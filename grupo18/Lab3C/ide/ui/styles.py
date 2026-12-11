"""
styles.py - Estilos visuales del editor, separados del código que los aplica.

Solo datos (sin Qt): colores en hexadecimal y atributos de fuente. Para cambiar el
aspecto del editor basta con editar este archivo. Cada tipo de elemento de
ide.core.syntax tiene un estilo (lo verifica tests/test_ide_ui_styles.py).
"""

from dataclasses import dataclass

from ide.core import syntax

__all__ = [
    "CURRENT_LINE_BACKGROUND",
    "CURRENT_LINE_NUMBER_COLOR",
    "LINE_NUMBER_BACKGROUND",
    "LINE_NUMBER_COLOR",
    "TOKEN_STYLES",
    "TokenStyle",
]


@dataclass(frozen=True)
class TokenStyle:
    """Aspecto de un tipo de elemento: color (#RRGGBB), negrita y cursiva."""
    color: str
    bold: bool = False
    italic: bool = False


CURRENT_LINE_BACKGROUND = "#2A3442"

LINE_NUMBER_BACKGROUND = "#202630"
LINE_NUMBER_COLOR = "#7F8A9A"
CURRENT_LINE_NUMBER_COLOR = "#E5E9F0"

TOKEN_STYLES = {
    syntax.INSTRUCTION: TokenStyle("#82AAFF", bold=True),
    syntax.DIRECTIVE: TokenStyle("#C792EA", bold=True),
    syntax.REGISTER: TokenStyle("#89DDFF"),
    syntax.NUMBER: TokenStyle("#F78C6C"),
    syntax.STRING: TokenStyle("#C3E88D"),
    syntax.LABEL_DEF: TokenStyle("#FFCB6B", bold=True),
    syntax.LABEL_REF: TokenStyle("#FFCB6B"),
    syntax.COMMENT: TokenStyle("#7F8C98", italic=True),
}
