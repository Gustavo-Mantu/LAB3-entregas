"""Pruebas de lc3/assembler/symbols.py (ejecutar desde la carpeta raíz Lab3C)."""

import unittest

from lc3.assembler.lexer import lex
from lc3.assembler.parser import parse
from lc3.assembler.symbols import build_symbol_table
from lc3.errors import DiagnosticKind, Stage
from lc3.object_module import ExternalName


def table_of(text):
    lines, d1 = lex(text, "t.asm")
    program, d2 = parse(lines, "t.asm")
    assert not d1 and not d2, (d1, d2)
    return build_symbol_table(program, "t.asm")


def ok(text):
    table, diagnostics = table_of(text)
    assert table is not None and not diagnostics, diagnostics
    return table


def errors(text):
    table, diagnostics = table_of(text)
    assert table is None
    assert all(d.stage is Stage.SYMBOLS for d in diagnostics)
    return [d.kind for d in diagnostics]


class TestLayout(unittest.TestCase):

    def test_sizes_in_words(self):
        table = ok('.ORIG x3000\nA ADD R0,R0,#1\nB .FILL #1\nC .BLKW #3\nD .STRINGZ "ab"\n'
                   'E HALT\n.END')
        self.assertEqual(dict(table.symbols), {"A": 0, "B": 1, "C": 2, "D": 5, "E": 8})
        self.assertEqual(table.size, 9)
        self.assertEqual(table.origin, 0x3000)

    def test_empty_string_takes_one_word(self):
        self.assertEqual(ok('S .STRINGZ ""\nT HALT\n.END').symbols["T"], 1)

    def test_offsets_are_relative_even_with_orig(self):
        table = ok(".ORIG x4000\nX HALT\n.END")
        self.assertEqual(table.symbols["X"], 0)

    def test_label_alone_points_to_next_statement(self):
        table = ok("HALT\nLOOP\n\n; c\nADD R0,R0,#1\nFIN\n.END")
        self.assertEqual(table.symbols["LOOP"], 1)
        self.assertEqual(table.symbols["FIN"], 2)              # etiqueta al final = tamaño

    def test_line_offsets_only_for_memory_lines(self):
        table = ok(".ORIG x3000\n.EXTERNAL M-X\nA HALT\nB .BLKW #2\nC .FILL #0\n.END")
        self.assertEqual(dict(table.line_offsets), {3: 0, 4: 1, 5: 3})

    def test_no_orig_means_relocatable(self):
        self.assertIsNone(ok("HALT\n.END").origin)

    def test_orig_after_comments_is_fine(self):
        self.assertEqual(ok("; cabecera\n\n.ORIG x3000\nHALT\n.END").origin, 0x3000)

    def test_externals_in_order_without_repeats(self):
        table = ok(".EXTERNAL B-Y\n.EXTERNAL A-X\n.EXTERNAL B-Y\nHALT\n.END")
        self.assertEqual([d.external for d in table.externals],
                         [ExternalName("B", "Y"), ExternalName("A", "X")])
        self.assertEqual([d.location.line for d in table.externals], [1, 2])

    def test_external_declared_after_its_use(self):
        table = ok("P .FILL M-X\n.EXTERNAL M-X\n.END")
        self.assertIn(ExternalName("M", "X"), table.declared_externals)

    def test_largest_module_that_fits(self):
        self.assertEqual(ok(".ORIG xFFFF\nHALT\n.END").size, 1)
        self.assertEqual(ok(".BLKW #65535\nHALT\n.END").size, 65536)


class TestErrors(unittest.TestCase):

    def test_duplicate_label(self):
        table, diagnostics = table_of("A HALT\nB HALT\nA HALT\n.END")
        self.assertEqual([d.kind for d in diagnostics], [DiagnosticKind.DUPLICATE_LABEL])
        self.assertEqual(diagnostics[0].line, 3)
        self.assertIn("línea 1", diagnostics[0].message)

    def test_same_name_different_case_is_not_duplicate(self):
        self.assertEqual(len(ok("a HALT\nA HALT\n.END").symbols), 2)

    def test_two_origs(self):
        self.assertEqual(errors(".ORIG x3000\n.ORIG x4000\nHALT\n.END"), [DiagnosticKind.ORIG])

    def test_orig_after_code_or_label(self):
        self.assertEqual(errors("HALT\n.ORIG x3000\n.END"), [DiagnosticKind.ORIG])
        self.assertEqual(errors("A\n.ORIG x3000\nHALT\n.END"), [DiagnosticKind.ORIG])

    def test_missing_end(self):
        table, diagnostics = table_of("HALT")
        self.assertEqual([d.kind for d in diagnostics], [DiagnosticKind.END])
        self.assertIsNone(diagnostics[0].line)

    def test_module_past_the_end_of_memory(self):
        self.assertEqual(errors(".ORIG xFFFF\nHALT\nHALT\n.END"), [DiagnosticKind.LAYOUT])
        self.assertEqual(errors(".BLKW #65536\nHALT\n.END"), [DiagnosticKind.LAYOUT])

    def test_errors_accumulate(self):
        self.assertEqual(errors("A HALT\nA HALT\n.ORIG x3000"),
                         [DiagnosticKind.DUPLICATE_LABEL, DiagnosticKind.ORIG,
                          DiagnosticKind.END])


if __name__ == "__main__":
    unittest.main()
