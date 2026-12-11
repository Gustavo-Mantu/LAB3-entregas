"""
code_editor.py - Editor de texto con números de línea y resaltado de la línea actual.

Sigue la estructura del ejemplo oficial "Code Editor" de Qt for Python: un widget
LineNumberArea dibuja los números en el margen izquierdo del QPlainTextEdit, cuyo ancho
se reserva con setViewportMargins.

No sabe nada de archivos ni de la ISA: es reutilizable para cualquier texto.
"""

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFontDatabase, QPainter, QTextFormat
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from ide.ui import styles

__all__ = ["CodeEditor", "LineNumberArea"]

_LINE_NUMBER_PADDING = 12           # píxeles a los lados de los números
_MIN_LINE_NUMBER_DIGITS = 3
_TAB_WIDTH_IN_SPACES = 4


class LineNumberArea(QWidget):
    """Margen izquierdo del editor; el dibujo lo hace CodeEditor."""

    def __init__(self, editor):
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self):
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self._editor.paint_line_numbers(event)


class CodeEditor(QPlainTextEdit):
    """QPlainTextEdit con números de línea, línea actual resaltada y fuente monoespaciada."""

    def __init__(self, parent=None):
        super().__init__(parent)

       
        self._line_number_area = LineNumberArea(self)

        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        self.setFont(font)

        # Colores base del editor.
        self.setStyleSheet("""
            QPlainTextEdit {
		    background-color: #1E232B;
        color: #D8DEE9;
        selection-background-color: #3B4A61;
        selection-color: #FFFFFF;
        border: none;

            }
        """)

        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(
            _TAB_WIDTH_IN_SPACES * self.fontMetrics().horizontalAdvance(" "))

        self.blockCountChanged.connect(self._update_line_number_area_width)
        self.updateRequest.connect(self._update_line_number_area)
        self.cursorPositionChanged.connect(self._highlight_current_line)

        self._update_line_number_area_width(0)
        self._highlight_current_line()

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------
    @property
    def line_number_area(self):
        return self._line_number_area

    def line_number_area_width(self):
        """Ancho del margen: lo necesario para el número de línea más grande."""
        digits = max(_MIN_LINE_NUMBER_DIGITS, len(str(max(1, self.blockCount()))))
        return _LINE_NUMBER_PADDING + self.fontMetrics().horizontalAdvance("9") * digits

    def cursor_position(self):
        """(línea, columna) del cursor, ambas desde 1."""
        cursor = self.textCursor()
        return cursor.blockNumber() + 1, cursor.positionInBlock() + 1

    # ------------------------------------------------------------------
    # Números de línea
    # ------------------------------------------------------------------
    def _update_line_number_area_width(self, _block_count):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_line_number_area(self, rect, dy):
        if dy:
            self._line_number_area.scroll(0, dy)
        else:
            self._line_number_area.update(0, rect.y(), self._line_number_area.width(),
                                          rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_line_number_area_width(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        contents = self.contentsRect()
        self._line_number_area.setGeometry(QRect(contents.left(), contents.top(),
                                                 self.line_number_area_width(),
                                                 contents.height()))

    def paint_line_numbers(self, event):
        painter = QPainter(self._line_number_area)
        painter.fillRect(event.rect(), QColor(styles.LINE_NUMBER_BACKGROUND))

        block = self.firstVisibleBlock()
        number = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        current = self.textCursor().blockNumber()
        width = self._line_number_area.width() - _LINE_NUMBER_PADDING // 2
        height = self.fontMetrics().height()

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                color = (styles.CURRENT_LINE_NUMBER_COLOR if number == current
                         else styles.LINE_NUMBER_COLOR)
                painter.setPen(QColor(color))
                painter.drawText(0, top, width, height, Qt.AlignmentFlag.AlignRight,
                                 str(number + 1))
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            number += 1
        painter.end()

    # ------------------------------------------------------------------
    # Línea actual
    # ------------------------------------------------------------------
    def _highlight_current_line(self):
        selection = QTextEdit.ExtraSelection()
        selection.format.setBackground(QColor(styles.CURRENT_LINE_BACKGROUND))
        selection.format.setProperty(
            QTextFormat.Property.FullWidthSelection, True
        )
        selection.cursor = self.textCursor()
        selection.cursor.clearSelection()
        self.setExtraSelections([selection])
        self._line_number_area.update()        
