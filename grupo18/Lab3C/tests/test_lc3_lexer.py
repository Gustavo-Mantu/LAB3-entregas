"""Pruebas de lc3/assembler/lexer.py (ejecutar desde la carpeta raíz Lab3C)."""

import unittest

from lc3.assembler.lexer import TokenKind, lex
from lc3.errors import DiagnosticKind, Stage

K = TokenKind


def tokens(text):
    lines, diagnostics = lex(text)
    assert not diagnostics, diagnostics
    return [(t.kind, t.value if t.value is not None else t.text) for t in lines[0].tokens]


def error_of(text):
    lines, diagnostics = lex(text)
    assert len(diagnostics) == 1, diagnostics
    assert lines[0].error and lines[0].tokens == ()
    return diagnostics[0]


class TestLines(unittest.TestCase):

    def test_lf_and_crlf_give_the_same_tokens(self):
        lf, _ = lex("ADD R1, R1, #1\nHALT\n")
        crlf, _ = lex("ADD R1, R1, #1\r\nHALT\r\n")
        self.assertEqual([l.tokens for l in lf], [l.tokens for l in crlf])
        self.assertEqual(crlf[0].text, "ADD R1, R1, #1")         # sin \r

    def test_line_numbers_start_at_one(self):
        lines, _ = lex("\n\nHALT")
        self.assertEqual([l.number for l in lines], [1, 2, 3])
        self.assertEqual(lines[2].tokens[0].text, "HALT")

    def test_bom_is_ignored(self):
        lines, _ = lex("﻿.ORIG x3000")
        self.assertEqual(lines[0].tokens[0].value, ".ORIG")

    def test_blank_and_comment_lines_have_no_tokens(self):
        lines, diagnostics = lex("   \n; comentario\n\t; otro")
        self.assertEqual(diagnostics, ())
        self.assertTrue(all(l.tokens == () and not l.error for l in lines))

    def test_comment_after_code(self):
        self.assertEqual(tokens("HALT ; fin"), [(K.WORD, "HALT")])

    def test_utf8_in_comments(self):
        self.assertEqual(tokens("HALT ; señal ¿ñandú?"), [(K.WORD, "HALT")])

    def test_source_must_be_text(self):
        with self.assertRaises(TypeError):
            lex(b"HALT")


class TestTokens(unittest.TestCase):

    def test_words_commas_and_colon(self):
        self.assertEqual(tokens("LOOP: ADD R1,R2 , R3"), [
            (K.WORD, "LOOP"), (K.COLON, ":"), (K.WORD, "ADD"), (K.WORD, "R1"),
            (K.COMMA, ","), (K.WORD, "R2"), (K.COMMA, ","), (K.WORD, "R3")])

    def test_decimal_literals(self):
        self.assertEqual(tokens("#10 #-5 #0 #-32768"),
                         [(K.NUMBER, 10), (K.NUMBER, -5), (K.NUMBER, 0), (K.NUMBER, -32768)])

    def test_hexadecimal_literals(self):
        self.assertEqual(tokens("x3000 XFFFF xa x0"),
                         [(K.NUMBER, 0x3000), (K.NUMBER, 0xFFFF), (K.NUMBER, 10), (K.NUMBER, 0)])

    def test_words_that_start_with_x_but_are_not_hex(self):
        self.assertEqual(tokens("XOR x xG1"), [(K.WORD, "XOR"), (K.WORD, "x"), (K.WORD, "xG1")])

    def test_directive_is_uppercased(self):
        self.assertEqual(tokens(".fill #1"), [(K.DIRECTIVE, ".FILL"), (K.NUMBER, 1)])

    def test_qualified_name(self):
        self.assertEqual(tokens(".EXTERNAL G27_MAIN_MENU_PROGRESO-MAIN_MENU"), [
            (K.DIRECTIVE, ".EXTERNAL"), (K.QUALIFIED, ("G27_MAIN_MENU_PROGRESO", "MAIN_MENU"))])

    def test_qualified_name_splits_at_the_first_hyphen_only_once(self):
        lines, diagnostics = lex(".FILL A-B-C")
        self.assertEqual(diagnostics[0].kind, DiagnosticKind.LITERAL)

    def test_strings(self):
        self.assertEqual(tokens('.STRINGZ "Hola, mundo; sin comentario"'), [
            (K.DIRECTIVE, ".STRINGZ"), (K.STRING, "Hola, mundo; sin comentario")])

    def test_string_escapes(self):
        self.assertEqual(tokens(r'"a\nb\t\r\\\""')[0], (K.STRING, 'a\nb\t\r\\"'))

    def test_empty_string(self):
        self.assertEqual(tokens('""'), [(K.STRING, "")])

    def test_columns(self):
        lines, _ = lex("  ADD R1")
        self.assertEqual([t.column for t in lines[0].tokens], [3, 7])


class TestErrors(unittest.TestCase):

    def test_number_without_prefix(self):
        diagnostic = error_of("ADD R1, R1, 5")
        self.assertEqual(diagnostic.kind, DiagnosticKind.LITERAL)
        self.assertEqual(diagnostic.stage, Stage.LEXER)
        self.assertIn("#5", diagnostic.message)

    def test_malformed_decimal(self):
        for text in ("#", "#abc", "#1a", "#--1"):
            with self.subTest(text=text):
                self.assertEqual(error_of(text).kind, DiagnosticKind.LITERAL)

    def test_malformed_hexadecimal(self):
        self.assertEqual(error_of("x-10").kind, DiagnosticKind.LITERAL)

    def test_unterminated_string(self):
        self.assertEqual(error_of('.STRINGZ "abc').kind, DiagnosticKind.STRING)
        self.assertEqual(error_of('.STRINGZ "abc\\').kind, DiagnosticKind.STRING)

    def test_unknown_escape(self):
        self.assertEqual(error_of(r'.STRINGZ "a\qb"').kind, DiagnosticKind.STRING)

    def test_unexpected_character(self):
        for text in ("ADD R1 @", "LD R0, [R1]", "ADD R1, R1, $1"):
            with self.subTest(text=text):
                self.assertEqual(error_of(text).kind, DiagnosticKind.CHARACTER)

    def test_lonely_dot(self):
        self.assertEqual(error_of(". FILL").kind, DiagnosticKind.SYNTAX)

    def test_error_keeps_file_and_line(self):
        lines, diagnostics = lex("HALT\nADD R1, R1, 5", "prog.asm")
        self.assertEqual((diagnostics[0].filename, diagnostics[0].line), ("prog.asm", 2))
        self.assertEqual(diagnostics[0].source, "ADD R1, R1, 5")
        self.assertEqual(str(diagnostics[0]).split(": ")[0], "prog.asm:2")

    def test_one_error_per_line_and_other_lines_survive(self):
        lines, diagnostics = lex("x-1 @\nHALT")
        self.assertEqual(len(diagnostics), 1)
        self.assertEqual(lines[1].tokens[0].text, "HALT")


if __name__ == "__main__":
    unittest.main()
