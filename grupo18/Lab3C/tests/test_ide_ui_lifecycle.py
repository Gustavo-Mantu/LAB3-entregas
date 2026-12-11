"""
Pruebas gráficas de la fase 7, etapa 3.2f: ciclo de vida de la ejecución.

  - D1: el cursor sigue la próxima instrucción aunque, durante una sesión pausada, el
    documento se guarde por primera vez o con «Guardar como» (la ubicación se compara
    con la ruta con la que se construyó la sesión).
  - Cerrar la pestaña dueña de la ejecución cuando NO es la activa y está a su
    derecha (Qt no emite currentChanged: la detención llega por `destroyed`), en LC-3
    y en Nativo.
  - Paso a paso dentro de una biblioteca.
  - Cambio de arquitectura con una sesión LC-3 pausada o esperando entrada.
  - Recarga externa del documento durante una sesión.

Se ejecutan en modo offscreen con un FakePrompter y se omiten si PySide6 no está
instalado. Las esperas usan QtTestCase.wait_until (con tiempo máximo); la retención del
hilo nativo usa threading.Event.
"""

import os
import threading
import unittest
from unittest import mock

from tests._ide_qt_support import HAS_QT, FakePrompter, QtTestCase
from tests._ide_support import ProtectRepositoryFilesMixin

if HAS_QT:
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtWidgets import QApplication

    from ide.core.toolchains import HALTED, PAUSED, STOPPED, WAITING_INPUT, Architecture
    from ide.ui.execution import RUNNING
    from ide.ui.main_window import MainWindow
    from ide.ui.run_driver import native_threads

LC3_COUNT = ".ORIG x3000\n        AND R1 R1 #0\n        ADD R1 R1 #1\n        ADD R1 R1 #1\n        HALT\n.END\n"
LC3_HELLO = '.ORIG x3000\n        LEA R0 T\n        PUTS\n        HALT\nT .STRINGZ "hola"\n.END\n'
# Distinto tamaño que LC3_HELLO: el cambio en disco se detecta aunque el reloj del
# sistema de archivos tenga poca resolución.
LC3_CHAU = '.ORIG x3000\n        LEA R0 T\n        PUTS\n        HALT\nT .STRINGZ "adios"\n.END\n'
LC3_ENDLESS = ".ORIG x3000\nB BR B\n.END\n"
LC3_ECHO2 = ".ORIG x3000\n        GETC\n        OUT\n        GETC\n        OUT\n        HALT\n.END\n"
# Programa principal (líneas 3-6: LD, LD, JSRR, HALT) y biblioteca lib/math.asm
# (línea 1: ADD, línea 2: RET).
LC3_CALLER = (".ORIG x3000\n.EXTERNAL MATH-DOBLE\n        LD R0 V\n        LD R1 F\n"
              "        JSRR R1\n        HALT\nV .FILL #21\nF .FILL MATH-DOBLE\n.END\n")
LIBRARY_DOBLE = "DOBLE   ADD R0 R0 R0\n        RET\n.END\n"
NATIVE_HELLO = '.ORIG x3000\n    LEA R0, MSG\n    TRAP x22\n    HALT\nMSG: .STRINGZ "hola"\n.END\n'

TIMEOUT = 30.0


class LifecycleTestCase(ProtectRepositoryFilesMixin, QtTestCase):

    def setUp(self):
        super().setUp()
        self.prompter = FakePrompter()
        self.window = self.dispose(MainWindow(project_root=self.tmp, prompter=self.prompter))
        self.addCleanup(self.wait_no_native_threads)
        self.addCleanup(self.window.shutdown_execution)
        self.panel = self.window.bottom_panel
        self.execution = self.window.execution
        self.tabs = self.window.tabs

    def wait_no_native_threads(self):
        self.wait_until(lambda: not native_threads(), timeout=TIMEOUT)

    def open(self, name, text):
        editor = self.tabs.open_file(self.write_text(name, text))
        self.assertIsNotNone(editor)
        return editor

    def count(self):
        return self.execution.report().instruction_count

    def console_text(self):
        return self.panel.console.toPlainText()

    def flush_deletions(self):
        """Procesa los deleteLater pendientes (closeTab -> editor.deleteLater)."""
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.process_events()

    def close_tab_to_the_right(self, owner, active):
        """Cierra `owner` (a la derecha de `active`) sin que sea la pestaña activa."""
        self.tabs.setCurrentWidget(active)
        owner_index, active_index = self.tabs.indexOf(owner), self.tabs.indexOf(active)
        self.assertGreater(owner_index, active_index)
        self.assertTrue(self.tabs.close_tab(owner_index))
        self.assertIs(self.tabs.current_editor(), active)        # no cambió la activa
        self.flush_deletions()


# ======================================================================
# D1: guardar durante una sesión pausada
# ======================================================================
class TestNavigationAfterSaving(LifecycleTestCase):

    def setUp(self):
        super().setUp()
        self.window.set_architecture(Architecture.LC3)

    def test_first_save_during_a_paused_session(self):
        editor = self.tabs.new_document()
        editor.selectAll()
        editor.insertPlainText(LC3_COUNT)
        self.assertTrue(self.window.step_current().ok)           # pausada, sin ejecutar
        session = self.execution.session
        self.assertEqual(editor.cursor_position(), (2, 1))
        path = self.tmp_path("guardado.asm")
        self.prompter.save_paths.append(path)
        self.assertTrue(self.tabs.save(editor))                  # primera vez
        self.assertEqual(editor.state.path, path)
        editor.go_to_line(1)
        self.window.step_current()                               # AND
        self.assertEqual(editor.cursor_position(), (3, 1))       # sigue al próximo paso
        self.window.step_current()                               # ADD
        self.assertEqual(editor.cursor_position(), (4, 1))
        self.assertIs(self.execution.session, session)           # ni se reensambló
        self.assertTrue(self.execution.owns(editor))
        self.assertEqual(self.count(), 2)
        self.assertEqual(self.execution.state, PAUSED)

    def test_save_as_during_a_paused_session(self):
        editor = self.open("p.asm", LC3_COUNT)
        self.assertTrue(self.window.step_current().ok)
        session = self.execution.session
        other = self.tmp_path("q.asm")
        self.prompter.save_paths.append(other)
        self.assertTrue(self.tabs.save_as(editor))
        self.assertEqual(editor.state.path, other)
        editor.go_to_line(1)
        self.window.step_current()
        self.assertEqual(editor.cursor_position(), (3, 1))
        self.assertIs(self.execution.session, session)
        self.assertTrue(self.execution.owns(editor))
        for _ in range(3):
            event = self.window.step_current()
        self.assertEqual(event.state, HALTED)
        self.assertEqual(event.report.registers[1], 2)          # el resultado no cambió

    def test_unsaved_document_still_navigates(self):
        editor = self.tabs.new_document()
        editor.selectAll()
        editor.insertPlainText(LC3_COUNT)
        self.window.step_current()
        editor.go_to_line(1)
        self.window.step_current()
        self.assertEqual(editor.cursor_position(), (3, 1))
        self.assertIsNone(editor.state.path)


# ======================================================================
# Cerrar la pestaña dueña cuando no es la activa
# ======================================================================
class TestClosingANonActiveOwnerTab(LifecycleTestCase):

    def test_lc3(self):
        self.window.set_architecture(Architecture.LC3)
        active = self.open("a.asm", LC3_HELLO)
        owner = self.open("b.asm", LC3_ENDLESS)                  # a la derecha
        self.assertTrue(self.window.run_current().ok)
        self.wait_until(lambda: self.count() > 0)
        self.close_tab_to_the_right(owner, active)
        self.wait_until(lambda: not self.execution.active, timeout=TIMEOUT)
        self.assertEqual(self.execution.state, STOPPED)
        self.assertFalse(self.window.run_timer_active)
        self.assertIn("Se cerró b.asm", self.console_text())
        self.assertIsNone(self.window._owner_link)
        count = self.count()
        for _ in range(5):
            self.process_events()
        self.assertEqual(self.count(), count)                     # no avanza más
        self.assertIs(self.tabs.current_editor(), active)        # la activa, intacta
        self.assertEqual(active.text(), LC3_HELLO)
        self.assertIsNone(active.build_result)
        self.assertTrue(self.window.run_action.isEnabled())

    def test_native(self):
        self.window.set_architecture(Architecture.NATIVE)
        toolchain = self.window.assembly.toolchain(Architecture.NATIVE)
        entered, release = threading.Event(), threading.Event()
        original = toolchain.run

        def held(*args, **kwargs):
            entered.set()
            if not release.wait(TIMEOUT):
                raise RuntimeError("la prueba no liberó la ejecución")
            return original(*args, **kwargs)

        self.addCleanup(release.set)
        with mock.patch.object(toolchain, "run", held):
            active = self.open("a.asm", NATIVE_HELLO)
            owner = self.open("b.asm", NATIVE_HELLO)
            self.assertTrue(self.window.run_current().ok)
            self.wait_until(entered.is_set, timeout=TIMEOUT)
            self.close_tab_to_the_right(owner, active)
            self.assertTrue(self.window.native_running)          # sigue hasta terminar
            self.assertIn("Se cerró b.asm", self.console_text())
            release.set()
            self.wait_until(lambda: not self.execution.active and not native_threads(),
                            timeout=TIMEOUT)
        self.assertEqual(self.execution.state, HALTED)
        self.assertIn("=== Ejecución de b.asm · Nativo (Lab3C) === (documento cerrado)\nhola",
                      self.console_text())
        self.assertIs(self.tabs.current_editor(), active)
        self.assertEqual(active.text(), NATIVE_HELLO)
        self.assertIsNone(active.build_result)


# ======================================================================
# Paso a paso dentro de una biblioteca
# ======================================================================
class TestSteppingIntoALibrary(LifecycleTestCase):

    def test_location_names_the_library_and_the_cursor_stays(self):
        self.window.set_architecture(Architecture.LC3)
        os.makedirs(self.tmp_path("lib"))
        self.write_text(os.path.join("lib", "math.asm"), LIBRARY_DOBLE)
        main = self.open("p.asm", LC3_CALLER)
        self.assertTrue(self.window.step_current().ok)
        for _ in range(3):                                       # LD, LD, JSRR
            self.window.step_current()
        self.assertIn("(p.asm:5)", self.window.step_label.text())     # el JSRR
        position = main.cursor_position()
        self.window.step_current()                               # ADD en la biblioteca
        self.assertIn("(math.asm:1)", self.window.step_label.text())
        self.assertEqual(main.cursor_position(), position)       # no se movió
        self.window.step_current()                               # RET en la biblioteca
        self.assertIn("(math.asm:2)", self.window.step_label.text())
        self.assertEqual(main.cursor_position(), (6, 1))         # vuelve: HALT
        self.assertEqual(self.tabs.count(), 1)                   # no se abrió la biblioteca
        self.assertIs(self.tabs.current_editor(), main)
        event = self.window.step_current()                       # HALT
        self.assertEqual(event.state, HALTED)
        self.assertEqual(event.report.registers[0], 42)


# ======================================================================
# Cambio de arquitectura con una sesión LC-3
# ======================================================================
class TestArchitectureChangeDuringAnLC3Session(LifecycleTestCase):

    def setUp(self):
        super().setUp()
        self.window.set_architecture(Architecture.LC3)

    def test_paused(self):
        self.open("p.asm", LC3_HELLO)
        self.assertTrue(self.window.step_current().ok)
        session = self.execution.session
        self.window.architecture_combo.setCurrentIndex(0)        # Nativo en el selector
        self.assertIs(self.window.architecture, Architecture.NATIVE)
        self.assertIs(self.execution.architecture, Architecture.LC3)
        self.assertIn("LC-3", self.window.execution_label.text())
        self.assertTrue(self.window.step_action.isEnabled())     # de la sesión, no del selector
        self.assertTrue(self.window.resume_action.isEnabled())
        self.assertTrue(self.window.stop_action.isEnabled())
        self.assertFalse(self.window.run_action.isEnabled())
        self.assertFalse(self.window.run_with_input_action.isEnabled())
        self.window.step_current()
        self.assertEqual(self.count(), 1)
        self.window.resume_execution()
        self.wait_until(lambda: not self.execution.active, timeout=TIMEOUT)
        self.assertIs(self.execution.session, session)
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "hola")
        self.assertTrue(self.window.run_with_input_action.isEnabled())  # ahora, Nativo

    def test_waiting_for_input(self):
        self.open("p.asm", LC3_ECHO2)
        self.assertTrue(self.window.run_current().ok)
        self.wait_until(lambda: self.execution.state == WAITING_INPUT)
        self.window.set_architecture(Architecture.NATIVE)
        self.assertEqual(self.execution.state, WAITING_INPUT)
        self.assertTrue(self.panel.input_enabled)               # la entrada sigue
        self.assertTrue(self.window.stop_action.isEnabled())
        self.assertFalse(self.window.run_action.isEnabled())
        self.assertFalse(self.window.run_timer_active)
        self.panel.input_field.setText("ab")
        self.panel.input_field.returnPressed.emit()
        self.assertEqual(self.execution.state, RUNNING)
        self.wait_until(lambda: not self.execution.active, timeout=TIMEOUT)
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "ab")
        self.assertFalse(self.panel.input_enabled)


# ======================================================================
# Recarga externa durante una sesión
# ======================================================================
class TestExternalReloadDuringASession(LifecycleTestCase):

    def test_the_session_keeps_the_program_assembled_at_start(self):
        self.window.set_architecture(Architecture.LC3)
        editor = self.open("p.asm", LC3_HELLO)
        self.assertTrue(self.window.step_current().ok)
        session = self.execution.session
        self.write_text("p.asm", LC3_CHAU)                       # otro programa en disco
        self.prompter.reload_answers.append(True)
        self.window._on_application_state_changed(Qt.ApplicationState.ApplicationActive)
        self.assertEqual(editor.text(), LC3_CHAU)                # el editor se recargó
        self.assertTrue(self.execution.owns(editor))
        self.window.resume_execution()
        self.wait_until(lambda: not self.execution.active, timeout=TIMEOUT)
        self.assertIs(self.execution.session, session)
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "hola")  # el programa del inicio
        self.assertNotIn("adios", self.console_text())


if __name__ == "__main__":
    unittest.main()
