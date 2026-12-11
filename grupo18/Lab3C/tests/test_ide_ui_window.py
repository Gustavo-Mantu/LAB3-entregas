"""
Pruebas gráficas de la ventana (etapa 2): explorador, panel inferior y ventana principal.

Se ejecutan en modo offscreen con un FakePrompter y se omiten si PySide6 no está instalado.
"""

import os
import unittest

from ide.ui.prompts import CANCEL, DISCARD
from tests._ide_qt_support import HAS_QT, FakePrompter, QtTestCase
from tests._ide_support import ProtectRepositoryFilesMixin, demo_source, sha256_of

if HAS_QT:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTextCursor
    from PySide6.QtWidgets import QAbstractItemView

    from ide.ui.bottom_panel import BottomPanel
    from ide.ui.explorer import FileExplorer
    from ide.ui.main_window import APPLICATION_TITLE, MainWindow

PROGRAM = ".ORIG x3000\n    HALT\n.END\n"


class ExplorerTestCase(QtTestCase):

    def setUp(self):
        super().setUp()
        self.asm = self.write_text("a.asm", PROGRAM)
        self.bin = self.write_text("a.bin", b"\x00\x30\x00\xc0")
        os.mkdir(self.tmp_path("sub"))
        self.nested = self.write_text(os.path.join("sub", "b.asm"), PROGRAM)
        os.mkdir(self.tmp_path("__pycache__"))
        self.write_text(os.path.join("__pycache__", "x.pyc"), b"")
        self.explorer = self.dispose(FileExplorer(self.tmp))
        self.opened = []
        self.messages = []
        self.explorer.asmFileActivated.connect(self.opened.append)
        self.explorer.statusMessage.connect(self.messages.append)

    def visible_names(self):
        model = self.explorer.model()
        root = self.explorer.rootIndex()
        return {model.index(row, 0, root).data() for row in range(model.rowCount(root))}


class TestFileExplorer(ExplorerTestCase):

    def test_shows_the_project_tree(self):
        self.wait_until(lambda: {"a.asm", "a.bin", "sub"} <= self.visible_names())
        self.assertNotIn("__pycache__", self.visible_names())
        self.assertEqual(self.explorer.root_path, os.path.abspath(self.tmp))

    def test_is_read_only(self):
        self.assertTrue(self.explorer.is_read_only())
        self.assertEqual(self.explorer.editTriggers(),
                         QAbstractItemView.EditTrigger.NoEditTriggers)
        self.assertEqual(self.explorer.dragDropMode(),
                         QAbstractItemView.DragDropMode.NoDragDrop)
        self.assertFalse(self.explorer.acceptDrops())

    def wait_for_index(self, path):
        self.wait_until(lambda: self.explorer.index_for(path).isValid())
        return self.explorer.index_for(path)

    def test_double_click_on_an_asm_file(self):
        self.explorer.doubleClicked.emit(self.wait_for_index(self.asm))
        self.assertEqual([os.path.normpath(p) for p in self.opened], [self.asm])

    def test_open_a_nested_file(self):
        self.explorer.open_path(self.nested)
        self.assertEqual(self.opened, [self.nested])

    def test_other_files_are_not_opened(self):
        self.explorer.open_path(self.bin)
        self.assertEqual(self.opened, [])
        self.assertEqual(len(self.messages), 1)
        self.assertIn("solo abre archivos .asm", self.messages[0])

    def test_directories_are_not_opened(self):
        self.explorer.open_path(self.tmp_path("sub"))
        self.assertEqual((self.opened, self.messages), ([], []))

    def test_opening_does_not_touch_the_files(self):
        before = sha256_of(self.asm), os.stat(self.asm).st_mtime_ns
        self.explorer.doubleClicked.emit(self.wait_for_index(self.asm))
        self.process_events()
        self.assertEqual((sha256_of(self.asm), os.stat(self.asm).st_mtime_ns), before)


class TestBottomPanel(QtTestCase):

    def test_tabs(self):
        panel = self.dispose(BottomPanel())
        self.assertEqual([panel.tabText(i) for i in range(panel.count())],
                         ["Consola", "Problemas"])
        self.assertTrue(panel.console.isReadOnly())
        self.assertIn("python3 -m assembler", panel.console.toPlainText())
        self.assertEqual(panel.problems.columnCount(), 5)
        self.assertEqual(panel.problems.rowCount(), 0)

    def test_append_console(self):
        panel = self.dispose(BottomPanel())
        panel.append_console("hola")
        self.assertTrue(panel.console.toPlainText().endswith("hola"))


class TestMainWindow(ProtectRepositoryFilesMixin, QtTestCase):

    def setUp(self):
        super().setUp()
        self.prompter = FakePrompter()
        self.window = self.dispose(MainWindow(project_root=self.tmp, prompter=self.prompter))

    def menu_titles(self):
        return [action.text().replace("&", "") for action in self.window.menuBar().actions()]

    def test_layout(self):
        self.assertEqual(self.window.windowTitle(), APPLICATION_TITLE)
        self.assertEqual(self.menu_titles(), ["Archivo", "Editar", "Ver", "Programa", "Ayuda"])
        self.assertIs(self.window.centralWidget(), self.window.tabs)
        self.assertEqual(self.window.dockWidgetArea(self.window.explorer_dock),
                         Qt.DockWidgetArea.LeftDockWidgetArea)
        self.assertEqual(self.window.dockWidgetArea(self.window.bottom_dock),
                         Qt.DockWidgetArea.BottomDockWidgetArea)
        self.assertEqual(self.window.explorer.root_path, os.path.abspath(self.tmp))

    def test_no_run_or_debug_actions_yet(self):
        texts = []
        for menu_action in self.window.menuBar().actions():
            texts += [a.text().replace("&", "").lower() for a in menu_action.menu().actions()]
        self.assertTrue(any("ensamblar" in text for text in texts))     # fase 7, etapa 3.1
        self.assertTrue(any("ejecutar" in text for text in texts))      # fase 7, etapa 3.2b
        self.assertFalse(any("depurar" in text for text in texts), "depurar")

    def test_editor_actions_depend_on_an_open_document(self):
        self.assertFalse(self.window.save_action.isEnabled())
        self.window.new_action.trigger()
        self.assertTrue(self.window.save_action.isEnabled())
        self.assertEqual(self.window.windowTitle(), f"sin_titulo_1.asm — {APPLICATION_TITLE}")

    def test_open_from_the_explorer(self):
        path = self.write_text("p.asm", PROGRAM)
        self.window.explorer.asmFileActivated.emit(path)
        self.assertEqual(self.window.tabs.count(), 1)
        self.assertEqual(self.window.tabs.current_editor().state.path, path)

    def test_open_with_the_dialog(self):
        paths = [self.write_text("p.asm", PROGRAM), self.write_text("q.asm", PROGRAM)]
        self.prompter.open_paths.append(paths)
        self.window.open_action.trigger()
        self.assertEqual([e.state.path for e in self.window.tabs.editors()], paths)
        self.assertEqual(self.prompter.calls, [("open_paths", self.tmp)])

    def test_open_files_from_the_command_line(self):
        path = self.write_text("p.asm", PROGRAM)
        self.window.open_files([path])
        self.assertEqual(self.window.tabs.count(), 1)

    def test_window_title_and_status_bar(self):
        path = self.write_text("crlf.asm", PROGRAM.replace("\n", "\r\n"))
        editor = self.window.tabs.open_file(path)
        self.assertEqual(self.window.windowTitle(), f"crlf.asm — {APPLICATION_TITLE}")
        self.assertEqual(self.window.format_label.text(), "UTF-8 · CRLF")
        self.assertEqual(self.window.position_label.text(), "Lín 1, Col 1")
        editor.moveCursor(QTextCursor.MoveOperation.End)
        editor.insertPlainText("; x")
        self.assertEqual(self.window.windowTitle(), f"crlf.asm* — {APPLICATION_TITLE}")
        self.assertEqual(self.window.position_label.text(), "Lín 4, Col 4")

    def test_demo_shows_read_only_mode(self):
        self.window.tabs.open_file(demo_source("05_subrutinas"))
        self.assertEqual(self.window.mode_label.text(), "Solo lectura")

    def test_undo_action(self):
        editor = self.window.tabs.new_document()
        editor.insertPlainText("; x")
        self.window.undo_action.trigger()
        self.assertFalse(editor.modified)

    def test_closing_asks_about_unsaved_changes(self):
        editor = self.window.tabs.new_document()
        editor.insertPlainText("; x")
        self.window.show()
        self.prompter.unsaved_answers.append(CANCEL)
        self.assertFalse(self.window.close())
        self.prompter.unsaved_answers.append(DISCARD)
        self.assertTrue(self.window.close())

    def test_closing_without_changes_does_not_ask(self):
        self.window.tabs.open_file(self.write_text("p.asm", PROGRAM))
        self.window.show()
        self.assertTrue(self.window.close())
        self.assertEqual(self.prompter.calls, [])

    def test_external_changes_are_checked_when_the_application_is_activated(self):
        path = self.write_text("p.asm", PROGRAM)
        self.window.tabs.open_file(path)
        self.write_text("p.asm", PROGRAM + "; externo\n")
        self.prompter.reload_answers.append(True)
        self.window._on_application_state_changed(Qt.ApplicationState.ApplicationActive)
        self.assertEqual(self.window.tabs.current_editor().text(), PROGRAM + "; externo\n")

    def test_view_menu_toggles_the_panels(self):
        toggle = self.window.explorer_dock.toggleViewAction()
        self.window.show()
        self.process_events()
        self.assertTrue(self.window.explorer_dock.isVisible())
        toggle.trigger()
        self.assertFalse(self.window.explorer_dock.isVisible())


if __name__ == "__main__":
    unittest.main()
