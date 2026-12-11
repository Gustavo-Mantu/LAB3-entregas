"""
Pruebas gráficas de la fase 7, etapa 3.2c: entrada interactiva LC-3 desde el campo
«Entrada» de la Consola.

Semántica que se verifica (la de lc3, sin cambios):
  - GETC lee UN carácter, sin eco; IN lee UN carácter y escribe el mensaje y el eco
    DESPUÉS de leerlo. Lo que sobra de un envío queda para las lecturas siguientes.
  - Enter / «Enviar» entrega el texto exacto (ExecutionController.feed) y «Enviar línea»
    el texto más "\\n" (submit_line). La interfaz no agrega ni quita nada.
  - Lo enviado se muestra junto al campo («Enviado: …»); en la consola solo aparece lo
    que escribe el programa.

Se ejecutan en modo offscreen con un FakePrompter y se omiten si PySide6 no está
instalado. Las esperas usan QtTestCase.wait_until (con tiempo máximo), sin dormir un
tiempo fijo.
"""

import time
import unittest

from tests._ide_qt_support import HAS_QT, FakePrompter, QtTestCase
from tests._ide_support import ProtectRepositoryFilesMixin

if HAS_QT:
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from ide.core.toolchains import HALTED, STOPPED, WAITING_INPUT, Architecture
    from ide.ui.bottom_panel import INPUT_IDLE_TEXT, OUTPUT, BottomPanel
    from ide.ui.execution import RUNNING
    from ide.ui.main_window import WAITING_INPUT_MESSAGE, MainWindow

PROMPT = "\nInput a character> "          # mensaje de IN en lc3 (DEFAULT_IN_PROMPT)

LC3_HELLO = '.ORIG x3000\n        LEA R0 T\n        PUTS\n        HALT\nT .STRINGZ "hola"\n.END\n'
LC3_GETC = ".ORIG x3000\n        GETC\n        HALT\n.END\n"
LC3_ECHO2 = ".ORIG x3000\n        GETC\n        OUT\n        GETC\n        OUT\n        HALT\n.END\n"
LC3_IN2 = ".ORIG x3000\n        IN\n        IN\n        HALT\n.END\n"
# Lee con GETC hasta "\n" y hace eco de cada carácter con OUT.
LC3_GETC_LINE = (".ORIG x3000\nL       GETC\n        ADD R1 R0 #-10\n        BRz F\n"
                 "        OUT\n        BRnzp L\nF       HALT\n.END\n")
# Lee con IN hasta "\n" (IN escribe su mensaje y el eco de cada carácter).
LC3_IN_LINE = (".ORIG x3000\nL       IN\n        ADD R1 R0 #-10\n        BRz F\n"
               "        BRnzp L\nF       HALT\n.END\n")
LC3_ENDLESS = ".ORIG x3000\nB BR B\n.END\n"
NATIVE_ECHO = (".ORIG x3000\nLOOP:\n    TRAP x20\n    CMP R0, #-1\n    BRz FIN\n"
               "    TRAP x21\n    BRnzp LOOP\nFIN:\n    HALT\n.END\n")


class InputWindowTestCase(ProtectRepositoryFilesMixin, QtTestCase):

    def setUp(self):
        super().setUp()
        self.prompter = FakePrompter()
        self.window = self.dispose(MainWindow(project_root=self.tmp, prompter=self.prompter))
        self.addCleanup(self.window.shutdown_execution)
        self.panel = self.window.bottom_panel
        self.execution = self.window.execution
        self.window.set_architecture(Architecture.LC3)

    # --- ayudas -------------------------------------------------------------
    def open(self, name, text):
        editor = self.window.tabs.open_file(self.write_text(name, text))
        self.assertIsNotNone(editor)
        return editor

    def run_program(self, text, name="p.asm"):
        self.open(name, text)
        started = self.window.run_current()
        self.assertTrue(started.ok)
        return started

    def wait_waiting(self):
        self.wait_until(lambda: self.execution.state == WAITING_INPUT)

    def wait_finished(self):
        self.wait_until(lambda: not self.execution.active, timeout=20.0)

    def send(self, text):
        """Como el usuario: escribe en el campo y presiona Enter."""
        self.panel.input_field.setText(text)
        self.panel.input_field.returnPressed.emit()

    def send_line(self, text):
        """Como el usuario: escribe en el campo y presiona «Enviar línea»."""
        self.panel.input_field.setText(text)
        self.panel.send_line_button.click()

    def pending_input(self):
        return self.execution.session.console.pending_input

    def console_text(self):
        return self.panel.console.toPlainText()

    def console_body(self, name="p.asm"):
        """Lo que la consola muestra después del encabezado de la última ejecución."""
        header = f"=== Ejecución de {name} · LC-3 ==="
        text = self.console_text()
        start = text.rindex(header) + len(header)
        self.assertEqual(text[start], "\n")          # la salida empieza en su línea
        return text[start + 1:]

    def assert_console_shows_only_the_program(self, name="p.asm"):
        """La consola = salida exacta del programa (+ resumen final): sin eco del IDE ni
        saltos de línea agregados."""
        output = self.execution.report().output
        body = self.console_body(name)
        self.assertTrue(body.startswith(output), (body, output))
        rest = body[len(output):]
        if self.execution.active:
            self.assertEqual(rest, "")
        else:
            expected_start = "--- " if (not output or output.endswith("\n")) else "\n--- "
            self.assertTrue(rest.startswith(expected_start), rest)


# ======================================================================
# Cuándo se acepta entrada
# ======================================================================
class TestInputAvailability(InputWindowTestCase):

    def test_disabled_without_a_waiting_session(self):
        self.assertFalse(self.panel.input_enabled)
        self.assertFalse(self.panel.send_button.isEnabled())
        self.assertFalse(self.panel.send_line_button.isEnabled())
        self.assertEqual(self.panel.input_status.text(), INPUT_IDLE_TEXT)
        self.run_program(LC3_ENDLESS)
        self.wait_until(lambda: self.execution.report().instruction_count > 0)
        self.assertEqual(self.execution.state, RUNNING)
        self.assertFalse(self.panel.input_enabled)               # ejecuta, no espera
        self.assertIsNone(self.window.send_input("x"))
        self.assertEqual(self.pending_input(), "")
        self.window.stop_execution()

    def test_enabled_only_while_waiting(self):
        self.run_program(LC3_GETC)
        self.wait_waiting()
        self.assertTrue(self.panel.input_enabled)
        self.assertTrue(self.panel.send_button.isEnabled())
        self.assertTrue(self.panel.send_line_button.isEnabled())
        self.assertEqual(self.panel.input_status.text(), WAITING_INPUT_MESSAGE)
        self.assertIs(self.panel.currentWidget(), self.panel.console)
        self.send("A")
        self.assertFalse(self.panel.input_enabled)               # ya no espera
        self.wait_finished()
        self.assertFalse(self.panel.input_enabled)
        self.assertEqual(self.panel.input_status.text(), INPUT_IDLE_TEXT)

    def test_a_disabled_field_does_not_submit(self):
        submitted = []
        self.panel.inputSubmitted.connect(lambda *args: submitted.append(args))
        self.panel.input_field.setText("x")
        self.panel.input_field.returnPressed.emit()
        self.panel.send_line_button.click()
        self.assertEqual(submitted, [])

    def test_empty_text_with_send_has_no_effect(self):
        self.run_program(LC3_GETC)
        self.wait_waiting()
        self.assertIsNone(self.window.send_input(""))
        self.assertEqual(self.execution.state, WAITING_INPUT)
        self.assertTrue(self.panel.input_enabled)
        self.assertIn("No hay texto para enviar", self.window.statusBar().currentMessage())
        self.window.stop_execution()

    def test_the_real_enter_key(self):
        self.window.show()
        self.run_program(LC3_GETC)
        self.wait_waiting()
        QTest.keyClicks(self.panel.input_field, "Q")
        QTest.keyClick(self.panel.input_field, Qt.Key.Key_Return)
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().registers[0], ord("Q"))


# ======================================================================
# GETC e IN
# ======================================================================
class TestGetcAndIn(InputWindowTestCase):

    def test_getc_receives_one_character(self):
        self.run_program(LC3_GETC)
        self.wait_waiting()
        self.send("A")
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().registers[0], ord("A"))
        self.assertEqual(self.execution.report().output, "")      # GETC no hace eco
        self.assertEqual(self.pending_input(), "")

    def test_in_receives_a_line_one_character_per_in(self):
        self.run_program(LC3_IN_LINE)
        self.wait_waiting()
        self.send_line("ab")                                      # "ab\n"
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output,
                         PROMPT + "a" + PROMPT + "b" + PROMPT + "\n")
        self.assertEqual(self.pending_input(), "")
        self.assert_console_shows_only_the_program()

    def test_a_line_read_with_getc(self):
        self.run_program(LC3_GETC_LINE)
        self.wait_waiting()
        self.send_line("hola")
        self.wait_finished()
        self.assertEqual(self.execution.report().output, "hola")
        self.assert_console_shows_only_the_program()

    def test_no_newline_is_added(self):
        self.run_program(LC3_ECHO2)
        self.wait_waiting()
        self.send("x")                                            # exacto: sin "\n"
        self.wait_waiting()                                       # el 2.º GETC espera
        self.assertEqual(self.pending_input(), "")
        self.assertEqual(self.execution.report().output, "x")
        self.send_line("y")                                       # "y\n" pedido
        self.wait_finished()
        self.assertEqual(self.execution.report().output, "xy")
        self.assertEqual(self.pending_input(), "\n")              # el "\n" sobró
        self.assert_console_shows_only_the_program()

    def test_extra_characters_stay_for_the_next_reads(self):
        self.run_program(LC3_ECHO2)
        self.wait_waiting()
        self.send("ab")                                           # los dos GETC
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "ab")

    def test_no_duplicated_echo(self):
        self.run_program(LC3_IN2)
        self.wait_waiting()
        self.send("a")
        self.wait_waiting()
        self.assert_console_shows_only_the_program()
        self.send("b")
        self.wait_finished()
        self.assertEqual(self.execution.report().output, PROMPT + "a" + PROMPT + "b")
        self.assert_console_shows_only_the_program()
        body = self.console_body()
        self.assertEqual(body.count("Input a character> a"), 1)
        self.assertNotIn("aa", body)

    def test_getc_input_does_not_appear_in_the_console(self):
        self.run_program(LC3_GETC)
        self.wait_waiting()
        self.send("Z")
        self.wait_finished()
        self.assertNotIn("Z", self.console_body())
        self.assertEqual(self.panel.sent_label.text(), "Enviado: «Z»")


# ======================================================================
# Cómo se muestra
# ======================================================================
class TestInputDisplay(InputWindowTestCase):

    def test_sent_input_is_shown_beside_the_field(self):
        self.run_program(LC3_ECHO2)
        self.wait_waiting()
        self.send("x")
        self.assertEqual(self.panel.sent_label.text(), "Enviado: «x»")
        self.assertEqual(self.panel.input_field.text(), "")       # se limpió
        self.wait_waiting()
        self.send_line("y")
        self.assertEqual(self.panel.sent_label.text(), "Enviado: «y⏎»")
        self.wait_finished()
        # En la consola, el texto del programa tiene estilo de salida.
        document = self.panel.console.document()
        found = document.find("xy")
        self.assertFalse(found.isNull())
        cursor = self.panel.console.textCursor()
        cursor.setPosition(found.selectionStart() + 1)
        self.assertEqual(BottomPanel.kind_of(cursor.charFormat()), OUTPUT)

    def test_a_new_run_clears_the_last_sent_input(self):
        self.run_program(LC3_GETC)
        self.wait_waiting()
        self.send("A")
        self.wait_finished()
        self.assertTrue(self.panel.sent_label.text())
        self.assertTrue(self.window.run_current().ok)
        self.assertEqual(self.panel.sent_label.text(), "")
        self.window.stop_execution()

    def test_output_starts_on_its_own_line(self):
        self.run_program(LC3_HELLO)
        self.wait_finished()
        self.assertIn("=== Ejecución de p.asm · LC-3 ===\nhola", self.console_text())
        self.assert_console_shows_only_the_program()


# ======================================================================
# Temporizador
# ======================================================================
class TestTimer(InputWindowTestCase):

    def test_the_timer_stops_while_waiting(self):
        self.run_program(LC3_GETC)
        self.wait_waiting()
        self.assertFalse(self.window.run_timer_active)
        count = self.execution.report().instruction_count
        for _ in range(10):
            self.process_events()
        self.assertEqual(self.execution.report().instruction_count, count)
        self.assertEqual(self.execution.state, WAITING_INPUT)
        self.window.stop_execution()

    def test_the_timer_resumes_after_input(self):
        self.run_program(LC3_ECHO2)
        self.wait_waiting()
        event = self.window.send_input("x")
        self.assertEqual(event.state, RUNNING)
        self.assertTrue(self.window.run_timer_active)            # retomó en seguida
        self.assertEqual(self.execution.state, RUNNING)
        self.wait_waiting()
        self.assertFalse(self.window.run_timer_active)
        self.window.send_input("y")
        self.wait_finished()
        self.assertFalse(self.window.run_timer_active)
        self.assertEqual(self.execution.state, HALTED)

    def test_several_requests(self):
        self.run_program(LC3_GETC_LINE)
        waits = 0
        for char in "abc":
            self.wait_waiting()
            waits += 1
            self.send(char)
        self.wait_waiting()
        waits += 1
        self.send_line("")                                        # solo "\n"
        self.wait_finished()
        self.assertEqual(waits, 4)
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "abc")
        self.assert_console_shows_only_the_program()

    def test_the_window_responds_while_waiting(self):
        self.run_program(LC3_GETC, "a.asm")
        self.wait_waiting()
        other = self.open("b.asm", LC3_HELLO)                    # abrir, cambiar, ensamblar
        begin = time.monotonic()
        result = self.window.assemble_current()
        for _ in range(10):
            self.process_events()
        self.assertLess(time.monotonic() - begin, 2.0)
        self.assertTrue(result.ok)
        self.assertIs(self.window.tabs.current_editor(), other)
        self.assertEqual(self.execution.state, WAITING_INPUT)    # sigue esperando
        self.assertTrue(self.panel.input_enabled)
        self.send("A")
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)


# ======================================================================
# Sesiones terminadas, antiguas o distintas
# ======================================================================
class TestSessions(InputWindowTestCase):

    def test_after_halt_input_has_no_effect(self):
        self.run_program(LC3_GETC)
        self.wait_waiting()
        self.send("A")
        self.wait_finished()
        report = self.execution.report()
        self.assertIsNone(self.window.send_input("B"))
        self.assertIsNone(self.window.send_input("B", add_newline=True))
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report(), report)
        self.assertEqual(self.pending_input(), "")

    def test_after_stop_input_has_no_effect(self):
        self.run_program(LC3_GETC)
        self.wait_waiting()
        self.panel.input_field.setText("escrito")
        self.window.stop_action.trigger()
        self.assertEqual(self.execution.state, STOPPED)
        self.assertFalse(self.panel.input_enabled)
        self.assertEqual(self.panel.input_field.text(), "")       # se descartó
        self.assertIsNone(self.window.send_input("x"))
        self.assertEqual(self.pending_input(), "")
        self.assertEqual(self.execution.state, STOPPED)

    def test_input_cannot_go_to_another_session(self):
        self.run_program(LC3_GETC, "a.asm")
        self.wait_waiting()
        old_session = self.execution.session
        self.panel.input_field.setText("para a.asm")
        self.window.stop_execution()
        self.open("b.asm", LC3_GETC)
        self.assertTrue(self.window.run_current().ok)
        self.wait_waiting()
        new_session = self.execution.session
        self.assertIsNot(new_session, old_session)
        self.assertEqual(self.panel.input_field.text(), "")       # nada de la anterior
        self.assertIs(self.window._input_session, new_session)
        # Si el campo hubiera quedado ligado a la sesión vieja, no se entrega nada.
        self.window._input_session = old_session
        self.assertIsNone(self.window.send_input("x"))
        self.assertEqual(new_session.console.pending_input, "")
        self.assertEqual(old_session.console.pending_input, "")
        self.assertEqual(self.execution.state, WAITING_INPUT)
        self.window.stop_execution()


# ======================================================================
# Cierre durante la espera
# ======================================================================
class TestClosingWhileWaiting(InputWindowTestCase):

    def test_closing_the_tab(self):
        self.run_program(LC3_GETC)
        self.wait_waiting()
        self.assertTrue(self.window.tabs.close_current())
        self.process_events()
        self.assertEqual(self.execution.state, STOPPED)
        self.assertFalse(self.window.run_timer_active)
        self.assertFalse(self.panel.input_enabled)
        self.assertIsNone(self.window._input_session)
        self.assertIsNone(self.window._owner_link)
        self.assertIsNone(self.window.send_input("x"))

    def test_closing_the_window(self):
        self.window.show()
        self.run_program(LC3_GETC)
        self.wait_waiting()
        self.assertTrue(self.window.close())
        self.assertEqual(self.execution.state, STOPPED)
        self.assertFalse(self.window.run_timer_active)
        self.assertFalse(self.panel.input_enabled)
        self.assertIsNone(self.window._input_session)

    def test_destroying_the_window(self):
        window = MainWindow(project_root=self.tmp, prompter=FakePrompter())
        execution = window.execution
        window.set_architecture(Architecture.LC3)
        window.tabs.open_file(self.write_text("p.asm", LC3_GETC))
        window.run_current()
        self.wait_until(lambda: execution.state == WAITING_INPUT)
        window.hide()
        window.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.process_events()
        self.assertFalse(execution.active)
        count = execution.report().instruction_count
        for _ in range(5):
            self.process_events()
        self.assertEqual(execution.report().instruction_count, count)


# ======================================================================
# Sin cambios para el resto
# ======================================================================
class TestUnchanged(InputWindowTestCase):

    def test_programs_without_input(self):
        self.run_program(LC3_HELLO)
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "hola")
        self.assertFalse(self.panel.input_enabled)
        self.assertEqual(self.panel.sent_label.text(), "")

    def test_native_does_not_enable_input(self):
        # Etapa 3.2e: Nativo se ejecuta (en un QThread), pero nunca con entrada
        # interactiva: GETC sin entrada inicial recibe xFFFF y el programa termina.
        self.window.set_architecture(Architecture.NATIVE)
        self.open("n.asm", NATIVE_ECHO)
        self.assertTrue(self.window.run_current().ok)
        self.assertTrue(self.window.native_running)               # en curso
        self.assertFalse(self.panel.input_enabled)
        self.assertIsNone(self.window.send_input("x"))
        self.wait_finished()
        self.assertEqual(self.execution.state, HALTED)
        self.assertEqual(self.execution.report().output, "")
        self.assertFalse(self.panel.input_enabled)
        self.assertIsNone(self.window.send_input("x"))
        self.assertEqual(self.prompter.calls, [])


if __name__ == "__main__":
    unittest.main()
