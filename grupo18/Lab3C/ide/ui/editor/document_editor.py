"""
document_editor.py - Un CodeEditor asociado a un documento.

Une el editor de texto con su DocumentState (ide.core.documents): ruta, formato original
(saltos de línea, BOM), huella en disco y modo de solo lectura. La marca de
"modificado" es la del QTextDocument (isModified), que Qt mantiene con deshacer/rehacer.

build_result guarda el último ensamblado de ESTE documento (ide.ui.assembly.
AssemblyResult, o None): así los diagnósticos de una pestaña no se mezclan con los de
otra. go_to_line lleva el cursor a una línea (navegación desde Problemas).
"""

from PySide6.QtGui import QTextCursor

from ide.ui.editor.code_editor import CodeEditor
from ide.ui.editor.highlighter import AsmHighlighter

__all__ = ["DocumentEditor"]


class DocumentEditor(CodeEditor):
    """Editor de un documento .asm, con resaltado de sintaxis."""

    def __init__(self, state, text, parent=None):
        super().__init__(parent)
        self.state = state
        self.highlighter = AsmHighlighter(self.document())
        # Si el archivo cambia en disco y el usuario decide conservar su versión, se
        # recuerda la huella para no volver a preguntar por el mismo cambio.
        self.dismissed_disk_fingerprint = None
        self.build_result = None
        self.set_text(text)
        self.setReadOnly(state.read_only)

    @property
    def modified(self):
        return self.document().isModified()

    def text(self):
        """Texto del editor, con saltos de línea "\\n"."""
        return self.toPlainText()

    def set_text(self, text):
        """Reemplaza todo el texto y lo marca como no modificado (reinicia deshacer)."""
        self.setPlainText(text)
        self.document().setModified(False)

    def reload(self, state, text):
        """Carga de nuevo el archivo: nuevo estado y texto, sin cambios pendientes."""
        self.state = state
        self.dismissed_disk_fingerprint = None
        self.set_text(text)
        self.setReadOnly(state.read_only)

    def go_to_line(self, line):
        """Ubica el cursor al comienzo de `line` (desde 1; se limita al documento)."""
        block_count = self.document().blockCount()
        line = max(1, min(int(line), block_count))
        cursor = QTextCursor(self.document().findBlockByNumber(line - 1))
        self.setTextCursor(cursor)
        self.centerCursor()
        self.setFocus()
        return line
