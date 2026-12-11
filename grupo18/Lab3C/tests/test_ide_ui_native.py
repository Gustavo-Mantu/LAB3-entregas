"""
Pruebas gráficas de la fase 7, etapa 3.2e: ejecución nativa en un QThread.

Para que sean deterministas, varias pruebas reemplazan NativeToolchain.run por una
«compuerta» que, en el hilo de trabajo, avisa que entró (threading.Event) y espera a que
la prueba la libere antes de ejecutar el simulador real. Así se verifica qué pasa en la
ventana MIENTRAS el trabajo está en curso, sin esperas arbitrarias.

Se ejecutan en modo offscreen con un FakePrompter y se omiten si PySide6 no está
instalado. Las esperas usan QtTestCase.wait_until (procesa eventos, con tiempo máximo).
"""

import threading
import time
import unittest
from unittest import mock

from ide.core import run as native_run
from ide.core.toolchains import toolchain_for
from tests._ide_qt_support import HAS_QT, FakePrompter, QtTestCase
from tests._ide_support import ProtectRepositoryFilesMixin

if HAS_QT:
    from PySide6.QtCore import QEvent, QTimer
    from PySide6.QtWidgets import QApplication

    from ide.core.toolchains import ERROR, HALTED, STEP_LIMIT, Architecture
    from ide.ui.bottom_panel import ERROR_MESSAGE, BottomPanel
    from ide.ui.execution import RUNNING
    from ide.ui.main_window import NATIVE_CLOSING_MESSAGE, MainWindow
    from ide.ui.run_driver import native_threads, wait_for_native_threads

NATIVE_HELLO = '.ORIG x3000\n    LEA R0, MSG\n    TRAP x22\n    HALT\nMSG: .STRINGZ "hola"\n.END\n'
NATIVE_ECHO = (".ORIG x3000\nLOOP:\n    TRAP x20\n    CMP R0, #-1\n    BRz FIN\n"
               "    TRAP x21\n    BRnzp LOOP\nFIN:\n    HALT\n.END\n")
NATIVE_ENDLESS = ".ORIG x3000\nL:  BRnzp L\n.END\n"
NATIVE_ODD_JUMP = ".ORIG x3000\n    LEA R1, #5\n    JMP R1\n    HALT\n.END\n"
NATIVE_BROKEN = ".ORIG x3000\n    ADD R0, R0\n    HALT\n.END\n"
LC3_HELLO = '.ORIG x3000\n        LEA R0 T\n        PUTS\n        HALT\nT .STRINGZ "hola"\n.END\n'

GATE_TIMEOUT = 30.0          # si una prueba olvidara liberar, el trabajo falla (no cuelga)


def expected_native(text, input_text=""):
    """Resultado de referencia: ide.core.run.run_build (validado contra la terminal)."""
    build = toolchain_for(Architecture.NATIVE).build(text).original
    return native_run.run_build(build, input_text).result


class Gate:
    """Reemplazo de NativeToolchain.run que se detiene en el hilo de trabajo."""

    def __init__(self, original):
        self.original = original
        self.entered = threading.Event()
        self.release = threading.Event()
        self.thread_ident = None
        self.calls = 0

    def __call__(self, *args, **kwargs):
        self.calls += 1
        self.thread_ident = threading.get_ident()
        self.entered.set()
        if not self.release.wait(GATE_TIMEOUT):
            raise RuntimeError("la prueba no liberó la ejecución")
        return self.original(*args, **kwargs)


class NativeWindowTestCase(ProtectRepositoryFilesMixin, QtTestCase):

    def setUp(self):
        super().setUp()
        self.prompter = FakePrompter()
        self.window = self.dispose(MainWindow(project_root=self.tmp, prompter=self.prompter))
        self.addCleanup(self.wait_no_native_threads)
        self.addCleanup(self.window.shutdown_execution)
        self.panel = self.window.bottom_panel
        self.execution = self.window.execution
        self.toolchain = self.window.assembly.toolchain(Architecture.NATIVE)
        self.window.set_architecture(Architecture.NATIVE)

    # --- ayudas -------------------------------------------------------------
    def wait_no_native_threads(self):
        self.wait_until(lambda: not native_threads(), timeout=GATE_TIMEOUT)

    def hold(self):
        """Retiene la próxima ejecución nativa en el hilo de trabajo hasta release."""
        gate = Gate(self.toolchain.run)
        patcher = mock.patch.object(self.toolchain, "run", gate)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(gate.release.set)            # nunca queda un hilo esperando
        return gate

    def open(self, name, text):
        editor = self.window.tabs.open_file(self.write_text(name, text))
        self.assertIsNotNone(editor)
        return editor

    def start(self, text, name="p.asm"):
        editor = self.open(name, text)
        started = self.window.run_current()
        self.assertTrue(started.ok)
        return editor

    def wait_entered(self, gate):
        self.wait_until(gate.entered.is_set, timeout=GATE_TIMEOUT)

    def wait_finished(self):
        self.wait_until(lambda: not self.execution.active and not native_threads(),
                        timeout=GATE_TIMEOUT)

    def console_text(self):
        return self.panel.console.toPlainText()

    def kind_at(self, text):
        document = self.panel.console.document()
        found = document.find(text)
        self.assertFalse(found.isNull(), text)
        cursor = self.panel.console.textCursor()
        cursor.setPosition(found.selectionStart() + 1)
        return BottomPanel.kind_of(cursor.charFormat())

    def assert_idle(self):
        self.assertFalse(self.window.native_running)
        self.assertFalse(self.execution.active)
        self.assertTrue(self.window.run_action.isEnabled())
        self.assertTrue(self.window.run_with_input_action.isEnabled())
        self.assertFalse(self.window.stop_action.isEnabled())
        self.assertTrue(self.window.architecture_combo.isEnabled())
        self.assertFalse(self.panel.input_enabled)


# ======================================================================
# Hilo de trabajo
# ======================================================================
class TestThread(NativeWindowTestCase):

    def test_runs_outside_the_gui_thread(self):
        gate = self.hold()
        self.start(NATIVE_HELLO)
        self.wait_entered(gate)
        main = threading.get_ident()
        self.assertNotEqual(gate.thread_ident, main)
        worker = self.window.native_driver.worker
        self.assertEqual(worker.thread_ident, gate.thread_ident)
        threads = native_threads()
        self.assertEqual(len(threads), 1)
        self.assertTrue(threads[0].isRunning())
        self.assertIsNot(threads[0], QApplication.instance().thread())
        self.assertIs(worker.thread(), threads[0])
        gate.release.set()
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(gate.calls, 1)

    def test_starting_does_not_block(self):
        gate = self.hold()
        begin = time.monotonic()
        self.start(NATIVE_HELLO)                     # la compuerta está cerrada
        self.assertLess(time.monotonic() - begin, 2.0)
        self.assertEqual(self.execution.state, RUNNING)
        self.assertTrue(self.window.native_running)
        self.assertFalse(self.window.run_timer_active)            # no es el QTimer LC-3
        gate.release.set()
        self.wait_finished()

    def test_the_window_processes_events_while_the_worker_runs(self):
        gate = self.hold()
        self.start(NATIVE_HELLO, "a.asm")
        self.wait_entered(gate)
        fired = []
        QTimer.singleShot(0, lambda: fired.append(True))
        self.wait_until(lambda: fired)                            # el bucle de eventos gira
        other = self.open("b.asm", NATIVE_HELLO)                  # abrir, ensamblar, cambiar
        result = self.window.assemble_current()
        self.assertTrue(result.ok)
        self.assertIs(self.window.tabs.current_editor(), other)
        self.assertTrue(self.window.native_running)               # sigue en el hilo
        self.assertEqual(self.execution.state, RUNNING)
        gate.release.set()
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)

    def test_the_registry_is_cleaned(self):
        for _ in range(3):
            self.start(NATIVE_HELLO)
            self.assertEqual(len(native_threads()), 1)
            self.wait_finished()
            self.assertEqual(native_threads(), [])
        self.assertTrue(wait_for_native_threads(0))

    def test_waiting_for_threads_is_bounded(self):
        gate = self.hold()
        self.start(NATIVE_HELLO)
        self.wait_entered(gate)
        self.assertFalse(wait_for_native_threads(50))             # sigue: no espera de más
        gate.release.set()
        self.assertTrue(wait_for_native_threads(int(GATE_TIMEOUT * 1000)))
        self.wait_finished()


# ======================================================================
# Resultados
# ======================================================================
class TestResults(NativeWindowTestCase):

    def test_output_once_and_equal_to_the_terminal(self):
        expected = expected_native(NATIVE_HELLO)
        self.start(NATIVE_HELLO)
        self.wait_finished()
        report = self.execution.report()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(report.output, expected.output)
        self.assertEqual(report.instruction_count, expected.instruction_count)
        self.assertEqual(report.pc, expected.pc)
        self.assertEqual(report.registers, tuple(expected.registers))
        text = self.console_text()
        self.assertIn("=== Ejecución de p.asm · Nativo (Lab3C) ===\nhola\n--- Finalizado (HALT)",
                      text)
        self.assertEqual(text.count("hola"), 1)
        self.assertEqual(text.count("Finalizado (HALT)"), 1)

    def test_summary(self):
        expected = expected_native(NATIVE_HELLO)
        self.start(NATIVE_HELLO)
        self.wait_finished()
        text = self.console_text()
        self.assertIn(f"Instrucciones ejecutadas: {expected.instruction_count}", text)
        self.assertIn(f"PC: x{expected.pc:04X}", text)
        self.assertIn("Finalizado (HALT)", self.window.execution_label.text())
        self.assertIn("Nativo (Lab3C)", self.window.execution_label.text())
        self.assert_idle()

    def test_instruction_limit(self):
        self.start(NATIVE_ENDLESS)
        self.wait_finished()
        self.assertEqual(self.execution.state, STEP_LIMIT)
        self.assertEqual(self.execution.report().instruction_count,
                         native_run.DEFAULT_MAX_STEPS)
        self.assertIn("Límite de instrucciones alcanzado", self.console_text())
        self.assertEqual(self.kind_at("Límite de instrucciones alcanzado"), ERROR_MESSAGE)
        self.assert_idle()

    def test_simulator_error(self):
        expected = expected_native(NATIVE_ODD_JUMP)
        self.start(NATIVE_ODD_JUMP)
        self.wait_finished()
        self.assertEqual(self.execution.state, ERROR)
        self.assertIn(expected.error_type, self.console_text())
        self.assertIn("Error de ejecución", self.window.execution_label.text())
        self.assert_idle()

    def test_unexpected_worker_exception(self):
        with mock.patch.object(self.toolchain, "run", side_effect=RuntimeError("defecto")):
            self.start(NATIVE_HELLO)
            self.wait_finished()
        self.assertEqual(self.execution.state, ERROR)
        self.assertIn("Fallo interno del IDE: RuntimeError: defecto", self.console_text())
        self.assertEqual(native_threads(), [])
        self.assert_idle()
        self.assertTrue(self.window.run_current().ok)              # se puede volver a ejecutar
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)

    def test_assembly_failure_does_not_start_a_thread(self):
        self.open("p.asm", NATIVE_BROKEN)
        started = self.window.run_current()
        self.assertFalse(started.ok)
        self.assertEqual(native_threads(), [])
        self.assertEqual(self.panel.problems.rowCount(), 1)
        self.assert_idle()

    def test_runs_the_current_text(self):
        editor = self.open("p.asm", NATIVE_ENDLESS)
        editor.selectAll()
        editor.insertPlainText(NATIVE_HELLO)
        self.assertTrue(self.window.run_current().ok)
        self.wait_finished()
        self.assertEqual(self.execution.report().output, "hola")
        self.assertTrue(editor.modified)


# ======================================================================
# Acciones durante la ejecución
# ======================================================================
class TestActionsWhileRunning(NativeWindowTestCase):

    def test_stop_is_disabled_and_is_not_a_cancellation(self):
        gate = self.hold()
        self.start(NATIVE_HELLO)
        self.wait_entered(gate)
        self.assertFalse(self.window.stop_action.isEnabled())
        self.assertIn("no se puede interrumpir", self.window.stop_action.toolTip())
        self.assertIsNone(self.window.stop_execution())
        self.assertIn("no se puede interrumpir", self.window.statusBar().currentMessage())
        self.assertEqual(self.execution.state, RUNNING)           # no se finge detenida
        self.assertTrue(self.window.native_running)
        gate.release.set()
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)            # terminó sola
        self.assertNotIn("Detenido por el usuario", self.console_text())

    def test_no_second_execution(self):
        gate = self.hold()
        self.start(NATIVE_HELLO, "a.asm")
        self.wait_entered(gate)
        session = self.execution.session
        self.open("b.asm", NATIVE_HELLO)
        self.assertFalse(self.window.run_action.isEnabled())
        self.assertFalse(self.window.run_with_input_action.isEnabled())
        self.assertIsNone(self.window.run_current())
        self.assertIsNone(self.window.run_with_input_current())
        self.assertIs(self.execution.session, session)
        self.assertEqual(len(native_threads()), 1)
        self.assertEqual(gate.calls, 1)
        self.assertEqual(self.prompter.calls, [])                 # ni se pidió entrada
        gate.release.set()
        self.wait_finished()

    def test_lc3_capabilities_stay_disabled(self):
        gate = self.hold()
        self.start(NATIVE_ECHO)
        self.wait_entered(gate)
        window = self.window
        for action in (window.step_action, window.pause_action, window.resume_action,
                       window.run_action, window.run_with_input_action, window.stop_action):
            self.assertFalse(action.isEnabled(), action.text())
            self.assertTrue(action.toolTip(), action.text())       # explica por qué
        self.assertIn("paso a paso", window.step_action.toolTip())
        self.assertFalse(window.architecture_combo.isEnabled())
        self.assertIn("ejecución nativa", window.architecture_combo.toolTip())
        self.assertFalse(self.panel.input_enabled)
        self.assertIsNone(window.step_current())
        self.assertIsNone(window.pause_execution())
        self.assertIsNone(window.resume_execution())
        self.assertIsNone(window.send_input("x"))
        gate.release.set()
        self.wait_finished()
        self.assertFalse(self.panel.input_enabled)
        for action in (window.step_action, window.pause_action, window.resume_action):
            self.assertFalse(action.isEnabled())                   # tampoco después
        self.assert_idle()

    def test_selector_is_enabled_again_after_running(self):
        gate = self.hold()
        self.start(NATIVE_HELLO)
        self.wait_entered(gate)
        self.assertFalse(self.window.architecture_combo.isEnabled())
        gate.release.set()
        self.wait_finished()
        self.assertTrue(self.window.architecture_combo.isEnabled())


# ======================================================================
# Ejecutar con entrada…
# ======================================================================
class TestRunWithInput(NativeWindowTestCase):

    def test_exact_text(self):
        text = "abc\n  x y \n"
        expected = expected_native(NATIVE_ECHO, text)
        self.open("n.asm", NATIVE_ECHO)
        self.prompter.program_inputs.append(text)
        started = self.window.run_with_input_current()
        self.assertTrue(started.ok)
        self.assertEqual(self.prompter.calls, [("program_input", "n.asm")])
        self.wait_finished()
        self.assertEqual(self.execution.report().output, expected.output)
        self.assertEqual(self.execution.report().output, text)    # eco exacto
        self.assertIn(f"Entrada inicial: {len(text)} carácter(es)", self.console_text())

    def test_the_menu_action(self):
        self.open("n.asm", NATIVE_ECHO)
        self.prompter.program_inputs.append("z")
        self.window.run_with_input_action.trigger()
        self.wait_finished()
        self.assertEqual(self.execution.report().output, "z")

    def test_cancel_does_not_run(self):
        self.open("n.asm", NATIVE_ECHO)
        self.prompter.program_inputs.append(None)
        self.assertIsNone(self.window.run_with_input_current())
        self.assertIsNone(self.execution.session)
        self.assertEqual(native_threads(), [])
        self.assertNotIn("=== Ejecución", self.console_text())
        self.assertIsNone(self.window.tabs.current_editor().build_result)
        self.assert_idle()

    def test_f5_runs_with_empty_input(self):
        self.open("n.asm", NATIVE_ECHO)
        self.window.run_action.trigger()
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "")      # GETC recibió xFFFF
        self.assertEqual(self.prompter.calls, [])

    def test_not_available_for_lc3(self):
        self.window.set_architecture(Architecture.LC3)
        self.open("p.asm", LC3_HELLO)
        self.assertFalse(self.window.run_with_input_action.isEnabled())
        self.assertIn("LC-3", self.window.run_with_input_action.toolTip())
        self.assertIsNone(self.window.run_with_input_current())
        self.assertEqual(self.prompter.calls, [])
        self.assertIsNone(self.execution.session)


# ======================================================================
# Documentos cerrados y sesiones antiguas
# ======================================================================
class TestStaleResults(NativeWindowTestCase):

    def test_closing_the_document_during_the_run(self):
        other = self.open("b.asm", NATIVE_HELLO)
        gate = self.hold()
        self.start(NATIVE_HELLO, "a.asm")
        self.wait_entered(gate)
        self.assertTrue(self.window.tabs.close_current())          # cierra a.asm
        self.process_events()
        self.assertTrue(self.window.native_running)                # sigue hasta terminar
        self.assertIn("Se cerró a.asm", self.console_text())
        self.assertIsNone(self.window._owner_link)
        gate.release.set()
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertIn("=== Ejecución de a.asm · Nativo (Lab3C) === (documento cerrado)\nhola",
                      self.console_text())
        self.assertEqual(self.console_text().count("hola"), 1)
        self.assertIs(self.window.tabs.current_editor(), other)    # la otra pestaña, intacta
        self.assertIsNone(other.build_result)
        self.assertEqual(other.text(), NATIVE_HELLO)
        self.assertFalse(other.modified)

    def test_result_under_its_header_when_the_console_changed(self):
        gate = self.hold()
        self.start(NATIVE_HELLO, "a.asm")
        self.wait_entered(gate)
        self.open("b.asm", NATIVE_HELLO)
        self.window.assemble_current()                             # escribe en la consola
        gate.release.set()
        self.wait_finished()
        text = self.console_text()
        self.assertEqual(text.count("=== Ejecución de a.asm · Nativo (Lab3C) ==="), 2)
        self.assertIn("=== Ejecución de a.asm · Nativo (Lab3C) ===\nhola", text)
        self.assertNotIn("(documento cerrado)", text)

    def test_an_old_result_is_not_applied_to_a_new_session(self):
        self.start(NATIVE_HELLO, "a.asm")
        self.wait_finished()
        old_work = self.window.native_driver.worker.work
        gate = self.hold()
        self.start(NATIVE_ECHO, "b.asm")
        self.wait_entered(gate)
        new_session = self.execution.session
        before = self.console_text()
        self.window.native_driver._on_done(old_work)               # resultado viejo
        self.assertEqual(self.console_text(), before)               # no se mostró nada
        self.assertIs(self.execution.session, new_session)
        self.assertEqual(self.execution.state, RUNNING)
        self.assertTrue(self.window.native_running)
        gate.release.set()
        self.wait_finished()
        self.assertEqual(self.execution.document_name, "b.asm")
        self.assertEqual(self.execution.state, HALTED)


# ======================================================================
# Cierre de la ventana
# ======================================================================
class TestWindowClose(NativeWindowTestCase):

    def test_close_is_postponed_without_blocking(self):
        gate = self.hold()
        self.window.show()
        self.start(NATIVE_HELLO)
        self.wait_entered(gate)
        begin = time.monotonic()
        self.assertFalse(self.window.close())                      # pospuesto
        self.assertLess(time.monotonic() - begin, 1.0)             # sin esperar al hilo
        self.assertTrue(self.window.isVisible())
        self.assertIn(NATIVE_CLOSING_MESSAGE, self.window.statusBar().currentMessage())
        fired = []
        QTimer.singleShot(0, lambda: fired.append(True))
        self.wait_until(lambda: fired)                             # la interfaz responde
        self.assertTrue(self.window.native_running)
        gate.release.set()
        self.wait_until(lambda: not self.window.isVisible(), timeout=GATE_TIMEOUT)
        self.assertEqual(self.execution.state, HALTED)
        self.assertIn("hola", self.console_text())                 # el resultado llegó
        self.assertEqual(native_threads(), [])

    def test_postponed_close_does_not_ask_again(self):
        from ide.ui.prompts import DISCARD
        gate = self.hold()
        editor = self.start(NATIVE_HELLO)
        editor.insertPlainText("; cambio\n")                       # sin guardar
        self.window.show()
        self.wait_entered(gate)
        self.prompter.unsaved_answers.append(DISCARD)
        self.assertFalse(self.window.close())
        gate.release.set()
        self.wait_until(lambda: not self.window.isVisible(), timeout=GATE_TIMEOUT)
        self.assertEqual([c for c in self.prompter.calls if c[0] == "unsaved"],
                         [("unsaved", "p.asm")])                   # una sola vez

    def test_cancelled_close_is_not_postponed(self):
        from ide.ui.prompts import CANCEL
        gate = self.hold()
        editor = self.start(NATIVE_HELLO)
        editor.insertPlainText("; cambio\n")
        self.window.show()
        self.wait_entered(gate)
        self.prompter.unsaved_answers.append(CANCEL)
        self.assertFalse(self.window.close())
        gate.release.set()
        self.wait_finished()
        self.process_events()
        self.assertTrue(self.window.isVisible())                   # no se cerró después

    def test_closing_without_a_native_run_is_immediate(self):
        self.open("p.asm", NATIVE_HELLO)
        self.window.show()
        self.assertTrue(self.window.close())
        self.assertEqual(native_threads(), [])

    def test_destroying_the_window_leaves_no_thread(self):
        prompter = FakePrompter()
        window = MainWindow(project_root=self.tmp, prompter=prompter)
        window.set_architecture(Architecture.NATIVE)
        toolchain = window.assembly.toolchain(Architecture.NATIVE)
        gate = Gate(toolchain.run)
        self.addCleanup(gate.release.set)
        with mock.patch.object(toolchain, "run", gate):
            window.tabs.open_file(self.write_text("p.asm", NATIVE_HELLO))
            self.assertTrue(window.run_current().ok)
            self.wait_entered(gate)
            thread = native_threads()[0]
            window.hide()
            window.deleteLater()
            QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            self.process_events()
            self.assertTrue(thread.isRunning())                    # no se destruyó en marcha
            gate.release.set()
            self.wait_no_native_threads()
        self.assertFalse(thread.isRunning())


# ======================================================================
# LC-3 sin cambios
# ======================================================================
class TestLC3Unchanged(NativeWindowTestCase):

    def test_lc3_still_uses_the_timer(self):
        self.window.set_architecture(Architecture.LC3)
        self.open("p.asm", LC3_HELLO)
        self.assertTrue(self.window.run_current().ok)
        self.assertTrue(self.window.run_timer_active)
        self.assertFalse(self.window.native_running)
        self.assertEqual(native_threads(), [])
        self.assertTrue(self.window.architecture_combo.isEnabled())  # como antes
        self.wait_until(lambda: not self.execution.active)
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "hola")
        self.assertEqual(native_threads(), [])


if __name__ == "__main__":
    unittest.main()
