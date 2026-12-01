"""Regression tests for rebuilding code and data from binary images."""

from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from assembler import assemble
from disassembler import disassemble


ROOT = Path(__file__).resolve().parent


class ConverterTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def source(self, name, text):
        path = self.directory / name
        path.write_text(text, encoding="utf-8")
        return path

    def round_trip(self, image, target="lab3c", instruction_addresses=None):
        recreated = disassemble(image, target=target, instruction_addresses=instruction_addresses)
        regenerated = assemble(self.source("recreated.asm", recreated), target=target)
        self.assertEqual(regenerated.image, image)
        return recreated

    def invoke(self, *arguments):
        return subprocess.run(
            [sys.executable, str(ROOT / "converter.py"), *map(str, arguments)],
            capture_output=True, text=True, timeout=10,
        )

    def test_lc3_instruction_encodings(self):
        source = self.source("classic.asm", """
            .ORIG x4000
            BRnz #-256
            ADD R3, R4, #15
            ADD R3, R4, R2
            LD R1, #255
            ST R1, #-256
            JSR #1023
            JSRR R7
            AND R7, R2, #-16
            AND R3, R4, R2
            LDR R2, R4, #-32
            STR R3, R5, #31
            RTI
            NOT R4, R7
            LDI R5, #255
            STI R6, #-256
            JMP R6
            RET
            LEA R0, #255
            TRAP x82
            HALT
            .FILL xD000
            .END
        """)
        image = assemble(source, target="lc3").image
        text = self.round_trip(image, target="lc3")
        self.assertIn("JSRR R7", text)
        self.assertIn(".FILL xD000", text)

    def test_lab3c_alu_wide_and_far_instruction_encodings(self):
        source = self.source("isa.asm", """
            .ORIG x4400
            NOP
            BRp #127
            ADD R5, R6, #-16
            LD R1, #-128
            ST R2, #127
            JSR #-512
            JSRR R4
            AND R2, R2, #15
            LDR R7, R5, #-16
            STR R2, R1, #15
            RTI
            NOT R1, R3
            LDI R2, #-128
            STI R3, #127
            JMP R6
            ADD R6, R5, R4
            AND R7, R4, R1
            SUB R3, R4, R5
            XOR R5, R2, R7
            LEA R3, #0
            TRAP x7F
            SHL R0, R7, #15
            LSR R4, R1, R7
            ASR R1, R6, #0
            SHLW R2, R6, R3
            LSRW R4, R2, #5
            ASRW R6, R4, R7
            MULW R0, R7, R6
            MULUW R6, R5, R4
            DIVW R2, R6, R3
            DIVUW R4, R0, R3
            LDBL R1, R4, #-16
            LDBH R2, R5, #15
            STBL R3, R0, #-1
            STBH R2, R7, #1
            SEXT8 R6, R4
            ADC R3, R1, R0
            SBC R4, R0, R2
            OR R5, R7, R0
            LD R0, #128
            ST R1, #-129
            LEA R3, #255
            BRnp #-256
            HALT
            .END
        """)
        image = assemble(source).image
        text = self.round_trip(image)
        for operation in (
            "MULW", "MULUW", "DIVW", "DIVUW", "ASRW", "LDBL", "STBH", "SEXT8",
            "LD R0, #128", "ST R1, #-129", "LEA R3, #255", "BRnp #-256",
        ):
            with self.subTest(operation=operation):
                self.assertIn(operation.upper(), text.upper())

    def test_mixed_data_alignment_and_odd_tail(self):
        source = self.source("mixed.asm", """
            .ORIG x3FF0
            BR entry
        marker .BYTE x3F
        entry ADD R4, R4, #1
            HALT
        text .ASCIZ "go"
            .BYTE xAB, xCD
            .END
        """)
        image = assemble(source).image
        self.assertEqual(len(image) % 2, 1)
        mapped = self.round_trip(image, instruction_addresses={0x3FF0, 0x3FF4, 0x3FF6})
        self.assertIn(".BYTE x3F, x00", mapped)
        self.assertIn(".BYTE x67, x6F, x00, xAB, xCD", mapped)
        self.assertIn("ADD R4, R4, #1", mapped)
        self.round_trip(image)

    def test_raw_bits_round_trip_with_canonical_and_reserved_encodings(self):
        random = Random(9)
        words = [0x0000, 0x0001, 0xFFFF, 0x8001, 0xF125, 0xD000, 0x5FFF, 0x98FF]
        words.extend(random.randrange(1 << 16) for _ in range(384))
        image = b"\x00\x00" + b"".join(word.to_bytes(2, "big") for word in words)
        for target in ("lc3", "lab3c"):
            with self.subTest(target=target):
                self.round_trip(image, target=target)

    def test_cli_round_trip_with_map_and_external_module(self):
        source = self.source("main.asm", """
            .ORIG x3000
            .EXTERNAL HELPER-ENTRY
            LD R1, helper_pointer
            JSRR R1
            HALT
        helper_pointer .FILL HELPER-ENTRY
            .END
        """)
        self.source("helper.asm", "ENTRY ADD R0, R0, #9\nRET\n.END\n")
        image = self.directory / "main.bin"
        metadata = self.directory / "main.map.json"
        restored = self.directory / "restored.asm"

        encoded = self.invoke("ensamblar", source, "-o", image, "-I", self.directory, "--map", metadata)
        self.assertEqual(encoded.returncode, 0, encoded.stderr)
        decoded = self.invoke("desensamblar", image, "-o", restored, "--map", metadata)
        self.assertEqual(decoded.returncode, 0, decoded.stderr)
        text = restored.read_text(encoding="utf-8")
        self.assertIn("ADD R0, R0, #9", text)
        self.assertIn(".BYTE", text)
        self.assertEqual(assemble(restored).image, image.read_bytes())

        mismatched = self.invoke("desensamblar", image, "-o", restored, "--target", "lc3", "--map", metadata)
        self.assertNotEqual(mismatched.returncode, 0)
        self.assertEqual(restored.read_text(encoding="utf-8"), text)
        image.write_bytes(image.read_bytes() + b"\x00")
        stale = self.invoke("desensamblar", image, "-o", restored, "--map", metadata)
        self.assertNotEqual(stale.returncode, 0)
        self.assertEqual(restored.read_text(encoding="utf-8"), text)

    def test_image_bounds_and_truncated_words(self):
        self.round_trip(b"\x30\x00")
        self.round_trip(b"\x30\x00", target="lc3")
        self.round_trip(b"\x30\x00\xff")
        for image, target, addresses in (
            (b"\x30", "lab3c", None),
            (b"\x30\x01\x00\x00", "lab3c", None),
            (b"\xff\xfe\x00\x00\x00", "lab3c", None),
            (b"\x30\x00\xff", "lc3", None),
            (b"\x30\x00\x00\x00", "lab3c", {0x3001}),
            (b"\x30\x00\x00\x00", "lc3", {0x3001}),
        ):
            with self.subTest(image=image, target=target, addresses=addresses), self.assertRaises(ValueError):
                disassemble(image, target=target, instruction_addresses=addresses)

    def test_calculator_images_round_trip(self):
        variants = [
            ("lab3c", ROOT / "ported", (ROOT / "optimized", ROOT / "ported")),
            ("lc3", ROOT / "original", (ROOT / "original",)),
        ]
        for target, folder, modules in variants:
            with self.subTest(target=target):
                image = assemble(folder / "main_grupo27.asm", target=target, module_dirs=modules).image
                self.round_trip(image, target=target)


if __name__ == "__main__":
    unittest.main()
