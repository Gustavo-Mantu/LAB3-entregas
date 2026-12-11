"""
layout.py - Distribución de memoria del linker LC-3 (fase 4).

POLÍTICA (primera versión)
--------------------------
  1. La raíz va primero. Si tiene .ORIG, se ubica en ese origen; si no, en la
     dirección inicial configurable del Linker (por defecto x3000).
  2. Los módulos alcanzables restantes van a continuación, uno tras otro, sin
     huecos, ordenados por nombre canónico (sin distinguir mayúsculas).
  3. El .ORIG de un módulo dependiente NO es una dirección obligatoria: es la base
     con la que se ensambló. El módulo se reubica y se emite una advertencia
     ORIG_IGNORED. Es posible porque todo lo que depende de la base está en sus
     relocalizaciones (ver lc3/object_module.py).

LÍMITES
-------
El final de cada módulo es EXCLUSIVO: un módulo que termina exactamente en x10000
es válido; uno que lo pasa es un desbordamiento (MEMORY_OVERFLOW). check_layout
valida además que ningún par de módulos se solape (OVERLAP). Con la política de
arriba no puede haber solapamientos; el control existe como invariante para
cualquier distribución.

Si la imagen ocupa alguna dirección de xFE00..xFFFF se emite una advertencia: es la
región de dispositivos y la memoria LC-3 rechaza cargar ahí con su política por
defecto.
"""

from dataclasses import dataclass

from lc3.isa import DEVICE_REGION_START, MEMORY_WORDS
from lc3.linker.errors import LinkDiagnosticKind, error, warning
from lc3.linker.resolver import canonical

__all__ = ["Placement", "check_layout", "plan_layout"]


@dataclass(frozen=True)
class Placement:
    """Ubicación de un módulo: palabras base .. end-1."""
    module: str
    base: int
    size: int

    @property
    def end(self):
        """Primera dirección después del módulo (exclusiva; puede valer x10000 o más)."""
        return self.base + self.size


def plan_layout(modules, root, reachable, default_origin):
    """Aplica la política. Devuelve (tupla de Placement en orden de memoria, advertencias).

    modules         mapping nombre -> ObjectModule
    reachable       nombres alcanzables (incluye la raíz)
    """
    order = [root] + sorted((n for n in reachable if n != root), key=canonical)
    start = modules[root].origin if modules[root].origin is not None else default_origin
    placements, warnings, cursor = [], [], start
    for name in order:
        module = modules[name]
        placements.append(Placement(name, cursor, module.size))
        if name != root and module.origin is not None and module.origin != cursor:
            warnings.append(warning(
                LinkDiagnosticKind.ORIG_IGNORED,
                f"se ignora .ORIG x{module.origin:04X} de '{name}': módulo dependiente "
                f"reubicado en x{cursor:04X}", name))
        cursor += module.size
    return tuple(placements), tuple(warnings)


def check_layout(placements):
    """Valida límites y solapamientos. Devuelve diagnósticos (errores y advertencias)."""
    diagnostics = []
    for p in placements:
        if p.base < 0 or p.base > MEMORY_WORDS or p.size < 0:
            diagnostics.append(error(LinkDiagnosticKind.ADDRESS_OUT_OF_RANGE,
                                     f"'{p.module}' tiene una base inválida ({p.base})", p.module))
        elif p.end > MEMORY_WORDS:
            diagnostics.append(error(LinkDiagnosticKind.MEMORY_OVERFLOW,
                                     f"'{p.module}' ({p.size} palabras desde x{p.base:04X}) "
                                     f"termina en x{p.end:X}, después de xFFFF", p.module))
    occupied = sorted((p for p in placements if p.size > 0), key=lambda p: (p.base, p.end))
    for previous, current in zip(occupied, occupied[1:]):
        if current.base < previous.end:
            diagnostics.append(error(
                LinkDiagnosticKind.OVERLAP,
                f"'{current.module}' (x{current.base:04X}-x{current.end - 1:04X}) se solapa con "
                f"'{previous.module}' (x{previous.base:04X}-x{previous.end - 1:04X})",
                current.module))
    if not any(d.is_error for d in diagnostics):
        for p in occupied:
            if p.end > DEVICE_REGION_START:
                diagnostics.append(warning(
                    LinkDiagnosticKind.DEVICE_REGION,
                    f"'{p.module}' ocupa la región de dispositivos (xFE00-xFFFF)", p.module))
    return tuple(diagnostics)
