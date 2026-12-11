"""
bottom_panel.py - Panel inferior con las pestañas Consola y Problemas.

Consola: el resumen de cada ensamblado y, desde la fase 7 (etapa 3.2b), la ejecución.
Distingue por estilo la salida del PROGRAMA (append_program_output: se agrega tal cual,
sin saltos de línea de más) de los mensajes del IDE (append_message: encabezados,
estados y resúmenes; en gris, o en rojo si son errores). Los colores están acá y no en
styles.py.
Entrada (fase 7, etapa 3.2c): una fila en la esquina de las pestañas con un campo de
texto y los botones «Enviar» (Enter: el texto exacto) y «Enviar línea» (el texto más un
salto de línea). Está deshabilitada salvo cuando la ventana la habilita (el programa
espera entrada); al enviar emite inputSubmitted y la ventana decide. Lo enviado se
muestra junto al campo («Enviado: …»), NUNCA en la consola: allí solo aparece lo que el
programa escribe (su propio eco, si lo hace).
Problemas: los diagnósticos del último ensamblado del documento activo, uno por fila,
con severidad, etapa, archivo, línea y mensaje. Un doble clic emite problemActivated
con la fila (ide.ui.assembly.ProblemRow) para que la ventana vaya a esa línea.
"""

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFontDatabase, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QWidget,
)

__all__ = ["BottomPanel", "ERROR_MESSAGE", "MESSAGE", "OUTPUT", "TEXT", "visible_input"]

CONSOLE_TITLE = "Consola"
PROBLEMS_TITLE = "Problemas"
PROBLEM_COLUMNS = ("Severidad", "Etapa", "Archivo", "Línea", "Mensaje")
FILE_COLUMN = PROBLEM_COLUMNS.index("Archivo")
MESSAGE_COLUMN = PROBLEM_COLUMNS.index("Mensaje")

CONSOLE_WELCOME = (
    "Lab3C Studio\n"
    "Elija la arquitectura en la barra de herramientas y use Programa > Ensamblar "
    "(Ctrl+B).\n"
    "LC-3: Programa > Ejecutar (F5) y Detener (Shift+F5). Cuando el programa espera "
    "entrada (GETC/IN), escríbala en el campo «Entrada» y presione Enter.\n"
    "Nativo: Programa > Ejecutar (F5) ejecuta sin entrada (GETC recibe xFFFF) y "
    "«Ejecutar con entrada…» pide antes la entrada completa. Desde la terminal:\n"
    "  python3 -m assembler programa.asm\n"
    "  python3 -m simulator programa.bin\n"
    "  python3 -m lc3 programa.asm\n"
)

# Tipos de texto de la consola.
OUTPUT = "salida"            # salida del programa
MESSAGE = "mensaje"          # mensajes del IDE (encabezado, estado, resumen)
ERROR_MESSAGE = "error"      # mensajes del IDE que informan un error
TEXT = "texto"               # texto común (resúmenes de ensamblado)

MESSAGE_COLOR = "#808080"    # se lee sobre fondo claro y oscuro
ERROR_COLOR = "#d03030"

INPUT_IDLE_TEXT = "Entrada:"
INPUT_PLACEHOLDER = "solo cuando el programa espera entrada"
INPUT_TIP = ("Enter o «Enviar»: entrega el texto exacto, sin agregar nada.\n"
             "«Enviar línea»: entrega el texto seguido de un salto de línea.\n"
             "GETC e IN leen un carácter por vez; lo que sobra queda para las lecturas "
             "siguientes.")
_VISIBLE = {"\n": "⏎", "\r": "␍", "\t": "⇥"}


def visible_input(text):
    """Texto enviado con los caracteres de control a la vista (para «Enviado: …»)."""
    return "".join(_VISIBLE.get(char, char if char >= " " else f"\\x{ord(char):02x}")
                   for char in text)


# Propiedad de usuario del formato donde se guarda el tipo de texto (para las pruebas).
_KIND_PROPERTY = QTextFormat.Property.UserProperty
_KIND_PROPERTY = int(getattr(_KIND_PROPERTY, "value", _KIND_PROPERTY))


class BottomPanel(QTabWidget):
    """Pestañas inferiores: consola de texto y tabla de problemas."""

    problemActivated = Signal(object)        # ProblemRow
    inputSubmitted = Signal(str, bool)       # texto, True si se agrega un salto de línea

    def __init__(self, parent=None):
        super().__init__(parent)
        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.console.setPlainText(CONSOLE_WELCOME)

        self.problems = QTableWidget(0, len(PROBLEM_COLUMNS))
        self.problems.setHorizontalHeaderLabels(list(PROBLEM_COLUMNS))
        self.problems.horizontalHeader().setSectionResizeMode(
            MESSAGE_COLUMN, QHeaderView.ResizeMode.Stretch)
        self.problems.verticalHeader().setVisible(False)
        self.problems.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.problems.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.problems.setToolTip("Errores y advertencias del último ensamblado del documento "
                                 "activo. Doble clic: ir a la línea.")
        self.problems.cellDoubleClicked.connect(self._on_double_clicked)
        self._rows = []

        self.addTab(self.console, CONSOLE_TITLE)
        self.addTab(self.problems, PROBLEMS_TITLE)
        self._create_input_row()

    # ------------------------------------------------------------------
    # Consola
    # ------------------------------------------------------------------
    def append_console(self, text):
        """Agrega `text` como un párrafo nuevo al final de la consola (texto común)."""
        self._append_paragraph(text, TEXT)

    def append_message(self, text, error=False):
        """Mensaje del IDE en un párrafo propio, con su estilo (gris, o rojo si es error)."""
        self._append_paragraph(text, ERROR_MESSAGE if error else MESSAGE)

    def append_program_output(self, text):
        """Salida del programa, exactamente como llega (puede cortar una línea)."""
        if text:
            self._insert(text, OUTPUT)

    def begin_program_output(self):
        """Termina el párrafo actual (p. ej. el encabezado) para que la salida del
        programa empiece en una línea propia. El salto es del IDE, no del programa."""
        if self.console.document().lastBlock().text():
            self._insert("\n", MESSAGE)

    @staticmethod
    def text_format(kind):
        """QTextCharFormat de cada tipo de texto de la consola."""
        text_format = QTextCharFormat()
        text_format.setProperty(_KIND_PROPERTY, kind)
        if kind == MESSAGE:
            text_format.setForeground(QColor(MESSAGE_COLOR))
        elif kind == ERROR_MESSAGE:
            text_format.setForeground(QColor(ERROR_COLOR))
        return text_format

    @staticmethod
    def kind_of(text_format):
        """Tipo de texto (OUTPUT, MESSAGE...) guardado en un formato de la consola."""
        return text_format.property(_KIND_PROPERTY)

    def _append_paragraph(self, text, kind):
        document = self.console.document()
        separate = not document.isEmpty() and bool(document.lastBlock().text())
        self._insert(("\n" if separate else "") + text, kind)

    def _insert(self, text, kind):
        scroll = self.console.verticalScrollBar()
        at_bottom = scroll.value() >= scroll.maximum()
        cursor = QTextCursor(self.console.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(text, self.text_format(kind))
        if at_bottom:
            scroll.setValue(scroll.maximum())

    # ------------------------------------------------------------------
    # Entrada
    # ------------------------------------------------------------------
    def _create_input_row(self):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(4, 0, 4, 0)
        self.input_status = QLabel(INPUT_IDLE_TEXT)
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText(INPUT_PLACEHOLDER)
        self.input_field.setToolTip(INPUT_TIP)
        self.input_field.setMinimumWidth(180)
        self.send_button = QPushButton("Enviar")
        self.send_button.setToolTip("Entrega el texto exacto (Enter)")
        self.send_line_button = QPushButton("Enviar línea")
        self.send_line_button.setToolTip("Entrega el texto seguido de un salto de línea")
        self.sent_label = QLabel()
        self.sent_label.setToolTip("Última entrada entregada al programa")
        for widget in (self.input_status, self.input_field, self.send_button,
                       self.send_line_button, self.sent_label):
            layout.addWidget(widget)
        self.setCornerWidget(row, Qt.Corner.TopRightCorner)
        self.input_row = row
        self.input_field.returnPressed.connect(lambda: self._submit(False))
        self.send_button.clicked.connect(lambda: self._submit(False))
        self.send_line_button.clicked.connect(lambda: self._submit(True))
        self.set_input_enabled(False)

    @property
    def input_enabled(self):
        return self.input_field.isEnabled()

    def set_input_enabled(self, enabled, waiting_text=None):
        """Habilita la entrada (con el aviso `waiting_text`) o la deshabilita y limpia."""
        for widget in (self.input_field, self.send_button, self.send_line_button):
            widget.setEnabled(enabled)
        font = self.input_status.font()
        font.setBold(enabled)
        self.input_status.setFont(font)
        self.input_status.setText(waiting_text if enabled and waiting_text
                                  else INPUT_IDLE_TEXT)
        if enabled:
            self.input_field.setFocus()
        else:
            self.input_field.clear()

    def show_sent(self, text):
        """Muestra junto al campo lo que se entregó al programa."""
        self.sent_label.setText(f"Enviado: «{visible_input(text)}»")

    def clear_sent(self):
        self.sent_label.clear()

    def _submit(self, newline):
        if self.input_enabled:
            self.inputSubmitted.emit(self.input_field.text(), newline)

    # ------------------------------------------------------------------
    # Problemas
    # ------------------------------------------------------------------
    @property
    def problem_rows(self):
        """Filas que se muestran ahora (ProblemRow), en orden."""
        return list(self._rows)

    def show_problems(self, rows, document_name=None):
        """Reemplaza el contenido de Problemas por `rows` (no acumula)."""
        self._rows = list(rows)
        self.problems.setRowCount(len(self._rows))
        for index, row in enumerate(self._rows):
            cells = row.cells(document_name)
            for column, text in enumerate(cells):
                shown = os.path.basename(text) if column == FILE_COLUMN and text else text
                item = QTableWidgetItem(shown)
                if column == FILE_COLUMN and text:
                    item.setToolTip(text)
                if column == MESSAGE_COLUMN:
                    detail = getattr(row.diagnostic, "detail", None)
                    source = getattr(row.diagnostic, "source", None)
                    tip = text + (f"\n({detail})" if detail else "")
                    tip += f"\n{source.rstrip()}" if source else ""
                    item.setToolTip(tip)
                self.problems.setItem(index, column, item)

    def clear_problems(self):
        self.show_problems(())

    def _on_double_clicked(self, row, _column):
        if 0 <= row < len(self._rows):
            self.problemActivated.emit(self._rows[row])
