"""
lc3.linker - Linker LC-3 (fase 4).

Combina los ObjectModule del ensamblador en una imagen de memoria resuelta:

    from lc3.linker import Linker
    image = Linker().link(modules, root="main_grupo27")

Ver lc3/linker/README.md para el contrato completo.
"""

from lc3.linker.errors import LinkDiagnostic, LinkDiagnosticKind, LinkError
from lc3.linker.image import AppliedRelocation, LinkedImage, PlacedModule
from lc3.linker.linker import Linker

__all__ = ["AppliedRelocation", "LinkDiagnostic", "LinkDiagnosticKind", "LinkError",
           "LinkedImage", "Linker", "PlacedModule"]
