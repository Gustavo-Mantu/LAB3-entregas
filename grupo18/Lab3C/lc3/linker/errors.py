"""
errors.py - Diagnósticos del linker LC-3 (fase 4).

El linker acumula sus problemas como LinkDiagnostic. Si al terminar una etapa hay
al menos un error, lanza LinkError con todos los diagnósticos reunidos hasta ese
punto. Las advertencias de un enlace exitoso viajan en LinkedImage.warnings.

Cada diagnóstico conserva, cuando existe, el módulo y la ubicación fuente
(archivo y línea) de la relocalización que lo provocó.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from lc3.errors import LC3Error, Severity
from lc3.object_module import SourceLocation

__all__ = ["LinkDiagnostic", "LinkDiagnosticKind", "LinkError"]


class LinkDiagnosticKind(Enum):
    # errores
    ROOT_NOT_FOUND = "módulo raíz inexistente"
    DUPLICATE_MODULE = "módulo duplicado"
    MODULE_NOT_FOUND = "módulo externo inexistente"
    AMBIGUOUS_MODULE = "alias ambiguo"
    LABEL_NOT_FOUND = "etiqueta externa inexistente"
    INVALID_RELOCATION = "relocalización inválida"
    ADDRESS_OUT_OF_RANGE = "dirección fuera de rango"
    OVERLAP = "solapamiento entre módulos"
    MEMORY_OVERFLOW = "desbordamiento de memoria"
    UNRESOLVED_REFERENCES = "referencias pendientes"
    INVALID_MODULE = "módulo objeto inconsistente"
    # advertencias
    ORIG_IGNORED = ".ORIG de un módulo dependiente ignorado"
    UNREACHABLE_MODULE = "módulo no alcanzable desde la raíz"
    DEVICE_REGION = "imagen en la región de dispositivos"


@dataclass(frozen=True)
class LinkDiagnostic:
    """Un error o advertencia del linker.

    module    módulo involucrado (el que contiene la relocalización), o None
    location  archivo y línea de la relocalización, o None si no aplica
    """
    severity: Severity
    kind: LinkDiagnosticKind
    message: str
    module: Optional[str] = None
    location: Optional[SourceLocation] = None

    @property
    def is_error(self):
        return self.severity is Severity.ERROR

    def __str__(self):
        if self.location is not None:
            where = f"{self.location.filename or self.module or '<módulo>'}:{self.location.line}"
        else:
            where = self.module or "<enlace>"
        return f"{where}: {self.severity.value}: {self.message}"


def error(kind, message, module=None, location=None):
    return LinkDiagnostic(Severity.ERROR, kind, message, module, location)


def warning(kind, message, module=None, location=None):
    return LinkDiagnostic(Severity.WARNING, kind, message, module, location)


class LinkError(LC3Error):
    """El enlace falló. Lleva TODOS los diagnósticos acumulados (al menos un error)."""

    def __init__(self, diagnostics):
        self.diagnostics = tuple(diagnostics)
        self.errors = tuple(d for d in self.diagnostics if d.is_error)
        self.warnings = tuple(d for d in self.diagnostics if not d.is_error)
        if not self.errors:
            raise ValueError("LinkError necesita al menos un error")
        detail = "\n".join(f"  {d}" for d in self.errors)
        super().__init__(f"{len(self.errors)} error(es) de enlace:\n{detail}")

    @property
    def kinds(self):
        """Tipos de los errores, en orden (útil para pruebas y reportes)."""
        return tuple(d.kind for d in self.errors)
