"""
Pruebas gráficas del editor (etapa 2): CodeEditor, AsmHighlighter y DocumentEditor.

Se ejecutan en modo offscreen y se omiten si PySide6 no está instalado.
"""

import unittest

from ide.core.documents import DocumentState, load_document
from ide.core.syntax import COMMENT, INSTRUCTION, TOKEN_KINDS, to_utf16_span, tokenize_line
from ide.ui.styles import CURRENT_LINE_BACKGROUND, TOKEN_STYLES
from tests._ide_qt_support import HAS_QT, QtTestCase
from tests._ide_support import DEMO_PROGRAMS, demo_source

if HAS_QT:
    from PySide6.QtGui import QTextCursor, QTextFormat

    from ide.ui.editor.code_editor import CodeEditor
    from ide.ui.editor.document_editor import DocumentEditor


def highlighted_ranges(editor, block_number=0):
    """[(inicio, longitud, color)] aplicados por el resaltador en un bloque."""
    editor.highlighter.rehighlight()
    block = editor.document().findBlockByNumber(block_number)
    return sorted((r.start, r.length, r.format.foreground().color().name().lower())
                  for r in block.layout().formats())


def expected_ranges(text):
    return sorted(to_utf16_span(text, t) + (TOKEN_STYLES[t.kind].color.lower(),)
                  for t in tokenize_line(text))


class TestCodeEditor(QtTestCase):

    def make_editor(self, text=""):
        editor = self.dispose(CodeEditor())
        editor.setPlainText(text)
        return editor

    def test_line_number_area_grows_with_the_number_of_lines(self):
        editor = self.make_editor("una línea")
        narrow = editor.line_number_area_width()
        editor.setPlainText("\n" * 12000)
        wide = editor.line_number_area_width()
        self.assertGreater(wide, narrow)
        self.assertEqual(editor.viewportMargins().left(), wide)
        self.assertEqual(editor.line_number_area.sizeHint().width(), wide)

    def test_line_numbers_are_painted(self):
        editor = self.make_editor("\n".join(f"linea {n}" for n in range(200)))
        editor.resize(500, 300)
        editor.show()
        self.process_events()
        pixmap = editor.line_number_area.grab()          # ejecuta paintEvent
        self.assertFalse(pixmap.isNull())
        self.assertEqual(editor.line_number_area.width(), editor.line_number_area_width())

    def test_current_line_is_highlighted(self):
        editor = self.make_editor("a\nb\nc")
        cursor = editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.NextBlock)
        editor.setTextCursor(cursor)
        selections = editor.extraSelections()
        self.assertEqual(len(selections), 1)
        self.assertEqual(selections[0].cursor.blockNumber(), 1)
        self.assertTrue(selections[0].format.property(QTextFormat.Property.FullWidthSelection))
        self.assertEqual(selections[0].format.background().color().name().lower(),
                         CURRENT_LINE_BACKGROUND.lower())

    def test_cursor_position_is_one_based(self):
        editor = self.make_editor("ADD R1, R1, #1\nHALT")
        self.assertEqual(editor.cursor_position(), (1, 1))
        cursor = editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        editor.setTextCursor(cursor)
        self.assertEqual(editor.cursor_position(), (2, 5))

    def test_long_lines_are_not_wrapped(self):
        editor = self.make_editor("x" * 1000)
        self.assertEqual(editor.document().blockCount(), 1)
        self.assertEqual(editor.lineWrapMode(), CodeEditor.LineWrapMode.NoWrap)


class TestHighlighter(QtTestCase):

    def make_editor(self, text):
        state = DocumentState.untitled(1)
        return self.dispose(DocumentEditor(state, text))

    def test_every_kind_has_a_format(self):
        editor = self.make_editor("")
        for kind in TOKEN_KINDS:
            with self.subTest(kind=kind):
                self.assertIsNotNone(editor.highlighter.format_for(kind))

    def test_a_line_is_colored_as_the_core_says(self):
        line = 'BUCLE:  ADD R1, R1, #-1   ; decrementa'
        editor = self.make_editor(line)
        self.assertEqual(highlighted_ranges(editor), expected_ranges(line))

    def test_comment_is_italic_and_instruction_is_bold(self):
        line = "HALT ; fin"
        editor = self.make_editor(line)
        editor.highlighter.rehighlight()
        layout = editor.document().firstBlock().layout()
        formats = {
            r.start: (r.format.fontItalic(), r.format.fontWeight())
            for r in layout.formats()
        }
        self.assertTrue(formats[line.index(";")][0])
        weight = formats[0][1]
        self.assertEqual(getattr(weight, "value", weight), 700)         # QFont.Weight.Bold
        self.assertTrue(TOKEN_STYLES[INSTRUCTION].bold)
        self.assertTrue(TOKEN_STYLES[COMMENT].italic)

    def test_characters_outside_the_basic_plane(self):
        line = "HALT ; 😀 fin"
        editor = self.make_editor(line)
        self.assertEqual(highlighted_ranges(editor), expected_ranges(line))
        start, length, _color = highlighted_ranges(editor)[-1]
        self.assertEqual(start + length, len(line.encode("utf-16-le")) // 2)

    def test_every_line_of_the_demo_programs(self):
        for name in DEMO_PROGRAMS:
            with self.subTest(program=name):
                loaded = load_document(demo_source(name))
                editor = self.make_editor(loaded.text)
                editor.highlighter.rehighlight()
                block = editor.document().firstBlock()
                while block.isValid():
                    text = block.text()
                    layout = block.layout()
                    ranges = sorted((r.start, r.length,
                                     r.format.foreground().color().name().lower())
                                    for r in layout.formats())
                    self.assertEqual(ranges, expected_ranges(text), text)
                    block = block.next()

    def test_editing_rehighlights_the_line(self):
        editor = self.make_editor("FOO R1")
        self.assertEqual(len(highlighted_ranges(editor)), 1)     # solo el registro
        cursor = editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        cursor.movePosition(QTextCursor.MoveOperation.NextWord, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText("NOT ")
        self.assertEqual(highlighted_ranges(editor), expected_ranges(editor.toPlainText()))


class TestDocumentEditor(QtTestCase):

    def test_a_new_editor_is_not_modified(self):
        editor = self.dispose(DocumentEditor(DocumentState.untitled(1), "HALT\n"))
        self.assertFalse(editor.modified)
        self.assertEqual(editor.text(), "HALT\n")
        editor.insertPlainText("; x")
        self.assertTrue(editor.modified)

    def test_set_text_clears_the_modified_flag(self):
        editor = self.dispose(DocumentEditor(DocumentState.untitled(1), "HALT\n"))
        editor.insertPlainText("; x")
        editor.set_text("NOP\n")
        self.assertFalse(editor.modified)
        self.assertEqual(editor.text(), "NOP\n")

    def test_read_only_state(self):
        state = DocumentState(path="/x/demo.asm", read_only=True, fingerprint="f")
        editor = self.dispose(DocumentEditor(state, "HALT\n"))
        self.assertTrue(editor.isReadOnly())

    def test_reload(self):
        editor = self.dispose(DocumentEditor(DocumentState(path="/x/a.asm"), "HALT\n"))
        editor.insertPlainText("; x")
        editor.dismissed_disk_fingerprint = "vieja"
        editor.reload(DocumentState(path="/x/a.asm", read_only=True), "NOP\n")
        self.assertEqual(editor.text(), "NOP\n")
        self.assertFalse(editor.modified)
        self.assertTrue(editor.isReadOnly())
        self.assertIsNone(editor.dismissed_disk_fingerprint)


if __name__ == "__main__":
    unittest.main()
