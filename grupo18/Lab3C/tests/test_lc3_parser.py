"""Pruebas de lc3/assembler/parser.py (ejecutar desde la carpeta raíz Lab3C)."""

import unittest

from lc3.assembler.lexer import lex
from lc3.assembler.parser import (
    SIGNATURES,
    BlkwDirective,
    EndDirective,
    ExternalDirective,
    FillDirective,
    Immediate,
    Instruction,
    LabelRef,
    OrigDirective,
    Register,
    StringzDirective,
    field_range,
    keyword,
    parse,
)
from lc3.errors import DiagnosticKind, Severity
from lc3.isa import INSTRUCTIONS_BY_MNEMONIC
from lc3.object_module import ExternalName


def parse_text(text):
    lines, lex_diagnostics = lex(text, "t.asm")
    assert not lex_diagnostics, lex_diagnostics
    return parse(lines, "t.asm")


def one(text):
    program, diagnostics = parse_text(text)
    assert not diagnostics, diagnostics
    assert len(program.lines) == 1
    return program.lines[0]


def error(text):
    program, diagnostics = parse_text(text)
    errors = [d for d in diagnostics if d.severity is Severity.ERROR]
    assert len(errors) == 1, diagnostics
    return errors[0]


class TestKeywords(unittest.TestCase):

    def test_every_branch_variant(self):
        expected = {"BR": 0b111, "BRN": 0b100, "BRZ": 0b010, "BRP": 0b001, "BRNZ": 0b110,
                    "BRNP": 0b101, "BRZP": 0b011, "BRNZP": 0b111}
        for word, nzp in expected.items():
            for spelling in (word, word.lower(), "BR" + word[2:].lower()):
                with self.subTest(spelling=spelling):
                    self.assertEqual(keyword(spelling), ("instr", "BR", nzp))

    def test_branch_suffixes_must_be_in_nzp_order(self):
        for word in ("BRZN", "BRPN", "BRNN", "BRX"):
            with self.subTest(word=word):
                self.assertIsNone(keyword(word))

    def test_instructions_and_aliases_ignore_case(self):
        self.assertEqual(keyword("add"), ("instr", "ADD", None))
        self.assertEqual(keyword("Ret"), ("alias", "RET", None))
        self.assertIsNone(keyword("LOOP"))

    def test_signatures_cover_the_isa(self):
        self.assertEqual(set(SIGNATURES), set(INSTRUCTIONS_BY_MNEMONIC))

    def test_field_ranges_come_from_the_isa(self):
        self.assertEqual(field_range("imm5"), (-16, 15))
        self.assertEqual(field_range("offset6"), (-32, 31))
        self.assertEqual(field_range("pcoffset9"), (-256, 255))
        self.assertEqual(field_range("pcoffset11"), (-1024, 1023))
        self.assertEqual(field_range("trapvect8"), (0, 255))


class TestLabels(unittest.TestCase):

    def test_label_with_and_without_colon_and_alone(self):
        for text in ("LOOP ADD R1, R1, #-1", "LOOP: ADD R1, R1, #-1", "LOOP:ADD R1 R1 #-1"):
            with self.subTest(text=text):
                line = one(text)
                self.assertEqual(line.label, "LOOP")
                self.assertEqual(line.statement.mnemonic, "ADD")
        for text in ("LOOP", "LOOP:"):
            with self.subTest(text=text):
                self.assertEqual((one(text).label, one(text).statement), ("LOOP", None))

    def test_instruction_in_column_zero_is_not_a_label(self):
        line = one("ST R1, GUARDADO_R1")
        self.assertIsNone(line.label)
        self.assertEqual(line.statement.mnemonic, "ST")

    def test_labels_are_case_sensitive(self):
        self.assertEqual(one("guardado_r1 .FILL #0").label, "guardado_r1")

    def test_label_before_directive(self):
        line = one("DATO .FILL #5")
        self.assertEqual((line.label, line.statement), ("DATO", FillDirective(Immediate(5))))

    def test_invalid_label_names(self):
        for text in ("R3 ADD R1, R1, #1", "r7", "xFACE .FILL #1", "#5 HALT",
                     "MOD-ETQ .FILL #1", ", HALT"):
            with self.subTest(text=text):
                self.assertEqual(error(text).kind, DiagnosticKind.LABEL_NAME)

    def test_two_labels_is_an_unknown_instruction(self):
        self.assertEqual(error("UNO DOS").kind, DiagnosticKind.UNKNOWN_MNEMONIC)

    def test_label_cannot_go_with_orig_end_or_external(self):
        for text in ("A .ORIG x3000", "A .END", "A .EXTERNAL M-X"):
            with self.subTest(text=text):
                self.assertEqual(error(text).kind, DiagnosticKind.SYNTAX)


class TestInstructions(unittest.TestCase):

    def test_operands_with_commas_spaces_or_both(self):
        expected = (Register(1), Register(2), Immediate(-3))
        for text in ("ADD R1, R2, #-3", "ADD R1 R2 #-3", "ADD R1,R2,#-3", "add r1 ,r2, #-3"):
            with self.subTest(text=text):
                self.assertEqual(one(text).statement.operands, expected)

    def test_every_instruction_shape(self):
        cases = {
            "ADD R1, R2, R3": ("ADD", (Register(1), Register(2), Register(3))),
            "AND R0, R0, #0": ("AND", (Register(0), Register(0), Immediate(0))),
            "NOT R0, R1": ("NOT", (Register(0), Register(1))),
            "BRz FIN": ("BR", (LabelRef("FIN"),)),
            "JMP R2": ("JMP", (Register(2),)),
            "JSR SUB": ("JSR", (LabelRef("SUB"),)),
            "JSRR R3": ("JSRR", (Register(3),)),
            "LD R0, DATO": ("LD", (Register(0), LabelRef("DATO"))),
            "LDI R0, PTR": ("LDI", (Register(0), LabelRef("PTR"))),
            "LDR R1, R6, #-2": ("LDR", (Register(1), Register(6), Immediate(-2))),
            "LEA R0, MSG": ("LEA", (Register(0), LabelRef("MSG"))),
            "ST R1, DATO": ("ST", (Register(1), LabelRef("DATO"))),
            "STI R1, PTR": ("STI", (Register(1), LabelRef("PTR"))),
            "STR R1, R6, #3": ("STR", (Register(1), Register(6), Immediate(3))),
            "TRAP x25": ("TRAP", (Immediate(0x25),)),
            "RTI": ("RTI", ()),
        }
        for text, (mnemonic, operands) in cases.items():
            with self.subTest(text=text):
                statement = one(text).statement
                self.assertEqual((statement.mnemonic, statement.operands), (mnemonic, operands))

    def test_branch_keeps_its_mask_and_spelling(self):
        statement = one("BRnp LOOP").statement
        self.assertEqual((statement.nzp, statement.written), (0b101, "BRnp"))

    def test_numeric_pc_offset(self):
        self.assertEqual(one("BR #-3").statement.operands, (Immediate(-3),))

    def test_aliases_become_real_instructions(self):
        self.assertEqual(one("RET").statement, Instruction("JMP", (Register(7),), written="RET"))
        for alias, vector in (("GETC", 0x20), ("OUT", 0x21), ("PUTS", 0x22), ("IN", 0x23),
                              ("PUTSP", 0x24), ("HALT", 0x25)):
            with self.subTest(alias=alias):
                statement = one(alias.lower()).statement
                self.assertEqual((statement.mnemonic, statement.operands),
                                 ("TRAP", (Immediate(vector),)))

    def test_limits_that_are_accepted(self):
        for text in ("ADD R0, R0, #15", "ADD R0, R0, #-16", "LDR R0, R1, #31",
                     "STR R0, R1, #-32", "TRAP #0", "TRAP xFF", "BR #255", "BR #-256",
                     "JSR #1023", "JSR #-1024", "LD R0, #-256"):
            with self.subTest(text=text):
                one(text)


class TestInstructionErrors(unittest.TestCase):

    def check(self, text, kind):
        diagnostic = error(text)
        self.assertEqual(diagnostic.kind, kind, diagnostic.message)
        self.assertEqual((diagnostic.filename, diagnostic.line), ("t.asm", 1))

    def test_unknown_instruction(self):
        for text in ("MUL R1, R2, R3", "BRzn LOOP", "LOOP HALTX R0"):
            with self.subTest(text=text):
                self.check(text, DiagnosticKind.UNKNOWN_MNEMONIC)

    def test_nonexistent_register(self):
        for text in ("ADD R8, R1, R1", "NOT R0, R9", "JMP R10"):
            with self.subTest(text=text):
                self.check(text, DiagnosticKind.REGISTER)

    def test_operand_count(self):
        for text in ("ADD R1, R2", "NOT R1", "JMP", "TRAP", "RET R7", "HALT x25",
                     "LDR R1, R2", "RTI R0", "BR A, B"):
            with self.subTest(text=text):
                self.check(text, DiagnosticKind.OPERAND_COUNT)

    def test_operand_type(self):
        for text in ("ADD R1, R2, LOOP", "NOT R1, #1", "JMP LOOP", "LDR R1, R2, LOOP",
                     "TRAP R0", "LD #1, DATO", "BR R1"):
            with self.subTest(text=text):
                self.check(text, DiagnosticKind.OPERAND_TYPE)

    def test_immediate_out_of_range(self):
        for text in ("ADD R0, R0, #16", "ADD R0, R0, #-17", "AND R0, R0, x10",
                     "LDR R0, R1, #32", "STR R0, R1, #-33", "TRAP x100", "TRAP #-1"):
            with self.subTest(text=text):
                self.check(text, DiagnosticKind.IMMEDIATE_RANGE)

    def test_numeric_pc_offset_out_of_range(self):
        for text in ("BR #256", "BR #-257", "LD R0, #256", "JSR #1024", "JSR #-1025"):
            with self.subTest(text=text):
                self.check(text, DiagnosticKind.OFFSET_RANGE)

    def test_external_only_in_fill(self):
        for text in ("LD R0, M-X", "JSR M-X", "BR M-X", "LEA R0, M-X"):
            with self.subTest(text=text):
                self.check(text, DiagnosticKind.EXTERNAL)

    def test_stray_commas_and_colons(self):
        for text in ("ADD R1,, R2, R3", "ADD , R1, R2, R3", "ADD R1, R2, R3,", "ADD R1: R2 R3"):
            with self.subTest(text=text):
                self.check(text, DiagnosticKind.SYNTAX)


class TestDirectives(unittest.TestCase):

    def test_each_directive(self):
        self.assertEqual(one(".ORIG x3000").statement, OrigDirective(0x3000))
        self.assertEqual(one(".END").statement, EndDirective())
        self.assertEqual(one(".FILL #-1").statement, FillDirective(Immediate(-1)))
        self.assertEqual(one(".FILL xFFFF").statement, FillDirective(Immediate(0xFFFF)))
        self.assertEqual(one(".FILL DATO").statement, FillDirective(LabelRef("DATO")))
        self.assertEqual(one(".FILL MOD-ETQ").statement,
                         FillDirective(ExternalName("MOD", "ETQ")))
        self.assertEqual(one(".BLKW #3").statement, BlkwDirective(3))
        self.assertEqual(one('.STRINGZ "Hi\\n"').statement, StringzDirective("Hi\n"))
        self.assertEqual(one(".EXTERNAL g4_potencia-EXP_RAPIDA").statement,
                         ExternalDirective(ExternalName("g4_potencia", "EXP_RAPIDA")))

    def test_directives_ignore_case(self):
        self.assertEqual(one(".orig x3000").statement, OrigDirective(0x3000))

    def test_limits(self):
        one(".ORIG x0000")
        one(".ORIG xFFFF")
        one(".FILL #-32768")
        one(".FILL #65535")
        one(".BLKW #1")
        one(".BLKW #65536")
        one('.STRINGZ ""')

    def check(self, text, kind):
        self.assertEqual(error(text).kind, kind, text)

    def test_errors(self):
        cases = [
            (".ORIG x10000", DiagnosticKind.ORIG), (".ORIG #-1", DiagnosticKind.ORIG),
            (".ORIG", DiagnosticKind.OPERAND_COUNT), (".ORIG START", DiagnosticKind.ORIG),
            (".END x3000", DiagnosticKind.END),
            (".FILL #65536", DiagnosticKind.FILL), (".FILL #-32769", DiagnosticKind.FILL),
            (".FILL R1", DiagnosticKind.FILL), (".FILL", DiagnosticKind.OPERAND_COUNT),
            (".FILL #1, #2", DiagnosticKind.OPERAND_COUNT),
            (".BLKW #0", DiagnosticKind.BLKW), (".BLKW #-1", DiagnosticKind.BLKW),
            (".BLKW #65537", DiagnosticKind.BLKW), (".BLKW N", DiagnosticKind.BLKW),
            (".STRINGZ HOLA", DiagnosticKind.STRING), (".STRINGZ", DiagnosticKind.OPERAND_COUNT),
            ('.STRINGZ "€"', DiagnosticKind.STRING),
            (".EXTERNAL SOLO", DiagnosticKind.EXTERNAL),
            (".WORD #1", DiagnosticKind.UNKNOWN_DIRECTIVE),
        ]
        for text, kind in cases:
            with self.subTest(text=text):
                self.check(text, kind)

    def test_non_ascii_latin1_characters_are_accepted(self):
        self.assertEqual(one('.STRINGZ "ñ"').statement, StringzDirective("ñ"))


class TestProgram(unittest.TestCase):

    def test_blank_and_comment_lines_are_dropped_but_numbers_kept(self):
        program, _ = parse_text("; c\n\nHALT\n.END")
        self.assertEqual([l.number for l in program.lines], [3, 4])
        self.assertEqual(program.end_line, 4)

    def test_text_after_end_is_ignored_with_one_warning(self):
        program, diagnostics = parse_text(".END\nHALT\nBASURA SIN SENTIDO\n")
        self.assertEqual(len(program.lines), 1)
        self.assertEqual([d.kind for d in diagnostics], [DiagnosticKind.TEXT_AFTER_END])
        self.assertIs(diagnostics[0].severity, Severity.WARNING)

    def test_missing_end_is_not_a_parser_error(self):
        program, diagnostics = parse_text("HALT")
        self.assertIsNone(program.end_line)
        self.assertEqual(diagnostics, ())

    def test_errors_accumulate_one_per_line(self):
        program, diagnostics = parse_text("MUL R1\nADD R9, R1, R1\nHALT\nNOT R1")
        self.assertEqual([d.line for d in diagnostics], [1, 2, 4])
        self.assertEqual(len(program.lines), 1)


if __name__ == "__main__":
    unittest.main()
