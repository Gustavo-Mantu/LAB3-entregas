"""
Pruebas de ide/core/syntax.py (etapa 2): análisis léxico para el resaltado.

La referencia es el parser real del ensamblador: en cada línea de los siete programas
de demostración, lo que el resaltador marca como etiqueta, instrucción, directiva,
registro o referencia a etiqueta debe coincidir con lo que entiende parse_line().
"""

import unittest

from assembler.parser import (
    BlkwDirective,
    EndDirective,
    ExternalDirective,
    FillDirective,
    Instruction,
    LabelRef,
    OrigDirective,
    ParseError,
    Register,
    StringzDirective,
    normalize_mnemonic,
    parse_line,
)
from ide.core.files import read_source
from ide.core.syntax import (
    COMMENT,
    DIRECTIVE,
    DIRECTIVES,
    INSTRUCTION,
    LABEL_DEF,
    LABEL_REF,
    NUMBER,
    REGISTER,
    STRING,
    TOKEN_KINDS,
    tokenize_line,
)
from simulator.isa import INSTRUCTIONS
from tests._ide_support import DEMO_PROGRAMS, demo_source

_DIRECTIVE_CLASSES = {
    OrigDirective: ".ORIG", EndDirective: ".END", FillDirective: ".FILL",
    BlkwDirective: ".BLKW", StringzDirective: ".STRINGZ", ExternalDirective: ".EXTERNAL",
}


def kinds(text):
    return [(text[t.start:t.end], t.kind) for t in tokenize_line(text)]


def texts_of(text, kind):
    return [text[t.start:t.end] for t in tokenize_line(text) if t.kind == kind]


def demo_lines():
    for name in DEMO_PROGRAMS:
        for number, line in enumerate(read_source(demo_source(name)).splitlines(), start=1):
            yield name, number, line


class TestAgainstTheParser(unittest.TestCase):
    """Cada línea de las demos: el resaltado coincide con parse_line()."""

    def test_every_line_of_the_demo_programs(self):
        checked = 0
        for name, number, line in demo_lines():
            with self.subTest(program=name, line=number, text=line):
                parsed = parse_line(line, number)
                statement = parsed.statement

                self.assertEqual(texts_of(line, LABEL_DEF),
                                 [parsed.label] if parsed.label else [])

                instructions = texts_of(line, INSTRUCTION)
                if isinstance(statement, Instruction):
                    self.assertEqual(len(instructions), 1)
                    self.assertEqual(normalize_mnemonic(instructions[0])[0],
                                     statement.mnemonic)
                    registers = [op for op in statement.operands if isinstance(op, Register)]
                    self.assertEqual(len(texts_of(line, REGISTER)), len(registers))
                    labels = [op.name for op in statement.operands if isinstance(op, LabelRef)]
                    self.assertEqual(texts_of(line, LABEL_REF), labels)
                else:
                    self.assertEqual(instructions, [])
                    self.assertEqual(texts_of(line, REGISTER), [])

                directives = [d.upper() for d in texts_of(line, DIRECTIVE)]
                expected = ([_DIRECTIVE_CLASSES[type(statement)]]
                            if type(statement) in _DIRECTIVE_CLASSES else [])
                self.assertEqual(directives, expected)
                if isinstance(statement, StringzDirective):
                    self.assertEqual(len(texts_of(line, STRING)), 1)
                if isinstance(statement, FillDirective) and isinstance(statement.value, LabelRef):
                    self.assertEqual(texts_of(line, LABEL_REF), [statement.value.name])
                checked += 1
        self.assertGreater(checked, 1000)

    def test_tokens_are_ordered_and_do_not_overlap(self):
        for name, number, line in demo_lines():
            with self.subTest(program=name, line=number):
                tokens = tokenize_line(line)
                for token in tokens:
                    self.assertIn(token.kind, TOKEN_KINDS)
                    self.assertGreater(token.length, 0)
                    self.assertLessEqual(token.end, len(line))
                for before, after in zip(tokens, tokens[1:]):
                    self.assertLessEqual(before.end, after.start)

    def test_every_kind_appears_in_the_demo_programs(self):
        seen = {token.kind for _n, _l, line in demo_lines() for token in tokenize_line(line)}
        self.assertEqual(seen, set(TOKEN_KINDS))


class TestVocabulary(unittest.TestCase):
    """Solo se resalta lo que la ISA y el ensamblador aceptan."""

    def test_all_32_instructions_are_recognized(self):
        self.assertEqual(len(INSTRUCTIONS), 32)
        for spec in INSTRUCTIONS:
            with self.subTest(mnemonic=spec.mnemonic):
                self.assertEqual(kinds(spec.mnemonic), [(spec.mnemonic, INSTRUCTION)])
                self.assertEqual(kinds(spec.mnemonic.lower()),
                                 [(spec.mnemonic.lower(), INSTRUCTION)])

    def test_branch_variants(self):
        for variant in ("BR", "BRn", "BRz", "BRp", "BRnz", "BRnp", "BRzp", "BRnzp", "brNZP"):
            with self.subTest(variant=variant):
                self.assertEqual(kinds(variant + " L"),
                                 [(variant, INSTRUCTION), ("L", LABEL_REF)])

    def test_invalid_branch_variants_are_not_highlighted(self):
        for variant in ("BRpn", "BRzn", "BRx", "BRnn"):
            with self.subTest(variant=variant):
                self.assertIsNone(normalize_mnemonic(variant))
                self.assertEqual(texts_of(variant + " L", INSTRUCTION), [])

    def test_mnemonics_that_do_not_exist_are_not_highlighted(self):
        # Alias de LC-3 que esta ISA NO tiene (ver docs/ENSAMBLADOR.md).
        for word in ("RET", "GETC", "OUT", "PUTS", "LD", "ST", "LDR", "STR", "RTI"):
            with self.subTest(word=word):
                self.assertEqual(texts_of(word, INSTRUCTION), [])

    def test_the_directives_are_the_ones_the_parser_accepts(self):
        examples = {".ORIG": ".ORIG x3000", ".END": ".END", ".FILL": ".FILL #1",
                    ".BLKW": ".BLKW #1", ".STRINGZ": '.STRINGZ "a"',
                    ".EXTERNAL": ".EXTERNAL EXT"}
        self.assertEqual(set(examples), DIRECTIVES)
        for directive, line in examples.items():
            with self.subTest(directive=directive):
                parse_line(line)                                  # no lanza
                self.assertEqual(texts_of(line, DIRECTIVE), [directive])
                self.assertEqual(texts_of(line.lower(), DIRECTIVE), [directive.lower()])

    def test_unknown_directives_are_not_highlighted(self):
        for line in (".BYTE #1", ".WORD x1", ".INCLUDE"):
            with self.subTest(line=line):
                with self.assertRaises(ParseError):
                    parse_line(line)
                self.assertEqual(texts_of(line, DIRECTIVE), [])

    def test_registers_are_the_ones_the_parser_accepts(self):
        for register in ("R0", "R1", "R2", "R3", "R4", "R5", "R6", "R7", "SP", "LR",
                         "r3", "sp", "lr"):
            with self.subTest(register=register):
                parse_line(f"ADD {register}, R0, R0")              # no lanza
                self.assertEqual(texts_of(f"ADD {register}, R0, R0", REGISTER)[0], register)

    def test_register_like_names_are_not_registers(self):
        for word in ("R8", "R12"):
            with self.subTest(word=word):
                with self.assertRaises(ParseError):
                    parse_line(f"ADD {word}, R0, R0")
                self.assertNotIn(word, texts_of(f"ADD {word}, R0, R0", REGISTER))

    def test_numbers(self):
        line = "ADD R1, R1, #-3"
        self.assertEqual(texts_of(line, NUMBER), ["#-3"])
        for literal in ("#5", "#0", "#-32768", "x25", "X25", "0x25", "0X25", "xFFFF", "x0"):
            with self.subTest(literal=literal):
                self.assertEqual(kinds(f".FILL {literal}"),
                                 [(".FILL", DIRECTIVE), (literal, NUMBER)])

    def test_numbers_without_prefix_are_not_numbers(self):
        # "5" no es un literal válido en esta ISA.
        with self.assertRaises(ParseError):
            parse_line(".FILL 5")
        self.assertEqual(texts_of(".FILL 5", NUMBER), [])


class TestLineStructure(unittest.TestCase):

    def test_a_full_line(self):
        line = 'BUCLE:  ADD R1, R1, #-1   ; decrementa'
        self.assertEqual(kinds(line), [
            ("BUCLE", LABEL_DEF), ("ADD", INSTRUCTION), ("R1", REGISTER), ("R1", REGISTER),
            ("#-1", NUMBER), ("; decrementa", COMMENT)])

    def test_label_alone(self):
        self.assertEqual(kinds("FIN:"), [("FIN", LABEL_DEF)])
        self.assertEqual(kinds("  FIN :"), [("FIN", LABEL_DEF)])

    def test_a_label_reference_is_not_a_definition(self):
        self.assertEqual(kinds("    BRnzp FIN"), [("BRnzp", INSTRUCTION), ("FIN", LABEL_REF)])

    def test_comment_only_and_empty_lines(self):
        self.assertEqual(kinds("; solo un comentario"), [("; solo un comentario", COMMENT)])
        self.assertEqual(kinds(""), [])
        self.assertEqual(kinds("   \t"), [])

    def test_a_semicolon_inside_a_string_is_not_a_comment(self):
        line = 'MSG: .STRINGZ "a;b" ; fin'
        self.assertEqual(kinds(line), [("MSG", LABEL_DEF), (".STRINGZ", DIRECTIVE),
                                       ('"a;b"', STRING), ("; fin", COMMENT)])

    def test_escaped_quotes_stay_inside_the_string(self):
        line = r'.STRINGZ "dice \"hola\"\n" ; x'
        self.assertEqual(texts_of(line, STRING), [r'"dice \"hola\"\n"'])
        self.assertEqual(texts_of(line, COMMENT), ["; x"])

    def test_an_unterminated_string_runs_to_the_end_of_the_line(self):
        line = '.STRINGZ "sin cerrar ; no es comentario'
        self.assertEqual(texts_of(line, STRING), ['"sin cerrar ; no es comentario'])
        self.assertEqual(texts_of(line, COMMENT), [])

    def test_operands_without_spaces_after_commas(self):
        self.assertEqual(kinds("ADD R1,R2,#3"), [("ADD", INSTRUCTION), ("R1", REGISTER),
                                                ("R2", REGISTER), ("#3", NUMBER)])

    def test_an_unknown_mnemonic_leaves_its_operands_highlighted(self):
        self.assertEqual(kinds("FOO R1, #2"), [("R1", REGISTER), ("#2", NUMBER)])

    def test_a_label_before_a_comment(self):
        self.assertEqual(kinds("L: ; nada"), [("L", LABEL_DEF), ("; nada", COMMENT)])

    def test_trap_with_a_vector(self):
        self.assertEqual(kinds("TRAP x22"), [("TRAP", INSTRUCTION), ("x22", NUMBER)])


if __name__ == "__main__":
    unittest.main()
