"""
Pruebas gráficas de la fase 7, etapa 3.1: selector de arquitectura, «Ensamblar» y panel
Problemas en la ventana principal.

Se ejecutan en modo offscreen con un FakePrompter y se omiten si PySide6 no está
instalado. La lógica sin Qt se prueba en tests/test_ide_assembly.py.
"""

import os
import unittest

from tests._ide_qt_support import HAS_QT, FakePrompter, QtTestCase
from tests._ide_support import ProtectRepositoryFilesMixin

if HAS_QT:
    from PySide6.QtGui import QTextCursor

    from ide.core.toolchains import Architecture
    from ide.ui.bottom_panel import PROBLEM_COLUMNS
    from ide.ui.main_window import MainWindow

NATIVE_OK = '.ORIG x3000\n    LEA R0, MSG\n    TRAP x22\n    HALT\nMSG: .STRINGZ "hola"\n.END\n'
NATIVE_BAD = ".ORIG x3000\n    ADD R0, R0\n    HALT\n.END\n"
NATIVE_TWO_ERRORS = ".ORIG x3000\n    ADD R0, R0\n    HALT\n    FOO R1\n.END\n"
LC3_OK = '.ORIG x3000\n        LEA R0 T\n        PUTS\n        HALT\nT .STRINGZ "hola"\n.END\n'
LC3_WARNING = ".ORIG x3000\n.EXTERNAL X-Y\n        HALT\n.END\n"
LC3_CALLER = (".ORIG x3000\n.EXTERNAL MATH-DOBLE\n        LD R0 V\n        LD R1 F\n"
              "        JSRR R1\n        HALT\nV .FILL #21\nF .FILL MATH-DOBLE\n.END\n")


class AssemblyWindowTestCase(ProtectRepositoryFilesMixin, QtTestCase):

    def setUp(self):
        super().setUp()
        self.prompter = FakePrompter()
        self.window = self.dispose(MainWindow(project_root=self.tmp, prompter=self.prompter))
        self.panel = self.window.bottom_panel

    def open(self, name, text):
        editor = self.window.tabs.open_file(self.write_text(name, text))
        self.assertIsNotNone(editor)
        return editor

    def replace_text(self, editor, text):
        """Como si el usuario escribiera: el documento queda modificado y sin guardar."""
        editor.selectAll()
        editor.insertPlainText(text)

    def problem_cells(self):
        table = self.panel.problems
        return [tuple(table.item(row, column).text() for column in range(table.columnCount()))
                for row in range(table.rowCount())]

    def console_text(self):
        return self.panel.console.toPlainText()


class TestArchitectureSelector(AssemblyWindowTestCase):

    def test_starts_in_native(self):
        self.assertIs(self.window.architecture, Architecture.NATIVE)
        self.assertEqual(self.window.architecture_combo.currentIndex(), 0)
        self.assertEqual(self.window.architecture_combo.currentText(), "Nativo (Lab3C)")
        self.assertEqual(self.window.architecture_label.text(), "Arquitectura: Nativo (Lab3C)")

    def test_select_lc3_and_back_with_the_selector(self):
        self.window.architecture_combo.setCurrentIndex(1)
        self.assertIs(self.window.architecture, Architecture.LC3)
        self.assertEqual(self.window.architecture_label.text(), "Arquitectura: LC-3")
        self.window.architecture_combo.setCurrentIndex(0)
        self.assertIs(self.window.architecture, Architecture.NATIVE)

    def test_set_architecture_updates_the_selector(self):
        self.window.set_architecture(Architecture.LC3)
        self.assertEqual(self.window.architecture_combo.currentText(), "LC-3")
        self.window.set_architecture(Architecture.NATIVE)
        self.assertEqual(self.window.architecture_combo.currentIndex(), 0)

    def test_selection_decides_the_toolchain(self):
        self.open("p.asm", LC3_OK)
        native = self.window.assemble_current()
        self.assertIs(native.report.architecture, Architecture.NATIVE)
        self.assertFalse(native.ok)                         # sintaxis LC-3 en modo nativo
        self.window.architecture_combo.setCurrentIndex(1)
        lc3 = self.window.assemble_current()
        self.assertIs(lc3.report.architecture, Architecture.LC3)
        self.assertTrue(lc3.ok)

    def test_the_selector_does_not_touch_documents(self):
        editor = self.open("p.asm", NATIVE_OK)
        self.window.architecture_combo.setCurrentIndex(1)
        self.window.architecture_combo.setCurrentIndex(0)
        self.assertEqual(editor.text(), NATIVE_OK)
        self.assertFalse(editor.modified)
        self.assertIs(self.window.tabs.current_editor(), editor)


class TestAssemble(AssemblyWindowTestCase):

    def test_native_valid_program(self):
        self.open("p.asm", NATIVE_OK)
        result = self.window.assemble_current()
        self.assertTrue(result.ok)
        self.assertEqual(self.panel.problems.rowCount(), 0)
        self.assertIn("Ensamblado Nativo (Lab3C): correcto", self.console_text())
        self.assertIn("ensamblado correcto", self.window.statusBar().currentMessage())

    def test_lc3_valid_program(self):
        self.window.set_architecture(Architecture.LC3)
        self.open("p.asm", LC3_OK)
        result = self.window.assemble_current()
        self.assertTrue(result.ok)
        self.assertIn("Ensamblado LC-3: correcto", self.console_text())
        self.assertIn("Módulos: 1 (p)", self.console_text())

    def test_modified_text_is_assembled_without_saving(self):
        editor = self.open("p.asm", NATIVE_BAD)
        path = editor.state.path
        self.replace_text(editor, NATIVE_OK)
        self.assertTrue(editor.modified)
        result = self.window.assemble_current()
        self.assertTrue(result.ok)                          # el texto del editor, no el disco
        self.assertTrue(editor.modified)                    # no se guardó
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), NATIVE_BAD)
        self.assertEqual(self.prompter.calls, [])           # ningún diálogo de guardado

    def test_new_document_without_path(self):
        editor = self.window.tabs.new_document()
        self.replace_text(editor, NATIVE_BAD)
        result = self.window.assemble_current()
        self.assertIsNone(result.path)
        self.assertFalse(result.ok)
        self.assertEqual(self.problem_cells()[0][2], editor.state.display_name)
        self.assertIsNone(editor.state.path)                # sigue sin guardar

    def test_no_binary_and_no_file_is_written(self):
        self.open("nativo.asm", NATIVE_OK)
        self.window.assemble_current()
        self.window.set_architecture(Architecture.LC3)
        self.open("lc3.asm", LC3_OK)
        self.window.assemble_current()
        self.assertEqual(sorted(os.listdir(self.tmp)), ["lc3.asm", "nativo.asm"])

    def test_no_active_document(self):
        self.assertIsNone(self.window.assemble_current())
        self.assertEqual(len(self.prompter.infos), 1)
        self.assertIn("No hay ningún documento", self.prompter.infos[0][1])
        self.assertEqual(self.panel.problems.rowCount(), 0)

    def test_menu_and_shortcut(self):
        action = self.window.assemble_action
        self.assertEqual(action.shortcut().toString(), "Ctrl+B")
        self.open("p.asm", NATIVE_BAD)
        action.trigger()
        self.assertEqual(self.panel.problems.rowCount(), 1)


class TestProblemsPanel(AssemblyWindowTestCase):

    def test_columns_and_one_row_per_error(self):
        editor = self.open("p.asm", NATIVE_TWO_ERRORS)
        result = self.window.assemble_current()
        self.assertEqual(
            [self.panel.problems.horizontalHeaderItem(i).text() for i in range(5)],
            list(PROBLEM_COLUMNS))
        cells = self.problem_cells()
        self.assertEqual(len(cells), result.error_count)
        self.assertEqual(cells[0][:4], ("Error", "ensamblado", "p.asm", "2"))
        self.assertEqual(cells[0][4], result.rows[0].message)
        self.assertEqual(self.panel.problems.item(0, 2).toolTip(), editor.state.path)
        self.assertIs(self.panel.currentWidget(), self.panel.problems)

    def test_warnings_are_not_errors(self):
        self.window.set_architecture(Architecture.LC3)
        self.open("p.asm", LC3_WARNING)
        result = self.window.assemble_current()
        self.assertTrue(result.ok)
        self.assertEqual(self.problem_cells()[0][0], "Advertencia")
        self.assertEqual(self.problem_cells()[0][1], "ensamblado")
        self.assertIn("correcto", self.console_text())

    def test_reassembling_replaces_the_previous_diagnostics(self):
        editor = self.open("p.asm", NATIVE_BAD)
        self.window.assemble_current()
        self.window.assemble_current()
        self.assertEqual(self.panel.problems.rowCount(), 1)
        self.replace_text(editor, NATIVE_OK)
        self.window.assemble_current()
        self.assertEqual(self.panel.problems.rowCount(), 0)

    def test_each_tab_keeps_its_own_diagnostics(self):
        bad = self.open("malo.asm", NATIVE_BAD)
        self.window.assemble_current()
        good = self.open("bueno.asm", NATIVE_OK)
        self.assertEqual(self.panel.problems.rowCount(), 0)   # bueno.asm aún no se ensambló
        self.window.assemble_current()
        self.assertEqual(self.panel.problems.rowCount(), 0)
        self.window.tabs.setCurrentWidget(bad)
        self.assertEqual(self.problem_cells()[0][2], "malo.asm")
        self.window.tabs.setCurrentWidget(good)
        self.assertEqual(self.panel.problems.rowCount(), 0)
        self.assertIs(bad.build_result.report.architecture, Architecture.NATIVE)
        self.assertTrue(good.build_result.ok)

    def test_double_click_goes_to_the_line(self):
        editor = self.open("p.asm", NATIVE_TWO_ERRORS)
        self.window.assemble_current()
        editor.moveCursor(QTextCursor.MoveOperation.Start)
        last = self.panel.problems.rowCount() - 1
        self.panel.problems.cellDoubleClicked.emit(last, 0)
        expected = self.panel.problem_rows[last].line
        self.assertEqual(editor.cursor_position(), (expected, 1))
        self.assertIs(self.window.tabs.current_editor(), editor)

    def test_double_click_opens_the_library_file_of_the_diagnostic(self):
        os.makedirs(self.tmp_path("lib"))
        library = self.write_text(os.path.join("lib", "math.asm"),
                                  "DOBLE   ADD R0 R0 R0\n        ADD R0 R0\n.END\n")
        self.window.set_architecture(Architecture.LC3)
        self.open("p.asm", LC3_CALLER)
        result = self.window.assemble_current()
        self.assertFalse(result.ok)
        self.assertEqual(self.problem_cells()[0][2], "math.asm")
        self.panel.problems.cellDoubleClicked.emit(0, 0)
        current = self.window.tabs.current_editor()
        self.assertEqual(os.path.realpath(current.state.path), os.path.realpath(library))
        self.assertEqual(current.cursor_position(), (2, 1))


if __name__ == "__main__":
    unittest.main()
