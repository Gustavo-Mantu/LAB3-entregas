"""
Pruebas de ide/core/build.py (etapa 1).

Comprueban que ensamblar desde el núcleo del IDE es EQUIVALENTE a `python3 -m assembler`:
mismos bytes, mismo texto en stderr, mismo código de salida y mismo comportamiento ante
errores. Los programas de demostración se ensamblan siempre en copias temporales: los
.asm y .bin del repositorio no se tocan (lo verifica ProtectRepositoryFilesMixin).
"""

import os
import unittest

from assembler.assembler import assemble
from assembler.parser import parse_program
from assembler.symbols import SymbolTable, build_symbol_table
from ide.core.build import (
    PHASE_ENCODING,
    PHASE_LAYOUT,
    PHASE_OUTPUT,
    PHASE_READ,
    PHASE_SYNTAX,
    PHASE_WRITE,
    BuildResult,
    Diagnostic,
    assemble_text,
    build_file,
)
from ide.core.files import default_binary_path, read_source
from tests._ide_support import (
    DEMO_PROGRAMS,
    ProtectRepositoryFilesMixin,
    TempDirTestCase,
    demo_binary,
    demo_source,
    read_bytes,
    run_assembler_cli,
)

# Fuentes con error: (texto, fase esperada). Cubren las tres fases del ensamblador,
# errores con y sin número de línea, y varios errores juntos.
ERROR_SOURCES = {
    "dos_errores_de_sintaxis": (".ORIG x3000\nADD R1, R2\nFOO R1\nHALT\n", PHASE_SYNTAX),
    "sin_orig": ("HALT\n", PHASE_LAYOUT),
    "archivo_vacio": ("", PHASE_LAYOUT),
    "etiqueta_inexistente": (".ORIG x3000\nBR NOEXISTE\n.END\n", PHASE_LAYOUT),
    "orig_impar": (".ORIG x3001\nHALT\n", PHASE_LAYOUT),
    "no_entra_en_memoria": (".ORIG xFFFE\nHALT\nHALT\n", PHASE_LAYOUT),
    "salto_fuera_de_alcance": (".ORIG x3000\nBR LEJOS\n.BLKW #300\nLEJOS: HALT\n",
                               PHASE_ENCODING),
    "destino_impar": ('.ORIG x3000\nBR DATO\nS: .STRINGZ "AB"\nDATO: .FILL #1\n',
                      PHASE_ENCODING),
    "externo_sin_direccion": (".ORIG x3000\n.EXTERNAL R\nJSR R\nHALT\n", PHASE_ENCODING),
}

EXTERNAL_SOURCE = ".ORIG x3000\n.EXTERNAL RUTINA\n    JSR RUTINA\n    HALT\n.END\n"


class TestAssembleTextMatchesAssemble(unittest.TestCase):
    """Las tres etapas, llamadas por separado, dan lo mismo que assemble()."""

    def test_every_demo_program(self):
        for name in DEMO_PROGRAMS:
            with self.subTest(program=name):
                text = read_source(demo_source(name))
                result = assemble_text(text)
                self.assertTrue(result.ok)
                self.assertEqual(result.program, assemble(text))
                self.assertEqual(result.program, assemble(text, {}))
                self.assertEqual(result.program.data, read_bytes(demo_binary(name))[2:])

    def test_the_symbol_table_is_the_one_of_the_first_pass(self):
        for name in DEMO_PROGRAMS:
            with self.subTest(program=name):
                text = read_source(demo_source(name))
                result = assemble_text(text)
                self.assertIsInstance(result.symbols, SymbolTable)
                self.assertEqual(result.symbols, build_symbol_table(parse_program(text)))

    def test_errors_have_the_same_type_of_failure_as_assemble(self):
        for case, (text, phase) in ERROR_SOURCES.items():
            with self.subTest(case=case):
                result = assemble_text(text)
                self.assertFalse(result.ok)
                self.assertEqual(result.failed_phase, phase)
                with self.assertRaises(Exception) as caught:
                    assemble(text)
                self.assertEqual(len(caught.exception.errors), len(result.diagnostics))
                for error, diagnostic in zip(caught.exception.errors, result.diagnostics):
                    self.assertEqual(diagnostic, Diagnostic(
                        phase, error.message, error.line_number, error.source))

    def test_external_symbols(self):
        result = assemble_text(EXTERNAL_SOURCE, {"RUTINA": 0x3100})
        self.assertTrue(result.ok)
        self.assertEqual(result.program, assemble(EXTERNAL_SOURCE, {"RUTINA": 0x3100}))
        self.assertEqual(bytes(result.program.data), bytes([0x7F, 0x88, 0x00, 0xC0]))


class TestAssembleTextResult(unittest.TestCase):
    """Datos que el IDE necesita del resultado."""

    def test_no_files_are_involved(self):
        result = assemble_text(".ORIG x3000\nHALT\n")
        self.assertIsNone(result.source_path)
        self.assertIsNone(result.binary_path)
        self.assertFalse(result.binary_written)
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.diagnostics, ())

    def test_diagnostics_point_to_the_line(self):
        result = assemble_text(".ORIG x3000\nBR NOEXISTE\n.END\n")
        self.assertEqual(len(result.diagnostics), 1)
        diagnostic = result.diagnostics[0]
        self.assertEqual(diagnostic.phase, PHASE_LAYOUT)
        self.assertEqual(diagnostic.line, 2)
        self.assertEqual(diagnostic.source, "BR NOEXISTE")
        self.assertIn("NOEXISTE", diagnostic.message)

    def test_a_global_error_has_no_line(self):
        result = assemble_text("HALT\n")
        self.assertIsNone(result.diagnostics[0].line)

    def test_several_errors_are_reported_together(self):
        result = assemble_text(ERROR_SOURCES["dos_errores_de_sintaxis"][0])
        self.assertEqual([d.line for d in result.diagnostics], [2, 3])

    def test_line_addresses(self):
        text = ".ORIG x3000\n; comentario\nINICIO: ADD R1, R1, #1\n" \
               'MSG: .STRINGZ "AB"\n    HALT\n.END\n'
        result = assemble_text(text)
        self.assertEqual(dict(result.line_addresses), {3: 0x3000, 4: 0x3002, 5: 0x3006})
        self.assertEqual(dict(result.symbols.symbols), {"INICIO": 0x3000, "MSG": 0x3002})

    def test_symbols_are_kept_when_encoding_fails(self):
        result = assemble_text(ERROR_SOURCES["destino_impar"][0])
        self.assertEqual(result.failed_phase, PHASE_ENCODING)
        self.assertIsNotNone(result.symbols)
        self.assertIsNone(result.program)

    def test_no_line_addresses_without_a_symbol_table(self):
        result = assemble_text("FOO\n")
        self.assertIsNone(result.symbols)
        self.assertEqual(dict(result.line_addresses), {})

    def test_report_uses_a_neutral_name_for_text(self):
        result = assemble_text("HALT\n")
        self.assertTrue(result.report().startswith("<editor>: error: "))
        self.assertTrue(result.report("prog.asm").startswith("prog.asm: error: "))

    def test_report_of_a_successful_text_has_no_binary_line(self):
        report = assemble_text(".ORIG x3000\nHALT\n").report("prog.asm")
        self.assertIn("Fuente:            prog.asm", report)
        self.assertNotIn("Binario:", report)
        self.assertIn("Tamaño:            2 bytes", report)

    def test_rejects_bytes(self):
        with self.assertRaises(TypeError):
            assemble_text(b".ORIG x3000\n")

    def test_the_result_is_immutable(self):
        result = assemble_text(".ORIG x3000\nHALT\n")
        self.assertIsInstance(result, BuildResult)
        with self.assertRaises(Exception):
            result.failed_phase = PHASE_SYNTAX


class TestBuildFileMatchesTheCli(ProtectRepositoryFilesMixin, TempDirTestCase):
    """build_file() frente a `python3 -m assembler`, caso por caso."""

    def assert_same_as_cli(self, source, output=None, externals=None):
        """Ensambla con el IDE y con la CLI hacia binarios distintos y compara todo."""
        ide_output = output if output is not None else default_binary_path(source)
        cli_output = ide_output + ".cli"
        argv = [source, "-o", cli_output]
        for name, address in (externals or {}).items():
            argv += ["--external", f"{name}=0x{address:04X}"]

        result = build_file(source, ide_output, externals)
        code, out, err = run_assembler_cli(argv)

        self.assertEqual(result.exit_code, code)
        self.assertEqual(out, "")
        self.assertEqual(result.report(), err.replace(cli_output, ide_output))
        self.assertEqual(os.path.exists(ide_output), os.path.exists(cli_output))
        if code == 0:
            self.assertEqual(read_bytes(ide_output), read_bytes(cli_output))
        return result

    def test_every_demo_program(self):
        for name in DEMO_PROGRAMS:
            with self.subTest(program=name):
                source = self.copy_demo(name)
                result = self.assert_same_as_cli(source)
                self.assertTrue(result.ok)
                self.assertTrue(result.binary_written)
                self.assertEqual(result.binary_path, default_binary_path(source))
                self.assertEqual(read_bytes(result.binary_path), read_bytes(demo_binary(name)))

    def test_default_output_is_next_to_the_source(self):
        source = self.copy_demo("01_aritmetica_logica")
        result = build_file(source)
        self.assertEqual(result.binary_path, self.tmp_path("01_aritmetica_logica.bin"))
        code, _out, err = run_assembler_cli([source])
        self.assertEqual(code, 0)
        self.assertEqual(result.report(), err)

    def test_every_assembly_error(self):
        for case, (text, phase) in ERROR_SOURCES.items():
            with self.subTest(case=case):
                source = self.write_text(case + ".asm", text)
                result = self.assert_same_as_cli(source)
                self.assertEqual(result.failed_phase, phase)
                self.assertEqual(result.exit_code, 4)
                self.assertFalse(result.binary_written)

    def test_external_symbols(self):
        source = self.write_text("ext.asm", EXTERNAL_SOURCE)
        result = self.assert_same_as_cli(source, externals={"RUTINA": 0x3100})
        self.assertTrue(result.ok)
        self.assertEqual(read_bytes(result.binary_path), bytes.fromhex("0030 7F88 00C0"))

    def test_unreadable_source(self):
        result = self.assert_same_as_cli(self.tmp_path("no_existe.asm"))
        self.assertEqual(result.failed_phase, PHASE_READ)
        self.assertEqual(result.exit_code, 3)

    def test_invalid_utf8(self):
        source = self.write_text("mal.asm", b".ORIG x3000\n\xe9\n")
        result = self.assert_same_as_cli(source)
        self.assertEqual(result.failed_phase, PHASE_READ)

    def test_source_with_bom_and_crlf(self):
        source = self.write_text("crlf.asm", "﻿.ORIG x3000\r\nHALT\r\n.END\r\n")
        result = self.assert_same_as_cli(source)
        self.assertTrue(result.ok)

    def test_output_directory_does_not_exist(self):
        source = self.write_text("p.asm", ".ORIG x3000\nHALT\n")
        output = self.tmp_path("no_existe", "p.bin")
        result = build_file(source, output)
        code, _out, err = run_assembler_cli([source, "-o", output])
        self.assertEqual((result.exit_code, result.failed_phase), (code, PHASE_WRITE))
        self.assertEqual(result.report(), err)
        self.assertIsNotNone(result.program)
        self.assertFalse(result.binary_written)

    def test_the_source_is_never_overwritten(self):
        source = self.write_text("p.asm", ".ORIG x3000\nHALT\n")
        before = read_bytes(source)
        result = build_file(source, source)
        code, _out, err = run_assembler_cli([source, "-o", source])
        self.assertEqual((result.exit_code, result.failed_phase), (code, PHASE_OUTPUT))
        self.assertEqual(result.report(), err)
        self.assertEqual(read_bytes(source), before)

    def test_the_source_is_protected_through_a_symbolic_link(self):
        source = self.write_text("p.asm", ".ORIG x3000\nHALT\n")
        link = self.tmp_path("enlace.bin")
        try:
            os.symlink(source, link)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"el sistema no permite crear enlaces simbólicos: {error}")
        before = read_bytes(source)
        result = build_file(source, link)
        self.assertEqual(result.failed_phase, PHASE_OUTPUT)
        self.assertEqual(read_bytes(source), before)

    def test_a_failed_build_keeps_the_previous_binary(self):
        source = self.write_text("p.asm", ".ORIG x3000\nHALT\n")
        self.assertTrue(build_file(source).ok)
        previous = read_bytes(default_binary_path(source))
        self.write_text("p.asm", ".ORIG x3000\nFOO\n")
        result = build_file(source)
        self.assertFalse(result.ok)
        self.assertFalse(result.binary_written)
        self.assertEqual(read_bytes(default_binary_path(source)), previous)

    def test_an_existing_binary_is_overwritten(self):
        source = self.write_text("p.asm", ".ORIG x3000\nHALT\n")
        self.write_text("p.bin", b"basura")
        result = build_file(source)
        self.assertTrue(result.ok)
        self.assertEqual(read_bytes(result.binary_path), bytes.fromhex("0030 00C0"))


if __name__ == "__main__":
    unittest.main()
