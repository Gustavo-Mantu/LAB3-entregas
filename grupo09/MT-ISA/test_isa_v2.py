"""Regression tests for Lab 3c v2 encodings and memory side effects."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from assembler import assemble
from disassembler import disassemble
from simulator import Machine, MachineError, run


class IsaV2Tests(unittest.TestCase):
    def image(self, instructions, target="lab3c-v2"):
        with TemporaryDirectory() as directory:
            source = Path(directory) / "main.asm"
            source.write_text(f".ORIG x3000\n{instructions}\n.END\n", encoding="utf-8")
            return assemble(source, target=target).image

    def test_encodings_and_v1_rejection(self):
        instructions = "LDRX R3, R4, R5\nSTR.POST R7, R2"
        words = (0x2200 | (3 << 6) | (4 << 3) | 5, 0x4201 | (7 << 6) | (2 << 3))
        expected = b"\x30\x00" + b"".join(word.to_bytes(2, "big") for word in words)
        self.assertEqual(self.image(instructions), expected)
        self.assertEqual(
            disassemble(expected, target="lab3c-v2").splitlines()[1:-1],
            ["    LDRX R3, R4, R5", "    STR.POST R7, R2"],
        )
        for mnemonic in instructions.splitlines():
            for target in ("lc3", "lab3c"):
                with self.subTest(mnemonic=mnemonic, target=target), self.assertRaises(ValueError):
                    self.image(mnemonic, target=target)

    def test_indexed_load_word_stride_and_register_alias(self):
        image = self.image("""
            LEA R1, table
            ADD R2, R2, #1
            LDRX R3, R1, R2
            LDRX R1, R1, R2
            HALT
        table .FILL x0007
            .FILL xBEEF
        """)
        machine = run(image, target="lab3c-v2")
        self.assertEqual(machine.registers[1:4], [0xBEEF, 1, 0xBEEF])
        self.assertEqual(machine.cc, 4)
        self.assertEqual(machine.carry, 0)
        self.assertEqual(machine.metrics()["extension_counts"], {"LDRX": 2})

    def test_indexed_load_wrap_and_unchanged_carry(self):
        image = self.image("LDRX R0, R1, R2\nHALT")
        machine = Machine(image, target="lab3c-v2")
        machine.registers[2] = 0xFFFF
        machine.carry = 1
        machine.memory[0xFFFE:0x10000] = b"\x00\x2A"
        machine.step()
        self.assertEqual(machine.registers[0], 42)
        self.assertEqual(machine.cc, 1)
        self.assertEqual(machine.carry, 1)
        self.assertEqual(machine.read_bytes, {0xFFFE, 0xFFFF})

    def test_post_store_value_before_wrapping_base_increment(self):
        image = self.image("STR.POST R2, R2\nHALT")
        machine = Machine(image, target="lab3c-v2")
        machine.registers[2] = 0xFFFE
        machine.step()
        self.assertEqual(machine.read_word(0xFFFE), 0xFFFE)
        self.assertEqual(machine.registers[2], 0)
        self.assertEqual(machine.cc, 2)
        self.assertEqual(machine.carry, 1)
        self.assertEqual(machine.written_bytes, {0xFFFE, 0xFFFF})
        self.assertEqual(machine.metrics()["extension_counts"], {"STR.POST": 1})

    def test_odd_address_errors_preserve_registers_and_data(self):
        for operation in ("LDRX R0, R1, R2", "STR.POST R0, R1"):
            with self.subTest(operation=operation):
                machine = Machine(self.image(operation), target="lab3c-v2")
                machine.registers[:3] = [123, 0x7001, 2]
                before = machine.registers.copy()
                with self.assertRaisesRegex(MachineError, "Dirección de palabra impar"):
                    machine.step()
                self.assertEqual(machine.registers, before)
                self.assertFalse(machine.read_bytes)
                self.assertFalse(machine.written_bytes)

    def test_v2_runs_v1_programs(self):
        image = self.image("""
            LEA R4, data
            ADD R0, R0, #-7
            STR R0, R4, #0
            LDR R1, R4, #0
            HALT
        data .FILL #0
        """, target="lab3c")
        reference = run(image, target="lab3c")
        v2 = run(image, target="lab3c-v2")
        self.assertEqual(v2.registers, reference.registers)
        self.assertEqual(v2.memory, reference.memory)
        self.assertEqual(v2.steps, reference.steps)
        self.assertEqual(v2.metrics()["extension_counts"], {})

    def test_instruction_families_distinguish_shared_opcodes(self):
        image = self.image("""
            LEA R1, data
            ADD R2, R2, #1
            AND R2, R2, R2
            SUB R0, R0, R0
            ADC R0, R0, R0
            LDRX R3, R1, R2
            OR R3, R3, R3
            STR.POST R3, R1
            JSR subroutine
            HALT
        subroutine RET
        data .FILL #7
            .FILL #8
        """)
        machine = Machine(image, target="lab3c-v2", track_instruction_families=True).execute()
        self.assertEqual(machine.instruction_family_counts(), {
            "Aritmética": 3,
            "Lógica y bits": 2,
            "Lecturas de memoria": 1,
            "Escrituras de memoria": 1,
            "Cálculo de direcciones": 1,
            "Control de flujo": 2,
            "Llamadas TRAP": 1,
            "Reservadas": 0,
        })
        self.assertEqual(sum(machine.instruction_family_counts().values()), machine.steps)
        untracked_metrics = run(image, target="lab3c-v2").metrics()
        self.assertEqual(machine.metrics(), untracked_metrics)


if __name__ == "__main__":
    unittest.main()
