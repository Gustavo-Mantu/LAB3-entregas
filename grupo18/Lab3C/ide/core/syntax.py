"""
syntax.py - Análisis léxico de una línea Assembly para el resaltado de sintaxis.

No valida ni ensambla: solo dice QUÉ es cada parte de la línea, con las mismas reglas
que assembler/parser.py, para que el editor la coloree. Es independiente de Qt; el
resaltador de la interfaz (ide/ui/editor/highlighter.py) solo traduce estos elementos a
formatos.

  Elemento        Ejemplo                    Regla del parser
  LABEL_DEF       BUCLE:                     etiqueta al inicio, terminada en ':'
  INSTRUCTION     ADD, brnz, TRAP            normalize_mnemonic() (incluye variantes de BR)
  DIRECTIVE       .ORIG, .stringz            las seis directivas del parser
  REGISTER        R0..R7, SP, LR             sin distinguir mayúsculas
  NUMBER          #5, #-3, x25, 0x25         decimal con '#', hexadecimal sin signo
  STRING          "hola\\n"                   entre comillas dobles, con escapes
  LABEL_REF       BUCLE (como operando)      identificador que no es registro ni número
  COMMENT         ; texto                    ';' fuera de una cadena, hasta el fin de línea

Un mnemónico o una directiva inexistente NO se resalta: así el editor no sugiere
instrucciones que la ISA no tiene. Los errores se informan al ensamblar (etapa 3).

tests/test_ide_syntax.py contrasta este análisis con parse_line() en todas las líneas
de los programas de demostración.
"""

import re
from dataclasses import dataclass

from assembler.parser import normalize_mnemonic

__all__ = [
    "COMMENT",
    "DIRECTIVE",
    "DIRECTIVES",
    "INSTRUCTION",
    "LABEL_DEF",
    "LABEL_REF",
    "NUMBER",
    "REGISTER",
    "STRING",
    "TOKEN_KINDS",
    "Token",
    "to_utf16_span",
    "tokenize_line",
]

LABEL_DEF = "label_def"
INSTRUCTION = "instruction"
DIRECTIVE = "directive"
REGISTER = "register"
NUMBER = "number"
STRING = "string"
LABEL_REF = "label_ref"
COMMENT = "comment"

TOKEN_KINDS = (LABEL_DEF, INSTRUCTION, DIRECTIVE, REGISTER, NUMBER, STRING, LABEL_REF,
               COMMENT)

# Directivas que acepta el parser (assembler/parser.py, _DIRECTIVES).
DIRECTIVES = frozenset({".ORIG", ".END", ".FILL", ".BLKW", ".STRINGZ", ".EXTERNAL"})

_LABEL_PREFIX = re.compile(r'\s*([^\s:"]+)\s*:')          # igual que el parser
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_REGISTER = re.compile(r"R[0-7]|SP|LR", re.IGNORECASE)
_NUMBER = re.compile(r"#-?[0-9]+|(?:0[xX]|[xX])[0-9a-fA-F]+")
# Una cadena (posiblemente sin cerrar) o una palabra sin espacios, comas ni comillas.
_PIECE = re.compile(r'"(?:\\.|[^"\\])*"?|[^\s,"]+')


@dataclass(frozen=True)
class Token:
    """Un elemento de la línea: posición inicial, longitud y tipo (una constante)."""
    start: int
    length: int
    kind: str

    @property
    def end(self):
        return self.start + self.length


def _comment_start(text):
    """Posición del ';' que inicia el comentario, o None (respeta las cadenas)."""
    in_string = False
    escaped = False
    for index, char in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char == ";":
            return index
    return None


def _operand_kind(word):
    if _NUMBER.fullmatch(word):
        return NUMBER
    if _REGISTER.fullmatch(word):
        return REGISTER
    if _IDENTIFIER.fullmatch(word):
        return LABEL_REF
    return None


def _head_kind(word):
    if word.startswith("."):
        return DIRECTIVE if word.upper() in DIRECTIVES else None
    return INSTRUCTION if normalize_mnemonic(word) is not None else None


def tokenize_line(text):
    """Lista de Token de una línea, ordenados y sin superposiciones."""
    tokens = []
    comment = _comment_start(text)
    code_end = len(text) if comment is None else comment

    position = 0
    label = _LABEL_PREFIX.match(text, 0, code_end)
    if label:
        tokens.append(Token(label.start(1), len(label.group(1)), LABEL_DEF))
        position = label.end()

    first = True
    for piece in _PIECE.finditer(text, position, code_end):
        word = piece.group()
        if word.startswith('"'):
            kind = STRING
        elif first:
            kind = _head_kind(word)
        else:
            kind = _operand_kind(word)
        first = False
        if kind is not None:
            tokens.append(Token(piece.start(), len(word), kind))

    if comment is not None:
        tokens.append(Token(comment, len(text) - comment, COMMENT))
    return tokens


def to_utf16_span(text, token):
    """(inicio, longitud) del token en unidades UTF-16, las que usa Qt.

    Coincide con (token.start, token.length) salvo que la línea tenga caracteres fuera
    del plano básico (por ejemplo, emojis), que ocupan dos unidades en Qt.
    """
    if all(ord(char) <= 0xFFFF for char in text):
        return token.start, token.length

    def units(fragment):
        return len(fragment.encode("utf-16-le")) // 2

    start = units(text[:token.start])
    return start, units(text[token.start:token.end])
