"""
Pruebas gráficas del gestor de pestañas (etapa 2): crear, abrir, guardar, «Guardar como»,
cambios sin guardar, cierre con confirmación, cambios externos y protección de las demos.

Se ejecutan en modo offscreen con un FakePrompter (sin diálogos reales) y se omiten si
PySide6 no está instalado.
"""

import os
import unittest
from unittest import mock

from ide.core.documents import NEW_DOCUMENT_TEXT, DocumentSaveError
from ide.ui.prompts import CANCEL, DISCARD, SAVE
from tests._ide_qt_support import HAS_QT, FakePrompter, QtTestCase
from tests._ide_support import (
    ProtectRepositoryFilesMixin,
    demo_binary,
    demo_source,
    guard_repository_writes,
    read_bytes,
)

if HAS_QT:
    from PySide6.QtGui import QTextCursor

    from ide.ui import tabs as tabs_module
    from ide.ui.tabs import EditorTabs

PROGRAM = ".ORIG x3000\n    HALT\n.END\n"


class TabsTestCase(ProtectRepositoryFilesMixin, QtTestCase):

    def setUp(self):
        super().setUp()
        guard_repository_writes(self)
        self.prompter = FakePrompter()
        self.tabs = self.dispose(EditorTabs(self.prompter, project_root=self.tmp))
        self.messages = []
        self.tabs.statusMessage.connect(self.messages.append)

    def title(self, editor):
        return self.tabs.tabText(self.tabs.indexOf(editor))

    def type_text(self, editor, text):
        editor.moveCursor(QTextCursor.MoveOperation.End)
        editor.insertPlainText(text)


class TestNewDocuments(TabsTestCase):

    def test_new_document(self):
        editor = self.tabs.new_document()
        self.assertEqual(self.tabs.count(), 1)
        self.assertIs(self.tabs.current_editor(), editor)
        self.assertEqual(editor.text(), NEW_DOCUMENT_TEXT)
        self.assertFalse(editor.modified)
        self.assertEqual(self.title(editor), "sin_titulo_1.asm")
        self.assertEqual(self.title(self.tabs.new_document()), "sin_titulo_2.asm")
        self.assertEqual(self.tabs.count(), 2)

    def test_the_title_shows_unsaved_changes(self):
        editor = self.tabs.new_document()
        self.type_text(editor, "; cambio\n")
        self.assertEqual(self.title(editor), "sin_titulo_1.asm*")
        self.assertTrue(self.tabs.has_unsaved_changes())
        editor.undo()
        self.assertFalse(editor.modified)
        self.assertEqual(self.title(editor), "sin_titulo_1.asm")

    def test_saving_a_new_document_asks_for_a_path(self):
        editor = self.tabs.new_document()
        self.prompter.save_paths.append(self.tmp_path("nuevo"))       # sin extensión
        self.assertTrue(self.tabs.save(editor))
        self.assertEqual(self.prompter.calls[0], ("save_path", self.tmp_path("sin_titulo_1.asm")))
        self.assertEqual(read_bytes(self.tmp_path("nuevo.asm")), NEW_DOCUMENT_TEXT.encode())
        self.assertEqual(editor.state.path, self.tmp_path("nuevo.asm"))
        self.assertEqual(self.title(editor), "nuevo.asm")
        self.assertFalse(editor.modified)

    def test_cancelling_the_path_does_not_save(self):
        editor = self.tabs.new_document()
        self.prompter.save_paths.append(None)
        self.assertFalse(self.tabs.save(editor))
        self.assertTrue(editor.state.is_untitled)
        self.assertEqual(os.listdir(self.tmp), [])


class TestOpenAndSave(TabsTestCase):

    def test_open_an_existing_file(self):
        path = self.write_text("p.asm", PROGRAM)
        editor = self.tabs.open_file(path)
        self.assertEqual(editor.text(), PROGRAM)
        self.assertFalse(editor.modified)
        self.assertFalse(editor.isReadOnly())
        self.assertEqual(self.title(editor), "p.asm")
        self.assertEqual(self.tabs.tabToolTip(0), path)

    def test_opening_does_not_write_the_file(self):
        path = self.write_text("p.asm", PROGRAM.replace("\n", "\r\n"))
        before = (read_bytes(path), os.stat(path).st_mtime_ns)
        self.tabs.open_file(path)
        self.process_events()
        self.assertEqual((read_bytes(path), os.stat(path).st_mtime_ns), before)

    def test_a_file_is_opened_only_once(self):
        path = self.write_text("p.asm", PROGRAM)
        first = self.tabs.open_file(path)
        self.tabs.new_document()
        again = self.tabs.open_file(os.path.join(self.tmp, ".", "p.asm"))
        self.assertIs(again, first)
        self.assertIs(self.tabs.current_editor(), first)
        self.assertEqual(self.tabs.count(), 2)

    def test_several_tabs(self):
        paths = [self.write_text(f"p{n}.asm", PROGRAM) for n in range(3)]
        for path in paths:
            self.tabs.open_file(path)
        self.assertEqual([e.state.path for e in self.tabs.editors()], paths)

    def test_errors_when_opening(self):
        self.assertIsNone(self.tabs.open_file(self.tmp_path("no_existe.asm")))
        self.assertIsNone(self.tabs.open_file(self.write_text("mal.asm", b"\xff")))
        self.assertEqual(self.tabs.count(), 0)
        self.assertEqual([title for title, _ in self.prompter.errors],
                         ["No se pudo abrir el archivo"] * 2)

    def test_save_a_modified_file(self):
        path = self.write_text("p.asm", PROGRAM)
        editor = self.tabs.open_file(path)
        self.type_text(editor, "; fin\n")
        self.assertTrue(self.tabs.save(editor))
        self.assertEqual(read_bytes(path), (PROGRAM + "; fin\n").encode())
        self.assertFalse(editor.modified)
        self.assertEqual(self.title(editor), "p.asm")
        self.assertIn(f"Guardado: {path}", self.messages)

    def test_saving_without_changes_does_not_write(self):
        path = self.write_text("p.asm", PROGRAM)
        editor = self.tabs.open_file(path)
        with mock.patch.object(tabs_module, "save_document") as save:
            self.assertTrue(self.tabs.save(editor))
        save.assert_not_called()

    def test_saving_keeps_crlf_and_bom(self):
        raw = b"\xef\xbb\xbf" + PROGRAM.replace("\n", "\r\n").encode()
        path = self.write_text("p.asm", raw)
        editor = self.tabs.open_file(path)
        self.type_text(editor, "; x")
        self.tabs.save(editor)
        self.assertEqual(read_bytes(path), raw + b"; x")

    def test_save_as_moves_the_tab_to_the_new_file(self):
        path = self.write_text("p.asm", PROGRAM)
        editor = self.tabs.open_file(path)
        self.type_text(editor, "; copia\n")
        self.prompter.save_paths.append(self.tmp_path("q.asm"))
        self.assertTrue(self.tabs.save_as(editor))
        self.assertEqual(read_bytes(path), PROGRAM.encode())          # el original no cambia
        self.assertEqual(read_bytes(self.tmp_path("q.asm")), (PROGRAM + "; copia\n").encode())
        self.assertEqual(editor.state.path, self.tmp_path("q.asm"))
        self.assertEqual(self.title(editor), "q.asm")

    def test_save_as_onto_a_file_open_in_another_tab(self):
        first = self.tabs.open_file(self.write_text("p.asm", PROGRAM))
        self.tabs.open_file(self.write_text("q.asm", PROGRAM))
        self.prompter.save_paths.append(self.tmp_path("q.asm"))
        self.assertFalse(self.tabs.save_as(first))
        self.assertEqual(self.prompter.errors[0][0], "No se puede guardar")

    def test_a_failed_save_keeps_the_changes(self):
        editor = self.tabs.open_file(self.write_text("p.asm", PROGRAM))
        self.type_text(editor, "; x")
        error = DocumentSaveError("p.asm", "disco lleno")
        with mock.patch.object(tabs_module, "save_document", side_effect=error):
            self.assertFalse(self.tabs.save(editor))
        self.assertTrue(editor.modified)
        self.assertEqual(self.prompter.errors, [("No se pudo guardar", "disco lleno")])

    def test_save_with_no_editor(self):
        self.assertFalse(self.tabs.save())
        self.assertFalse(self.tabs.save_as())


class TestClosing(TabsTestCase):

    def test_an_unmodified_tab_closes_without_asking(self):
        self.tabs.open_file(self.write_text("p.asm", PROGRAM))
        self.assertTrue(self.tabs.close_tab(0))
        self.assertEqual(self.tabs.count(), 0)
        self.assertEqual(self.prompter.calls, [])

    def test_cancel_keeps_the_tab(self):
        editor = self.tabs.open_file(self.write_text("p.asm", PROGRAM))
        self.type_text(editor, "; x")
        self.prompter.unsaved_answers.append(CANCEL)
        self.assertFalse(self.tabs.close_tab(0))
        self.assertEqual(self.tabs.count(), 1)
        self.assertTrue(editor.modified)

    def test_discard_closes_without_saving(self):
        path = self.write_text("p.asm", PROGRAM)
        editor = self.tabs.open_file(path)
        self.type_text(editor, "; x")
        self.prompter.unsaved_answers.append(DISCARD)
        self.assertTrue(self.tabs.close_tab(0))
        self.assertEqual(self.tabs.count(), 0)
        self.assertEqual(read_bytes(path), PROGRAM.encode())

    def test_save_then_close(self):
        path = self.write_text("p.asm", PROGRAM)
        editor = self.tabs.open_file(path)
        self.type_text(editor, "; x")
        self.prompter.unsaved_answers.append(SAVE)
        self.assertTrue(self.tabs.close_tab(0))
        self.assertEqual(read_bytes(path), (PROGRAM + "; x").encode())

    def test_saving_a_new_document_on_close_can_be_cancelled(self):
        editor = self.tabs.new_document()
        self.type_text(editor, "; x")
        self.prompter.unsaved_answers.append(SAVE)
        self.prompter.save_paths.append(None)
        self.assertFalse(self.tabs.close_tab(0))
        self.assertEqual(self.tabs.count(), 1)

    def test_the_close_button_asks_too(self):
        editor = self.tabs.new_document()
        self.type_text(editor, "; x")
        self.prompter.unsaved_answers.append(CANCEL)
        self.tabs.tabCloseRequested.emit(0)
        self.assertEqual(self.tabs.count(), 1)
        self.assertEqual(self.prompter.calls, [("unsaved", "sin_titulo_1.asm")])

    def test_confirm_close_all(self):
        for _ in range(2):
            self.type_text(self.tabs.new_document(), "; x")
        self.prompter.unsaved_answers.extend([DISCARD, CANCEL])
        self.assertFalse(self.tabs.confirm_close_all())
        self.prompter.unsaved_answers.extend([DISCARD, DISCARD])
        self.assertTrue(self.tabs.confirm_close_all())

    def test_close_current(self):
        self.tabs.new_document()
        self.assertTrue(self.tabs.close_current())
        self.assertFalse(self.tabs.close_current())


class TestDemoPrograms(TabsTestCase):

    def test_a_demo_opens_read_only(self):
        editor = self.tabs.open_file(demo_source("06_booth"))
        self.assertTrue(editor.isReadOnly())
        self.assertTrue(self.title(editor).endswith("(solo lectura)"))
        self.assertTrue(any("solo lectura" in message for message in self.messages))

    def test_save_on_a_demo_becomes_save_as(self):
        editor = self.tabs.open_file(demo_source("06_booth"))
        self.prompter.save_paths.append(None)
        self.assertFalse(self.tabs.save(editor))
        self.assertEqual(self.prompter.calls[0],
                         ("save_path", self.tmp_path("06_booth_copia.asm")))

    def test_a_demo_cannot_be_overwritten_with_save_as(self):
        editor = self.tabs.open_file(demo_source("06_booth"))
        for target in (demo_source("04_memoria"), demo_binary("06_booth"), demo_source("06_booth")):
            with self.subTest(target=os.path.basename(target)):
                self.prompter.save_paths.append(target)
                self.assertFalse(self.tabs.save_as(editor))
        self.assertEqual(len(self.prompter.errors), 3)
        self.assertTrue(editor.isReadOnly())

    def test_work_on_a_copy_of_a_demo(self):
        editor = self.tabs.open_file(demo_source("insertion_sort"))
        self.prompter.save_paths.append(self.tmp_path("mi_sort.asm"))
        self.assertTrue(self.tabs.save(editor))
        self.assertEqual(read_bytes(self.tmp_path("mi_sort.asm")),
                         read_bytes(demo_source("insertion_sort")))
        self.assertFalse(editor.isReadOnly())
        self.assertEqual(self.title(editor), "mi_sort.asm")
        self.type_text(editor, "; mío\n")
        self.assertTrue(self.tabs.save(editor))                # ahora guarda sin preguntar


class TestExternalChanges(TabsTestCase):

    def setUp(self):
        super().setUp()
        self.path = self.write_text("p.asm", PROGRAM)
        self.editor = self.tabs.open_file(self.path)

    def test_no_changes_no_questions(self):
        self.tabs.check_external_changes()
        self.assertEqual(self.prompter.calls, [])

    def test_reload_a_modified_file(self):
        self.write_text("p.asm", PROGRAM + "; externo\n")
        self.prompter.reload_answers.append(True)
        self.tabs.check_external_changes()
        self.assertEqual(self.prompter.calls, [("reload", "p.asm", False)])
        self.assertEqual(self.editor.text(), PROGRAM + "; externo\n")
        self.assertFalse(self.editor.modified)
        self.tabs.check_external_changes()                       # ya está al día
        self.assertEqual(len(self.prompter.calls), 1)

    def test_keeping_the_editor_version_asks_only_once_per_change(self):
        self.write_text("p.asm", PROGRAM + "; externo\n")
        self.prompter.reload_answers.append(False)
        self.tabs.check_external_changes()
        self.tabs.check_external_changes()
        self.assertEqual(len(self.prompter.calls), 1)
        self.assertEqual(self.editor.text(), PROGRAM)
        self.write_text("p.asm", PROGRAM + "; otro cambio\n")
        self.prompter.reload_answers.append(False)
        self.tabs.check_external_changes()
        self.assertEqual(len(self.prompter.calls), 2)

    def test_local_changes_are_reported(self):
        self.type_text(self.editor, "; local")
        self.write_text("p.asm", PROGRAM + "; externo\n")
        self.prompter.reload_answers.append(False)
        self.tabs.check_external_changes()
        self.assertEqual(self.prompter.calls, [("reload", "p.asm", True)])
        self.assertTrue(self.editor.modified)

    def test_saving_over_an_external_change_asks_first(self):
        self.type_text(self.editor, "; local")
        self.write_text("p.asm", PROGRAM + "; externo\n")
        self.prompter.overwrite_answers.append(False)
        self.assertFalse(self.tabs.save(self.editor))
        self.assertEqual(read_bytes(self.path), (PROGRAM + "; externo\n").encode())
        self.prompter.overwrite_answers.append(True)
        self.assertTrue(self.tabs.save(self.editor))
        self.assertEqual(read_bytes(self.path), (PROGRAM + "; local").encode())

    def test_a_deleted_file(self):
        os.remove(self.path)
        self.tabs.check_external_changes()
        self.tabs.check_external_changes()
        self.assertEqual([call[0] for call in self.prompter.calls], ["info"])
        self.assertTrue(self.editor.modified)
        self.assertEqual(self.editor.text(), PROGRAM)

    def test_untitled_documents_are_ignored(self):
        self.tabs.new_document()
        self.tabs.check_external_changes()
        self.assertEqual(self.prompter.calls, [])


if __name__ == "__main__":
    unittest.main()
