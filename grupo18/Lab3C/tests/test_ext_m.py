"""Pruebas unitarias exhaustivas de la extensión M (MUL, MULH, MULHU, DIV, DIVU, MODU)."""

import unittest

from assembler.assembler import ParseErrors, assemble
from simulator.cpu import (
    CPU,
    CPUError,
    EXECUTION_ERRORS,
    DivisionByZeroError,
)
from simulator.decoder import ReservedFieldError, decode
from simulator.isa import INSTRUCTIONS_BY_MNEMONIC, MODE_IMMEDIATE, MODE_REGISTER
from simulator.loader import LoadedProgram
from simulator.runner import RunStatus, run_program

START = 0x3000


def _run_asm(lines, regs=None):
    """Ensambla y ejecuta un programa en `CPU`; devuelve la CPU tras HALT."""
    src = "\n".join([".ORIG x3000", *lines, "HALT", ".END"])
    prog = assemble(src)
    cpu = CPU()
    cpu.load_program(prog.data, prog.origin)
    if regs:
        for r, val in regs.items():
            cpu.registers.write(r, val)
    cpu.run()
    return cpu


class TestExtensionMEncodingDecoding(unittest.TestCase):
    """Codificación (assembler) y decodificación (decoder) en Formato A."""

    M_MNEMONICS = (
        ("MUL",   0b11010),
        ("MULH",  0b11011),
        ("MULHU", 0b11100),
        ("DIV",   0b11101),
        ("DIVU",  0b11110),
        ("MODU",  0b11111),
    )

    def test_register_mode_roundtrip(self):
        for mnemonic, opcode in self.M_MNEMONICS:
            with self.subTest(mnemonic=mnemonic):
                prog = assemble(f".ORIG x3000\n{mnemonic} R3, R5, R2\n.END")
                word = int.from_bytes(prog.data, "little")
                expected = (opcode << 11) | (3 << 8) | (5 << 5) | 2
                self.assertEqual(word, expected)
                d = decode(word)
                self.assertEqual(d.mnemonic, mnemonic)
                self.assertEqual(d.opcode, opcode)
                self.assertEqual((d.dr, d.sr1, d.mode, d.sr2), (3, 5, MODE_REGISTER, 2))
                self.assertIsNone(d.imm)

    def test_immediate_mode_positive_and_negative_bounds(self):
        for mnemonic, opcode in self.M_MNEMONICS:
            for imm, imm4 in ((-8, 0b1000), (-1, 0b1111), (0, 0b0000), (7, 0b0111)):
                with self.subTest(mnemonic=mnemonic, imm=imm):
                    prog = assemble(f".ORIG x3000\n{mnemonic} R1, R6, #{imm}\n.END")
                    word = int.from_bytes(prog.data, "little")
                    expected = (opcode << 11) | (1 << 8) | (6 << 5) | (1 << 4) | imm4
                    self.assertEqual(word, expected)
                    d = decode(word)
                    self.assertEqual(d.mnemonic, mnemonic)
                    self.assertEqual((d.dr, d.sr1, d.mode, d.imm), (1, 6, MODE_IMMEDIATE, imm))
                    self.assertIsNone(d.sr2)

    def test_immediate_out_of_range_rejected_by_assembler(self):
        for mnemonic, _ in self.M_MNEMONICS:
            for bad_imm in (-9, 8):
                with self.subTest(mnemonic=mnemonic, bad_imm=bad_imm):
                    with self.assertRaises(ParseErrors):
                        assemble(f".ORIG x3000\n{mnemonic} R0, R1, #{bad_imm}\n.END")

    def test_reserved_bit3_in_register_mode_rejected_by_decoder(self):
        for mnemonic, opcode in self.M_MNEMONICS:
            with self.subTest(mnemonic=mnemonic):
                bad_word = (opcode << 11) | (1 << 8) | (2 << 5) | 0b1000
                with self.assertRaises(ReservedFieldError):
                    decode(bad_word)


class TestExtensionMSemantics(unittest.TestCase):
    """Semántica de 16 bits, casos borde, banderas N/Z/P y PC += 2."""

    def test_pc_advances_by_two(self):
        for mnemonic in ("MUL", "MULH", "MULHU", "DIV", "DIVU", "MODU"):
            with self.subTest(mnemonic=mnemonic):
                prog = assemble(f".ORIG x3000\n{mnemonic} R0, R1, #2\n.END")
                cpu = CPU()
                cpu.load_program(prog.data, prog.origin)
                cpu.registers.write(1, 10)
                cpu.step()
                self.assertEqual(cpu.registers.pc, START + 2)
                self.assertEqual(cpu.instruction_count, 1)

    def test_mul_low16_and_flags(self):
        cases = [
            # (r1, r2, esperado, nzp)
            (0, 12345, 0x0000, (False, True, False)),
            (3, 7, 21, (False, False, True)),
            (0xFFFD, 7, (-21) & 0xFFFF, (True, False, False)),       # -3 * 7
            (0xFFFD, 0xFFF9, 21, (False, False, True)),              # -3 * -7
            (0x8000, 0xFFFF, 0x8000, (True, False, False)),          # -32768 * -1 -> 0x8000 (low 16)
            (0x8000, 0x8000, 0x0000, (False, True, False)),          # (-32768)^2 low 16 = 0
            (0xFFFF, 0xFFFF, 0x0001, (False, False, True)),          # -1 * -1 = 1
            (1000, 100, 100000 & 0xFFFF, (True, False, False)),      # 0x86A0 (bit 15 = 1 -> N)
        ]
        for a, b, expected, nzp in cases:
            with self.subTest(a=hex(a), b=hex(b)):
                cpu = _run_asm(["MUL R0, R1, R2"], {1: a, 2: b})
                self.assertEqual(cpu.registers.read(0), expected)
                self.assertEqual(cpu.registers.condition_codes, nzp)

        # Modo inmediato negativo
        cpu = _run_asm(["MUL R0, R1, #-1"], {1: 0x8000})
        self.assertEqual(cpu.registers.read(0), 0x8000)
        self.assertEqual(cpu.registers.condition_codes, (True, False, False))

    def test_mulh_signed_high16_and_flags(self):
        cases = [
            (0x8000, 0xFFFF, 0x0000, (False, True, False)),          # +32768 >> 16 = 0
            (0x8000, 0x8000, 0x4000, (False, False, True)),          # +1073741824 >> 16 = 0x4000
            (0xFFFF, 2, 0xFFFF, (True, False, False)),               # -2 >> 16 = -1 (0xFFFF)
            (0x7FFF, 0x7FFF, 0x3FFF, (False, False, True)),          # 32767^2 = 0x3FFF0001
            ((-20000) & 0xFFFF, 10000, ((-200000000) >> 16) & 0xFFFF, (True, False, False)),
        ]
        for a, b, expected, nzp in cases:
            with self.subTest(a=hex(a), b=hex(b)):
                cpu = _run_asm(["MULH R0, R1, R2"], {1: a, 2: b})
                self.assertEqual(cpu.registers.read(0), expected)
                self.assertEqual(cpu.registers.condition_codes, nzp)

        cpu = _run_asm(["MULH R0, R1, #-1"], {1: 0x8000})
        self.assertEqual(cpu.registers.read(0), 0x0000)
        self.assertEqual(cpu.registers.condition_codes, (False, True, False))

    def test_mulhu_unsigned_high16_and_flags(self):
        cases = [
            (0xFFFF, 0xFFFF, 0xFFFE, (True, False, False)),          # 65535^2 = 0xFFFE0001
            (0xFFFF, 2, 0x0001, (False, False, True)),
            (0x8000, 2, 0x0001, (False, False, True)),
            (0x8000, 0x8000, 0x4000, (False, False, True)),
            (100, 200, 0x0000, (False, True, False)),
        ]
        for a, b, expected, nzp in cases:
            with self.subTest(a=hex(a), b=hex(b)):
                cpu = _run_asm(["MULHU R0, R1, R2"], {1: a, 2: b})
                self.assertEqual(cpu.registers.read(0), expected)
                self.assertEqual(cpu.registers.condition_codes, nzp)

        # Inmediato negativo se convierte en patrón de 16 bits sin signo (-1 -> 0xFFFF)
        cpu = _run_asm(["MULHU R0, R1, #-1"], {1: 0xFFFF})
        self.assertEqual(cpu.registers.read(0), 0xFFFE)
        self.assertEqual(cpu.registers.condition_codes, (True, False, False))

    def test_div_signed_truncation_and_overflow_edge(self):
        cases = [
            (7, 2, 3, (False, False, True)),
            ((-7) & 0xFFFF, 2, (-3) & 0xFFFF, (True, False, False)),
            (7, (-2) & 0xFFFF, (-3) & 0xFFFF, (True, False, False)),
            ((-7) & 0xFFFF, (-2) & 0xFFFF, 3, (False, False, True)),
            (0, (-5) & 0xFFFF, 0, (False, True, False)),
            (0x8000, 0xFFFF, 0x8000, (True, False, False)),          # -32768 / -1 -> 0x8000
            (0x8000, 2, (-16384) & 0xFFFF, (True, False, False)),
        ]
        for a, b, expected, nzp in cases:
            with self.subTest(a=hex(a), b=hex(b)):
                cpu = _run_asm(["DIV R0, R1, R2"], {1: a, 2: b})
                self.assertEqual(cpu.registers.read(0), expected)
                self.assertEqual(cpu.registers.condition_codes, nzp)

        cpu = _run_asm(["DIV R0, R1, #-1"], {1: 0x8000})
        self.assertEqual(cpu.registers.read(0), 0x8000)

    def test_divu_and_modu_unsigned(self):
        divu_cases = [
            (0xFFFF, 2, 0x7FFF, (False, False, True)),
            (0x8000, 2, 0x4000, (False, False, True)),
            (0x8000, 0xFFFF, 0x0000, (False, True, False)),
            (0xFFFF, 1, 0xFFFF, (True, False, False)),
        ]
        for a, b, expected, nzp in divu_cases:
            with self.subTest(op="DIVU", a=hex(a), b=hex(b)):
                cpu = _run_asm(["DIVU R0, R1, R2"], {1: a, 2: b})
                self.assertEqual(cpu.registers.read(0), expected)
                self.assertEqual(cpu.registers.condition_codes, nzp)

        modu_cases = [
            (0xFFFF, 10, 5, (False, False, True)),
            (0x8000, 3, 2, (False, False, True)),
            (100, 10, 0, (False, True, False)),
            (5, 7, 5, (False, False, True)),
            (0xFFFF, 0x8000, 0x7FFF, (False, False, True)),
        ]
        for a, b, expected, nzp in modu_cases:
            with self.subTest(op="MODU", a=hex(a), b=hex(b)):
                cpu = _run_asm(["MODU R0, R1, R2"], {1: a, 2: b})
                self.assertEqual(cpu.registers.read(0), expected)
                self.assertEqual(cpu.registers.condition_codes, nzp)


class TestDivisionByZero(unittest.TestCase):
    """DivisionByZeroError restaura PC, no altera DR ni NZP ni instruction_count."""

    def test_hierarchy_and_execution_errors(self):
        err = DivisionByZeroError("división por cero")
        self.assertIsInstance(err, CPUError)
        self.assertIsInstance(err, EXECUTION_ERRORS)

    def test_precise_exception_restores_pc_and_state(self):
        for mnemonic in ("DIV", "DIVU", "MODU"):
            for line in (f"{mnemonic} R0, R1, R2", f"{mnemonic} R0, R1, #0"):
                with self.subTest(line=line):
                    prog = assemble(f".ORIG x3000\nADD R3, R3, #5\n{line}\nHALT\n.END")
                    cpu = CPU()
                    cpu.load_program(prog.data, prog.origin)
                    cpu.registers.write(0, 0x1234)
                    cpu.registers.write(1, 42)
                    cpu.registers.write(2, 0)
                    cpu.step()                              # ejecuta ADD -> PC = x3002, P = True
                    self.assertEqual(cpu.registers.pc, START + 2)
                    self.assertEqual(cpu.registers.condition_codes, (False, False, True))

                    with self.assertRaises(DivisionByZeroError):
                        cpu.step()

                    self.assertEqual(cpu.registers.pc, START + 2)
                    self.assertEqual(cpu.instruction_count, 1)
                    self.assertEqual(cpu.registers.read(0), 0x1234)
                    self.assertEqual(cpu.registers.condition_codes, (False, False, True))
                    self.assertFalse(cpu.halted)

    def test_runner_reports_division_by_zero(self):
        prog = assemble(".ORIG x3000\nDIVU R0, R1, #0\nHALT\n.END")
        res = run_program(LoadedProgram(origin=prog.origin, data=prog.data))
        self.assertIs(res.status, RunStatus.ERROR)
        self.assertEqual(res.error_type, "DivisionByZeroError")
        self.assertEqual(res.pc, START)
        self.assertEqual(res.instruction_count, 0)


if __name__ == "__main__":
    unittest.main()
