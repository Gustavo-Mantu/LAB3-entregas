"""
assembly.py - Lógica de la acción «Ensamblar» del IDE (fase 7, etapa 3.1). SIN Qt.

La ventana (main_window.py) solo dibuja: este módulo decide qué toolchain se usa,
ensambla el TEXTO del editor y prepara lo que se muestra (filas del panel Problemas y
resumen). Así se prueba sin PySide6 (tests/test_ide_assembly.py).

    controller = AssemblyController()             # arranca en Arquitectura.NATIVE
    controller.select(Architecture.LC3)
    result = controller.assemble(texto_del_editor, ruta_o_None)
    result.rows       filas para Problemas (una por diagnóstico, sin perder el original)
    result.summary    texto del resumen (solo datos reales del BuildReport)
    result.ok         True si se construyó

REGLAS
------
  - Se ensambla el texto recibido, nunca el archivo del disco: no se usa build_file, no
    se guarda el documento y no se escribe ningún binario (los toolchains de
    ide.core.toolchains construyen en memoria).
  - La arquitectura la elige el usuario; nunca se deduce de la extensión del archivo.
  - Un error de configuración (p. ej. carpeta de biblioteca inexistente) o un error
    inesperado NO es un diagnóstico del ensamblador: queda en `failure`, con su tipo y
    mensaje, sin trazas.
"""

from dataclasses import dataclass
from typing import Any, Optional, Tuple

from ide.core.toolchains import Architecture, toolchain_for

__all__ = ["ARCHITECTURE_LABELS", "AssemblyController", "AssemblyResult", "ProblemRow",
           "SEVERITY_LABELS", "Failure"]

ARCHITECTURE_LABELS = {
    Architecture.NATIVE: "Nativo (Lab3C)",
    Architecture.LC3: "LC-3",
}

SEVERITY_LABELS = {"error": "Error", "advertencia": "Advertencia"}


@dataclass(frozen=True)
class ProblemRow:
    """Una fila del panel Problemas. `diagnostic` es el BuildDiagnostic completo."""
    severity: str              # "error" o "advertencia"
    stage: str
    filename: Optional[str]
    line: Optional[int]
    message: str
    diagnostic: Any

    @property
    def is_error(self):
        return self.severity == "error"

    def cells(self, document_name=None):
        """Textos de las columnas Severidad, Etapa, Archivo, Línea y Mensaje.

        document_name  nombre a mostrar cuando el diagnóstico no tiene archivo (por
                       ejemplo, un documento nuevo sin guardar)
        """
        file_text = self.filename or document_name or ""
        return (SEVERITY_LABELS.get(self.severity, self.severity), self.stage, file_text,
                "" if self.line is None else str(self.line), self.message)


@dataclass(frozen=True)
class Failure:
    """Algo que impidió ensamblar y que NO es un diagnóstico del programa."""
    kind: str                  # "configuración" o "interno"
    message: str


@dataclass(frozen=True)
class AssemblyResult:
    """Resultado de un ensamblado pedido desde el editor.

    report    BuildReport de ide.core.toolchains (None si hubo `failure`)
    path      ruta del documento (None si es nuevo)
    """
    architecture: Architecture
    path: Optional[str]
    report: Any = None
    rows: Tuple[ProblemRow, ...] = ()
    summary: str = ""
    failure: Optional[Failure] = None

    @property
    def ok(self):
        return self.failure is None and self.report is not None and self.report.ok

    @property
    def error_count(self):
        return sum(row.is_error for row in self.rows)

    @property
    def warning_count(self):
        return sum(not row.is_error for row in self.rows)

    def status_text(self):
        """Mensaje corto para la barra de estado."""
        label = ARCHITECTURE_LABELS[self.architecture]
        if self.failure is not None:
            return f"{label}: no se pudo ensamblar ({self.failure.kind})"
        if self.ok:
            warnings = (f", {self.warning_count} advertencia(s)" if self.warning_count else "")
            return f"{label}: ensamblado correcto{warnings}"
        return f"{label}: ensamblado con {self.error_count} error(es)"


class AssemblyController:
    """Arquitectura activa y ensamblado del texto del editor."""

    def __init__(self, architecture=Architecture.NATIVE, toolchain_factory=toolchain_for):
        self._factory = toolchain_factory
        self._toolchains = {}
        self.architecture = Architecture(architecture)

    def select(self, architecture):
        """Cambia la arquitectura activa (no toca ningún documento)."""
        self.architecture = Architecture(architecture)
        return self.architecture

    def toolchain(self, architecture=None):
        """Toolchain de la arquitectura (la activa por defecto); se reutiliza."""
        architecture = self.architecture if architecture is None else Architecture(architecture)
        if architecture not in self._toolchains:
            self._toolchains[architecture] = self._factory(architecture)
        return self._toolchains[architecture]

    def assemble(self, text, path=None):
        """Ensambla `text` con la arquitectura activa. Nunca lanza por el programa."""
        architecture = self.architecture
        try:
            report = self.toolchain(architecture).build(text, path)
        except NotADirectoryError as error:
            return AssemblyResult(architecture, path,
                                  failure=Failure("configuración", str(error)))
        except Exception as error:                    # defecto inesperado: sin traza
            return AssemblyResult(architecture, path, failure=Failure(
                "interno", f"{type(error).__name__}: {error}"))
        rows = tuple(ProblemRow(d.severity, d.stage, d.filename, d.line, d.message, d)
                     for d in report.diagnostics)
        return AssemblyResult(architecture, path, report, rows, summary_of(report))


# ======================================================================
# Resumen (solo datos que da el BuildReport)
# ======================================================================
def summary_of(report):
    label = ARCHITECTURE_LABELS[report.architecture]
    errors, warnings = len(report.errors), len(report.warnings)
    if not report.ok:
        return (f"Ensamblado {label}: FALLÓ en la etapa de {report.failed_stage} "
                f"({errors} error(es), {warnings} advertencia(s)). Ver Problemas.")
    lines = [f"Ensamblado {label}: correcto"]
    if report.architecture is Architecture.NATIVE:
        program = report.artifact
        lines.append(f"  Origen 0x{program.origin:04X}, tamaño {program.size} byte(s), "
                     f"dirección final 0x{program.end_address:04X}")
        lines.append("  No se escribió ningún binario.")
    else:
        image = report.artifact
        names = [placed.name for placed in image.modules]
        lines.append(f"  Módulos: {len(names)} ({', '.join(names)})")
        if image.size:
            lines.append(f"  Imagen x{image.origin:04X}-x{image.end - 1:04X} "
                         f"({image.size} palabras)")
        else:
            lines.append(f"  Imagen vacía en x{image.origin:04X} (0 palabras)")
    if warnings:
        lines.append(f"  {warnings} advertencia(s): ver Problemas.")
    return "\n".join(lines)
