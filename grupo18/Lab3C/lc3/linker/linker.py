"""
linker.py - Linker LC-3 (fase 4).

    image = Linker(default_origin=0x3000).link(modules, root="main_grupo27")

Recibe ObjectModule (lc3/object_module.py) y devuelve una LinkedImage
(lc3/linker/image.py). Solo depende del contrato de ObjectModule: no importa nada
del ensamblador.

ETAPAS (si una termina con errores, se lanza LinkError y no sigue)
------------------------------------------------------------------
  1. Entrada    tipos, módulos duplicados (nombre canónico), raíz existente y
                consistencia de cada módulo recibido.
  2. Grafo      recorrido desde la raíz; resolución de cada MODULO-ETIQUETA
                (lc3/linker/resolver.py): módulo inexistente, alias ambiguo,
                etiqueta inexistente.
  3. Distribución  bases definitivas, desbordamiento y solapamiento
                (lc3/linker/layout.py).
  4. Relocalización  cada relocalización se aplica UNA vez:
        LOCAL_ABSOLUTE     valor_final = valor_inicial + (base_final - assembled_base)
        EXTERNAL_ABSOLUTE  valor_final = base(destino) + desplazamiento(etiqueta)
     El resultado se calcula sin módulo 2^16 y debe estar en x0000..xFFFF; si no,
     ADDRESS_OUT_OF_RANGE. Nada se trunca en silencio.
  5. Verificación  ninguna referencia externa sin aplicar (UNRESOLVED_REFERENCES).

Los módulos recibidos que no son alcanzables desde la raíz no se ubican: se listan
en LinkedImage.unreachable con una advertencia.
"""

from lc3.isa import USER_SPACE_START, WORD_MASK
from lc3.linker.errors import LinkDiagnosticKind, LinkError, error, warning
from lc3.linker.image import AppliedRelocation, LinkedImage, PlacedModule
from lc3.linker.layout import check_layout, plan_layout
from lc3.linker.resolver import ModuleResolver, canonical, walk_dependencies
from lc3.object_module import ObjectModule, RelocationKind

__all__ = ["Linker"]


def _raise_if_errors(diagnostics):
    if any(d.is_error for d in diagnostics):
        raise LinkError(diagnostics)


def _check_module(module):
    """Invariantes de las que depende el linker. Devuelve diagnósticos INVALID_MODULE.

    ObjectModule ya las valida al construirse; se repiten porque el linker no debe
    producir una imagen incorrecta si recibe un objeto alterado. Además se exige
    que no haya dos relocalizaciones sobre la misma palabra (el contrato no lo
    prohíbe y aplicarla dos veces sería un error).
    """
    problems = []
    seen_offsets = set()
    for reloc in module.relocations:
        where = f"relocalización de '{reloc.symbol}' en el desplazamiento {reloc.offset}"
        if not 0 <= reloc.offset < module.size:
            problems.append(error(LinkDiagnosticKind.INVALID_MODULE, f"{where}: fuera del módulo",
                                  module.name, reloc.location))
            continue
        if reloc.offset in seen_offsets:
            problems.append(error(LinkDiagnosticKind.INVALID_RELOCATION,
                                  f"{where}: la palabra ya tiene otra relocalización",
                                  module.name, reloc.location))
            continue
        seen_offsets.add(reloc.offset)
        word = module.words[reloc.offset]
        if reloc.kind is RelocationKind.LOCAL_ABSOLUTE:
            if reloc.symbol not in module.symbols:
                problems.append(error(LinkDiagnosticKind.INVALID_MODULE,
                                      f"{where}: el símbolo no existe en el módulo",
                                      module.name, reloc.location))
            elif word != module.assembled_base + module.symbols[reloc.symbol]:
                problems.append(error(LinkDiagnosticKind.INVALID_MODULE,
                                      f"{where}: la palabra vale x{word:04X} y no coincide con "
                                      f"la dirección ensamblada del símbolo",
                                      module.name, reloc.location))
        elif reloc.kind is RelocationKind.EXTERNAL_ABSOLUTE:
            if reloc.external is None or word != 0:
                problems.append(error(LinkDiagnosticKind.INVALID_MODULE,
                                      f"{where}: relocalización externa sin nombre o con palabra "
                                      f"distinta de 0", module.name, reloc.location))
        else:
            problems.append(error(LinkDiagnosticKind.INVALID_RELOCATION,
                                  f"{where}: tipo desconocido {reloc.kind!r}",
                                  module.name, reloc.location))
    return problems


class Linker:
    """Enlaza ObjectModule en una LinkedImage.

    default_origin  dirección de la raíz cuando la raíz no tiene .ORIG (x3000 por
                    defecto: el comienzo del espacio de usuario de LC-3). Si la raíz
                    tiene .ORIG, se respeta ese origen.
    """

    def __init__(self, default_origin=USER_SPACE_START):
        if isinstance(default_origin, bool) or not isinstance(default_origin, int):
            raise TypeError(f"default_origin debe ser un entero, se recibió {default_origin!r}")
        if not 0 <= default_origin <= WORD_MASK:
            raise ValueError(f"default_origin fuera de rango: {default_origin}")
        self.default_origin = default_origin

    def link(self, modules, root):
        """Enlaza `modules` (iterable de ObjectModule) desde el módulo `root`.

        `root` se busca por nombre sin distinguir mayúsculas (sin alias). Devuelve
        una LinkedImage o lanza LinkError. TypeError si los argumentos no tienen el
        tipo esperado.
        """
        modules = list(modules)
        for module in modules:
            if not isinstance(module, ObjectModule):
                raise TypeError(f"se esperaba un ObjectModule, se recibió {type(module).__name__}")
        if not isinstance(root, str):
            raise TypeError(f"root debe ser un nombre de módulo, se recibió {root!r}")

        # 1. Entrada ----------------------------------------------------
        diagnostics = []
        by_name, by_canonical = {}, {}
        for module in modules:
            key = canonical(module.name)
            if key in by_canonical:
                diagnostics.append(error(
                    LinkDiagnosticKind.DUPLICATE_MODULE,
                    f"módulo duplicado: '{module.name}' y '{by_canonical[key].name}' tienen el "
                    f"mismo nombre (sin distinguir mayúsculas)", module.name))
                continue
            by_canonical[key] = module
            by_name[module.name] = module
        if canonical(root) not in by_canonical:
            diagnostics.append(error(LinkDiagnosticKind.ROOT_NOT_FOUND,
                                     f"no se recibió el módulo raíz '{root}'"))
        for module in by_name.values():
            diagnostics.extend(_check_module(module))
        _raise_if_errors(diagnostics)
        root_name = by_canonical[canonical(root)].name

        # 2. Grafo ------------------------------------------------------
        resolver = ModuleResolver(by_name)
        reachable, edges, references, graph_diagnostics = walk_dependencies(
            by_name, root_name, resolver)
        diagnostics.extend(graph_diagnostics)
        _raise_if_errors(diagnostics)
        unreachable = tuple(sorted((n for n in by_name if n not in set(reachable)),
                                   key=canonical))
        for name in unreachable:
            diagnostics.append(warning(LinkDiagnosticKind.UNREACHABLE_MODULE,
                                       f"'{name}' no es alcanzable desde '{root_name}': no se "
                                       f"enlaza", name))

        # 3. Distribución -----------------------------------------------
        placements, layout_warnings = plan_layout(by_name, root_name, reachable,
                                                  self.default_origin)
        diagnostics.extend(layout_warnings)
        diagnostics.extend(check_layout(placements))
        _raise_if_errors(diagnostics)
        bases = {p.module: p.base for p in placements}
        origin = placements[0].base

        # 4. Relocalización ---------------------------------------------
        words = []
        for p in placements:
            words.extend(by_name[p.module].words)
        targets = {(ref.module, ref.relocation.offset): ref for ref in references}
        applied = []
        for p in placements:
            module = by_name[p.module]
            for reloc in sorted(module.relocations, key=lambda r: r.offset):
                before = module.words[reloc.offset]
                if reloc.kind is RelocationKind.LOCAL_ABSOLUTE:
                    target_module, label = module.name, reloc.symbol
                    value = before + (p.base - module.assembled_base)
                else:
                    reference = targets.get((module.name, reloc.offset))
                    if reference is None:            # no debería ocurrir tras la etapa 2
                        continue
                    target_module, label = reference.target_module, reference.label
                    value = bases[target_module] + by_name[target_module].symbols[label]
                if not 0 <= value <= WORD_MASK:
                    diagnostics.append(error(
                        LinkDiagnosticKind.ADDRESS_OUT_OF_RANGE,
                        f"'{reloc.symbol}' quedaría en x{value:X}, fuera de x0000-xFFFF",
                        module.name, reloc.location))
                    continue
                address = p.base + reloc.offset
                words[address - origin] = value
                applied.append(AppliedRelocation(
                    module.name, reloc.offset, address, reloc.kind, reloc.symbol,
                    target_module, label, value, before, value, reloc.location))
        _raise_if_errors(diagnostics)

        # 5. Verificación -----------------------------------------------
        pending = sum(len(by_name[name].pending_references) for name in reachable)
        done = sum(r.kind is RelocationKind.EXTERNAL_ABSOLUTE for r in applied)
        if done != pending:
            diagnostics.append(error(LinkDiagnosticKind.UNRESOLVED_REFERENCES,
                                     f"quedan {pending - done} referencia(s) externa(s) sin "
                                     f"resolver: no se genera la imagen"))
        _raise_if_errors(diagnostics)

        symbols = {(name, label): bases[name] + offset
                   for name in reachable for label, offset in by_name[name].symbols.items()}
        return LinkedImage(
            root=root_name,
            origin=origin,
            words=words,
            modules=tuple(PlacedModule(p.module, p.base, by_name[p.module]) for p in placements),
            symbols=symbols,
            dependencies={name: edges[name] for name in reachable},
            relocations=applied,
            unreachable=unreachable,
            warnings=tuple(d for d in diagnostics if not d.is_error),
        )
