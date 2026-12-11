"""
Pruebas de ide/ui/assembly.py (fase 7, etapa 3.1): la lógica de «Ensamblar» sin Qt.

Corren en cualquier entorno (no necesitan PySide6). Las pruebas de la ventana están en
tests/test_ide_ui_assembly.py.
"""

import ast
import os
import unittest

from ide.core.build import assemble_text
from ide.core.toolchains import Architecture, LC3Toolchain, NativeToolchain, toolchain_for
from ide.ui.assembly import AssemblyController
from tests._ide_support import PROJECT_ROOT, TempDirTestCase

NATIVE_OK = '.ORIG x3000\n    LEA R0, MSG\n    TRAP x22\n    HALT\nMSG: .STRINGZ "hola"\n.END\n'
NATIVE_BAD = ".ORIG x3000\n    ADD R0, R0\n    HALT\n.END\n"
LC3_OK = '.ORIG x3000\n        LEA R0 T\n        PUTS\n        HALT\nT .STRINGZ "hola"\n.END\n'
LC3_BAD = ".ORIG x3000\n        ADD R0 R0\n        HALT\n.END\n"
LC3_WARNING = ".ORIG x3000\n.EXTERNAL X-Y\n        HALT\n.END\n"
LC3_CALLER = (".ORIG x3000\n.EXTERNAL MATH-DOBLE\n        LD R0 V\n        LD R1 F\n"
              "        JSRR R1\n        HALT\nV .FILL #21\nF .FILL MATH-DOBLE\n.END\n")
DOBLE = "DOBLE   ADD R0 R0 R0\n        RET\n.END\n"


class RecordingFactory:
    """toolchain_for que registra qué arquitecturas se pidieron."""

    def __init__(self):
        self.requests = []

    def __call__(self, architecture, **options):
        self.requests.append(architecture)
        return toolchain_for(architecture, **options)


class TestSelection(unittest.TestCase):

    def test_starts_in_native(self):
        self.assertIs(AssemblyController().architecture, Architecture.NATIVE)

    def test_select_lc3_and_back(self):
        controller = AssemblyController()
        self.assertIs(controller.select(Architecture.LC3), Architecture.LC3)
        self.assertIs(controller.architecture, Architecture.LC3)
        self.assertIs(controller.select("nativo"), Architecture.NATIVE)
        with self.assertRaises(ValueError):
            controller.select("arm")

    def test_selection_decides_the_toolchain(self):
        factory = RecordingFactory()
        controller = AssemblyController(toolchain_factory=factory)
        native = controller.assemble(NATIVE_OK)
        controller.select(Architecture.LC3)
        lc3 = controller.assemble(LC3_OK)
        controller.assemble(LC3_OK)
        self.assertEqual(factory.requests, [Architecture.NATIVE, Architecture.LC3])  # reutiliza
        self.assertIs(native.report.architecture, Architecture.NATIVE)
        self.assertIs(lc3.report.architecture, Architecture.LC3)
        self.assertIsInstance(controller.toolchain(Architecture.NATIVE), NativeToolchain)
        self.assertIsInstance(controller.toolchain(), LC3Toolchain)

    def test_the_extension_does_not_change_the_architecture(self):
        controller = AssemblyController()
        result = controller.assemble(LC3_OK, "/x/programa_lc3.asm")
        self.assertIs(result.architecture, Architecture.NATIVE)
        self.assertFalse(result.ok)                     # sintaxis LC-3 en modo nativo


class TestAssemble(TempDirTestCase):

    def test_native_valid_program(self):
        result = AssemblyController().assemble(NATIVE_OK)
        self.assertTrue(result.ok)
        self.assertEqual(result.rows, ())
        self.assertEqual(result.report.artifact, assemble_text(NATIVE_OK).program)
        program = result.report.artifact
        self.assertIn(f"Origen 0x{program.origin:04X}, tamaño {program.size} byte(s)",
                      result.summary)
        self.assertIn("No se escribió ningún binario", result.summary)
        self.assertEqual(result.status_text(), "Nativo (Lab3C): ensamblado correcto")

    def test_lc3_valid_program(self):
        controller = AssemblyController(Architecture.LC3)
        result = controller.assemble(LC3_OK)
        self.assertTrue(result.ok)
        image = result.report.artifact
        self.assertIn("Módulos: 1 (programa)", result.summary)
        self.assertIn(f"Imagen x3000-x{image.end - 1:04X} ({image.size} palabras)",
                      result.summary)

    def test_unsaved_text_is_assembled_not_the_disk_file(self):
        path = self.write_text("p.asm", NATIVE_BAD)
        before = os.stat(path).st_mtime_ns, os.listdir(self.tmp)
        result = AssemblyController().assemble(NATIVE_OK, path)
        self.assertTrue(result.ok)
        self.assertEqual(result.path, path)
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), NATIVE_BAD)          # no se guardó
        self.assertEqual((os.stat(path).st_mtime_ns, os.listdir(self.tmp)), before)

    def test_no_binary_is_written(self):
        path = self.write_text("p.asm", NATIVE_OK)
        AssemblyController().assemble(NATIVE_OK, path)
        controller = AssemblyController(Architecture.LC3)
        controller.assemble(LC3_OK, self.write_text("q.asm", LC3_OK))
        self.assertEqual(sorted(os.listdir(self.tmp)), ["p.asm", "q.asm"])

    def test_new_document_without_path(self):
        for architecture, text in ((Architecture.NATIVE, NATIVE_BAD), (Architecture.LC3, LC3_BAD)):
            result = AssemblyController(architecture).assemble(text, None)
            self.assertIsNone(result.path)
            self.assertIsNone(result.rows[0].filename)
            self.assertEqual(result.rows[0].cells("sin_titulo_1.asm")[2], "sin_titulo_1.asm")

    def test_empty_document_shows_the_real_diagnostics(self):
        native = AssemblyController().assemble("")
        lc3 = AssemblyController(Architecture.LC3).assemble("")
        self.assertFalse(native.ok or lc3.ok)
        self.assertIn(".ORIG", native.rows[0].message)
        self.assertIn(".END", lc3.rows[0].message)

    def test_errors_are_shown_one_by_one_with_all_fields(self):
        source = ".ORIG x3000\n    ADD R0, R0\n    FOO R1\n    HALT\n.END\n"
        result = AssemblyController().assemble(source, "/proyecto/p.asm")
        self.assertFalse(result.ok)
        self.assertEqual(result.error_count, len(result.report.errors))
        self.assertGreaterEqual(result.error_count, 2)
        row = result.rows[0]
        self.assertEqual(row.cells(), ("Error", "ensamblado", "/proyecto/p.asm", "2", row.message))
        self.assertIs(row.diagnostic, result.report.diagnostics[0])     # sin perder el original
        self.assertIn("FALLÓ en la etapa de ensamblado", result.summary)

    def test_lc3_link_error_has_its_own_stage(self):
        result = AssemblyController(Architecture.LC3).assemble(LC3_CALLER, None)
        self.assertEqual((result.rows[0].stage, result.rows[0].line), ("enlace", 8))

    def test_warnings_are_not_errors(self):
        result = AssemblyController(Architecture.LC3).assemble(LC3_WARNING)
        self.assertTrue(result.ok)
        self.assertEqual((result.error_count, result.warning_count), (0, 1))
        self.assertEqual(result.rows[0].cells()[0], "Advertencia")
        self.assertIn("1 advertencia(s)", result.summary)
        self.assertIn("ensamblado correcto, 1 advertencia(s)", result.status_text())

    def test_lc3_libraries_next_to_the_document(self):
        os.makedirs(self.tmp_path("lib"))
        self.write_text(os.path.join("lib", "math.asm"), DOBLE)
        path = self.tmp_path("nuevo.asm")                   # todavía no existe en disco
        result = AssemblyController(Architecture.LC3).assemble(LC3_CALLER, path)
        self.assertTrue(result.ok, [r.message for r in result.rows])
        self.assertIn("Módulos: 2 (nuevo, math)", result.summary)

    def test_library_error_points_to_the_library_file(self):
        os.makedirs(self.tmp_path("lib"))
        library = self.write_text(os.path.join("lib", "math.asm"), "DOBLE ADD R0 R0\n.END\n")
        result = AssemblyController(Architecture.LC3).assemble(LC3_CALLER, self.tmp_path("p.asm"))
        self.assertFalse(result.ok)
        self.assertEqual((result.rows[0].filename, result.rows[0].line), (library, 1))

    def test_configuration_error_is_not_a_diagnostic(self):
        def factory(architecture):
            return LC3Toolchain(library_dirs=[self.tmp_path("no_existe")])
        controller = AssemblyController(Architecture.LC3, toolchain_factory=factory)
        result = controller.assemble(LC3_OK)
        self.assertFalse(result.ok)
        self.assertEqual(result.rows, ())
        self.assertEqual(result.failure.kind, "configuración")
        self.assertIn("no existe", result.failure.message)
        self.assertIn("no se pudo ensamblar (configuración)", result.status_text())

    def test_unexpected_error_is_reported_safely(self):
        class Broken:
            def build(self, text, path=None):
                raise ZeroDivisionError("defecto simulado")
        controller = AssemblyController(toolchain_factory=lambda architecture: Broken())
        result = controller.assemble(NATIVE_OK)
        self.assertEqual(result.failure.kind, "interno")
        self.assertEqual(result.failure.message, "ZeroDivisionError: defecto simulado")
        self.assertNotIn("Traceback", result.failure.message)

    def test_reassembling_gives_a_new_independent_result(self):
        controller = AssemblyController()
        first = controller.assemble(NATIVE_BAD)
        second = controller.assemble(NATIVE_OK)
        self.assertEqual(len(first.rows), 1)
        self.assertEqual(second.rows, ())


class TestStructure(unittest.TestCase):

    def test_assembly_module_does_not_import_qt_or_lc3(self):
        path = os.path.join(PROJECT_ROOT, "ide", "ui", "assembly.py")
        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module.split(".")[0])
        self.assertFalse(modules & {"PySide6", "lc3", "assembler", "simulator"}, modules)

    def test_toolchains_module_is_unchanged_in_its_role(self):
        # La capa de la etapa 2 sigue siendo la única que construye: el controlador
        # devuelve exactamente el BuildReport del toolchain.
        controller = AssemblyController(Architecture.LC3)
        result = controller.assemble(LC3_OK)
        direct = LC3Toolchain().build(LC3_OK)
        self.assertEqual(result.report.artifact, direct.artifact)
        self.assertEqual(result.report.diagnostics, direct.diagnostics)


if __name__ == "__main__":
    unittest.main()
