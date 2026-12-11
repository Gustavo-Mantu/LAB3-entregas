"""
Pruebas gráficas de la fase 7, etapa 3.2b: «Ejecutar» y «Detener» para LC-3 desde la
ventana principal (QTimer por tramos, Consola, estados, cierre).

Se ejecutan en modo offscreen con un FakePrompter y se omiten si PySide6 no está
instalado. La lógica sin Qt se prueba en tests/test_ide_execution.py.

Las esperas usan QtTestCase.wait_until (procesa eventos hasta que se cumple la
condición, con un tiempo máximo); ninguna prueba duerme un tiempo fijo.
"""

import os
import time
import unittest
from unittest import mock

from tests._ide_qt_support import HAS_QT, FakePrompter, QtTestCase
from tests._ide_support import ProtectRepositoryFilesMixin

if HAS_QT:
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QTextCursor
    from PySide6.QtWidgets import QApplication

    from ide.core.toolchains import (
        ERROR,
        HALTED,
        STEP_LIMIT,
        STOPPED,
        WAITING_INPUT,
        Architecture,
    )
    from ide.ui.bottom_panel import ERROR_MESSAGE, MESSAGE, OUTPUT, BottomPanel
    from ide.ui.execution import RUNNING
    from ide.ui.main_window import WAITING_INPUT_MESSAGE, MainWindow

LC3_HELLO = '.ORIG x3000\n        LEA R0 T\n        PUTS\n        HALT\nT .STRINGZ "hola"\n.END\n'
LC3_ENDLESS = ".ORIG x3000\nB BR B\n.END\n"
LC3_ECHO2 = ".ORIG x3000\n        GETC\n        OUT\n        GETC\n        OUT\n        HALT\n.END\n"
LC3_RESERVED = ".ORIG x3000\n        ADD R0 R0 #1\n        .FILL xD000\n.END\n"
LC3_BROKEN = ".ORIG x3000\n        ADD R0 R0\n        HALT\n.END\n"
LC3_WARNING = '.ORIG x3000\n.EXTERNAL X-Y\n        LEA R0 T\n        PUTS\n        HALT\nT .STRINGZ "ok"\n.END\n'
# 300 asteriscos con un bucle: la salida llega repartida en muchos tramos.
LC3_STARS = (".ORIG x3000\n        LD R1 N\n        LD R0 C\nL       OUT\n        ADD R1 R1 #-1\n"
             "        BRp L\n        HALT\nN .FILL #300\nC .FILL x2A\n.END\n")
NATIVE_HELLO = '.ORIG x3000\n    LEA R0, MSG\n    TRAP x22\n    HALT\nMSG: .STRINGZ "hola"\n.END\n'


class ExecutionWindowTestCase(ProtectRepositoryFilesMixin, QtTestCase):

    def setUp(self):
        super().setUp()
        self.prompter = FakePrompter()
        self.window = self.dispose(MainWindow(project_root=self.tmp, prompter=self.prompter))
        self.panel = self.window.bottom_panel
        self.execution = self.window.execution
        self.addCleanup(self.window.shutdown_execution)

    def lc3(self):
        self.window.set_architecture(Architecture.LC3)

    def open(self, name, text):
        editor = self.window.tabs.open_file(self.write_text(name, text))
        self.assertIsNotNone(editor)
        return editor

    def replace_text(self, editor, text):
        editor.selectAll()
        editor.insertPlainText(text)

    def console_text(self):
        return self.panel.console.toPlainText()

    def kind_at(self, text, occurrence=0):
        """Tipo de texto de la consola (OUTPUT, MESSAGE...) en la aparición de `text`."""
        document = self.panel.console.document()
        found = QTextCursor(document)
        for _ in range(occurrence + 1):
            found = document.find(text, found)
            self.assertFalse(found.isNull(), f"no está en la consola: {text!r}")
        cursor = QTextCursor(document)
        cursor.setPosition(found.selectionStart() + 1)
        return BottomPanel.kind_of(cursor.charFormat())

    def instructions(self):
        return self.execution.report().instruction_count

    def wait_finished(self, timeout=20.0):
        self.wait_until(lambda: not self.execution.active, timeout)

    def assert_idle_actions(self):
        self.assertTrue(self.window.run_action.isEnabled())
        self.assertFalse(self.window.stop_action.isEnabled())
        self.assertFalse(self.window.run_timer_active)


# ======================================================================
# Acciones
# ======================================================================
class TestActions(ExecutionWindowTestCase):

    def program_menu_actions(self):
        for menu_action in self.window.menuBar().actions():
            if menu_action.text().replace("&", "") == "Programa":
                return menu_action.menu().actions()
        self.fail("no hay menú Programa")

    def test_menu_and_shortcuts(self):
        actions = self.program_menu_actions()
        self.assertIn(self.window.run_action, actions)
        self.assertIn(self.window.stop_action, actions)
        self.assertEqual(self.window.run_action.shortcut().toString(), "F5")
        self.assertEqual(self.window.stop_action.shortcut().toString(), "Shift+F5")
        texts = [a.text().replace("&", "").lower() for a in actions]
        for word in ("paso", "pausar", "continuar"):                     # etapa 3.2d
            self.assertTrue(any(word in text for text in texts), word)
        # Etapa 3.2e: «Ejecutar con entrada…» (Nativo) es la única acción con "entrada".
        self.assertEqual([t for t in texts if "entrada" in t], ["ejecutar con entrada…"])
        self.assertFalse(any("depurar" in text for text in texts), "depurar")

    def test_enabled_states_without_and_with_a_document(self):
        self.assertFalse(self.window.run_action.isEnabled())
        self.assertFalse(self.window.stop_action.isEnabled())
        self.assertEqual(self.window.execution_label.text(), "Ejecución: Listo")
        self.lc3()
        self.open("p.asm", LC3_HELLO)
        self.assert_idle_actions()

    def test_no_document(self):
        self.lc3()
        self.assertIsNone(self.window.run_current())
        self.assertEqual(len(self.prompter.infos), 1)
        self.assertIn("No hay ningún documento", self.prompter.infos[0][1])
        self.assertIsNone(self.execution.session)

    def test_f5_action_runs(self):
        self.lc3()
        self.open("p.asm", LC3_HELLO)
        self.window.run_action.trigger()
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)


# ======================================================================
# Ejecutar LC-3
# ======================================================================
class TestRunLC3(ExecutionWindowTestCase):

    def test_runs_the_active_document_and_writes_the_console(self):
        self.lc3()
        editor = self.open("p.asm", LC3_HELLO)
        started = self.window.run_current()
        self.assertTrue(started.ok)
        self.assertTrue(self.execution.owns(editor))
        self.assertIn("=== Ejecución de p.asm · LC-3 ===", self.console_text())
        self.assertIs(self.panel.currentWidget(), self.panel.console)
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        text = self.console_text()
        self.assertIn("hola", text)
        self.assertIn("Finalizado (HALT)", text)
        self.assertLess(text.index("=== Ejecución de p.asm"), text.index("hola"))
        self.assertLess(text.index("hola"), text.index("Finalizado (HALT)"))
        self.assertIn("Finalizado (HALT)", self.window.execution_label.text())
        self.assertIn("p.asm", self.window.execution_label.text())
        self.assert_idle_actions()

    def test_runs_the_current_text_not_the_file_on_disk(self):
        self.lc3()
        editor = self.open("p.asm", LC3_ENDLESS)
        path = editor.state.path
        self.replace_text(editor, LC3_HELLO)
        self.window.run_current()
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "hola")
        self.assertTrue(editor.modified)                        # no se guardó
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), LC3_ENDLESS)
        self.assertEqual(self.prompter.calls, [])
        self.assertEqual(sorted(os.listdir(self.tmp)), ["p.asm"])   # ni binarios

    def test_reassembles_and_updates_problems(self):
        self.lc3()
        editor = self.open("p.asm", LC3_WARNING)
        self.window.run_current()
        self.assertIsNotNone(editor.build_result)
        self.assertTrue(editor.build_result.ok)
        self.assertEqual(self.panel.problems.rowCount(), 1)          # la advertencia
        self.assertIn("advertencia(s) de ensamblado", self.console_text())
        self.wait_finished()
        self.assertEqual(self.execution.report().output, "ok")

    def test_assembly_failure_does_not_run(self):
        self.lc3()
        editor = self.open("p.asm", LC3_BROKEN)
        started = self.window.run_current()
        self.assertFalse(started.ok)
        self.assertIsNone(self.execution.session)
        self.assertFalse(self.window.run_timer_active)
        self.assertEqual(self.panel.problems.rowCount(), 1)
        self.assertIs(self.panel.currentWidget(), self.panel.problems)
        self.assertIs(editor.build_result, started.assembly)
        self.assertIn("No se ejecutó", self.console_text())
        self.assertNotIn("=== Ejecución", self.console_text())
        self.assertEqual(self.prompter.errors, [])               # un error del programa
        self.assert_idle_actions()

    def test_configuration_failure_does_not_run(self):
        self.lc3()
        self.open("p.asm", LC3_HELLO)
        toolchain = self.window.assembly.toolchain(Architecture.LC3)
        with mock.patch.object(toolchain, "library_dirs", (self.tmp_path("no-existe"),)):
            started = self.window.run_current()
        self.assertFalse(started.ok)
        self.assertEqual(started.assembly.failure.kind, "configuración")
        self.assertIsNone(self.execution.session)
        self.assertEqual(len(self.prompter.errors), 1)

    def test_only_one_session(self):
        self.lc3()
        self.open("a.asm", LC3_ENDLESS)
        first = self.window.run_current()
        self.assertTrue(first.ok)
        session = self.execution.session
        self.assertFalse(self.window.run_action.isEnabled())
        self.open("b.asm", LC3_HELLO)
        self.assertFalse(self.window.run_action.isEnabled())       # sigue activa
        self.assertIsNone(self.window.run_current())
        self.assertIs(self.execution.session, session)
        self.assertEqual(self.execution.document_name, "a.asm")
        self.assertIn("Ya hay una ejecución activa", self.window.statusBar().currentMessage())
        self.window.stop_execution()

    def test_run_again_adds_a_new_header(self):
        self.lc3()
        self.open("p.asm", LC3_HELLO)
        for _ in range(2):
            self.assertTrue(self.window.run_current().ok)
            self.wait_finished()
        self.assertEqual(self.console_text().count("=== Ejecución de p.asm · LC-3 ==="), 2)
        self.assertEqual(self.console_text().count("Finalizado (HALT)"), 2)

    def test_selector_change_does_not_affect_the_running_session(self):
        self.lc3()
        self.open("p.asm", LC3_ENDLESS)
        self.window.run_current()
        self.window.set_architecture(Architecture.NATIVE)
        self.process_events()
        self.assertEqual(self.execution.state, RUNNING)
        self.assertTrue(self.window.stop_action.isEnabled())
        self.assertIn("LC-3", self.window.execution_label.text())
        self.window.stop_execution()
        self.assertEqual(self.execution.state, STOPPED)


# ======================================================================
# Tramos y temporizador
# ======================================================================
class TestChunks(ExecutionWindowTestCase):

    def test_run_returns_before_executing_anything(self):
        self.lc3()
        self.open("p.asm", LC3_ENDLESS)
        begin = time.monotonic()
        self.window.run_current()
        self.assertLess(time.monotonic() - begin, 2.0)
        self.assertEqual(self.instructions(), 0)          # el primer tramo va por el bucle
        self.assertTrue(self.window.run_timer_active)
        self.assertEqual(self.execution.state, RUNNING)
        self.window.stop_execution()

    def test_the_program_advances_in_bounded_chunks(self):
        self.lc3()
        self.execution.chunk_size = 1_000
        self.open("p.asm", LC3_ENDLESS)
        self.window.run_current()
        self.wait_until(lambda: self.instructions() > 0)
        count = self.instructions()
        self.assertEqual(count % 1_000, 0)                      # tramos completos
        self.assertTrue(self.window.run_timer_active)
        self.wait_until(lambda: self.instructions() >= 3 * 1_000)
        self.assertEqual(self.instructions() % 1_000, 0)
        self.assertEqual(self.execution.state, RUNNING)
        self.window.stop_execution()

    def test_each_chunk_is_short(self):
        self.lc3()
        self.open("p.asm", LC3_ENDLESS)
        self.window.run_current()
        begin = time.monotonic()
        self.wait_until(lambda: self.instructions() > 0)
        self.assertLess(time.monotonic() - begin, 1.0)          # un tramo: milisegundos
        self.window.stop_execution()

    def test_output_arrives_across_chunks_without_extra_newlines(self):
        self.lc3()
        self.execution.chunk_size = 7
        self.open("p.asm", LC3_STARS)
        self.window.run_current()
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertIn("*" * 300, self.console_text())

    def test_the_timer_stops_when_the_program_ends(self):
        self.lc3()
        self.open("p.asm", LC3_HELLO)
        self.window.run_current()
        self.assertTrue(self.window.run_timer_active)
        self.wait_finished()
        self.assertFalse(self.window.run_timer_active)
        self.process_events()
        self.assertFalse(self.window.run_timer_active)


# ======================================================================
# Estados finales
# ======================================================================
class TestFinalStates(ExecutionWindowTestCase):

    def test_stop_is_cooperative(self):
        self.lc3()
        self.execution.chunk_size = 1_000
        self.open("p.asm", LC3_ENDLESS)
        self.window.run_current()
        self.wait_until(lambda: self.instructions() >= 2_000)
        self.assertTrue(self.window.stop_action.isEnabled())
        begin = time.monotonic()
        self.window.stop_action.trigger()
        self.assertLess(time.monotonic() - begin, 0.1)
        self.assertEqual(self.execution.state, STOPPED)
        self.assertFalse(self.window.run_timer_active)
        count = self.instructions()
        self.assertEqual(count % 1_000, 0)                      # nunca a mitad de tramo
        for _ in range(5):
            self.process_events()
        self.assertEqual(self.instructions(), count)            # no avanzó más
        text = self.console_text()
        self.assertIn("Detenido por el usuario", text)
        self.assertNotIn("Finalizado (HALT)", text)
        self.assertIn("Detenido por el usuario", self.window.execution_label.text())
        self.assert_idle_actions()

    def test_runtime_error(self):
        self.lc3()
        self.open("prog.asm", LC3_RESERVED)
        self.window.run_current()
        self.wait_finished()
        self.assertEqual(self.execution.state, ERROR)
        text = self.console_text()
        self.assertIn("Error de ejecución", text)
        self.assertIn("(prog.asm:3)", text)
        self.assertIn("IllegalOpcodeError", text)
        self.assertEqual(self.kind_at("Error de ejecución"), ERROR_MESSAGE)
        self.assertIn("Error de ejecución", self.window.execution_label.text())
        self.assert_idle_actions()

    def test_step_limit(self):
        self.lc3()
        self.execution.chunk_size = 1_000
        self.open("p.asm", LC3_ENDLESS)
        toolchain = self.window.assembly.toolchain(Architecture.LC3)
        with mock.patch.object(toolchain, "default_max_steps", 2_500):
            self.window.run_current()
        self.wait_finished()
        self.assertEqual(self.execution.state, STEP_LIMIT)
        self.assertEqual(self.instructions(), 2_500)
        self.assertIn("Límite de instrucciones alcanzado", self.console_text())
        self.assertNotIn("Finalizado (HALT)", self.console_text())
        self.assertEqual(self.kind_at("Límite de instrucciones alcanzado"), ERROR_MESSAGE)
        self.assert_idle_actions()

    def test_waiting_input_stops_the_timer(self):
        self.lc3()
        self.open("p.asm", LC3_ECHO2)
        self.window.run_current()
        self.wait_until(lambda: self.execution.state == WAITING_INPUT)
        self.assertFalse(self.window.run_timer_active)
        self.assertTrue(self.execution.active)                  # no terminó
        # Etapa 3.2c: el aviso se muestra junto al campo «Entrada», no en la consola.
        self.assertEqual(self.panel.input_status.text(), WAITING_INPUT_MESSAGE)
        self.assertTrue(self.panel.input_enabled)
        self.assertIn("Esperando entrada", self.window.execution_label.text())
        self.assertTrue(self.window.stop_action.isEnabled())
        self.assertFalse(self.window.run_action.isEnabled())
        count = self.instructions()
        for _ in range(5):
            self.process_events()
        self.assertEqual(self.instructions(), count)
        self.assertNotIn(WAITING_INPUT_MESSAGE, self.console_text())
        self.window.stop_action.trigger()
        self.assertEqual(self.execution.state, STOPPED)
        self.assert_idle_actions()

    def test_console_styles(self):
        self.lc3()
        self.open("p.asm", LC3_HELLO)
        self.window.run_current()
        self.wait_finished()
        self.assertEqual(self.kind_at("=== Ejecución de p.asm"), MESSAGE)
        self.assertEqual(self.kind_at("hola"), OUTPUT)
        self.assertEqual(self.kind_at("Finalizado (HALT)"), MESSAGE)


# ======================================================================
# Arquitectura Nativo
# ======================================================================
class TestNativeNotYet(ExecutionWindowTestCase):
    """Etapa 3.2e: Nativo ya se ejecuta, en un QThread (tests/test_ide_ui_native.py).
    Acá se conserva lo que importaba de 3.2b: no usa el temporizador LC-3, no se puede
    detener y la ejecución identifica su documento y arquitectura."""

    def test_native_is_not_run(self):
        editor = self.open("p.asm", NATIVE_HELLO)
        self.assertTrue(self.window.run_action.isEnabled())
        started = self.window.run_current()
        self.assertTrue(started.ok)
        self.assertIs(editor.build_result, started.assembly)     # se reensambló
        self.assertFalse(self.window.run_timer_active)           # no es el QTimer LC-3
        self.assertTrue(self.window.native_running)
        self.assertFalse(self.window.stop_action.isEnabled())
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertIn("=== Ejecución de p.asm · Nativo (Lab3C) ===\nhola", self.console_text())
        self.assertEqual(self.console_text().count("hola"), 1)
        self.assertEqual(self.prompter.calls, [])


# ======================================================================
# Cierre de documento y de ventana
# ======================================================================
class TestClosing(ExecutionWindowTestCase):

    def test_closing_the_running_document_stops_the_session(self):
        self.lc3()
        self.open("p.asm", LC3_ENDLESS)
        self.window.run_current()
        self.wait_until(lambda: self.instructions() > 0)
        self.assertTrue(self.window.tabs.close_current())
        self.process_events()
        self.assertEqual(self.execution.state, STOPPED)
        self.assertFalse(self.window.run_timer_active)
        self.assertIn("Se cerró p.asm", self.console_text())
        count = self.instructions()
        for _ in range(5):
            self.process_events()
        self.assertEqual(self.instructions(), count)
        self.assertIsNone(self.window._owner_link)               # sin callbacks colgantes

    def test_closing_another_document_does_not_stop_it(self):
        self.lc3()
        running = self.open("a.asm", LC3_ENDLESS)
        self.window.run_current()
        self.open("b.asm", LC3_HELLO)
        self.assertTrue(self.window.tabs.close_current())        # cierra b.asm
        self.process_events()
        self.assertEqual(self.execution.state, RUNNING)
        self.assertTrue(self.execution.owns(running))
        self.window.stop_execution()

    def test_switching_tabs_does_not_stop_it(self):
        self.lc3()
        running = self.open("a.asm", LC3_ENDLESS)
        self.window.run_current()
        other = self.open("b.asm", LC3_HELLO)
        self.window.tabs.setCurrentWidget(running)
        self.window.tabs.setCurrentWidget(other)
        self.process_events()
        self.assertEqual(self.execution.state, RUNNING)
        self.assertTrue(self.window.stop_action.isEnabled())
        self.window.stop_execution()

    def test_finishing_releases_the_document_link(self):
        self.lc3()
        self.open("p.asm", LC3_HELLO)
        self.window.run_current()
        self.assertIsNotNone(self.window._owner_link)
        self.wait_finished()
        self.assertIsNone(self.window._owner_link)

    def test_closing_the_window_stops_everything(self):
        self.lc3()
        self.open("p.asm", LC3_ENDLESS)
        self.window.show()
        self.window.run_current()
        self.wait_until(lambda: self.instructions() > 0)
        self.assertTrue(self.window.close())
        self.assertFalse(self.window.run_timer_active)
        self.assertFalse(self.execution.active)
        self.assertEqual(self.execution.state, STOPPED)
        self.assertIsNone(self.window._owner_link)

    def test_cancelled_close_keeps_running(self):
        from ide.ui.prompts import CANCEL
        self.lc3()
        editor = self.open("p.asm", LC3_ENDLESS)
        self.replace_text(editor, LC3_ENDLESS + "; cambio\n")
        self.window.show()
        self.window.run_current()
        self.prompter.unsaved_answers.append(CANCEL)
        self.assertFalse(self.window.close())
        self.assertEqual(self.execution.state, RUNNING)
        self.assertTrue(self.window.run_timer_active)
        self.window.stop_execution()

    def test_destroying_the_window_leaves_no_timer(self):
        prompter = FakePrompter()
        window = MainWindow(project_root=self.tmp, prompter=prompter)
        execution = window.execution
        window.set_architecture(Architecture.LC3)
        window.tabs.open_file(self.write_text("p.asm", LC3_ENDLESS))
        window.run_current()
        self.wait_until(lambda: execution.report().instruction_count > 0)
        window.hide()
        window.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.process_events()
        count = execution.report().instruction_count
        for _ in range(5):
            self.process_events()
        self.assertEqual(execution.report().instruction_count, count)
        self.assertFalse(execution.active)


if __name__ == "__main__":
    unittest.main()
