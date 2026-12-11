"""
documents.py - Documentos del editor: carga, guardado y estado, sin Qt.

CONSERVAR LOS ARCHIVOS TAL COMO ESTÁN
-------------------------------------
QPlainTextEdit representa el texto con saltos de línea "\\n" y no guarda el BOM. Para
que guardar un archivo no cambie más que lo que el usuario editó:

  - al cargar se registran el BOM y el estilo de salto de línea (LF, CRLF o CR);
  - el editor recibe el texto con "\\n" (to_editor_text);
  - al guardar se restituyen el estilo y el BOM originales (encode_document).

Un archivo con saltos de línea MEZCLADOS se guarda con el estilo más frecuente
(LoadedDocument.mixed_newlines lo indica). Abrir un archivo nunca lo escribe.

GUARDADO SEGURO
---------------
save_document escribe en un archivo temporal del mismo directorio y lo reemplaza con
os.replace: un fallo a mitad de camino no deja el archivo truncado. Se conservan los
permisos del archivo anterior y, si la ruta es un enlace simbólico, se escribe en su
destino. Un enlace duro deja de compartir el contenido (limitación de os.replace).
Los programas de demostración están protegidos (ver ide.core.project).

CAMBIOS EXTERNOS
----------------
Cada carga o guardado devuelve la huella SHA-256 del contenido en disco. disk_status
la compara con el archivo actual para saber si otro programa lo modificó o lo borró.
"""

import hashlib
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from typing import Optional

from ide.core.files import is_same_file, read_source_file
from ide.core.project import is_protected

__all__ = [
    "ASM_EXTENSION",
    "DISK_MISSING",
    "DISK_MODIFIED",
    "DISK_UNCHANGED",
    "DISK_UNREADABLE",
    "DocumentSaveError",
    "DocumentState",
    "LoadedDocument",
    "NEW_DOCUMENT_TEXT",
    "NEWLINE_CR",
    "NEWLINE_CRLF",
    "NEWLINE_LF",
    "UntitledCounter",
    "detect_newline",
    "disk_fingerprint",
    "disk_status",
    "encode_document",
    "fingerprint_of",
    "from_editor_text",
    "load_document",
    "normalize_save_path",
    "same_document_path",
    "save_document",
    "suggested_copy_path",
    "to_editor_text",
]

ASM_EXTENSION = ".asm"

NEWLINE_LF = "\n"
NEWLINE_CRLF = "\r\n"
NEWLINE_CR = "\r"

DISK_UNCHANGED = "sin cambios"
DISK_MODIFIED = "modificado"
DISK_MISSING = "eliminado"
DISK_UNREADABLE = "inaccesible"

_BOM = b"\xef\xbb\xbf"
_LINE_BREAK = re.compile(r"\r\n|\r|\n")      # mismo criterio que assembler/parser.py

# Plantilla de un documento nuevo: un programa mínimo y válido.
NEW_DOCUMENT_TEXT = """\
; Programa nuevo
.ORIG x3000

    HALT
.END
"""


# ----------------------------------------------------------------------
# Saltos de línea
# ----------------------------------------------------------------------
def detect_newline(text):
    """(estilo, mezclado): el salto de línea más frecuente y si hay más de un estilo.

    Sin saltos de línea, el estilo es LF. Ante un empate se prefiere LF, luego CRLF.
    """
    crlf = text.count("\r\n")
    counts = {
        NEWLINE_LF: text.count("\n") - crlf,
        NEWLINE_CRLF: crlf,
        NEWLINE_CR: text.count("\r") - crlf,
    }
    used = [style for style, count in counts.items() if count]
    if not used:
        return NEWLINE_LF, False
    best = max(counts, key=lambda style: counts[style])   # max conserva el primer empate
    return best, len(used) > 1


def to_editor_text(text):
    """Texto con todos los saltos de línea convertidos a "\\n" (como lo muestra Qt)."""
    return _LINE_BREAK.sub("\n", text)


def from_editor_text(text, newline=NEWLINE_LF):
    """Texto del editor ("\\n") con el estilo de salto de línea `newline`."""
    if newline not in (NEWLINE_LF, NEWLINE_CRLF, NEWLINE_CR):
        raise ValueError(f"estilo de salto de línea inválido: {newline!r}")
    return text if newline == NEWLINE_LF else text.replace("\n", newline)


def encode_document(editor_text, newline=NEWLINE_LF, has_bom=False):
    """Bytes que se escriben en disco para el texto del editor."""
    data = from_editor_text(editor_text, newline).encode("utf-8")
    return _BOM + data if has_bom else data


def fingerprint_of(raw):
    """Huella del contenido en disco (SHA-256 en hexadecimal)."""
    return hashlib.sha256(raw).hexdigest()


# ----------------------------------------------------------------------
# Carga
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class LoadedDocument:
    """Un archivo listo para mostrarse en el editor.

    text            texto con saltos de línea "\\n"
    newline         estilo de salto de línea original (NEWLINE_*)
    mixed_newlines  True si el archivo mezclaba estilos
    has_bom         True si el archivo tenía BOM
    fingerprint     huella del contenido en disco
    read_only       True si es un programa de demostración protegido
    """
    path: str
    text: str
    newline: str
    mixed_newlines: bool
    has_bom: bool
    fingerprint: str
    read_only: bool


def load_document(path):
    """Lee `path` con las reglas de la CLI (ide.core.files.read_source_file).

    Lanza ide.core.files.FileAccessError si no se puede leer o no es UTF-8 válido.
    """
    source = read_source_file(path)
    newline, mixed = detect_newline(source.text)
    return LoadedDocument(
        path=path,
        text=to_editor_text(source.text),
        newline=newline,
        mixed_newlines=mixed,
        has_bom=source.has_bom,
        fingerprint=fingerprint_of(source.raw),
        read_only=is_protected(path),
    )


# ----------------------------------------------------------------------
# Guardado
# ----------------------------------------------------------------------
class DocumentSaveError(Exception):
    """No se pudo guardar un documento. `message` explica el motivo."""

    def __init__(self, path, message):
        self.path = path
        self.message = message
        super().__init__(message)


def _current_umask():
    mask = os.umask(0)
    os.umask(mask)
    return mask


def _atomic_write(target, data):
    directory = os.path.dirname(target) or "."
    descriptor, temporary = tempfile.mkstemp(
        prefix="." + os.path.basename(target) + ".", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if os.path.exists(target):
            shutil.copymode(target, temporary)
        else:                                # mkstemp crea con 0600: usar los permisos normales
            os.chmod(temporary, 0o666 & ~_current_umask())
        os.replace(temporary, target)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def save_document(path, editor_text, newline=NEWLINE_LF, has_bom=False):
    """Guarda el texto del editor en `path` y devuelve la huella del nuevo contenido.

    Lanza DocumentSaveError si `path` está protegido, es un directorio, no se puede
    escribir o falla la escritura. En ese caso el archivo anterior queda intacto.
    """
    if is_protected(path):
        raise DocumentSaveError(
            path, f"{os.path.basename(path)!r} es un programa de demostración protegido: "
                  f"use «Guardar como» para trabajar sobre una copia")
    data = encode_document(editor_text, newline, has_bom)
    target = os.path.realpath(path)
    try:
        if os.path.isdir(target):
            raise IsADirectoryError(21, "Es un directorio")
        if os.path.exists(target) and not os.access(target, os.W_OK):
            raise PermissionError(13, "Permiso denegado")
        _atomic_write(target, data)
    except OSError as error:
        raise DocumentSaveError(
            path, f"no se pudo guardar {path!r}: {error.strerror or str(error)}") from error
    return fingerprint_of(data)


def disk_fingerprint(path):
    """Huella del contenido actual de `path`, o None si no existe o no se puede leer."""
    try:
        with open(path, "rb") as handle:
            return fingerprint_of(handle.read())
    except OSError:
        return None


def disk_status(path, fingerprint):
    """Compara el archivo en disco con la huella guardada.

    Devuelve DISK_UNCHANGED, DISK_MODIFIED, DISK_MISSING (no existe) o DISK_UNREADABLE.
    """
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except FileNotFoundError:
        return DISK_MISSING
    except OSError:
        return DISK_UNREADABLE
    return DISK_UNCHANGED if fingerprint_of(raw) == fingerprint else DISK_MODIFIED


def normalize_save_path(path):
    """Agrega la extensión .asm si la ruta elegida no tiene extensión."""
    return path if os.path.splitext(path)[1] else path + ASM_EXTENSION


def suggested_copy_path(path, directory=None):
    """Ruta libre para una copia: `nombre_copia.asm`, `nombre_copia2.asm`, ..."""
    base = os.path.splitext(os.path.basename(path))[0]
    folder = directory if directory is not None else os.path.dirname(path)
    candidate = os.path.join(folder, f"{base}_copia{ASM_EXTENSION}")
    number = 2
    while os.path.exists(candidate):
        candidate = os.path.join(folder, f"{base}_copia{number}{ASM_EXTENSION}")
        number += 1
    return candidate


def same_document_path(first, second):
    """True si las dos rutas designan el mismo archivo (para no abrirlo dos veces)."""
    if first is None or second is None:
        return False
    return is_same_file(first, second)


# ----------------------------------------------------------------------
# Estado de un documento abierto
# ----------------------------------------------------------------------
class UntitledCounter:
    """Numera los documentos nuevos: sin_titulo_1.asm, sin_titulo_2.asm, ..."""

    def __init__(self):
        self._last = 0

    def next(self):
        self._last += 1
        return self._last


class DocumentState:
    """Lo que el IDE sabe de un documento abierto, además de su texto.

    El texto y la marca de "modificado" los mantiene el editor (QTextDocument); esta
    clase guarda la ruta, el formato original y la huella en disco.
    """

    def __init__(self, path=None, newline=NEWLINE_LF, has_bom=False, fingerprint=None,
                 read_only=False, untitled_number=None, mixed_newlines=False):
        if path is None and untitled_number is None:
            raise ValueError("un documento sin ruta necesita un número de 'sin título'")
        self.path: Optional[str] = path
        self.newline = newline
        self.has_bom = has_bom
        self.fingerprint: Optional[str] = fingerprint
        self.read_only = read_only
        self.untitled_number = untitled_number
        self.mixed_newlines = mixed_newlines

    @classmethod
    def untitled(cls, number):
        return cls(untitled_number=number)

    @classmethod
    def from_loaded(cls, loaded):
        return cls(path=loaded.path, newline=loaded.newline, has_bom=loaded.has_bom,
                   fingerprint=loaded.fingerprint, read_only=loaded.read_only,
                   mixed_newlines=loaded.mixed_newlines)

    @property
    def is_untitled(self):
        return self.path is None

    @property
    def needs_save_as(self):
        """True si «Guardar» debe pedir una ruta: documento nuevo o protegido."""
        return self.path is None or self.read_only

    @property
    def display_name(self):
        if self.path is None:
            return f"sin_titulo_{self.untitled_number}{ASM_EXTENSION}"
        return os.path.basename(self.path)

    def tab_title(self, modified):
        title = self.display_name + ("*" if modified else "")
        return title + " (solo lectura)" if self.read_only else title

    def tooltip(self):
        if self.path is None:
            return "Documento nuevo, todavía sin guardar"
        suffix = " — programa de demostración (solo lectura)" if self.read_only else ""
        return self.path + suffix

    def mark_saved(self, path, fingerprint):
        """Registra un guardado exitoso en `path` (una copia ya no es de solo lectura)."""
        self.path = path
        self.fingerprint = fingerprint
        self.read_only = False
        self.untitled_number = None
        self.mixed_newlines = False

    def disk_status(self):
        """Estado del archivo en disco respecto del último guardado o carga."""
        if self.path is None or self.fingerprint is None:
            return DISK_UNCHANGED
        return disk_status(self.path, self.fingerprint)
