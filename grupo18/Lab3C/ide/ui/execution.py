"""
execution.py - Lógica de la ejecución desde el IDE (fase 7, etapa 3.2). SIN Qt.

La ventana solo dibuja y programa el trabajo (temporizador para LC-3, hilo para el
nativo); este módulo decide qué se puede hacer, cuándo y qué se muestra. Se prueba sin
PySide6 (tests/test_ide_execution.py).

    controller = ExecutionController(assembly_controller)
    started = controller.start(texto_del_editor, ruta, documento, nombre="p.asm")
    if started.ok:
        while controller.needs_tick:          # en la GUI: un QTimer, un tramo por vez
            event = controller.tick()
            consola.agregar(event.output)

UNA SESIÓN A LA VEZ
-------------------
El controlador tiene como máximo una sesión activa, que pertenece al documento que la
inició. Mientras está activa no se puede iniciar otra. Cuando termina (HALT, error,
límite o detenida por el usuario) se conserva su último informe hasta la próxima.

QUÉ DELEGA Y QUÉ NO
-------------------
Toda la ejecución la hace la RunSession de ide.core.toolchains; acá no se simula nada.
Lo que la arquitectura no permite (nativo: paso, pausa, entrada interactiva, detener
durante la ejecución) lanza UnsupportedOperation y aparece deshabilitado en
enabled_actions(), con su motivo en UNAVAILABLE_REASONS.

TRABAJO FUERA DEL CONTROLADOR
-----------------------------
tick() = begin_work() + job() + end_work(job). La GUI usa tick() directamente para
LC-3 (tramos de CHUNK_SIZE instrucciones en el hilo de la interfaz) y, para el nativo,
ejecuta job() en un hilo y llama a end_work(job) en el hilo de la interfaz. Mientras un
trabajo está en curso (`busy`), el controlador rechaza toda otra operación: la sesión
nunca se toca desde dos hilos a la vez.
"""

from dataclasses import dataclass
from typing import Any, Optional

from ide.core.toolchains import (
    ERROR,
    FINAL_STATES,
    HALTED,
    PAUSED,
    READY,
    STEP_LIMIT,
    STOPPED,
    WAITING_INPUT,
    Architecture,
    SessionError,
    UnsupportedOperation,
)
from ide.ui.assembly import ARCHITECTURE_LABELS, Failure

__all__ = [
    "ACTIONS",
    "CHUNK_SIZE",
    "IDLE",
    "RUNNING",
    "STATE_LABELS",
    "UNAVAILABLE_REASONS",
    "ExecutionController",
    "ExecutionEvent",
    "StartResult",
    "Work",
]

# Instrucciones por tramo LC-3: unos 11 ms con Python 3.11 (medido en la etapa 3.2).
CHUNK_SIZE = 5_000

# Estados del controlador. Los finales y WAITING_INPUT son los de la sesión.
IDLE = "IDLE"            # nunca se ejecutó nada
RUNNING = "RUNNING"      # sesión activa avanzando (o un trabajo nativo en curso)
# PAUSED, WAITING_INPUT, HALTED, STEP_LIMIT, ERROR, STOPPED: ide.core.toolchains

STATE_LABELS = {
    IDLE: "Listo",
    READY: "Listo",
    RUNNING: "Ejecutando",
    PAUSED: "Pausado",
    WAITING_INPUT: "Esperando entrada",
    HALTED: "Finalizado (HALT)",
    STOPPED: "Detenido por el usuario",
    STEP_LIMIT: "Límite de instrucciones alcanzado",
    ERROR: "Error de ejecución",
}

# Acciones que la ventana habilita o deshabilita.
RUN = "run"                          # Ejecutar
RUN_WITH_INPUT = "run_with_input"    # Ejecutar con entrada… (solo nativo)
STEP = "step"                        # Paso (LC-3; sin sesión inicia una pausada)
PAUSE = "pause"                      # Pausar (LC-3)
RESUME = "resume"                    # Continuar (LC-3)
STOP = "stop"                        # Detener (LC-3)
SEND_INPUT = "send_input"            # Enviar una línea de entrada (LC-3)
ACTIONS = (RUN, RUN_WITH_INPUT, STEP, PAUSE, RESUME, STOP, SEND_INPUT)

# Por qué una acción NUNCA está disponible en una arquitectura.
UNAVAILABLE_REASONS = {
    Architecture.NATIVE: {
        STEP: "La ISA nativa no permite ejecución paso a paso.",
        PAUSE: "La ISA nativa ejecuta el programa de una sola vez: no se puede pausar.",
        RESUME: "La ISA nativa ejecuta el programa de una sola vez: no se puede pausar.",
        STOP: ("Una ejecución nativa no se puede interrumpir: termina sola por HALT, "
               "error o límite de instrucciones."),
        SEND_INPUT: ("La ISA nativa no tiene entrada interactiva: use «Ejecutar con "
                     "entrada…» para darla completa antes de ejecutar."),
    },
    Architecture.LC3: {
        RUN_WITH_INPUT: ("En LC-3 la entrada se escribe durante la ejecución, en la línea "
                         "de entrada de la consola."),
    },
}


# ======================================================================
# Resultados
# ======================================================================
@dataclass(frozen=True)
class StartResult:
    """Resultado de start().

    assembly  AssemblyResult del reensamblado (siempre presente)
    failure   algo que impidió crear la sesión aunque el ensamblado fuera correcto
    header    encabezado de la ejecución para la consola ("" si no empezó)
    """
    assembly: Any
    started: bool = False
    failure: Optional[Failure] = None
    header: str = ""

    @property
    def ok(self):
        return self.started


@dataclass(frozen=True)
class ExecutionEvent:
    """Lo que pasó en una operación (tick, paso, entrada, detener...).

    output     salida NUEVA del programa desde el evento anterior
    previous   estado del controlador antes de la operación
    state      estado del controlador después
    report     RunReport actual de la sesión
    trace      línea de traza (solo en step())
    summary    resumen final para la consola (solo si `finished`)
    failure    defecto inesperado durante el trabajo (la sesión se descarta)
    """
    output: str
    previous: str
    state: str
    report: Any = None
    trace: str = ""
    summary: str = ""
    failure: Optional[Failure] = None

    @property
    def finished(self):
        return self.state in FINAL_STATES

    @property
    def changed(self):
        return self.state != self.previous


class Work:
    """Trabajo de ejecución que puede correr en otro hilo.

    Llamarlo solo usa la sesión (que el controlador no toca hasta end_work) y guarda
    cualquier excepción inesperada en `error` en lugar de propagarla.
    """

    def __init__(self, session, max_steps):
        self._session = session
        self._max_steps = max_steps
        self.done = False
        self.error = None

    def __call__(self):
        try:
            if self._max_steps is None:
                self._session.advance()
            else:
                self._session.advance(self._max_steps)
        except Exception as error:               # defecto inesperado: sin traza
            self.error = error
        finally:
            self.done = True


# ======================================================================
# Controlador
# ======================================================================
class ExecutionController:
    """Una sesión de ejecución a la vez, ligada a un documento.

    assembly        AssemblyController de la etapa 3.1 (arquitectura activa y
                    ensamblado); se reutilizan sus toolchains
    chunk_size      instrucciones por tramo LC-3
    """

    def __init__(self, assembly, chunk_size=CHUNK_SIZE):
        if chunk_size < 1:
            raise ValueError("chunk_size debe ser positivo")
        self.assembly = assembly
        self.chunk_size = chunk_size
        self.session = None
        self.document = None
        self.document_name = ""
        self.architecture = None          # de la sesión (no la del selector)
        self._state = IDLE
        self._running = False             # el usuario quiere que avance sola
        self._busy = None                 # Work en curso

    # ------------------------------------------------------------------
    # Estado
    # ------------------------------------------------------------------
    @property
    def state(self):
        return self._state

    @property
    def active(self):
        """True si hay una sesión que todavía no terminó."""
        return self.session is not None and self._state not in FINAL_STATES

    @property
    def busy(self):
        """True mientras un trabajo (tick o hilo nativo) está en curso."""
        return self._busy is not None

    @property
    def needs_tick(self):
        """True si la GUI debe seguir llamando a tick()."""
        return self.active and not self.busy and self._state == RUNNING

    def owns(self, document):
        return self.session is not None and self.document is document

    def report(self):
        """RunReport actual (o final) de la sesión; None si nunca se ejecutó nada."""
        return None if self.session is None else self.session.report()

    def status_text(self):
        """Texto de la barra de estado."""
        label = STATE_LABELS[self._state]
        if self.session is None:
            return f"Ejecución: {label}"
        return (f"Ejecución: {label} · {self.document_name} · "
                f"{ARCHITECTURE_LABELS[self.architecture]}")

    def header(self):
        return (f"=== Ejecución de {self.document_name} · "
                f"{ARCHITECTURE_LABELS[self.architecture]} ===")

    # ------------------------------------------------------------------
    # Inicio
    # ------------------------------------------------------------------
    def start(self, text, path=None, document=None, name=None, input_text="",
              paused=False, max_steps=None):
        """Reensambla `text` con la arquitectura activa y, si funciona, crea la sesión.

        input_text  nativo: toda la entrada del programa; LC-3: entrada inicial (luego
                    se puede agregar más con feed)
        paused      LC-3: la sesión queda en Pausado, lista para step() (Paso sin
                    sesión). En nativo lanza UnsupportedOperation.
        """
        if self.active:
            raise SessionError("ya hay una ejecución activa: deténgala o espere a que termine")
        architecture = self.assembly.architecture
        if paused and not self.assembly.toolchain(architecture).capabilities.step:
            raise UnsupportedOperation(UNAVAILABLE_REASONS[architecture][STEP])
        assembly = self.assembly.assemble(text, path)
        if not assembly.ok:
            return StartResult(assembly)
        toolchain = self.assembly.toolchain(assembly.architecture)
        try:
            session = toolchain.start(assembly.report, input_text or "", max_steps)
        except Exception as error:               # defecto inesperado: sin traza
            return StartResult(assembly, failure=Failure(
                "interno", f"{type(error).__name__}: {error}"))
        self.session = session
        self.document = document
        self.document_name = name or _display_name(path)
        self.architecture = assembly.architecture
        self._running = not paused
        self._state = PAUSED if paused else RUNNING
        self._busy = None
        return StartResult(assembly, started=True, header=self.header())

    # ------------------------------------------------------------------
    # Avance
    # ------------------------------------------------------------------
    def begin_work(self):
        """Prepara el próximo trabajo: un tramo LC-3 o la ejecución nativa completa."""
        self._require_idle_session()
        if self._state != RUNNING:
            raise SessionError(f"la ejecución no está en curso ({STATE_LABELS[self._state]})")
        partial = self.session.capabilities.pause
        self._busy = Work(self.session, self.chunk_size if partial else None)
        return self._busy

    def end_work(self, work):
        """Incorpora el resultado de `work` (siempre en el hilo de la interfaz)."""
        if work is not self._busy:
            raise SessionError("ese trabajo no es el que está en curso")
        if not work.done:
            raise SessionError("el trabajo todavía no terminó")
        self._busy = None
        previous = self._state
        if work.error is not None:
            failure = Failure("interno", f"{type(work.error).__name__}: {work.error}")
            self._running = False
            self._state = ERROR
            return ExecutionEvent(self.session.take_output(), previous, ERROR,
                                  self.session.report(),
                                  summary=self._summary(self.session.report(), failure),
                                  failure=failure)
        return self._event(previous)

    def tick(self):
        """Avanza un trabajo en el hilo que llama (tramo LC-3 o ejecución nativa)."""
        work = self.begin_work()
        work()
        return self.end_work(work)

    def step(self):
        """LC-3: ejecuta UNA instrucción con la sesión pausada."""
        self._require_idle_session()
        if not self.session.capabilities.step:
            raise UnsupportedOperation(UNAVAILABLE_REASONS[self.architecture][STEP])
        if self._state == WAITING_INPUT:
            raise SessionError("el programa espera entrada: escríbala antes de dar otro paso")
        if self._running:
            raise SessionError("pause la ejecución antes de avanzar paso a paso")
        previous = self._state
        before = self.session.report()
        self.session.step()
        return self._event(previous, trace=self._trace(before))

    # ------------------------------------------------------------------
    # Control
    # ------------------------------------------------------------------
    def pause(self):
        """LC-3: deja de avanzar sola (entre tramos)."""
        self._require_idle_session()
        self._require_capability("pause", PAUSE)
        previous = self._state
        self._running = False
        if self._state == RUNNING:
            self._state = PAUSED
        return self._event(previous)

    def resume(self):
        """LC-3: vuelve a avanzar sola."""
        self._require_idle_session()
        self._require_capability("pause", RESUME)
        previous = self._state
        self._running = True
        if self._state == PAUSED:
            self._state = RUNNING
        return self._event(previous)

    def feed(self, text):
        """LC-3: entrega entrada (se puede escribir por adelantado)."""
        self._require_idle_session()
        self._require_capability("interactive_input", SEND_INPUT)
        previous = self._state
        self.session.feed(text)
        return self._event(previous)

    def submit_line(self, line):
        """Entrega una línea de la consola: el texto más el fin de línea."""
        return self.feed(line + "\n")

    def stop(self):
        """LC-3: termina la sesión (Detenido por el usuario).

        En nativo solo es posible antes de ejecutar: una ejecución nativa no se puede
        interrumpir (UnsupportedOperation).
        """
        if self.session is None or not self.active:
            raise SessionError("no hay una ejecución activa")
        if self.busy:
            if not self.session.capabilities.pause:
                raise UnsupportedOperation(UNAVAILABLE_REASONS[self.architecture][STOP])
            raise SessionError("hay un tramo en curso")
        previous = self._state
        self.session.stop()
        self._running = False
        return self._event(previous)

    # ------------------------------------------------------------------
    # Acciones habilitadas
    # ------------------------------------------------------------------
    def enabled_actions(self, has_document=True):
        """Acciones habilitadas ahora. Sin sesión activa decide la arquitectura del
        selector; con sesión, la de la sesión y su estado."""
        enabled = set()
        if not self.active:
            if has_document:
                enabled.add(RUN)
                architecture = self.assembly.architecture
                if architecture is Architecture.NATIVE:
                    enabled.add(RUN_WITH_INPUT)
                if self.assembly.toolchain(architecture).capabilities.step:
                    enabled.add(STEP)
            return frozenset(enabled)
        if self.busy and not self.session.capabilities.pause:
            return frozenset()                   # ejecución nativa en curso
        capabilities = self.session.capabilities
        if capabilities.pause:
            enabled.add(PAUSE if self._running else RESUME)
            enabled.add(STOP)
        if capabilities.step and not self._running and self._state != WAITING_INPUT:
            enabled.add(STEP)
        if capabilities.interactive_input:
            enabled.add(SEND_INPUT)
        return frozenset(enabled)

    def unavailable_reason(self, action, architecture=None):
        """Motivo por el que `action` nunca está disponible en la arquitectura (la de la
        sesión activa o, si no hay, la del selector); None si sí lo está."""
        if architecture is None:
            architecture = self.architecture if self.active else self.assembly.architecture
        return UNAVAILABLE_REASONS[Architecture(architecture)].get(action)

    # ------------------------------------------------------------------
    # Ubicación y textos
    # ------------------------------------------------------------------
    def location(self, pc=None):
        """(archivo, línea) de la instrucción en `pc` (por defecto, el PC actual).

        Solo LC-3: el nativo no ejecuta por pasos y no se inventa una correspondencia.
        archivo es None para un documento sin guardar. Devuelve None si no se conoce.
        """
        if self.session is None or self.architecture is not Architecture.LC3:
            return None
        if pc is None:
            pc = self.session.report().pc
        found = self.session.build_report.artifact.source_location(pc)
        return None if found is None else (found.filename, found.line)

    def _trace(self, before):
        """Línea de traza de un paso: qué instrucción se ejecutó y cómo quedó todo.

        Si el paso no ejecutó la instrucción (espera de entrada o error) se dice eso,
        sin numerarlo como un paso dado.
        """
        report = self.session.report()
        where = f"x{before.pc:04X}{self._where(before.pc)}"
        if report.instruction_count == before.instruction_count:
            if self.session.state == WAITING_INPUT:
                return f"[sin avanzar] {where}: el programa espera entrada"
            return f"[sin avanzar] {where}: {STATE_LABELS[self.session.state]}"
        registers = " ".join(f"R{i}=x{value:04X}" for i, value in enumerate(report.registers))
        return (f"[instrucción {report.instruction_count}] {where} → PC=x{report.pc:04X}  "
                f"{registers}  CC={report.condition}")

    def _where(self, pc):
        found = self.location(pc)
        if found is None:
            return ""
        filename, line = found
        name = self.document_name if filename is None else _display_name(filename)
        return f" ({name}:{line})"

    def _summary(self, report, failure=None):
        lines = [f"--- {STATE_LABELS[self._state]} ---"]
        if report.instruction_count is not None:
            lines.append(f"Instrucciones ejecutadas: {report.instruction_count}")
        if report.pc is not None:
            lines.append(f"PC: x{report.pc:04X}")
        if report.error is not None:
            error = report.error
            where = "" if error.pc is None else f" en x{error.pc:04X}{self._where(error.pc)}"
            lines.append(f"Error{where}: {error.type}: {error.message}")
        if failure is not None:
            lines.append(f"Fallo {failure.kind} del IDE: {failure.message}")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------
    def _require_idle_session(self):
        if self.session is None or not self.active:
            raise SessionError("no hay una ejecución activa")
        if self.busy:
            raise SessionError("hay un trabajo de ejecución en curso")

    def _require_capability(self, capability, action):
        if not getattr(self.session.capabilities, capability):
            raise UnsupportedOperation(UNAVAILABLE_REASONS[self.architecture][action])

    def _event(self, previous, trace=""):
        """Sincroniza el estado del controlador con el de la sesión y arma el evento."""
        session_state = self.session.state
        if session_state in FINAL_STATES or session_state == WAITING_INPUT:
            self._state = session_state
        else:                                    # READY o PAUSED en la sesión
            self._state = RUNNING if self._running else PAUSED
        if self._state in FINAL_STATES:
            self._running = False
        report = self.session.report()
        summary = self._summary(report) if self._state in FINAL_STATES else ""
        return ExecutionEvent(self.session.take_output(), previous, self._state, report,
                              trace=trace, summary=summary)


def _display_name(path):
    if not path:
        return "sin título"
    return path.replace("\\", "/").rsplit("/", 1)[-1]
