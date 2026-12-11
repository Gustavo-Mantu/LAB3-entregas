"""Pruebas de lc3/simulator/decoder.py (ejecutar desde la carpeta raíz Lab3C).

Además de casos puntuales, se decodifican las 65.536 palabras y se comparan con una
decodificación de referencia escrita acá con aritmética de bits directa, a partir
del apéndice A de LC-3 (sin usar lc3.isa), para que la tabla de campos y el
decodificador no puedan validarse a sí mismos.
"""

import unittest

from lc3.errors import IllegalOpcodeError
from lc3.isa import InstructionFormat
from lc3.simulator.decoder import DecodedInstruction, decode

F = InstructionFormat


def _sext(value, bits):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


def _reference(word):
    """(mnemónico, formato, campos) según el apéndice A, o None si es 1101."""
    op = word >> 12
    dr, sr1 = (word >> 9) & 7, (word >> 6) & 7
    pc9 = _sext(word, 9)
    if op in (0b0001, 0b0101):
        name = "ADD" if op == 0b0001 else "AND"
        if word & 0x20:
            return name, F.OPERATE_IMM, {"dr": dr, "sr1": sr1, "imm": _sext(word, 5)}
        return name, F.OPERATE_REG, {"dr": dr, "sr1": sr1, "sr2": word & 7}
    if op == 0b1001:
        return "NOT", F.NOT, {"dr": dr, "sr1": sr1}
    if op == 0b0000:
        return "BR", F.BRANCH, {"nzp": dr, "offset": pc9}
    pc_relative = {0b0010: "LD", 0b1010: "LDI", 0b1110: "LEA", 0b0011: "ST", 0b1011: "STI"}
    if op in pc_relative:
        return pc_relative[op], F.PC_RELATIVE, {"reg": dr, "offset": pc9}
    if op in (0b0110, 0b0111):
        return ("LDR" if op == 0b0110 else "STR"), F.BASE_OFFSET, {
            "reg": dr, "base": sr1, "offset": _sext(word, 6)}
    if op == 0b1100:
        return "JMP", F.JUMP, {"base": sr1}
    if op == 0b0100:
        if word & 0x800:
            return "JSR", F.JSR, {"offset": _sext(word, 11)}
        return "JSRR", F.JSRR, {"base": sr1}
    if op == 0b1111:
        return "TRAP", F.TRAP, {"vector": word & 0xFF}
    if op == 0b1000:
        return "RTI", F.RTI, {}
    return None                                            # 1101


_ALL_FIELDS = ("dr", "sr1", "sr2", "imm", "reg", "base", "offset", "nzp", "vector")


class TestExhaustive(unittest.TestCase):

    def test_every_16_bit_word_matches_the_reference(self):
        illegal = 0
        for word in range(0x10000):
            expected = _reference(word)
            if expected is None:
                illegal += 1
                with self.assertRaises(IllegalOpcodeError):
                    decode(word)
                continue
            got = decode(word)
            mnemonic, fmt, fields = expected
            actual = {name: getattr(got, name) for name in _ALL_FIELDS
                      if getattr(got, name) is not None}
            if (got.mnemonic, got.fmt, actual, got.word, got.opcode) != \
                    (mnemonic, fmt, fields, word, word >> 12):
                self.fail(f"x{word:04X}: se obtuvo {got}, se esperaba {expected}")
        self.assertEqual(illegal, 4096)                    # todas las palabras 1101xxxx...


class TestKnownWords(unittest.TestCase):
    """Codificaciones LC-3 estándar escritas a mano."""

    def check(self, word, mnemonic, fmt, **fields):
        got = decode(word)
        self.assertEqual(got.mnemonic, mnemonic)
        self.assertIs(got.fmt, fmt)
        for name, value in fields.items():
            self.assertEqual(getattr(got, name), value, name)

    def test_add_immediate_negative(self):                # ADD R1, R2, #-1
        self.check(0x12BF, "ADD", F.OPERATE_IMM, dr=1, sr1=2, imm=-1, sr2=None)

    def test_add_register(self):                          # ADD R1, R2, R3
        self.check(0x1283, "ADD", F.OPERATE_REG, dr=1, sr1=2, sr2=3, imm=None)

    def test_and_clear(self):                             # AND R0, R0, #0
        self.check(0x5020, "AND", F.OPERATE_IMM, dr=0, sr1=0, imm=0)

    def test_not(self):                                   # NOT R0, R1
        self.check(0x907F, "NOT", F.NOT, dr=0, sr1=1)

    def test_ret_is_jmp_r7(self):
        self.check(0xC1C0, "JMP", F.JUMP, base=7)

    def test_halt_is_trap_x25(self):
        self.check(0xF025, "TRAP", F.TRAP, vector=0x25)

    def test_brnzp(self):                                 # BRnzp #5
        self.check(0x0E05, "BR", F.BRANCH, nzp=0b111, offset=5)

    def test_br_never(self):                              # nzp = 000: válida, nunca salta
        self.check(0x0000, "BR", F.BRANCH, nzp=0, offset=0)

    def test_jsr_and_jsrr(self):
        self.check(0x4BFF, "JSR", F.JSR, offset=1023)
        self.check(0x4C00, "JSR", F.JSR, offset=-1024)
        self.check(0x41C0, "JSRR", F.JSRR, base=7)        # JSRR R7

    def test_ldr_str_offset6_limits(self):
        self.check(0x6F9F, "LDR", F.BASE_OFFSET, reg=7, base=6, offset=31)
        self.check(0x7FA0, "STR", F.BASE_OFFSET, reg=7, base=6, offset=-32)

    def test_pc_relative_offset9_limits(self):
        self.check(0x20FF, "LD", F.PC_RELATIVE, reg=0, offset=255)
        self.check(0x3100, "ST", F.PC_RELATIVE, reg=0, offset=-256)
        self.check(0xE1FF, "LEA", F.PC_RELATIVE, reg=0, offset=-1)
        self.check(0xA401, "LDI", F.PC_RELATIVE, reg=2, offset=1)
        self.check(0xB7FE, "STI", F.PC_RELATIVE, reg=3, offset=-2)

    def test_imm5_limits(self):
        self.check(0x102F, "ADD", F.OPERATE_IMM, imm=15)
        self.check(0x1030, "ADD", F.OPERATE_IMM, imm=-16)

    def test_rti(self):
        self.check(0x8000, "RTI", F.RTI)


class TestUnusedBitsAreIgnored(unittest.TestCase):
    """El hardware no interpreta los campos no usados; el decodificador tampoco."""

    def test_not_with_other_low_bits(self):
        self.assertEqual(decode(0x9040).mnemonic, "NOT")             # bits 5..0 = 000000
        self.assertEqual(decode(0x9040).sr1, decode(0x907F).sr1)

    def test_add_register_with_bits_4_3_set(self):
        got = decode(0x129B)                                          # bits 4..3 = 11
        self.assertEqual((got.mnemonic, got.sr2), ("ADD", 3))

    def test_jmp_trap_rti_with_garbage(self):
        self.assertEqual(decode(0xCFFF).base, 7)
        self.assertEqual(decode(0xFF25).vector, 0x25)
        self.assertEqual(decode(0x8FFF).mnemonic, "RTI")
        self.assertEqual(decode(0x47FF).base, 7)                     # JSRR con basura


class TestErrors(unittest.TestCase):

    def test_reserved_opcode(self):
        for word in (0xD000, 0xDFFF):
            with self.subTest(word=hex(word)):
                with self.assertRaises(IllegalOpcodeError) as caught:
                    decode(word)
                self.assertEqual(caught.exception.word, word)
                self.assertIsNone(caught.exception.address)

    def test_usage_errors(self):
        for bad in (-1, 0x10000):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    decode(bad)
        for bad in (True, "x1234", 1.0, None):
            with self.subTest(bad=bad):
                with self.assertRaises(TypeError):
                    decode(bad)


class TestResult(unittest.TestCase):

    def test_decoded_instruction_is_immutable(self):
        got = decode(0x1283)
        with self.assertRaises(AttributeError):
            got.dr = 5

    def test_equal_words_decode_equal(self):
        self.assertEqual(decode(0x1283), decode(0x1283))
        self.assertIsInstance(decode(0x1283), DecodedInstruction)


if __name__ == "__main__":
    unittest.main()
