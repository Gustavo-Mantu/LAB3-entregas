"""
highlighter.py - Resaltado de sintaxis de la ISA de Lab3C.

QUÉ es cada parte de una línea lo decide ide.core.syntax (sin Qt, contrastado con el
parser del ensamblador); CÓMO se ve lo decide ide.ui.styles. Este módulo solo une las
dos cosas. Cada línea se analiza por separado: en esta ISA nada abarca varias líneas.
"""

from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat

from ide.core.syntax import to_utf16_span, tokenize_line
from ide.ui.styles import TOKEN_STYLES

__all__ = ["AsmHighlighter", "make_format"]

# setFontWeight recibe un entero en Qt 6; según la versión, PySide6 expone QFont.Weight
# como enumeración de Python o como entero.
_BOLD_WEIGHT = getattr(QFont.Weight.Bold, "value", QFont.Weight.Bold)


def make_format(style):
    """QTextCharFormat de un TokenStyle."""
    text_format = QTextCharFormat()
    text_format.setForeground(QColor(style.color))
    if style.bold:
        text_format.setFontWeight(_BOLD_WEIGHT)
    if style.italic:
        text_format.setFontItalic(True)
    return text_format


class AsmHighlighter(QSyntaxHighlighter):
    """Colorea instrucciones, registros, directivas, números, cadenas, etiquetas y comentarios."""

    def __init__(self, document, token_styles=None):
        super().__init__(document)
        styles = TOKEN_STYLES if token_styles is None else token_styles
        self._formats = {kind: make_format(style) for kind, style in styles.items()}

    def format_for(self, kind):
        """Formato usado para un tipo de elemento (ide.core.syntax), o None."""
        return self._formats.get(kind)

    def highlightBlock(self, text):
        for token in tokenize_line(text):
            text_format = self._formats.get(token.kind)
            if text_format is not None:
                start, length = to_utf16_span(text, token)
                self.setFormat(start, length, text_format)
