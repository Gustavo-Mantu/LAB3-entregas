"""
Pruebas gráficas de la fase 7, etapa 3.2d: «Paso» (F10), «Pausar» (F6) y «Continuar»
(F5) para LC-3 en la ventana principal.

  - Paso sin ejecución activa reensambla y crea la sesión PAUSADA sin ejecutar nada;
    cada Paso siguiente ejecuta exactamente una instrucción y no arranca el temporizador.
  - Pausar frena los tramos sin perder CPU, memoria, entrada ni salida; Continuar los
    retoma en la misma sesión.
  - Recibir entrada con la sesión pausada NO la reanuda.
  - La traza del paso va a la etiqueta «Último paso», nunca a la Consola.

Se ejecutan en modo offscreen con un FakePrompter y se omiten si PySide6 no está
instalado. Las esperas usan QtTestCase.wait_until (con tiempo máximo).
"""

import unittest
from unittest import mock

from tests._ide_qt_support import HAS_QT, FakePrompter, QtTestCase
from tests._ide_support import ProtectRepositoryFilesMixin

if HAS_QT:
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from ide.core.toolchains import (
        ERROR,
        HALTED,
        PAUSED,
        STEP_LIMIT,
        STOPPED,
        WAITING_INPUT,
        Architecture,
    )
    from ide.ui.execution import RUNNING
    from ide.ui.main_window import MainWindow

LC3_HELLO = '.ORIG x3000\n        LEA R0 T\n        PUTS\n        HALT\nT .STRINGZ "hola"\n.END\n'
LC3_COUNT = ".ORIG x3000\n        AND R1 R1 #0\n        ADD R1 R1 #1\n        ADD R1 R1 #1\n        HALT\n.END\n"
LC3_OUT2 = ".ORIG x3000\n        LD R0 C\n        OUT\n        OUT\n        HALT\nC .FILL x2A\n.END\n"
LC3_RESERVED = ".ORIG x3000\n        ADD R0 R0 #1\n        .FILL xD000\n.END\n"
LC3_ENDLESS = ".ORIG x3000\nB BR B\n.END\n"
LC3_ECHO2 = ".ORIG x3000\n        GETC\n        OUT\n        GETC\n        OUT\n        HALT\n.END\n"
LC3_BROKEN = ".ORIG x3000\n        ADD R0 R0\n        HALT\n.END\n"
# Contador en memoria: V (x3004) aumenta en cada vuelta, para siempre.
LC3_COUNTER = (".ORIG x3000\nL       LD R1 V\n        ADD R1 R1 #1\n        ST R1 V\n"
               "        BRnzp L\nV .FILL #0\n.END\n")
COUNTER_ADDRESS = 0x3004
# 300 asteriscos con un bucle.
LC3_STARS = (".ORIG x3000\n        LD R1 N\n        LD R0 C\nL       OUT\n        ADD R1 R1 #-1\n"
             "        BRp L\n        HALT\nN .FILL #300\nC .FILL x2A\n.END\n")
NATIVE_HELLO = '.ORIG x3000\n    LEA R0, MSG\n    TRAP x22\n    HALT\nMSG: .STRINGZ "hola"\n.END\n'


class DebugWindowTestCase(ProtectRepositoryFilesMixin, QtTestCase):

    def setUp(self):
        super().setUp()
        self.prompter = FakePrompter()
        self.window = self.dispose(MainWindow(project_root=self.tmp, prompter=self.prompter))
        self.addCleanup(self.window.shutdown_execution)
        self.panel = self.window.bottom_panel
        self.execution = self.window.execution
        self.window.set_architecture(Architecture.LC3)

    def open(self, name, text):
        editor = self.window.tabs.open_file(self.write_text(name, text))
        self.assertIsNotNone(editor)
        return editor

    def start_paused(self, text, name="p.asm"):
        editor = self.open(name, text)
        started = self.window.step_current()
        self.assertTrue(started.ok)
        return editor

    def run_program(self, text, name="p.asm"):
        editor = self.open(name, text)
        self.assertTrue(self.window.run_current().ok)
        return editor

    def count(self):
        return self.execution.report().instruction_count

    def memory(self, address):
        return self.execution.session.cpu.memory.read(address)

    def wait_finished(self):
        self.wait_until(lambda: not self.execution.active, timeout=20.0)

    def console_text(self):
        return self.panel.console.toPlainText()

    def enabled(self):
        window = self.window
        names = {"run": window.run_action, "stop": window.stop_action,
                 "step": window.step_action, "pause": window.pause_action,
                 "resume": window.resume_action}
        return {name for name, action in names.items() if action.isEnabled()}


# ======================================================================
# Acciones y atajos
# ======================================================================
class TestActions(DebugWindowTestCase):

    def test_menu_toolbar_and_shortcuts(self):
        self.assertEqual(self.window.step_action.shortcut().toString(), "F10")
        self.assertEqual(self.window.pause_action.shortcut().toString(), "F6")
        self.assertEqual(self.window.resume_action.shortcut().toString(), "F5")
        self.assertEqual(self.window.run_action.shortcut().toString(), "F5")
        menu = next(a.menu() for a in self.window.menuBar().actions()
                    if a.text().replace("&", "") == "Programa")
        for action in (self.window.step_action, self.window.pause_action,
                       self.window.resume_action):
            self.assertIn(action, menu.actions())

    def test_enabled_states(self):
        self.assertEqual(self.enabled(), set())                       # sin documento
        self.open("p.asm", LC3_ENDLESS)
        self.assertEqual(self.enabled(), {"run", "step"})
        self.window.run_current()
        self.assertEqual(self.enabled(), {"stop", "pause"})            # ejecutando
        self.window.pause_execution()
        self.assertEqual(self.enabled(), {"stop", "step", "resume"})   # pausado
        self.window.resume_execution()
        self.assertEqual(self.enabled(), {"stop", "pause"})
        self.window.stop_execution()
        self.assertEqual(self.enabled(), {"run", "step"})

    def test_f5_runs_without_a_session_and_continues_a_paused_one(self):
        """Ejecutar y Continuar comparten F5 pero nunca están habilitadas a la vez."""
        self.open("p.asm", LC3_ENDLESS)
        self.assertTrue(self.window.run_action.isEnabled())
        self.assertFalse(self.window.resume_action.isEnabled())
        self.window.step_current()                                     # sesión pausada
        self.assertFalse(self.window.run_action.isEnabled())
        self.assertTrue(self.window.resume_action.isEnabled())

    def test_f5_key(self):
        self.open("p.asm", LC3_ENDLESS)
        self.window.show()
        self.window.activateWindow()
        for _ in range(20):
            if self.window.isActiveWindow():
                break
            self.process_events()
        if not self.window.isActiveWindow():
            self.skipTest("la plataforma de pruebas no activó la ventana (atajos)")
        session = None
        QTest.keyClick(self.window, Qt.Key.Key_F10)                    # inicia pausado
        self.process_events()
        self.assertEqual(self.execution.state, PAUSED)
        session = self.execution.session
        QTest.keyClick(self.window, Qt.Key.Key_F5)                     # continúa
        self.process_events()
        self.assertIs(self.execution.session, session)                 # la misma sesión
        self.assertEqual(self.execution.state, RUNNING)
        QTest.keyClick(self.window, Qt.Key.Key_F6)                     # pausa
        self.process_events()
        self.assertEqual(self.execution.state, PAUSED)
        self.window.stop_execution()
        QTest.keyClick(self.window, Qt.Key.Key_F5)                     # ejecuta de nuevo
        self.process_events()
        self.assertIsNot(self.execution.session, session)
        self.window.stop_execution()


# ======================================================================
# Paso a paso
# ======================================================================
class TestStep(DebugWindowTestCase):

    def test_first_step_starts_paused_without_executing(self):
        editor = self.start_paused(LC3_COUNT)
        self.assertEqual(self.execution.state, PAUSED)
        self.assertEqual(self.count(), 0)
        self.assertFalse(self.window.run_timer_active)
        self.assertEqual(editor.cursor_position(), (2, 1))             # primera instrucción
        self.assertIn("Listo para el primer paso: x3000 (p.asm:2)",
                      self.window.step_label.text())
        self.assertIn("=== Ejecución de p.asm · LC-3 ===", self.console_text())
        for _ in range(5):
            self.process_events()
        self.assertEqual(self.count(), 0)                              # nada automático

    def test_one_step_is_one_instruction(self):
        editor = self.start_paused(LC3_COUNT)
        event = self.window.step_current()
        self.assertEqual(self.count(), 1)
        self.assertEqual(event.report.pc, 0x3001)
        self.assertFalse(self.window.run_timer_active)
        for _ in range(5):
            self.process_events()
        self.assertEqual(self.count(), 1)                              # no hubo un segundo
        self.assertEqual(editor.cursor_position(), (3, 1))
        label = self.window.step_label.text()
        self.assertTrue(label.startswith("Último paso: [instrucción 1] x3000 (p.asm:2)"), label)
        self.assertIn("CC=Z", label)
        self.assertNotIn("[instrucción", self.console_text())         # la traza no va ahí

    def test_two_steps_two_instructions_without_duplicated_output(self):
        self.start_paused(LC3_OUT2)
        self.window.step_current()                                     # LD
        self.window.step_current()                                     # OUT
        self.assertEqual(self.count(), 2)
        self.assertEqual(self.execution.report().output, "*")
        self.window.step_current()                                     # OUT
        self.assertEqual(self.count(), 3)
        self.assertEqual(self.execution.report().output, "**")
        self.assertEqual(self.console_text().count("*"), 2)

    def test_halt_by_steps(self):
        self.start_paused(LC3_COUNT)
        for _ in range(4):
            event = self.window.step_current()
        self.assertEqual(event.state, HALTED)
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().registers[1], 2)
        self.assertIn("Finalizado (HALT)", self.console_text())
        self.assertIn("[instrucción 4]", self.window.step_label.text())
        self.assertEqual(self.enabled(), {"run", "step"})
        self.assertIsNone(self.window._owner_link)

    def test_error_by_steps(self):
        self.start_paused(LC3_RESERVED)
        self.window.step_current()
        event = self.window.step_current()
        self.assertEqual(event.state, ERROR)
        self.assertIn("Error de ejecución", self.console_text())
        self.assertIn("[sin avanzar] x3001", self.window.step_label.text())
        self.assertFalse(self.window.run_timer_active)

    def test_limit_by_steps(self):
        self.open("p.asm", LC3_ENDLESS)
        toolchain = self.window.assembly.toolchain(Architecture.LC3)
        with mock.patch.object(toolchain, "default_max_steps", 2):
            self.window.step_current()
        self.window.step_current()
        event = self.window.step_current()
        self.assertEqual(event.state, STEP_LIMIT)
        self.assertEqual(self.count(), 2)
        self.assertIn("Límite de instrucciones alcanzado", self.console_text())

    def test_cannot_step_while_running(self):
        self.run_program(LC3_ENDLESS)
        self.assertFalse(self.window.step_action.isEnabled())
        session = self.execution.session
        self.assertIsNone(self.window.step_current())
        self.assertIs(self.execution.session, session)
        self.assertEqual(self.execution.state, RUNNING)
        self.window.stop_execution()

    def test_step_into_input_waits_without_advancing(self):
        self.start_paused(LC3_ECHO2)
        event = self.window.step_current()                             # GETC sin entrada
        self.assertEqual(event.state, WAITING_INPUT)
        self.assertEqual(self.count(), 0)
        self.assertIn("[sin avanzar]", self.window.step_label.text())
        self.assertTrue(self.panel.input_enabled)
        self.assertFalse(self.window.step_action.isEnabled())          # primero, la entrada
        self.assertIsNone(self.window.step_current())

    def test_step_from_a_broken_program_does_not_start(self):
        self.open("p.asm", LC3_BROKEN)
        started = self.window.step_current()
        self.assertFalse(started.ok)
        self.assertIsNone(self.execution.session)
        self.assertEqual(self.panel.problems.rowCount(), 1)

    def test_cursor_only_moves_in_the_active_document(self):
        running = self.start_paused(LC3_COUNT, "a.asm")
        other = self.open("b.asm", LC3_HELLO)
        other.go_to_line(1)
        self.window.step_current()
        self.assertEqual(other.cursor_position(), (1, 1))              # no se tocó
        self.window.tabs.setCurrentWidget(running)
        self.window.step_current()
        self.assertEqual(running.cursor_position(), (4, 1))


# ======================================================================
# Pausar y continuar
# ======================================================================
class TestPauseResume(DebugWindowTestCase):

    def test_pause_stops_the_timer_and_keeps_the_state(self):
        self.run_program(LC3_COUNTER)
        self.wait_until(lambda: self.count() > 0)
        event = self.window.pause_execution()
        self.assertEqual(event.state, PAUSED)
        self.assertFalse(self.window.run_timer_active)
        count, registers = self.count(), self.execution.report().registers
        value = self.memory(COUNTER_ADDRESS)
        self.assertGreater(value, 0)
        for _ in range(10):
            self.process_events()
        self.assertEqual(self.count(), count)
        self.assertEqual(self.execution.report().registers, registers)
        self.assertEqual(self.memory(COUNTER_ADDRESS), value)
        self.assertIn("Pausado", self.window.execution_label.text())
        self.window.stop_execution()

    def test_resume_reactivates_the_timer_in_the_same_session(self):
        self.run_program(LC3_COUNTER)
        self.wait_until(lambda: self.count() > 0)
        session = self.execution.session
        self.window.pause_execution()
        value = self.memory(COUNTER_ADDRESS)
        event = self.window.resume_execution()
        self.assertEqual(event.state, RUNNING)
        self.assertTrue(self.window.run_timer_active)
        self.assertIs(self.execution.session, session)                 # ni sesión nueva
        self.wait_until(lambda: self.memory(COUNTER_ADDRESS) != value)  # sigue contando
        self.window.stop_execution()

    def test_pause_and_resume_do_not_duplicate_output(self):
        self.execution.chunk_size = 13
        self.run_program(LC3_STARS)
        while self.execution.active:
            self.wait_until(lambda: self.count() > 0)
            if self.execution.active and self.execution.state == RUNNING:
                self.window.pause_execution()
                self.window.step_current()
                if self.execution.active:
                    self.window.resume_execution()
            self.process_events()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "*" * 300)
        self.assertEqual(self.console_text().count("*"), 300)

    def test_cannot_pause_or_resume_a_finished_session(self):
        self.run_program(LC3_HELLO)
        self.wait_finished()
        self.assertFalse(self.window.pause_action.isEnabled())
        self.assertFalse(self.window.resume_action.isEnabled())
        self.assertIsNone(self.window.pause_execution())
        self.assertIsNone(self.window.resume_execution())
        self.assertEqual(self.execution.state, HALTED)

    def test_pause_before_any_session(self):
        self.open("p.asm", LC3_HELLO)
        self.assertIsNone(self.window.pause_execution())
        self.assertIsNone(self.window.resume_execution())
        self.assertIsNone(self.execution.session)

    def test_continue_after_stepping(self):
        self.start_paused(LC3_HELLO)
        self.window.step_current()
        self.window.resume_execution()
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "hola")


# ======================================================================
# Entrada interactiva (3.2c) con pausa
# ======================================================================
class TestInputWithPause(DebugWindowTestCase):

    def send(self, text):
        self.panel.input_field.setText(text)
        self.panel.input_field.returnPressed.emit()

    def test_input_while_running_resumes_as_before(self):
        self.run_program(LC3_ECHO2)
        self.wait_until(lambda: self.execution.state == WAITING_INPUT)
        self.assertFalse(self.window.run_timer_active)                 # WAITING_INPUT
        self.send("x")
        self.assertEqual(self.execution.state, RUNNING)
        self.assertTrue(self.window.run_timer_active)
        self.wait_until(lambda: self.execution.state == WAITING_INPUT)
        self.send("y")
        self.wait_finished()
        self.assertEqual(self.execution.report().output, "xy")

    def test_input_while_paused_does_not_resume(self):
        self.start_paused(LC3_ECHO2)
        self.window.step_current()                                     # espera entrada
        self.send("x")
        self.assertEqual(self.execution.state, PAUSED)                 # NO se reanudó
        self.assertFalse(self.window.run_timer_active)
        self.assertEqual(self.count(), 0)
        for _ in range(5):
            self.process_events()
        self.assertEqual(self.count(), 0)
        self.assertTrue(self.window.step_action.isEnabled())
        self.window.step_current()                                     # GETC lee "x"
        self.assertEqual(self.count(), 1)
        self.assertEqual(self.execution.report().registers[0], ord("x"))

    def test_pause_while_waiting_keeps_it_paused_after_input(self):
        self.run_program(LC3_ECHO2)
        self.wait_until(lambda: self.execution.state == WAITING_INPUT)
        event = self.window.pause_execution()
        self.assertEqual(event.state, WAITING_INPUT)                  # sigue esperando
        self.assertTrue(self.panel.input_enabled)
        self.assertTrue(self.window.resume_action.isEnabled())
        self.send("x")
        self.assertEqual(self.execution.state, PAUSED)
        self.assertFalse(self.window.run_timer_active)

    def test_continue_after_input(self):
        self.start_paused(LC3_ECHO2)
        self.window.step_current()
        self.send("ab")                                                # los dos GETC
        self.assertEqual(self.execution.state, PAUSED)
        self.window.resume_execution()
        self.assertTrue(self.window.run_timer_active)
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "ab")

    def test_continue_while_waiting_resumes_after_the_input(self):
        self.run_program(LC3_ECHO2)
        self.wait_until(lambda: self.execution.state == WAITING_INPUT)
        self.window.pause_execution()
        self.window.resume_execution()
        self.assertFalse(self.window.run_timer_active)                 # todavía espera
        self.assertEqual(self.execution.state, WAITING_INPUT)
        self.send("x")
        self.assertTrue(self.window.run_timer_active)                  # ahora sí
        self.wait_until(lambda: self.execution.state == WAITING_INPUT)
        self.window.stop_execution()


# ======================================================================
# Sesiones, cierre, Nativo y Ejecutar
# ======================================================================
class TestSessionsAndClosing(DebugWindowTestCase):

    def test_no_second_session_while_paused(self):
        self.start_paused(LC3_COUNT)
        session = self.execution.session
        self.assertFalse(self.window.run_action.isEnabled())
        self.assertIsNone(self.window.run_current())
        self.window.step_current()                                     # paso, no sesión
        self.assertIs(self.execution.session, session)
        self.assertEqual(self.count(), 1)

    def test_closing_the_document_while_paused(self):
        self.start_paused(LC3_COUNT)
        self.window.step_current()
        self.assertTrue(self.window.tabs.close_current())
        self.process_events()
        self.assertEqual(self.execution.state, STOPPED)
        self.assertFalse(self.window.run_timer_active)
        self.assertIsNone(self.window._owner_link)
        self.assertIsNone(self.window.step_current())                  # sin documento
        self.assertIsNone(self.window.resume_execution())

    def test_closing_the_window_while_paused(self):
        self.window.show()
        self.run_program(LC3_COUNTER)
        self.wait_until(lambda: self.count() > 0)
        self.window.pause_execution()
        self.assertTrue(self.window.close())
        self.assertEqual(self.execution.state, STOPPED)
        self.assertFalse(self.window.run_timer_active)
        self.assertIsNone(self.window._owner_link)

    def test_destroying_the_window_while_paused(self):
        window = MainWindow(project_root=self.tmp, prompter=FakePrompter())
        execution = window.execution
        window.set_architecture(Architecture.LC3)
        window.tabs.open_file(self.write_text("p.asm", LC3_COUNT))
        window.step_current()
        window.step_current()
        window.hide()
        window.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.process_events()
        self.assertFalse(execution.active)
        self.assertEqual(execution.report().instruction_count, 1)

    def test_native_does_not_offer_lc3_capabilities(self):
        self.window.set_architecture(Architecture.NATIVE)
        self.open("n.asm", NATIVE_HELLO)
        for action in (self.window.step_action, self.window.pause_action,
                       self.window.resume_action):
            self.assertFalse(action.isEnabled())
        self.assertIn("paso a paso", self.window.step_action.toolTip())
        self.assertIn("pausar", self.window.pause_action.toolTip())
        self.assertIsNone(self.window.step_current())
        self.assertIsNone(self.window.pause_execution())
        self.assertIsNone(self.window.resume_execution())
        self.assertIsNone(self.execution.session)
        self.assertEqual(self.prompter.calls, [])

    def test_run_still_works_as_before(self):
        self.run_program(LC3_HELLO)
        self.assertTrue(self.window.run_timer_active)
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertIn("=== Ejecución de p.asm · LC-3 ===\nhola", self.console_text())
        self.assertEqual(self.window.step_label.text(), "")             # sin pasos


if __name__ == "__main__":
    unittest.main()
