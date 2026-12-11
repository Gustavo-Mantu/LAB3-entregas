"""
run_driver.py - Programa la ejecución LC-3 por tramos con un QTimer (fase 7, etapa 3.2b).

Toda la lógica está en ide/ui/execution.py (ExecutionController, sin Qt); acá solo se
decide CUÁNDO se ejecuta el próximo tramo:

    driver = RunDriver(controller, parent=ventana)
    driver.eventOccurred.connect(ventana.mostrar_evento)
    controller.start(...)
    driver.start()            # el primer tramo corre en la próxima vuelta del bucle Qt

Cada disparo del temporizador (intervalo 0) hace begin_work() + work() + end_work(): un
tramo acotado (CHUNK_SIZE instrucciones, unos milisegundos) en el hilo de la interfaz,
que entre tramos procesa sus eventos (clics, Detener, cierre de la ventana). El
temporizador se detiene en cuanto el controlador ya no necesita tramos: HALT, error,
límite, detención o espera de entrada.

Etapa 3.2d: pause(), resume() y step() también pasan por acá, así el temporizador tiene
un único dueño. step() ejecuta UNA instrucción y nunca arranca el temporizador.

RunDriver es solo para LC-3: la ejecución nativa no se puede dividir en tramos.

EJECUCIÓN NATIVA EN UN QThread (etapa 3.2e)
--------------------------------------------
NativeRunDriver ejecuta la sesión nativa completa en un hilo de trabajo:

    hilo de la interfaz                         hilo de trabajo (QThread)
    -------------------                         -------------------------
    start(): work = controller.begin_work()
             _NativeWorker(work) -> moveToThread
             thread.start()  ----------------->  worker.run(): work()
                                                 (ide.core.toolchains -> simulator;
                                                  nada de Qt GUI)
                                                 QThread.currentThread().quit()
                             <-----------------  worker.done(work)   [queued]
    _on_done(work): controller.end_work(work)
                    eventOccurred(event)

  - El worker recibe SOLO el trabajo (Work); nunca widgets ni la ventana. Work guarda
    cualquier excepción del simulador, y el worker emite `done` siempre (finally).
  - controller.end_work se llama en el hilo de la interfaz. Mientras el trabajo está
    en curso el controlador rechaza toda otra operación (`busy`): la sesión nunca se
    toca desde dos hilos.
  - Un resultado que no es el del trabajo en curso se descarta (identidad de Work).

No hay detención: el simulador nativo (simulator.runner.run_program) no permite
interrumpir una ejecución en curso. Termina sola por HALT, error o límite de
instrucciones. No se usa QThread.terminate() ni nada parecido.

REGISTRO DE HILOS
-----------------
Cada QThread vive en el registro del módulo (`native_threads()`) desde que arranca
hasta que su trabajo termina: así nunca se destruye un QThread en marcha, aunque la
ventana que lo pidió ya no exista. Al recibir `done`, el registro espera el fin del hilo
(ya está saliendo: work() terminó), lo quita y suelta las referencias; Qt libera el
QThread y el worker detenidos. Al salir de la aplicación (aboutToQuit) se espera a los
que queden, con un tiempo máximo (QUIT_WAIT_MS).
"""

import threading

from PySide6.QtCore import QCoreApplication, QObject, QThread, QTimer, Signal, Slot

from ide.core.toolchains import SessionError, UnsupportedOperation

__all__ = ["NativeRunDriver", "QUIT_WAIT_MS", "RunDriver", "native_threads",
           "wait_for_native_threads"]

# Espera máxima al salir de la aplicación. Una ejecución nativa con el límite por
# defecto (100 000 instrucciones) tarda menos de un segundo.
QUIT_WAIT_MS = 10_000


class RunDriver(QObject):
    """Temporizador que avanza la sesión LC-3 del controlador tramo a tramo."""

    eventOccurred = Signal(object)          # ide.ui.execution.ExecutionEvent

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.timer = QTimer(self)
        self.timer.setInterval(0)
        self.timer.timeout.connect(self._on_timeout)

    @property
    def active(self):
        """True mientras el temporizador está programando tramos."""
        return self.timer.isActive()

    def start(self):
        """Empieza (o retoma) los tramos si la sesión los necesita."""
        session = self.controller.session
        if session is None:
            raise SessionError("no hay una ejecución para programar")
        if not session.capabilities.pause:
            raise SessionError("la ejecución por tramos es solo para LC-3")
        if self.controller.needs_tick:
            self.timer.start()
        return self.active

    def _on_timeout(self):
        if not self.controller.needs_tick:
            self.timer.stop()
            return
        work = self.controller.begin_work()
        work()
        event = self.controller.end_work(work)
        if not self.controller.needs_tick:
            self.timer.stop()
        self.eventOccurred.emit(event)

    def pause(self):
        """Deja de programar tramos (entre dos tramos: nunca hay uno a medias). La CPU,
        la entrada pendiente y la salida quedan intactas."""
        self.timer.stop()
        event = self.controller.pause()
        self.eventOccurred.emit(event)
        return event

    def resume(self):
        """Vuelve a avanzar sola desde donde quedó. Si el programa espera entrada, los
        tramos se retoman al recibirla (start() después de feed)."""
        event = self.controller.resume()
        if self.controller.needs_tick:
            self.timer.start()
        self.eventOccurred.emit(event)
        return event

    def step(self):
        """Una sola instrucción, con la sesión pausada. No arranca el temporizador."""
        if self.timer.isActive():
            raise SessionError("pause la ejecución antes de avanzar paso a paso")
        event = self.controller.step()
        self.eventOccurred.emit(event)
        return event

    def stop(self):
        """Detiene los tramos y, si la sesión sigue activa, la termina (cooperativo:
        entre tramos nunca hay uno a medias). Devuelve el evento o None."""
        self.timer.stop()
        if not self.controller.active:
            return None
        event = self.controller.stop()
        self.eventOccurred.emit(event)
        return event

    def shutdown(self):
        """Al cerrar: frena el temporizador y termina la sesión sin emitir nada."""
        self.timer.stop()
        if self.controller.active and not self.controller.busy:
            self.controller.stop()


# ======================================================================
# Ejecución nativa en un QThread
# ======================================================================
class _NativeWorker(QObject):
    """Ejecuta UN trabajo nativo en el hilo al que se lo mueve. Sin padre (requisito de
    moveToThread) y sin referencias a la interfaz."""

    done = Signal(object)                   # el Work, ya terminado

    def __init__(self, work):
        super().__init__()
        self.work = work
        self.thread_ident = None            # hilo donde corrió (para verificarlo)

    @Slot()
    def run(self):
        self.thread_ident = threading.get_ident()
        try:
            self.work()                     # Work guarda las excepciones del simulador
        except BaseException as error:      # defensa: el worker nunca queda sin `done`
            if self.work.error is None:
                self.work.error = error
            self.work.done = True
        finally:
            # quit() solo marca el fin del bucle de eventos de ESTE hilo: el hilo termina
            # en cuanto run() vuelve, aunque la interfaz esté ocupada (sin depender de
            # ella no puede haber una espera circular con el registro).
            QThread.currentThread().quit()
            self.done.emit(self.work)


class _NativeThreadRegistry(QObject):
    """Hilos nativos en marcha. Vive en el hilo de la interfaz (se crea desde allí)."""

    def __init__(self):
        super().__init__()
        self._entries = []                  # [(thread, worker)]
        application = QCoreApplication.instance()
        if application is not None:
            application.aboutToQuit.connect(self.wait_all)

    def launch(self, worker):
        thread = QThread()
        thread.setObjectName("lab3c-nativo")
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.done.connect(self._on_done)  # queued: se procesa en la interfaz
        self._entries.append((thread, worker))
        thread.start()
        return thread

    def threads(self):
        return [thread for thread, _worker in self._entries]

    @Slot(object)
    def _on_done(self, work):
        for entry in list(self._entries):
            thread, worker = entry
            if worker.work is work:
                thread.wait()               # ya está saliendo: work() terminó
                self._entries.remove(entry)

    def wait_all(self, timeout_ms=QUIT_WAIT_MS):
        """Espera a los hilos en marcha (al salir). True si no queda ninguno."""
        for thread, _worker in list(self._entries):
            thread.wait(timeout_ms)
        self._entries = [(t, w) for t, w in self._entries if t.isRunning()]
        return not self._entries


_registry = None


def _native_registry():
    global _registry
    if _registry is None:
        _registry = _NativeThreadRegistry()
    return _registry


def native_threads():
    """QThreads de ejecuciones nativas que todavía no terminaron (o no se recogieron)."""
    return [] if _registry is None else _registry.threads()


def wait_for_native_threads(timeout_ms=QUIT_WAIT_MS):
    """Espera a que terminen las ejecuciones nativas en marcha. True si no queda ninguna."""
    return True if _registry is None else _registry.wait_all(timeout_ms)


class NativeRunDriver(QObject):
    """Ejecuta la sesión nativa del controlador en un QThread, sin bloquear la interfaz."""

    eventOccurred = Signal(object)          # ide.ui.execution.ExecutionEvent

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self._work = None
        self.worker = None                  # el del trabajo en curso (o el último)

    @property
    def active(self):
        """True mientras un trabajo nativo está en el hilo de trabajo."""
        return self._work is not None

    def start(self):
        """Arranca la ejecución nativa de la sesión activa en un hilo de trabajo."""
        session = self.controller.session
        if session is None:
            raise SessionError("no hay una ejecución para iniciar")
        if session.capabilities.pause:
            raise SessionError("NativeRunDriver es solo para la arquitectura nativa")
        if self._work is not None:
            raise SessionError("ya hay una ejecución nativa en curso")
        work = self.controller.begin_work()
        worker = _NativeWorker(work)
        worker.done.connect(self._on_done)  # queued: este driver vive en la interfaz
        self._work, self.worker = work, worker
        _native_registry().launch(worker)
        return work

    @Slot(object)
    def _on_done(self, work):
        if work is not self._work:          # no es el trabajo en curso: se descarta
            return
        self._work = None
        event = self.controller.end_work(work)
        self.eventOccurred.emit(event)

    def stop(self):
        """Una ejecución nativa en curso no se puede interrumpir."""
        if self._work is not None:
            raise UnsupportedOperation(
                "una ejecución nativa no se puede interrumpir: termina sola por HALT, "
                "error o límite de instrucciones")
        return None
