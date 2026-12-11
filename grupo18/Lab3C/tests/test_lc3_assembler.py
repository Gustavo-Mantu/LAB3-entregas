"""
Pruebas de lc3/assembler/assembler.py y del benchmark real (ejecutar desde Lab3C).

Las pruebas del benchmark leen los 38 archivos originales SIN modificarlos, desde
la carpeta indicada por la variable de entorno LC3_BENCHMARK_DIR o, si no está
definida, desde /home/gregor/Escritorio/benchmark_actual. Si la carpeta no existe,
esas pruebas se omiten (no fallan).
"""

import glob
import os
import tempfile
import unittest

from lc3.assembler.assembler import assemble_file, assemble_source, module_name_for
from lc3.assembler.lexer import lex
from lc3.assembler.parser import Instruction, parse
from lc3.assembler.symbols import build_symbol_table
from lc3.errors import AssemblyError, DiagnosticKind, Stage
from lc3.object_module import ExternalName, ObjectModule, RelocationKind
from lc3.simulator.decoder import decode

BENCHMARK_DIR = os.environ.get("LC3_BENCHMARK_DIR", "/home/gregor/Escritorio/benchmark_actual")

PROGRAM = """\
; Suma de 1 a N
        .ORIG x3000
INICIO  AND R0, R0, #0       ; acumulador
        LD R1, N
LAZO:   ADD R0, R0, R1
        ADD R1 R1 #-1
        BRp LAZO
        ST R0, RES
        LEA R2, MSG
        PUTS
        HALT
N       .FILL #5
RES     .BLKW #1
PTR     .FILL RES
MSG     .STRINGZ "ok"
        .END
"""

class TestSmallProgram(unittest.TestCase):

    def setUp(self):
        self.module = assemble_source(PROGRAM, "suma", "suma.asm")

    def test_words(self):
        # Desplazamientos: INICIO 0, LD 1, LAZO 2, ADD 3, BRp 4, ST 5, LEA 6, PUTS 7,
        # HALT 8, N 9, RES 10, PTR 11, MSG 12..14
        expected = [
            0x5020,   # AND R0,R0,#0      0101 000 000 1 00000
            0x2207,   # LD R1,N           0010 001 [9-2=7]
            0x1001,   # ADD R0,R0,R1      0001 000 000 0 00 001
            0x127F,   # ADD R1,R1,#-1     0001 001 001 1 11111
            0x03FD,   # BRp LAZO          0000 001 [2-5=-3]
            0x3004,   # ST R0,RES         0011 000 [10-6=4]
            0xE405,   # LEA R2,MSG        1110 010 [12-7=5]
            0xF022,   # PUTS
            0xF025,   # HALT
            0x0005,   # N
            0x0000,   # RES
            0x300A,   # PTR = x3000 + 10
            0x006F, 0x006B, 0x0000,   # "ok"
        ]
        self.assertEqual(list(self.module.words), expected)

    def test_module_contents(self):
        m = self.module
        self.assertIsInstance(m, ObjectModule)
        self.assertEqual((m.name, m.source, m.origin, m.size), ("suma", "suma.asm", 0x3000, 15))
        self.assertEqual(dict(m.symbols), {"INICIO": 0, "LAZO": 2, "N": 9, "RES": 10,
                                           "PTR": 11, "MSG": 12})
        (reloc,) = m.relocations
        self.assertEqual((reloc.offset, reloc.kind, reloc.symbol),
                         (11, RelocationKind.LOCAL_ABSOLUTE, "RES"))
        self.assertEqual(m.line_map[0], 3)
        self.assertEqual((m.externals, m.pending_references, m.warnings), ((), (), ()))

    def test_crlf_gives_the_same_module(self):
        crlf = assemble_source(PROGRAM.replace("\n", "\r\n"), "suma", "suma.asm")
        self.assertEqual(crlf.words, self.module.words)
        self.assertEqual(dict(crlf.symbols), dict(self.module.symbols))

    def test_every_word_decodes_to_the_written_instruction(self):
        lines, _ = lex(PROGRAM)
        program, _ = parse(lines)
        offset = 0
        for line in program.lines:
            if isinstance(line.statement, Instruction):
                self.assertEqual(decode(self.module.words[offset]).mnemonic,
                                 line.statement.mnemonic)
                offset += 1


class TestExternals(unittest.TestCase):

    def test_library_module(self):
        source = """
            .EXTERNAL g4_potencia-EXP_RAPIDA
            .EXTERNAL GETVAL_BUFFER-BUFFER
sub_exp     .FILL g4_potencia-EXP_RAPIDA
buf         .FILL GETVAL_BUFFER-BUFFER
local       .FILL sub_exp
INICIO      LD R1, sub_exp
            JSRR R1
            RET
            .END
"""
        m = assemble_source(source, "menu")
        self.assertTrue(m.is_relocatable)
        self.assertEqual(list(m.words[:3]), [0, 0, 0])           # local: base 0 + 0
        self.assertEqual([d.external for d in m.externals],
                         [ExternalName("g4_potencia", "EXP_RAPIDA"),
                          ExternalName("GETVAL_BUFFER", "BUFFER")])
        self.assertEqual([(r.offset, r.symbol) for r in m.pending_references],
                         [(0, "g4_potencia-EXP_RAPIDA"), (1, "GETVAL_BUFFER-BUFFER")])
        self.assertEqual([(r.offset, r.symbol) for r in m.local_relocations], [(2, "sub_exp")])

    def test_external_is_not_an_undeclared_local_label(self):
        m = assemble_source(".EXTERNAL M-X\nP .FILL M-X\n.END", "m")
        self.assertEqual(len(m.pending_references), 1)

    def test_external_outside_fill_is_rejected(self):
        with self.assertRaises(AssemblyError) as caught:
            assemble_source(".EXTERNAL M-X\nJSR M-X\n.END", "m")
        self.assertEqual(caught.exception.errors[0].kind, DiagnosticKind.EXTERNAL)


class TestErrors(unittest.TestCase):

    def errors_of(self, source):
        with self.assertRaises(AssemblyError) as caught:
            assemble_source(source, "m", "m.asm")
        return caught.exception

    def test_stops_after_the_first_failing_stage_with_everything_from_it(self):
        error = self.errors_of("ADD R1, R1, 5\nMUL R1\nNOT R9, R1\nA HALT\nA HALT\n.END")
        self.assertEqual([(d.stage, d.line) for d in error.errors],
                         [(Stage.LEXER, 1), (Stage.PARSER, 2), (Stage.PARSER, 3)])

    def test_symbol_and_encoding_errors(self):
        self.assertEqual(self.errors_of("A HALT\nA HALT\n.END").errors[0].kind,
                         DiagnosticKind.DUPLICATE_LABEL)
        error = self.errors_of("BR NADA\n.END")
        self.assertEqual((error.errors[0].kind, error.errors[0].line),
                         (DiagnosticKind.UNDEFINED_LABEL, 1))

    def test_errors_carry_file_and_line(self):
        error = self.errors_of("HALT\n\nADD R1, R1, #99\n.END")
        self.assertIn("m.asm:3: error:", str(error))

    def test_warnings_travel_with_errors_and_with_the_module(self):
        error = self.errors_of(".EXTERNAL M-X\nBR NADA\n.END")
        self.assertEqual([d.kind for d in error.errors], [DiagnosticKind.UNDEFINED_LABEL])
        self.assertEqual([d.kind for d in error.warnings], [DiagnosticKind.UNUSED_EXTERNAL])
        m = assemble_source("HALT\n.END\nBASURA @@@\n", "m")
        self.assertEqual([w.kind for w in m.warnings], [DiagnosticKind.TEXT_AFTER_END])

    def test_lexical_errors_after_end_are_ignored(self):
        m = assemble_source("HALT\n.END\nx-1 \"sin cerrar\n", "m")
        self.assertEqual(m.words, (0xF025,))

    def test_missing_end(self):
        self.assertEqual(self.errors_of("HALT").errors[0].kind, DiagnosticKind.END)

    def test_bad_arguments(self):
        with self.assertRaises(ValueError):
            assemble_source("HALT\n.END", "")
        with self.assertRaises(TypeError):
            assemble_source(b"HALT", "m")


class TestFiles(unittest.TestCase):

    def test_assemble_file_uses_the_file_name(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "g99_prueba.asm")
            with open(path, "wb") as handle:
                handle.write("﻿; ñandú\r\nHALT\r\n.END".encode("utf-8"))
            m = assemble_file(path)
        self.assertEqual((m.name, m.source, m.words), ("g99_prueba", path, (0xF025,)))

    def test_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "x.asm")
            with open(path, "wb") as handle:
                handle.write(b"HALT ; \xff\n.END")
            with self.assertRaises(AssemblyError) as caught:
                assemble_file(path)
        self.assertEqual(caught.exception.errors[0].kind, DiagnosticKind.ENCODING)

    def test_missing_file_is_an_os_error(self):
        with self.assertRaises(OSError):
            assemble_file("/no/existe.asm")

    def test_module_name_for(self):
        self.assertEqual(module_name_for("/a/b/g18_booth.asm"), "g18_booth")


@unittest.skipUnless(os.path.isdir(BENCHMARK_DIR), f"no se encontró el benchmark en {BENCHMARK_DIR}")
class TestBenchmark(unittest.TestCase):
    """Los 38 archivos originales, ensamblados uno por uno (sin linker)."""

    @classmethod
    def setUpClass(cls):
        cls.paths = ([os.path.join(BENCHMARK_DIR, "main_grupo27.asm")]
                     + sorted(glob.glob(os.path.join(BENCHMARK_DIR, "lib", "*.asm"))))
        cls.modules = {module_name_for(p): assemble_file(p) for p in cls.paths}

    def test_all_38_files_assemble(self):
        self.assertEqual(len(self.paths), 38)
        self.assertEqual(len(self.modules), 38)

    def test_totals(self):
        modules = self.modules.values()
        self.assertEqual(sum(m.size for m in modules), 7896)
        self.assertEqual(sum(len(m.externals) for m in modules), 48)
        self.assertEqual(sum(len(m.pending_references) for m in modules), 48)
        self.assertEqual(sum(len(m.local_relocations) for m in modules), 262)
        self.assertEqual(sum(len(m.warnings) for m in modules), 0)

    def test_instruction_count(self):
        total = 0
        for path in self.paths:
            with open(path, encoding="utf-8-sig") as handle:
                program, _ = parse(lex(handle.read())[0])
            total += sum(isinstance(l.statement, Instruction) for l in program.lines)
        self.assertEqual(total, 4017)

    def test_origins(self):
        with_orig = {name: m.origin for name, m in self.modules.items() if m.origin is not None}
        self.assertEqual(with_orig, {"main_grupo27": 0x3000,
                                     "g19_cordic_multiplicacion": 0x3000,
                                     "g21_senotaylor_subrutina": 0x3000})

    def test_main_program_first_words(self):
        main = self.modules["main_grupo27"]
        # BR main (main en el desplazamiento 2) -> BRnzp #1; .FILL externo; AND R0 R0 #0
        self.assertEqual(list(main.words[:3]), [0x0E01, 0x0000, 0x5020])
        (reference,) = main.pending_references
        self.assertEqual(reference.external,
                         ExternalName("G27_MAIN_MENU_PROGRESO", "MAIN_MENU"))

    def test_every_instruction_word_decodes_to_its_source_mnemonic(self):
        for path in self.paths:
            module = self.modules[module_name_for(path)]
            with open(path, encoding="utf-8-sig") as handle:
                program, _ = parse(lex(handle.read())[0])
            table, _ = build_symbol_table(program)
            for line in program.lines:
                if isinstance(line.statement, Instruction):
                    offset = table.line_offsets[line.number]
                    with self.subTest(module=module.name, line=line.number):
                        self.assertEqual(decode(module.words[offset]).mnemonic,
                                         line.statement.mnemonic)


if __name__ == "__main__":
    unittest.main()
