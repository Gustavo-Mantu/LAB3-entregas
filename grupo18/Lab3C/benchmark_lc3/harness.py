"""
harness.py - Infraestructura común de la validación del benchmark (fase 6).

Todo pasa por la API pública de lc3/ (lexer, parser, ensamblador, linker, CPU). Los
38 archivos originales solo se LEEN.

    Benchmark.load(directorio)       ensambla los 38 módulos y guarda N1/N2 de cada uno
    benchmark.link(raiz)             enlaza una raíz con todo el benchmark disponible
    check_link(benchmark, modulo)    N3 de un módulo usado como raíz
    execute(imagen, ...)             ejecuta registrando cobertura por módulo, la pila
                                     mínima y las lecturas de N/Z/P posteriores a un TRAP
    build_driver(...)                módulo raíz NUEVO que llama a una función pública

ESTADOS
-------
    OK         comprobado con evidencia
    ERROR      comprobado y falla
    BLOQUEADO  no se puede decidir con la información disponible (se dice qué falta)
    NO APLICA  el criterio no tiene sentido para ese archivo (p. ej. un módulo de datos)
"""

import glob
import os
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from lc3.assembler.assembler import assemble_source, module_name_for
from lc3.assembler.lexer import lex
from lc3.assembler.parser import EndDirective, ExternalDirective, Instruction, parse
from lc3.errors import AssemblyError, LC3Error, LC3ExecutionError
from lc3.isa import DEVICE_REGION_START, USER_SPACE_END, USER_SPACE_START, sets_condition_codes
from lc3.linker import Linker
from lc3.linker.errors import LinkDiagnosticKind, LinkError
from lc3.simulator.errors import InputExhaustedError
from lc3.simulator.runner import DEFAULT_STACK_POINTER, create_cpu

OK, ERROR, BLOQUEADO, NO_APLICA = "OK", "ERROR", "BLOQUEADO", "NO APLICA"

DEFAULT_BENCHMARK_DIR = os.environ.get("LC3_BENCHMARK_DIR",
                                       "/home/gregor/Escritorio/benchmark_actual")
MAIN_MODULE = "main_grupo27"
DEFAULT_MAX_STEPS = 2_000_000


@dataclass
class Check:
    """Resultado de un criterio: estado, evidencia, error y observación."""
    status: str
    evidence: str = ""
    error: Optional[str] = None
    note: Optional[str] = None

    def as_dict(self):
        return {"estado": self.status, "evidencia": self.evidence,
                "error": self.error, "observacion": self.note}


# ======================================================================
# Carga del benchmark: N1 y N2 por archivo
# ======================================================================
@dataclass
class ModuleEntry:
    """Un archivo del benchmark con sus resultados N1/N2."""
    name: str
    path: str
    relative_path: str
    source: str
    n1: Check
    n2: Check
    obj: Optional[object] = None          # ObjectModule si N2 es OK
    instructions: int = 0
    data_words: int = 0


def _first_errors(diagnostics, limit=3):
    errors = [d for d in diagnostics if getattr(d, "is_error", False)]
    return "; ".join(str(d) for d in errors[:limit]) + (
        f" (y {len(errors) - limit} más)" if len(errors) > limit else "")


def check_source(path, benchmark_dir):
    """N1 (lexer + parser) y N2 (tabla de símbolos + codificación) de un archivo."""
    name = module_name_for(path)
    relative = os.path.relpath(path, benchmark_dir)
    with open(path, "rb") as handle:
        raw = handle.read()
    try:
        source = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        failed = Check(ERROR, error=f"no es UTF-8 válido (byte {error.start})")
        return ModuleEntry(name, path, relative, "", failed,
                           Check(BLOQUEADO, note="N1 falló"))

    lines, lex_diagnostics = lex(source, path)
    program, parse_diagnostics = parse(lines, path)
    diagnostics = tuple(lex_diagnostics) + tuple(parse_diagnostics)
    if program.end_line is not None:
        diagnostics = tuple(d for d in diagnostics
                            if d.line is None or d.line <= program.end_line
                            or not d.is_error)
    statements = [line.statement for line in program.lines if line.statement is not None]
    instructions = sum(isinstance(s, Instruction) for s in statements)
    externals = sum(isinstance(s, ExternalDirective) for s in statements)
    warnings = [d for d in diagnostics if not d.is_error]
    if any(d.is_error for d in diagnostics):
        n1 = Check(ERROR, error=_first_errors(diagnostics))
        return ModuleEntry(name, path, relative, source, n1,
                           Check(BLOQUEADO, note="N1 falló"), instructions=instructions)
    has_end = any(isinstance(s, EndDirective) for s in statements)
    n1 = Check(OK, evidence=(f"{len(program.lines)} líneas con contenido, "
                             f"{instructions} instrucciones, {externals} .EXTERNAL, "
                             f".END {'presente' if has_end else 'ausente'}"),
               note="; ".join(str(w) for w in warnings) or None)

    try:
        obj = assemble_source(source, name, path)
    except AssemblyError as error:
        n2 = Check(ERROR, error=_first_errors(error.diagnostics))
        return ModuleEntry(name, path, relative, source, n1, n2, instructions=instructions)
    data_words = obj.size - instructions
    origin = "sin .ORIG (reubicable)" if obj.origin is None else f".ORIG x{obj.origin:04X}"
    n2 = Check(OK, evidence=(f"módulo objeto de {obj.size} palabras ({origin}), "
                             f"{len(obj.symbols)} etiquetas, {len(obj.externals)} externos, "
                             f"{len(obj.local_relocations)} relocalizaciones locales"),
               note="; ".join(str(w) for w in obj.warnings) or None)
    return ModuleEntry(name, path, relative, source, n1, n2, obj, instructions, data_words)


def benchmark_paths(benchmark_dir):
    """main_grupo27.asm primero y después lib/*.asm en orden alfabético."""
    main = os.path.join(benchmark_dir, f"{MAIN_MODULE}.asm")
    library = sorted(glob.glob(os.path.join(benchmark_dir, "lib", "*.asm")))
    return ([main] if os.path.isfile(main) else []) + library


class Benchmark:
    """Los archivos del benchmark ensamblados (solo lectura)."""

    def __init__(self, directory, entries):
        self.directory = directory
        self.entries: Dict[str, ModuleEntry] = {e.name: e for e in entries}
        self._linker = Linker(default_origin=USER_SPACE_START)
        self._images = {}

    @classmethod
    def load(cls, directory=DEFAULT_BENCHMARK_DIR):
        if not os.path.isdir(directory):
            raise FileNotFoundError(f"no existe la carpeta del benchmark: {directory}")
        return cls(directory, [check_source(p, directory) for p in benchmark_paths(directory)])

    @property
    def names(self):
        return list(self.entries)

    @property
    def objects(self):
        return [e.obj for e in self.entries.values() if e.obj is not None]

    def link(self, root, extra=()):
        """Imagen de `root` enlazada con todos los módulos del benchmark (+ `extra`).

        Las imágenes sin módulos extra se reutilizan (son inmutables).
        """
        key = (root, tuple(m.name for m in extra))
        if key not in self._images or extra:
            image = self._linker.link(list(extra) + self.objects, root=root)
            if extra:
                return image
            self._images[key] = image
        return self._images[key]


# ======================================================================
# N3: enlace de un módulo como raíz
# ======================================================================
def image_layout_problems(image):
    """Lista de problemas de ubicación: solapamiento, fuera del espacio de usuario."""
    problems = []
    previous = None
    for placed in image.modules:
        if previous is not None and placed.base < previous.end:
            problems.append(f"{placed.name} se solapa con {previous.name}")
        previous = placed
    if image.origin < USER_SPACE_START:
        problems.append(f"la imagen empieza en x{image.origin:04X}, antes de x3000")
    if image.end > USER_SPACE_END + 1:
        problems.append(f"la imagen termina en x{image.end:04X}, dentro de la región "
                        f"de dispositivos")
    return problems


def relevant_warnings(image):
    """Advertencias del enlace sin las de módulos no alcanzables.

    Se enlaza siempre con los 38 módulos disponibles; los que la raíz no usa quedan
    afuera con una advertencia UNREACHABLE_MODULE que no es un problema.
    """
    return [w for w in image.warnings
            if getattr(w, "kind", None) is not LinkDiagnosticKind.UNREACHABLE_MODULE]


def check_link(benchmark, name):
    """N3 de `name`: se enlaza como raíz con todo el benchmark disponible."""
    entry = benchmark.entries[name]
    if entry.obj is None:
        return Check(BLOQUEADO, note="N2 falló"), None
    try:
        image = benchmark.link(name)
    except (LinkError, LC3Error) as error:
        return Check(ERROR, error=str(error)), None
    problems = image_layout_problems(image)
    if problems:
        return Check(ERROR, error="; ".join(problems)), image
    externals = [r for r in image.external_relocations if r.module == name]
    evidence = (f"raíz en x{image.origin:04X}-x{image.end - 1:04X} ({image.size} palabras, "
                f"{len(image.modules)} módulos), {len(externals)} referencias externas propias "
                f"resueltas, {len(image.relocations)} relocalizaciones aplicadas, sin solapamientos; "
                f"{len(image.unreachable)} módulos del benchmark no hacen falta")
    note = "; ".join(str(w) for w in relevant_warnings(image)) or None
    return Check(OK, evidence=evidence, note=note), image


def dependency_cycles(dependencies):
    """Ciclos del grafo módulo -> dependencias (lista de caminos; vacía si no hay)."""
    cycles, state = [], {}

    def visit(node, path):
        state[node] = 1
        for child in dependencies.get(node, ()):
            if state.get(child) == 1:
                cycles.append(path[path.index(child):] + [child] if child in path
                              else [node, child])
            elif state.get(child) is None:
                visit(child, path + [child])
        state[node] = 2

    for node in sorted(dependencies):
        if state.get(node) is None:
            visit(node, [node])
    return cycles


# ======================================================================
# Ejecución con registro de cobertura
# ======================================================================
@dataclass
class Execution:
    """Una ejecución completa con la información de trazado que necesita la fase 6."""
    image: object
    cpu: object
    stop: str                                   # HALTED / STEP_LIMIT / INPUT_EXHAUSTED / ERROR
    error: Optional[str]
    steps: int
    output: str
    coverage: Dict[str, int]                    # módulo -> instrucciones ejecutadas en él
    lowest_outside_write: Optional[int]         # menor dirección escrita por encima de la
                                                # imagen (zona de pila), o None
    initial_stack: Optional[int]
    trap_cc_reads: List[Tuple[int, int]]        # (pc del BR, pc del TRAP previo)
    trap_counts: Dict[str, int] = field(default_factory=dict)
    executed: frozenset = frozenset()           # direcciones ejecutadas al menos una vez

    def executed_offsets(self, module):
        """Desplazamientos (dentro de `module`) de las instrucciones ejecutadas."""
        placed = next((p for p in self.image.modules if p.name == module), None)
        if placed is None:
            return set()
        return {pc - placed.base for pc in self.executed if placed.contains(pc)}

    @property
    def halted(self):
        return self.stop == "HALTED"

    def register(self, index):
        return self.cpu.registers.read(index)

    def read(self, address):
        return self.cpu.memory.read(address)

    def read_symbol(self, module, label, offset=0):
        return self.read(self.image.address_of(module, label) + offset)

    def read_string(self, address, limit=256):
        chars = []
        for i in range(limit):
            word = self.read(address + i)
            if word == 0:
                return "".join(chars)
            chars.append(chr(word & 0xFF))
        return "".join(chars) + "…"


def execute(image, input_text="", max_steps=DEFAULT_MAX_STEPS,
            stack_pointer=DEFAULT_STACK_POINTER, device_policy=None):
    """Ejecuta `image` paso a paso con la CPU de lc3/ y devuelve una Execution.

    Además de lo que da la CPU, registra:
      - cobertura: cuántas instrucciones se ejecutaron dentro de cada módulo;
      - la menor dirección escrita por encima de la imagen: es lo más bajo que llegó
        la pila (R6 no sirve para medirlo: g19 lo usa también como puntero de datos);
      - cada BR condicional que lee N/Z/P fijados ANTES de un TRAP sin que una
        instrucción intermedia los haya vuelto a fijar. Nuestros TRAP no modifican
        N/Z/P y el simulador de la cátedra sí (ver docs/LC3_BENCHMARK.md): si esta
        lista está vacía, esa diferencia no afecta a la ejecución.
    """
    options = {} if device_policy is None else {"device_policy": device_policy}
    cpu = create_cpu(image, input_text=input_text, stack_pointer=stack_pointer, **options)
    registers = cpu.registers
    pcs = Counter()
    trap_pc = None
    trap_reads = []
    stop, error = "STEP_LIMIT", None
    try:
        while cpu.instruction_count < max_steps:
            pc = registers.pc
            decoded = cpu.step()
            pcs[pc] += 1
            mnemonic = decoded.mnemonic
            if mnemonic == "TRAP":
                trap_pc = pc
            elif mnemonic == "BR":
                if trap_pc is not None and decoded.nzp not in (0, 7):
                    trap_reads.append((pc, trap_pc))
            elif trap_pc is not None and sets_condition_codes(mnemonic):
                trap_pc = None
            if cpu.halted:
                stop = "HALTED"
                break
    except InputExhaustedError as exc:
        stop, error = "INPUT_EXHAUSTED", str(exc)
    except LC3ExecutionError as exc:
        stop, error = "ERROR", f"{type(exc).__name__}: {exc}"

    coverage = Counter()
    for pc, count in pcs.items():
        placed = image.module_at(pc)
        coverage[placed.name if placed else f"fuera de la imagen (x{pc:04X})"] += count
    above = [a for a in cpu.memory.written_addresses if a >= image.end]
    result = cpu.result()
    return Execution(image=image, cpu=cpu, stop=stop, error=error,
                     steps=cpu.instruction_count, output=cpu.output,
                     coverage=dict(coverage),
                     lowest_outside_write=min(above) if above else None,
                     initial_stack=stack_pointer, trap_cc_reads=trap_reads,
                     trap_counts=dict(result.trap_counts), executed=frozenset(pcs))


def stack_summary(execution):
    """Texto con la zona de pila usada y su distancia a la imagen."""
    low = execution.lowest_outside_write
    if low is None:
        return "no escribió por encima de la imagen (sin uso de pila)"
    top = execution.initial_stack if execution.initial_stack is not None else DEVICE_REGION_START
    return (f"pila usada x{low:04X}-x{top - 1:04X} ({top - low} palabras); "
            f"separación con la imagen: {low - execution.image.end} palabras")


def execution_problems(execution):
    """Problemas que impiden N4 en una ejecución (lista vacía si terminó bien)."""
    problems = []
    if execution.stop != "HALTED":
        problems.append(f"terminó por {execution.stop}" +
                        (f": {execution.error}" if execution.error else ""))
    if execution.initial_stack is not None:
        if execution.cpu.registers.read(6) != execution.initial_stack:
            problems.append(f"R6 final x{execution.cpu.registers.read(6):04X} distinto del "
                            f"inicial x{execution.initial_stack:04X}")
    outside = [k for k in execution.coverage if k.startswith("fuera")]
    if outside:
        problems.append("se ejecutaron instrucciones fuera de la imagen: " + ", ".join(outside))
    return problems


# ======================================================================
# Drivers: un módulo raíz nuevo que llama a una función pública
# ======================================================================
SENTINELS = {0: 0x0A0A, 1: 0x1B1B, 2: 0x2C2C, 3: 0x3D3D, 4: 0x4E4E, 5: 0x5F5F}


def word_literal(value):
    return f"x{value & 0xFFFF:04X}"


def _string_literal(text):
    escaped = (text.replace("\\", "\\\\").replace('"', '\\"')
               .replace("\n", "\\n").replace("\t", "\\t"))
    return f'"{escaped}"'


@dataclass
class Driver:
    """Fuente y metadatos de un driver generado."""
    name: str
    source: str
    entry_registers: Dict[int, object]          # registro -> valor o ("@", etiqueta)
    call_register: int


def build_driver_source(name, module, label, registers=None, data=(), call_register=5):
    """Fuente LC-3 de un driver.

    registers      {índice: valor} para R0-R5; un valor ("@", etiqueta) carga la
                   dirección de una etiqueta del driver (LEA). Los registros no dados
                   reciben un centinela distinto (SENTINELS) para comprobar su
                   preservación. R6 lo fija el runner (pila) y R7 lo escribe JSRR.
    data           [(etiqueta, contenido)] con contenido str (.STRINGZ), int (.FILL),
                   ("blkw", n) o lista de enteros (.FILL consecutivos)
    call_register  registro que lleva la dirección de la función (su valor de entrada
                   para la comprobación de preservación es esa dirección)
    """
    registers = dict(registers or {})
    if call_register in registers:
        raise ValueError(f"R{call_register} es el registro de llamada: elija otro")
    lines = [f"; driver generado por benchmark_lc3 (no forma parte del benchmark)",
             f".EXTERNAL {module}-{label}"]
    entry = {}
    for index in range(6):
        if index == call_register:
            continue
        value = registers.get(index, SENTINELS[index])
        entry[index] = value
        if isinstance(value, tuple) and value[0] == "@":
            lines.append(f"        LEA R{index} {value[1]}")
        else:
            lines.append(f"        LD R{index} DRV_R{index}")
    lines += [f"        LD R{call_register} DRV_FUNC",
              f"        JSRR R{call_register}",
              f"        HALT"]
    for index, value in entry.items():
        if not (isinstance(value, tuple) and value[0] == "@"):
            lines.append(f"DRV_R{index} .FILL {word_literal(value)}")
    lines.append(f"DRV_FUNC .FILL {module}-{label}")
    for data_label, content in data:
        if isinstance(content, str):
            lines.append(f"{data_label} .STRINGZ {_string_literal(content)}")
        elif isinstance(content, tuple) and content[0] == "blkw":
            lines.append(f"{data_label} .BLKW #{content[1]}")
        elif isinstance(content, (list, tuple)):
            lines.append(f"{data_label} .FILL {word_literal(content[0])}")
            lines += [f"        .FILL {word_literal(v)}" for v in content[1:]]
        else:
            lines.append(f"{data_label} .FILL {word_literal(content)}")
    lines.append(".END")
    return Driver(name, "\n".join(lines) + "\n", entry, call_register)


def link_driver(benchmark, driver):
    """Ensambla el driver y lo enlaza como raíz con el benchmark."""
    obj = assemble_source(driver.source, driver.name, f"<{driver.name}>")
    return benchmark.link(driver.name, extra=(obj,))


def resolve_entry_value(image, driver_name, value):
    if isinstance(value, tuple) and value[0] == "@":
        return image.address_of(driver_name, value[1])
    return value & 0xFFFF


def to_signed(value):
    value &= 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


def fmt_word(value):
    return f"x{value & 0xFFFF:04X} ({to_signed(value)})"
