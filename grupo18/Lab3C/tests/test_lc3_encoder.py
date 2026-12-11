"""Pruebas de lc3/assembler/encoder.py (ejecutar desde la carpeta raíz Lab3C).

Las codificaciones esperadas están calculadas a mano a partir del apéndice A de LC-3
y escritas como constantes; el encoder no se usa como oráculo de sí mismo. Cada
comentario muestra los campos de la palabra esperada.
"""

import unittest

from lc3.assembler.encoder import encode, pack
from lc3.assembler.lexer import lex
from lc3.assembler.parser import parse
from lc3.assembler.symbols import build_symbol_table
from lc3.errors import DiagnosticKind, Severity, Stage
from lc3.isa import InstructionFormat
from lc3.object_module import ExternalName, RelocationKind


def encode_text(text):
    lines, d1 = lex(text, "t.asm")
    program, d2 = parse(lines, "t.asm")
    table, d3 = build_symbol_table(program, "t.asm")
    assert not (d1 + d2) and table is not None, d1 + d2 + d3
    return encode(program, table, "t.asm")


def words(text):
    encoded, diagnostics = encode_text(text + "\n.END")
    assert encoded is not None and not diagnostics, diagnostics
    return list(encoded.words)


def word(instruction):
    return words(instruction)[0]


class TestPack(unittest.TestCase):

    def test_fixed_fields_come_from_the_isa(self):
        # NOT: 1001 DR SR 111111
        self.assertEqual(pack(InstructionFormat.NOT, 0b1001, dr=0, sr1=1), 0x907F)

    def test_negative_values_use_twos_complement_in_the_field(self):
        self.assertEqual(pack(InstructionFormat.OPERATE_IMM, 1, dr=1, sr1=2, imm5=-1), 0x12BF)

    def test_out_of_range_is_never_truncated(self):
        with self.assertRaises(ValueError):
            pack(InstructionFormat.OPERATE_IMM, 1, dr=0, sr1=0, imm5=16)
        with self.assertRaises(ValueError):
            pack(InstructionFormat.TRAP, 15, trapvect8=256)
        with self.assertRaises(ValueError):
            pack(InstructionFormat.OPERATE_REG, 1, dr=8, sr1=0, sr2=0)

    def test_missing_or_extra_fields(self):
        with self.assertRaises(ValueError):
            pack(InstructionFormat.NOT, 9, dr=0)
        with self.assertRaises(ValueError):
            pack(InstructionFormat.NOT, 9, dr=0, sr1=0, sr2=0)


class TestEveryInstruction(unittest.TestCase):

    def test_operate(self):
        cases = {
            "ADD R1, R2, R3": 0x1283,     # 0001 001 010 0 00 011
            "ADD R1, R2, #-1": 0x12BF,    # 0001 001 010 1 11111
            "ADD R7, R7, #15": 0x1FEF,    # 0001 111 111 1 01111
            "ADD R0, R0, #-16": 0x1030,   # 0001 000 000 1 10000
            "AND R0, R0, #0": 0x5020,     # 0101 000 000 1 00000
            "AND R3, R4, R5": 0x5705,     # 0101 011 100 0 00 101
            "NOT R0, R1": 0x907F,         # 1001 000 001 111111
            "NOT R7, R6": 0x9FBF,         # 1001 111 110 111111
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(word(text), expected)

    def test_every_branch_variant_with_offset_zero(self):
        cases = {"BRn": 0x0800, "BRz": 0x0400, "BRp": 0x0200, "BRnz": 0x0C00,
                 "BRnp": 0x0A00, "BRzp": 0x0600, "BRnzp": 0x0E00, "BR": 0x0E00}
        for mnemonic, expected in cases.items():
            with self.subTest(mnemonic=mnemonic):
                self.assertEqual(words(f"{mnemonic} SIG\nSIG HALT")[0], expected)

    def test_jumps(self):
        self.assertEqual(word("JMP R2"), 0xC080)        # 1100 000 010 000000
        self.assertEqual(word("JSRR R3"), 0x40C0)       # 0100 0 00 011 000000
        self.assertEqual(word("JSR #-1"), 0x4FFF)       # 0100 1 11111111111
        self.assertEqual(word("JSR #1023"), 0x4BFF)
        self.assertEqual(word("JSR #-1024"), 0x4C00)
        self.assertEqual(word("RTI"), 0x8000)

    def test_memory(self):
        cases = {
            "LD R0, #2": 0x2002,          # 0010 000 000000010
            "LDI R1, #-1": 0xA3FF,        # 1010 001 111111111
            "LEA R2, #0": 0xE400,         # 1110 010 000000000
            "ST R3, #255": 0x36FF,        # 0011 011 011111111
            "STI R4, #-256": 0xB900,      # 1011 100 100000000
            "LDR R5, R6, #-32": 0x6BA0,   # 0110 101 110 100000
            "STR R0, R6, #31": 0x719F,    # 0111 000 110 011111
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(word(text), expected)

    def test_trap_and_aliases(self):
        cases = {"TRAP x25": 0xF025, "TRAP #0": 0xF000, "TRAP xFF": 0xF0FF, "RET": 0xC1C0,
                 "GETC": 0xF020, "OUT": 0xF021, "PUTS": 0xF022, "IN": 0xF023,
                 "PUTSP": 0xF024, "HALT": 0xF025}
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(word(text), expected)


class TestPcOffsets(unittest.TestCase):

    def test_forward_and_backward_labels(self):
        program = """
START LD R0, DATA      ; 0: DATA(4) - 1 = 3   -> 0010 000 000000011
      BRz START        ; 1: 0 - 2 = -2        -> 0000 010 111111110
      JSR SUB          ; 2: SUB(5) - 3 = 2    -> 0100 1 00000000010
      HALT             ; 3
DATA  .FILL #-1        ; 4
SUB   RET              ; 5
"""
        self.assertEqual(words(program), [0x2003, 0x05FE, 0x4802, 0xF025, 0xFFFF, 0xC1C0])

    def test_lea_ldi_st_sti_use_the_incremented_pc(self):
        self.assertEqual(words("LEA R0, X\nLDI R1, X\nST R2, X\nSTI R3, X\nX .FILL #0")[:4],
                         [0xE003, 0xA202, 0x3401, 0xB600])

    def test_pc9_limits_with_labels(self):
        self.assertEqual(words("LD R0, FAR\n.BLKW #255\nFAR .FILL #0")[0], 0x20FF)
        self.assertEqual(words("FAR .FILL #0\n.BLKW #254\nLD R0, FAR")[-1], 0x2100)

    def test_pc11_limits_with_labels(self):
        self.assertEqual(words("JSR FAR\n.BLKW #1023\nFAR RET")[0], 0x4BFF)
        self.assertEqual(words("FAR RET\n.BLKW #1022\nJSR FAR")[-1], 0x4C00)

    def test_result_does_not_depend_on_orig(self):
        text = "LD R0, X\nBR #-2\nX .FILL #7"
        self.assertEqual(words(".ORIG x3000\n" + text), words(text))


class TestOffsetErrors(unittest.TestCase):

    def error_of(self, text):
        encoded, diagnostics = encode_text(text + "\n.END")
        self.assertIsNone(encoded)
        self.assertTrue(all(d.stage is Stage.ENCODER for d in diagnostics))
        return diagnostics

    def test_pc9_one_past_each_limit(self):
        for text in ("LD R0, FAR\n.BLKW #256\nFAR .FILL #0",
                     "FAR .FILL #0\n.BLKW #255\nLD R0, FAR",
                     "BRz FAR\n.BLKW #256\nFAR HALT"):
            with self.subTest(text=text.splitlines()[0]):
                diagnostics = self.error_of(text)
                self.assertEqual([d.kind for d in diagnostics], [DiagnosticKind.OFFSET_RANGE])
                self.assertIn("FAR", diagnostics[0].message)

    def test_pc11_one_past_the_limit(self):
        diagnostics = self.error_of("JSR FAR\n.BLKW #1024\nFAR RET")
        self.assertEqual(diagnostics[0].kind, DiagnosticKind.OFFSET_RANGE)
        self.assertEqual(diagnostics[0].line, 1)

    def test_undefined_labels(self):
        diagnostics = self.error_of("LD R0, NADA\nBR OTRA\n.FILL TAMPOCO\nHALT")
        self.assertEqual([(d.kind, d.line) for d in diagnostics],
                         [(DiagnosticKind.UNDEFINED_LABEL, 1), (DiagnosticKind.UNDEFINED_LABEL, 2),
                          (DiagnosticKind.UNDEFINED_LABEL, 3)])

    def test_labels_are_case_sensitive(self):
        self.assertEqual(self.error_of("BR fin\nFIN HALT")[0].kind,
                         DiagnosticKind.UNDEFINED_LABEL)

    def test_external_used_without_declaration(self):
        self.assertEqual(self.error_of(".FILL M-X")[0].kind, DiagnosticKind.EXTERNAL)


class TestDirectives(unittest.TestCase):

    def test_fill_numbers(self):
        self.assertEqual(words(".FILL x3000\n.FILL #-32768\n.FILL #65535\n.FILL #-1\n.FILL #0"),
                         [0x3000, 0x8000, 0xFFFF, 0xFFFF, 0x0000])

    def test_blkw_and_stringz(self):
        self.assertEqual(words('.BLKW #3\n.STRINGZ "Hi\\n"\n.STRINGZ ""'),
                         [0, 0, 0, 0x48, 0x69, 0x0A, 0x00, 0x00])

    def test_fill_local_label_with_orig(self):
        encoded, _ = encode_text(".ORIG x3000\nHALT\nP .FILL X\nX .FILL #9\n.END")
        self.assertEqual(list(encoded.words), [0xF025, 0x3002, 0x0009])
        (reloc,) = encoded.relocations
        self.assertEqual((reloc.offset, reloc.kind, reloc.symbol),
                         (1, RelocationKind.LOCAL_ABSOLUTE, "X"))
        self.assertEqual(reloc.location.line, 3)

    def test_fill_local_label_without_orig(self):
        encoded, _ = encode_text("HALT\nP .FILL X\nX .FILL #9\n.END")
        self.assertEqual(list(encoded.words), [0xF025, 0x0002, 0x0009])

    def test_fill_external_is_zero_and_pending(self):
        encoded, diagnostics = encode_text(".EXTERNAL MOD-ETQ\nP .FILL MOD-ETQ\n.END")
        self.assertEqual((list(encoded.words), diagnostics), ([0], ()))
        (reloc,) = encoded.relocations
        self.assertEqual((reloc.offset, reloc.kind, reloc.symbol, reloc.external),
                         (0, RelocationKind.EXTERNAL_ABSOLUTE, "MOD-ETQ",
                          ExternalName("MOD", "ETQ")))

    def test_unused_external_is_a_warning(self):
        encoded, diagnostics = encode_text(".EXTERNAL M-X\nHALT\n.END")
        self.assertIsNotNone(encoded)
        self.assertEqual([(d.severity, d.kind) for d in diagnostics],
                         [(Severity.WARNING, DiagnosticKind.UNUSED_EXTERNAL)])

    def test_line_map(self):
        encoded, _ = encode_text("HALT\n.BLKW #2\n; c\nRET\n.END")
        self.assertEqual(dict(encoded.line_map), {0: 1, 1: 2, 3: 4})


if __name__ == "__main__":
    unittest.main()
