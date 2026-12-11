"""
toolchains.py - Capa común del IDE para los dos toolchains (fase 7, etapa 2).

El IDE trabaja con dos arquitecturas que NO comparten implementación:

    Architecture.NATIVE  ISA de Lab3C: ide.core.build (assemble_text) e ide.core.run
                         (run_build -> simulator.runner.run_program)
    Architecture.LC3     LC-3: lc3.toolchain.build / run, y para las sesiones
                         lc3.simulator.runner.create_cpu + LC3CPU.run/step/result

Este módulo solo ADAPTA: no ensambla, no enlaza, no resuelve bibliotecas ni ejecuta
nada por su cuenta. No importa Qt ni widgets y no usa hilos.

    toolchain = toolchain_for(Architecture.LC3, library_dirs=["/ruta/lib"])
    report = toolchain.build(texto_del_editor, ruta_del_documento)   # BuildReport
    if report.ok:
        result = toolchain.run(report, input_text="512\\n768\\n")       # RunReport
        session = toolchain.start(report)                             # RunSession

TEXTO DEL EDITOR
----------------
build() recibe SIEMPRE el texto (aunque el documento no esté guardado). La ruta, si
se da, solo identifica el archivo en los diagnósticos y, en LC-3, decide el nombre del
módulo raíz, su exclusión de las bibliotecas y la carpeta lib/ por defecto.

RESULTADOS NORMALIZADOS
-----------------------
BuildReport y RunReport tienen los campos comunes que la interfaz necesita y conservan
el resultado ORIGINAL de cada arquitectura (`original`). Un dato que una arquitectura
no da queda en None (por ejemplo, la ISA nativa no informa N/Z/P ni advertencias).

DIFERENCIAS QUE NO SE ESCONDEN
------------------------------
                         nativo                         LC-3
  bibliotecas            no (.EXTERNAL solo con         carpetas, bajo demanda
                         external_symbols explícitos)
  advertencias           no existen                     sí (ensamblado, biblioteca, enlace)
  etapas de error        ensamblado                     lectura, ensamblado, biblioteca,
                                                        enlace
  entrada                completa antes de ejecutar;    completa o interactiva (sesión)
                         al agotarse GETC da xFFFF
  sesión                 una sola ejecución completa    pasos, tramos, entrada, detener
  N/Z/P final            None                           N, Z o P
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, Tuple

import lc3.toolchain as lc3_toolchain
from ide.core import run as native_run
from ide.core.build import assemble_text
from lc3.simulator.console import BufferedConsole
from lc3.errors import LC3ExecutionError
from lc3.simulator.errors import InputExhaustedError
from lc3.simulator.result import StopReason
from lc3.simulator.runner import create_cpu
from simulator.runner import RunStatus

__all__ = [
    "Architecture",
    "BuildDiagnostic",
    "BuildReport",
    "LC3Toolchain",
    "NativeToolchain",
    "RunError",
    "RunReport",
    "RunSession",
    "SessionCapabilities",
    "SessionError",
    "UnsupportedOperation",
    "toolchain_for",
]


class Architecture(Enum):
    NATIVE = "nativo"
    LC3 = "lc3"


# Etapas de construcción (las de LC-3; el nativo solo produce STAGE_ASSEMBLY).
STAGE_READ = lc3_toolchain.STAGE_READ
STAGE_ASSEMBLY = lc3_toolchain.STAGE_ASSEMBLY
STAGE_LIBRARY = lc3_toolchain.STAGE_LIBRARY
STAGE_LINK = lc3_toolchain.STAGE_LINK

# Motivos de parada normalizados (RunReport.stop_reason y RunSession.state).
READY = "READY"                       # sesión creada, todavía no ejecutó nada
PAUSED = "PAUSED"                     # sesión detenida en un tramo: puede seguir
WAITING_INPUT = "WAITING_INPUT"       # GETC/IN sin entrada: hay que dar texto con feed()
HALTED = "HALTED"
STEP_LIMIT = "STEP_LIMIT"             # se agotó el límite de instrucciones
ERROR = "ERROR"                       # error de ejecución del programa
STOPPED = "STOPPED"                   # detenida por el usuario (RunSession.stop)
FINAL_STATES = frozenset({HALTED, STEP_LIMIT, ERROR, STOPPED})


class SessionError(RuntimeError):
    """Operación inválida en el estado actual de la sesión (p. ej. ya terminó)."""


class UnsupportedOperation(SessionError):
    """La arquitectura no permite esa operación (ver RunSession.capabilities)."""


# ======================================================================
# Resultados
# ======================================================================
@dataclass(frozen=True)
class BuildDiagnostic:
    """Diagnóstico común a ambas arquitecturas.

    stage     STAGE_READ / STAGE_ASSEMBLY / STAGE_LIBRARY / STAGE_LINK
    detail    fase o tipo original ("sintaxis", "mapa de memoria", ...)
    original  el diagnóstico de la arquitectura, sin cambios
    """
    stage: str
    severity: str
    message: str
    filename: Optional[str] = None
    line: Optional[int] = None
    source: Optional[str] = None
    detail: Optional[str] = None
    original: Any = None

    @property
    def is_error(self):
        return self.severity == "error"


@dataclass(frozen=True)
class BuildReport:
    """Resultado de una construcción.

    artifact  EncodedProgram (nativo) o LinkedImage (LC-3); None si falló
    original  BuildResult (ide.core.build) o BuildOutcome (lc3.toolchain)
    """
    architecture: Architecture
    ok: bool
    diagnostics: Tuple[BuildDiagnostic, ...]
    original: Any
    artifact: Any = None
    path: Optional[str] = None

    @property
    def errors(self):
        return tuple(d for d in self.diagnostics if d.is_error)

    @property
    def warnings(self):
        return tuple(d for d in self.diagnostics if not d.is_error)

    @property
    def failed_stage(self):
        return self.errors[0].stage if self.errors else None


@dataclass(frozen=True)
class RunError:
    """Error de ejecución. pc y address son None si la arquitectura no los informa."""
    type: str
    message: str
    pc: Optional[int] = None
    address: Optional[int] = None


@dataclass(frozen=True)
class RunReport:
    """Resultado (final o parcial) de una ejecución.

    stop_reason        uno de los motivos normalizados (HALTED, STEP_LIMIT, ERROR,
                       PAUSED, WAITING_INPUT, STOPPED, READY)
    condition          "N", "Z" o "P"; None si la arquitectura no lo informa
    original           RunResult (nativo) o ExecutionResult (LC-3)
    """
    architecture: Architecture
    stop_reason: str
    output: str
    instruction_count: Optional[int]
    pc: Optional[int]
    registers: Optional[Tuple[int, ...]]
    condition: Optional[str]
    error: Optional[RunError]
    original: Any

    @property
    def ok(self):
        """True solo si el programa terminó con HALT."""
        return self.stop_reason == HALTED

    @property
    def finished(self):
        return self.stop_reason in FINAL_STATES


@dataclass(frozen=True)
class SessionCapabilities:
    """Qué permite una sesión. Lo que es False lanza UnsupportedOperation."""
    step: bool                 # step() y advance(n) con tramos parciales
    pause: bool                # advance(n) puede dejar la ejecución a mitad de camino
    interactive_input: bool    # feed() durante la ejecución


def _check_architecture(report, architecture):
    if not isinstance(report, BuildReport):
        raise TypeError(f"se esperaba un BuildReport, se recibió {type(report).__name__}")
    if report.architecture is not architecture:
        raise ValueError(f"el resultado es de la arquitectura {report.architecture.value}; "
                         f"este toolchain es {architecture.value}")
    if not report.ok:
        raise ValueError("la construcción falló: no hay programa para ejecutar")


# ======================================================================
# Nativo
# ======================================================================
_NATIVE_STOP = {RunStatus.HALTED: HALTED, RunStatus.INSTRUCTION_LIMIT: STEP_LIMIT,
                RunStatus.ERROR: ERROR}


class NativeToolchain:
    """ISA nativa de Lab3C sobre ide.core.build e ide.core.run (sin cambios)."""

    architecture = Architecture.NATIVE
    default_max_steps = native_run.DEFAULT_MAX_STEPS
    capabilities = SessionCapabilities(step=False, pause=False, interactive_input=False)

    def __init__(self, external_symbols=None):
        """external_symbols: nombre -> dirección para .EXTERNAL (como assemble_text)."""
        self.external_symbols = dict(external_symbols or {})

    def build(self, text, path=None):
        """Ensambla el texto del editor con assemble_text. No escribe ningún binario."""
        result = assemble_text(text, self.external_symbols)
        diagnostics = tuple(
            BuildDiagnostic(STAGE_ASSEMBLY, "error", d.message, path, d.line, d.source,
                            d.phase, d)
            for d in result.diagnostics)
        return BuildReport(self.architecture, result.ok, diagnostics, result,
                           result.program if result.ok else None, path)

    def run(self, report, input_text="", max_steps=None):
        """Ejecuta de una sola vez con ide.core.run.run_build."""
        _check_architecture(report, self.architecture)
        execution = native_run.run_build(report.original, input_text or "",
                                         max_steps or self.default_max_steps)
        return self._report(execution.result)

    def start(self, report, input_text="", max_steps=None):
        _check_architecture(report, self.architecture)
        return _NativeSession(self, report, input_text or "", max_steps or self.default_max_steps)

    def _report(self, result):
        error = None
        if result.status is RunStatus.ERROR:
            error = RunError(result.error_type, result.error_message, result.pc)
        return RunReport(self.architecture, _NATIVE_STOP[result.status], result.output,
                         result.instruction_count, result.pc, tuple(result.registers),
                         None, error, result)


# ======================================================================
# LC-3
# ======================================================================
_LC3_STOP = {StopReason.HALTED: HALTED, StopReason.STEP_LIMIT: STEP_LIMIT,
             StopReason.ERROR: ERROR, StopReason.INPUT_EXHAUSTED: WAITING_INPUT,
             StopReason.PAUSED: PAUSED}


class LC3Toolchain:
    """LC-3 sobre lc3.toolchain (construcción y ejecución) y create_cpu (sesiones).

    library_dirs  carpetas de biblioteca, en orden. None usa la regla de
                  lc3.toolchain.default_library_dirs (lib/ junto al documento).
    """

    architecture = Architecture.LC3
    default_max_steps = lc3_toolchain.DEFAULT_MAX_STEPS
    capabilities = SessionCapabilities(step=True, pause=True, interactive_input=True)

    def __init__(self, library_dirs=None):
        self.library_dirs = None if library_dirs is None else tuple(library_dirs)

    def effective_library_dirs(self, path=None):
        """Carpetas que se usarán para un documento en `path`."""
        if self.library_dirs is not None:
            return list(self.library_dirs)
        return lc3_toolchain.default_library_dirs(path)

    def build(self, text, path=None):
        """Construye el texto del editor con lc3.toolchain.build.

        Lanza NotADirectoryError si una carpeta de biblioteca no existe (error de
        configuración, no del programa).
        """
        outcome = lc3_toolchain.build(text, path, self.effective_library_dirs(path))
        diagnostics = tuple(
            BuildDiagnostic(d.stage, d.severity, d.message, d.filename, d.line, d.source,
                            d.detail, d)
            for d in outcome.diagnostics)
        return BuildReport(self.architecture, outcome.ok, diagnostics, outcome,
                           outcome.image, path)

    def run(self, report, input_text="", max_steps=None):
        """Ejecuta de una sola vez con lc3.toolchain.run."""
        _check_architecture(report, self.architecture)
        result = lc3_toolchain.run(report.original, input_text=input_text or "",
                                   max_steps=max_steps or self.default_max_steps)
        return self._report(result)

    def start(self, report, input_text="", max_steps=None):
        _check_architecture(report, self.architecture)
        return _LC3Session(self, report, input_text or "", max_steps or self.default_max_steps)

    def _report(self, result, state=None):
        error = None
        if result.error is not None:
            error = RunError(result.error.type, result.error.message, result.error.pc,
                             result.error.address)
        return RunReport(self.architecture, state or _LC3_STOP[result.stop_reason],
                         result.output, result.state.instruction_count, result.state.pc,
                         tuple(result.state.registers), result.state.condition.name, error,
                         result)


# ======================================================================
# Sesiones
# ======================================================================
class RunSession:
    """Ejecución controlada por la interfaz, sin hilos.

    state             motivo normalizado (READY al crearla)
    capabilities      qué operaciones admite
    advance(n)        ejecuta hasta n instrucciones más (o todo, en el nativo)
    step()            una instrucción
    feed(texto)       entrega entrada para GETC/IN
    stop()            termina la sesión (STOPPED)
    take_output()     salida nueva desde la última llamada
    report()          RunReport con el estado actual
    """

    def __init__(self, toolchain, report, max_steps):
        self.toolchain = toolchain
        self.build_report = report
        self.max_steps = max_steps
        self.capabilities = toolchain.capabilities
        self.state = READY
        self._taken = 0

    @property
    def architecture(self):
        return self.toolchain.architecture

    @property
    def finished(self):
        return self.state in FINAL_STATES

    def _require_active(self):
        if self.finished:
            raise SessionError(f"la sesión ya terminó ({self.state})")

    def _unsupported(self, what):
        raise UnsupportedOperation(f"la arquitectura {self.architecture.value} no permite {what}")

    def take_output(self):
        output = self.output
        new, self._taken = output[self._taken:], len(output)
        return new


class _NativeSession(RunSession):
    """Sesión nativa: el simulador ejecuta de una sola vez (ide.core.run.run_build), con
    toda la entrada dada al crearla. No hay pasos, pausa ni entrada interactiva."""

    def __init__(self, toolchain, report, input_text, max_steps):
        super().__init__(toolchain, report, max_steps)
        self._input_text = input_text
        self._report = None

    @property
    def output(self):
        return self._report.output if self._report is not None else ""

    def advance(self, max_steps=None):
        """Ejecuta el programa completo. Un límite parcial no está soportado."""
        self._require_active()
        if max_steps is not None and max_steps < self.max_steps:
            self._unsupported("ejecutar por tramos")
        self._report = self.toolchain.run(self.build_report, self._input_text, self.max_steps)
        self.state = self._report.stop_reason
        return self.state

    def step(self):
        self._unsupported("ejecutar paso a paso")

    def feed(self, text):
        self._unsupported("entrada interactiva (la entrada se da completa al iniciar)")

    def stop(self):
        """Solo antes de ejecutar: una ejecución nativa no se puede interrumpir."""
        if self.state == READY:
            self.state = STOPPED
        elif not self.finished:
            self._unsupported("detener una ejecución en curso")
        return self.state

    def report(self):
        if self._report is None:
            return RunReport(self.architecture, self.state, "", None, None, None, None,
                             None, None)
        return self._report


class _LC3Session(RunSession):
    """Sesión LC-3 sobre LC3CPU: pasos, tramos, entrada interactiva y detención.

    max_steps es el presupuesto TOTAL de la sesión: al agotarse, el estado es
    STEP_LIMIT (igual que lc3.toolchain.run con el mismo límite).
    """

    def __init__(self, toolchain, report, input_text, max_steps):
        super().__init__(toolchain, report, max_steps)
        self.console = BufferedConsole(input_text)
        self.cpu = create_cpu(report.artifact, console=self.console)

    @property
    def output(self):
        return self.cpu.output

    @property
    def instruction_count(self):
        return self.cpu.instruction_count

    def _remaining(self):
        return self.max_steps - self.cpu.instruction_count

    def advance(self, max_steps=None):
        """Ejecuta hasta `max_steps` instrucciones más (o hasta el límite total)."""
        self._require_active()
        if self.state == WAITING_INPUT:
            raise SessionError("el programa espera entrada: use feed() antes de avanzar")
        budget = self._remaining() if max_steps is None else min(max_steps, self._remaining())
        if budget < 1:
            self.state = STEP_LIMIT
            return self.state
        reason = self.cpu.run(budget)
        self.state = self._state_after(reason)
        return self.state

    def step(self):
        self._require_active()
        if self.state == WAITING_INPUT:
            raise SessionError("el programa espera entrada: use feed() antes de avanzar")
        if self._remaining() < 1:
            self.state = STEP_LIMIT
            return self.state
        try:
            self.cpu.step()
        except (InputExhaustedError, LC3ExecutionError):
            pass                                # cpu.result() ya registra el motivo
        self.state = self._state_after(self.cpu.result().stop_reason)
        return self.state

    def _state_after(self, reason):
        state = _LC3_STOP[reason]
        if state in (PAUSED, STEP_LIMIT):
            state = STEP_LIMIT if self._remaining() < 1 else PAUSED
        return state

    def feed(self, text):
        """Agrega entrada. Si el programa la esperaba, la sesión queda en PAUSED."""
        self._require_active()
        if not isinstance(text, str):
            raise TypeError(f"la entrada debe ser texto, se recibió {type(text).__name__}")
        self.console.feed(text)
        if self.state == WAITING_INPUT:
            self.state = PAUSED

    def stop(self):
        if not self.finished:
            self.state = STOPPED
        return self.state

    def report(self):
        return self.toolchain._report(self.cpu.result(), state=self.state)


# ======================================================================
# Selección
# ======================================================================
def toolchain_for(architecture, **options):
    """Toolchain de `architecture` (Architecture o su valor: "nativo", "lc3").

    options: external_symbols (nativo) o library_dirs (LC-3).
    """
    architecture = Architecture(architecture)
    if architecture is Architecture.NATIVE:
        return NativeToolchain(**options)
    return LC3Toolchain(**options)
