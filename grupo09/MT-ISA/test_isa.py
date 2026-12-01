"""Regression tests for instruction encoding, linking and execution."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from random import Random

from assembler import assemble
from simulator import Machine, MachineError, run


class IsaTests(unittest.TestCase):
    def program(self, source, *, target="lab3c", modules=None):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            path = folder / "main.asm"
            path.write_text(source, encoding="utf-8")
            for name, body in (modules or {}).items():
                (folder / name).write_text(body, encoding="utf-8")
            binary = assemble(path, target=target)
        return run(binary.image, target=target)

    def test_byte_operations_alignment_and_signed_extension(self):
        machine = self.program("""
            .ORIG x3000
            BR entry
        sample .BYTE xFE
        entry LEA R1, aligned
            LD R0, initial
            LEA R5, sample
            LDBL R0, R5, #0
            STBL R0, R1, #1
            SEXT8 R2, R0
            STBH R0, R1, #0
            LDBH R3, R1, #1
            LDR R4, R1, #0
            HALT
        initial .FILL xAB12
        aligned .FILL #0
            .END
        """)
        self.assertEqual(machine.registers[0], 0xABFE)
        self.assertEqual(machine.registers[2:5], [0xFFFE, 0xFE00, 0xABFE])

    def test_native_arithmetic_and_in_place_pairs(self):
        machine = self.program("""
            .ORIG x3000
            AND R4, R4, #0
            ADD R4, R4, #-7
            ADD R5, R5, #3
            MULW R0, R4, R5
            ADD R4, R4, #3
            DIVW R0, R0, R4
            ASR R2, R4, #1
            SHLW R4, R0, #1
            HALT
            .END
        """)
        self.assertEqual(machine.registers[:6], [5, 0xFFFF, 0xFFFE, 0, 10, 0xFFFE])

    def test_unsigned_arithmetic_and_carry(self):
        machine = self.program("""
            .ORIG x3000
            LD R2, positive
            ADD R3, R3, #2
            MULUW R0, R2, R3
            DIVUW R0, R0, R3
            ADD R4, R4, #-1
            ADD R4, R4, #1
            ADC R4, R4, R4
            SUB R5, R5, R4
            SBC R5, R4, R4
            HALT
        positive .FILL xFEDC
            .END
        """)
        self.assertEqual(machine.registers[:2], [0xFEDC, 0])
        self.assertEqual(machine.registers[4:6], [1, 0xFFFF])

    def test_dependencies_and_far_branches(self):
        machine = self.program("""
            .ORIG x3000
            .EXTERNAL A-START
            LEA R1, entry
            BR entry
            .BLKW #140
        entry LD R2, address
            JSRR R2
            HALT
        address .FILL A-START
            .END
        """, modules={
            "A.asm": """
                .EXTERNAL B-ANSWER
            START LD R0, value
                RET
            value .FILL B-ANSWER
                .END
            """,
            "B.asm": "ANSWER .FILL #42\n.END\n",
        })
        self.assertEqual(machine.read_word(machine.registers[0]), 42)
        self.assertEqual(machine.steps, 7)

    def test_packed_string_and_alignment_after_odd_length(self):
        machine = self.program("""
            .ORIG x3000
            LEA R0, text
            TRAP x26
            BR entry
        text .ASCIZ "ab"
        entry HALT
            .END
        """)
        self.assertEqual(machine.output, "ab")
        self.assertEqual(machine.steps, 4)

    def test_odd_jump_and_division_by_zero(self):
        programs = [
            ("ADD R1, R1, #1\nJMP R1", "Destino de salto impar"),
            ("DIVUW R0, R2, R4", "División por cero"),
        ]
        for instructions, message in programs:
            with self.subTest(instructions=instructions), self.assertRaisesRegex(MachineError, message):
                self.program(f".ORIG x3000\n{instructions}\nHALT\n.END\n")

    def test_formatter_preserves_legacy_fraction_truncation(self):
        root = Path(__file__).resolve().parent
        engines = []
        with TemporaryDirectory() as directory:
            main = Path(directory) / "check.asm"
            main.write_text(
                ".ORIG x3000\n.EXTERNAL G27_TODEC-TODEC\nHALT\n.END\n",
                encoding="utf-8",
            )
            for paths in [(root / "ported",), (root / "optimized", root / "ported")]:
                engines.append(assemble(main, module_dirs=paths))

        random = Random(27)
        samples = [
            (integer, fraction, mode)
            for integer, fraction in [(0, 0), (0, 3), (0, 127), (0, 4096),
                                      (0x8000, 0), (0xFFFF, 0xFFFF), (32767, 65535)]
            for mode in range(8)
        ]
        samples.extend(
            (random.randrange(65536), random.randrange(65536), random.randrange(8))
            for _ in range(50)
        )
        for integer, fraction, mode in samples:
            strings = []
            for binary in engines:
                machine = Machine(binary.image)
                machine.pc = binary.symbols["G27_TODEC-TODEC"]
                machine.registers[:4] = [integer, fraction, 0x7000, mode]
                machine.registers[7] = binary.origin
                machine.execute()
                result = []
                for address in range(0x7000, 0x7000 + 34, 2):
                    word = machine.read_word(address)
                    if word == 0:
                        break
                    result.append(chr(word))
                strings.append("".join(result))
            self.assertEqual(*strings, msg=(integer, fraction, mode))


if __name__ == "__main__":
    unittest.main()
