"""
Pruebas de ide/ui/execution.py (fase 7, etapa 3.2a): el controlador de ejecución del
IDE, sin Qt.

Todo se ejecuta con llamadas deterministas a tick(), step(), feed()... sin
temporizadores ni hilos. Los resultados se comparan con los toolchains de
ide.core.toolchains (y, en el nativo, con ide.core.run), que ya están validados contra
las CLI.
"""

import os
import tempfile
import threading
import unittest
from unittest import mock

from ide.core import run as native_run
from ide.core.toolchains import (
    ERROR,
    HALTED,
    PAUSED,
    STEP_LIMIT,
    STOPPED,
    WAITING_INPUT,
    Architecture,
    SessionError,
    UnsupportedOperation,
    toolchain_for,
)
from ide.ui.assembly import AssemblyController
from ide.ui.execution import (
    ACTIONS,
    CHUNK_SIZE,
    IDLE,
    RUNNING,
    STATE_LABELS,
    UNAVAILABLE_REASONS,
    ExecutionController,
)

# --- programas nativos (sintaxis de Lab3C) ---------------------------------
NATIVE_HELLO = '.ORIG x3000\n    LEA R0, MSG\n    TRAP x22\n    HALT\nMSG: .STRINGZ "hola"\n.END\n'
NATIVE_ECHO = (".ORIG x3000\nLOOP:\n    TRAP x20\n    CMP R0, #-1\n    BRz FIN\n"
               "    TRAP x21\n    BRnzp LOOP\nFIN:\n    HALT\n.END\n")
NATIVE_ENDLESS = ".ORIG x3000\nL:  BRnzp L\n.END\n"
NATIVE_ODD_JUMP = ".ORIG x3000\n    LEA R1, #5\n    JMP R1\n    HALT\n.END\n"
NATIVE_BROKEN = ".ORIG x3000\n    ADD R0, R0\n    HALT\n.END\n"

# --- programas LC-3 ------------------------------------------------------------
LC3_HELLO = '.ORIG x3000\n        LEA R0 T\n        PUTS\n        HALT\nT .STRINGZ "hola"\n.END\n'
LC3_ECHO2 = ".ORIG x3000\n        GETC\n        OUT\n        GETC\n        OUT\n        HALT\n.END\n"
LC3_ENDLESS = ".ORIG x3000\nB BR B\n.END\n"
LC3_RESERVED = ".ORIG x3000\n        ADD R0 R0 #1\n        .FILL xD000\n.END\n"
LC3_COUNT = ".ORIG x3000\n        AND R1 R1 #0\n        ADD R1 R1 #1\n        ADD R1 R1 #1\n        HALT\n.END\n"
LC3_BROKEN = ".ORIG x3000\n        ADD R0 R0\n        HALT\n.END\n"
# Imprime 300 asteriscos con un bucle: muchas instrucciones y salida en varios tramos.
LC3_STARS = (".ORIG x3000\n        LD R1 N\n        LD R0 C\nL       OUT\n        ADD R1 R1 #-1\n"
             "        BRp L\n        HALT\nN .FILL #300\nC .FILL x2A\n.END\n")
# Lee líneas con IN hasta recibir '.', haciendo eco con OUT.
LC3_IN_LOOP = (".ORIG x3000\nL       IN\n        LD R1 P\n        ADD R1 R0 R1\n"
               "        BRz F\n        BRnzp L\nF       HALT\nP .FILL #-46\n.END\n")
LC3_CALLER = (".ORIG x3000\n.EXTERNAL MATH-DOBLE\n        LD R0 V\n        LD R1 F\n"
              "        JSRR R1\n        HALT\nV .FILL #21\nF .FILL MATH-DOBLE\n.END\n")
DOBLE = "DOBLE   ADD R0 R0 R0\n        RET\n.END\n"

BENCHMARK_MAIN = "/home/gregor/Escritorio/benchmark_actual/main_grupo27.asm"


def controller_for(architecture, chunk_size=CHUNK_SIZE, **toolchain_options):
    factory = (lambda arch: toolchain_for(arch, **toolchain_options)) if toolchain_options \
        else toolchain_for
    assembly = AssemblyController(architecture, toolchain_factory=factory)
    return ExecutionController(assembly, chunk_size=chunk_size)


def run_to_end(controller, limit=100_000):
    """Llama a tick() mientras la ejecución avance sola; devuelve (salida, eventos)."""
    output, events = [], []
    for _ in range(limit):
        if not controller.needs_tick:
            break
        event = controller.tick()
        output.append(event.output)
        events.append(event)
    else:
        raise AssertionError("la ejecución no se detuvo")
    return "".join(output), events


class TempDirMixin:
    def setUp(self):
        super().setUp()
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.addCleanup(self._tmp.cleanup)

    def write(self, relative, text):
        path = os.path.join(self.tmp, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path


# ======================================================================
# Inicio: reensamblado del texto actual
# ======================================================================
class TestStart(TempDirMixin, unittest.TestCase):
    def test_initial_state(self):
        controller = controller_for(Architecture.LC3)
        self.assertEqual(controller.state, IDLE)
        self.assertFalse(controller.active)
        self.assertFalse(controller.needs_tick)
        self.assertIsNone(controller.report())
        self.assertEqual(controller.status_text(), "Ejecución: Listo")

    def test_start_assembles_the_given_text_not_the_file_on_disk(self):
        path = self.write("p.asm", LC3_ENDLESS)          # en disco: un bucle infinito
        controller = controller_for(Architecture.LC3)
        started = controller.start(LC3_HELLO, path)       # en el editor: hola
        self.assertTrue(started.ok)
        output, _ = run_to_end(controller)
        self.assertEqual(output, "hola")
        self.assertEqual(controller.state, HALTED)
        with open(path, encoding="utf-8") as handle:     # no se guardó nada
            self.assertEqual(handle.read(), LC3_ENDLESS)

    def test_unsaved_document(self):
        controller = controller_for(Architecture.LC3)
        started = controller.start(LC3_HELLO, None)
        self.assertTrue(started.ok)
        self.assertEqual(controller.document_name, "sin título")
        self.assertIn("sin título", started.header)

    def test_assembly_failure_does_not_create_a_session(self):
        for architecture, text in ((Architecture.LC3, LC3_BROKEN),
                                   (Architecture.NATIVE, NATIVE_BROKEN)):
            with self.subTest(architecture=architecture):
                controller = controller_for(architecture)
                started = controller.start(text, None)
                self.assertFalse(started.ok)
                self.assertFalse(started.assembly.ok)
                self.assertTrue(started.assembly.rows)        # filas para Problemas
                self.assertEqual(started.header, "")
                self.assertIsNone(controller.session)
                self.assertEqual(controller.state, IDLE)
                self.assertFalse(controller.active)

    def test_configuration_failure_does_not_create_a_session(self):
        controller = controller_for(Architecture.LC3,
                                    library_dirs=[os.path.join(self.tmp, "no-existe")])
        started = controller.start(LC3_HELLO, None)
        self.assertFalse(started.ok)
        self.assertEqual(started.assembly.failure.kind, "configuración")
        self.assertIsNone(controller.session)

    def test_session_creation_failure_is_reported_without_a_session(self):
        controller = controller_for(Architecture.LC3)
        toolchain = controller.assembly.toolchain()
        with mock.patch.object(toolchain, "start", side_effect=RuntimeError("roto")):
            started = controller.start(LC3_HELLO, None)
        self.assertFalse(started.ok)
        self.assertTrue(started.assembly.ok)
        self.assertEqual(started.failure.kind, "interno")
        self.assertIn("RuntimeError: roto", started.failure.message)
        self.assertIsNone(controller.session)

    def test_uses_the_selected_architecture_and_identifies_the_document(self):
        document = object()
        controller = controller_for(Architecture.NATIVE)
        controller.assembly.select(Architecture.LC3)
        started = controller.start(LC3_HELLO, "/x/y/prog.asm", document)
        self.assertTrue(started.ok)
        self.assertIs(controller.architecture, Architecture.LC3)
        self.assertEqual(started.header, "=== Ejecución de prog.asm · LC-3 ===")
        self.assertTrue(controller.owns(document))
        self.assertFalse(controller.owns(object()))
        self.assertEqual(controller.status_text(), "Ejecución: Ejecutando · prog.asm · LC-3")

    def test_explicit_name_overrides_the_path(self):
        controller = controller_for(Architecture.NATIVE)
        started = controller.start(NATIVE_HELLO, None, name="Nuevo 1")
        self.assertEqual(started.header, "=== Ejecución de Nuevo 1 · Nativo (Lab3C) ===")

    def test_selector_change_does_not_affect_an_active_session(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_HELLO, None)
        controller.assembly.select(Architecture.NATIVE)
        self.assertIs(controller.architecture, Architecture.LC3)
        output, _ = run_to_end(controller)
        self.assertEqual(output, "hola")

    def test_library_from_lib_folder_next_to_the_document(self):
        self.write("lib/math.asm", DOBLE)
        path = self.write("p.asm", "")
        controller = controller_for(Architecture.LC3)
        self.assertTrue(controller.start(LC3_CALLER, path).ok)
        run_to_end(controller)
        self.assertEqual(controller.state, HALTED)
        self.assertEqual(controller.report().registers[0], 42)


# ======================================================================
# Una sola sesión
# ======================================================================
class TestSingleSession(unittest.TestCase):
    def test_cannot_start_while_active(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ENDLESS, None)
        with self.assertRaises(SessionError):
            controller.start(LC3_HELLO, None)

    def test_can_start_again_after_finishing(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_HELLO, None, name="a.asm")
        run_to_end(controller)
        self.assertFalse(controller.active)
        self.assertEqual(controller.state, HALTED)          # se conserva el final
        self.assertEqual(controller.report().output, "hola")
        started = controller.start(LC3_COUNT, None, name="b.asm")
        self.assertTrue(started.ok)
        self.assertEqual(controller.document_name, "b.asm")
        self.assertEqual(controller.state, RUNNING)

    def test_can_start_again_after_stopping(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ENDLESS, None)
        controller.tick()
        controller.stop()
        self.assertTrue(controller.start(LC3_HELLO, None).ok)

    def test_failed_assembly_keeps_the_previous_finished_session(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_HELLO, None, name="a.asm")
        run_to_end(controller)
        self.assertFalse(controller.start(LC3_BROKEN, None).ok)
        self.assertEqual(controller.state, HALTED)
        self.assertEqual(controller.document_name, "a.asm")


# ======================================================================
# LC-3: ejecución por tramos
# ======================================================================
class TestLC3Run(TempDirMixin, unittest.TestCase):
    def assert_same_as_toolchain(self, text, input_text="", chunk_size=7, max_steps=None):
        toolchain = toolchain_for(Architecture.LC3)
        expected = toolchain.run(toolchain.build(text), input_text, max_steps)
        controller = controller_for(Architecture.LC3, chunk_size=chunk_size)
        self.assertTrue(controller.start(text, None, input_text=input_text,
                                         max_steps=max_steps).ok)
        output, events = run_to_end(controller)
        report = controller.report()
        self.assertEqual(output, expected.output)
        self.assertEqual(report.output, expected.output)
        self.assertEqual(report.stop_reason, expected.stop_reason)
        self.assertEqual(report.instruction_count, expected.instruction_count)
        self.assertEqual(report.pc, expected.pc)
        self.assertEqual(report.registers, expected.registers)
        self.assertEqual(report.condition, expected.condition)
        self.assertEqual(report.error, expected.error)
        return events

    def test_chunks_give_the_same_result_as_toolchain_run(self):
        events = self.assert_same_as_toolchain(LC3_STARS)
        self.assertGreater(len(events), 100)                   # muchos tramos
        self.assertEqual(sum(bool(e.output) for e in events) > 1, True)   # salida parcial

    def test_with_initial_input(self):
        self.assert_same_as_toolchain(LC3_ECHO2, input_text="ab")

    def test_runtime_error(self):
        self.assert_same_as_toolchain(LC3_RESERVED)

    def test_step_limit_is_the_total_of_the_session(self):
        self.assert_same_as_toolchain(LC3_ENDLESS, chunk_size=7, max_steps=50)

    def test_chunk_size_is_respected(self):
        controller = controller_for(Architecture.LC3, chunk_size=100)
        controller.start(LC3_ENDLESS, None)
        for expected in (100, 200, 300):
            event = controller.tick()
            self.assertEqual(event.state, RUNNING)
            self.assertEqual(event.report.instruction_count, expected)
            self.assertFalse(event.finished)

    def test_default_chunk_is_bounded(self):
        controller = controller_for(Architecture.LC3)
        self.assertEqual(controller.chunk_size, CHUNK_SIZE)
        self.assertLessEqual(CHUNK_SIZE, 20_000)
        controller.start(LC3_ENDLESS, None)
        self.assertEqual(controller.tick().report.instruction_count, CHUNK_SIZE)

    def test_invalid_chunk_size(self):
        with self.assertRaises(ValueError):
            controller_for(Architecture.LC3, chunk_size=0)

    def test_final_event_has_a_summary(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_COUNT, None)
        event = controller.tick()
        self.assertTrue(event.finished)
        self.assertTrue(event.changed)
        self.assertEqual(event.previous, RUNNING)
        self.assertEqual(event.state, HALTED)
        self.assertIn("Finalizado (HALT)", event.summary)
        self.assertIn("Instrucciones ejecutadas: 4", event.summary)
        self.assertFalse(controller.needs_tick)
        with self.assertRaises(SessionError):
            controller.tick()

    def test_runtime_error_summary_has_the_source_location(self):
        path = self.write("prog.asm", LC3_RESERVED)
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_RESERVED, path)
        event = controller.tick()
        self.assertEqual(event.state, ERROR)
        self.assertIn("Error de ejecución", event.summary)
        self.assertIn("x3001 (prog.asm:3)", event.summary)
        self.assertIn("IllegalOpcodeError", event.summary)

    def test_step_limit_summary(self):
        controller = controller_for(Architecture.LC3, chunk_size=10)
        controller.start(LC3_ENDLESS, None, max_steps=25)
        run_to_end(controller)
        self.assertEqual(controller.state, STEP_LIMIT)
        self.assertIn("Límite de instrucciones alcanzado", controller.status_text())

    def test_status_text_follows_the_state(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_HELLO, "/a/p.asm")
        run_to_end(controller)
        self.assertEqual(controller.status_text(), "Ejecución: Finalizado (HALT) · p.asm · LC-3")

    @unittest.skipUnless(os.path.isfile(BENCHMARK_MAIN), "benchmark no disponible")
    def test_benchmark_main_matches_toolchain_run(self):
        with open(BENCHMARK_MAIN, encoding="utf-8") as handle:
            text = handle.read()
        toolchain = toolchain_for(Architecture.LC3)
        expected = toolchain.run(toolchain.build(text, BENCHMARK_MAIN))
        controller = controller_for(Architecture.LC3)
        self.assertTrue(controller.start(text, BENCHMARK_MAIN).ok)
        output, _ = run_to_end(controller)
        self.assertEqual(output, expected.output)
        self.assertEqual(controller.state, expected.stop_reason)
        self.assertEqual(controller.report().instruction_count, expected.instruction_count)


# ======================================================================
# LC-3: detener, pausar, continuar
# ======================================================================
class TestLC3Control(unittest.TestCase):
    def test_stop_between_chunks(self):
        controller = controller_for(Architecture.LC3, chunk_size=1_000)
        controller.start(LC3_ENDLESS, None)
        for _ in range(3):
            controller.tick()
        event = controller.stop()
        self.assertEqual(event.state, STOPPED)
        self.assertTrue(event.finished)
        self.assertEqual(event.report.instruction_count, 3_000)   # no avanzó más
        self.assertIn("Detenido por el usuario", event.summary)
        self.assertNotIn("Finalizado", event.summary)
        self.assertFalse(controller.active)
        self.assertFalse(controller.needs_tick)

    def test_stopped_is_not_halted(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_HELLO, None)
        controller.stop()
        self.assertEqual(controller.state, STOPPED)
        self.assertFalse(controller.report().ok)
        self.assertEqual(STATE_LABELS[STOPPED], "Detenido por el usuario")

    def test_stop_without_session(self):
        controller = controller_for(Architecture.LC3)
        with self.assertRaises(SessionError):
            controller.stop()
        controller.start(LC3_HELLO, None)
        run_to_end(controller)
        with self.assertRaises(SessionError):
            controller.stop()

    def test_stop_while_waiting_input(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ECHO2, None)
        controller.tick()
        self.assertEqual(controller.state, WAITING_INPUT)
        self.assertEqual(controller.stop().state, STOPPED)

    def test_pause_and_resume(self):
        controller = controller_for(Architecture.LC3, chunk_size=50)
        controller.start(LC3_ENDLESS, None)
        controller.tick()
        event = controller.pause()
        self.assertEqual(event.state, PAUSED)
        self.assertFalse(controller.needs_tick)
        self.assertTrue(controller.active)
        with self.assertRaises(SessionError):
            controller.tick()
        count = controller.report().instruction_count
        event = controller.resume()
        self.assertEqual(event.state, RUNNING)
        self.assertTrue(controller.needs_tick)
        self.assertEqual(controller.tick().report.instruction_count, count + 50)

    def test_pause_before_the_first_chunk(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_HELLO, None)
        self.assertEqual(controller.pause().state, PAUSED)
        self.assertEqual(controller.report().instruction_count, 0)

    def test_pause_and_resume_give_the_same_result(self):
        toolchain = toolchain_for(Architecture.LC3)
        expected = toolchain.run(toolchain.build(LC3_STARS))
        controller = controller_for(Architecture.LC3, chunk_size=13)
        controller.start(LC3_STARS, None)
        output = []
        while controller.active:
            output.append(controller.tick().output)
            if controller.active:
                output.append(controller.pause().output)
                output.append(controller.step().output)
                output.append(controller.resume().output)
        self.assertEqual("".join(output), expected.output)
        self.assertEqual(controller.report().instruction_count, expected.instruction_count)


# ======================================================================
# LC-3: entrada interactiva
# ======================================================================
class TestLC3Input(unittest.TestCase):
    def test_waits_without_blocking_and_continues_after_feed(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ECHO2, None)
        event = controller.tick()
        self.assertEqual(event.state, WAITING_INPUT)
        self.assertEqual(controller.status_text(), "Ejecución: Esperando entrada · sin título · LC-3")
        self.assertFalse(controller.needs_tick)              # no se llama a tick esperando
        with self.assertRaises(SessionError):
            controller.tick()
        event = controller.feed("x")
        self.assertEqual(event.previous, WAITING_INPUT)
        self.assertEqual(event.state, RUNNING)
        self.assertTrue(controller.needs_tick)
        self.assertEqual(controller.tick().state, WAITING_INPUT)   # segundo GETC
        controller.feed("y")
        output, _ = run_to_end(controller)
        self.assertEqual(controller.report().output, "xy")       # GETC sin eco; OUT sí
        self.assertEqual(controller.state, HALTED)

    def test_type_ahead_is_kept(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ECHO2, None)
        controller.feed("ab")                                    # antes del primer tramo
        run_to_end(controller)
        self.assertEqual(controller.state, HALTED)
        self.assertEqual(controller.report().output, "ab")

    def test_submit_line_adds_the_newline(self):
        toolchain = toolchain_for(Architecture.LC3)
        expected = toolchain.run(toolchain.build(LC3_IN_LOOP), "1\n.\n")
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_IN_LOOP, None)
        output = [controller.tick().output]
        self.assertEqual(controller.state, WAITING_INPUT)
        output.append(controller.submit_line("1").output)
        while controller.active:
            if controller.state == WAITING_INPUT:
                output.append(controller.submit_line(".").output)
            else:
                output.append(controller.tick().output)
        self.assertEqual("".join(output), expected.output)
        self.assertEqual(controller.state, HALTED)

    def test_feed_while_paused_and_waiting_stays_paused(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ECHO2, None, paused=True)
        event = controller.step()                       # GETC sin entrada
        self.assertEqual(event.state, WAITING_INPUT)
        self.assertIn("espera entrada", event.trace)
        self.assertTrue(event.trace.startswith("[sin avanzar]"))
        self.assertEqual(controller.feed("q").state, PAUSED)
        self.assertFalse(controller.needs_tick)

    def test_pause_while_waiting(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ECHO2, None)
        controller.tick()
        self.assertEqual(controller.pause().state, WAITING_INPUT)
        self.assertEqual(controller.feed("q").state, PAUSED)

    def test_feed_requires_text(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ECHO2, None)
        with self.assertRaises(TypeError):
            controller.feed(5)

    def test_feed_without_session(self):
        controller = controller_for(Architecture.LC3)
        with self.assertRaises(SessionError):
            controller.feed("a")


# ======================================================================
# LC-3: paso a paso
# ======================================================================
class TestLC3Step(TempDirMixin, unittest.TestCase):
    def test_start_paused_and_step(self):
        path = self.write("c.asm", LC3_COUNT)
        controller = controller_for(Architecture.LC3)
        started = controller.start(LC3_COUNT, path, paused=True)
        self.assertTrue(started.ok)
        self.assertEqual(controller.state, PAUSED)
        self.assertFalse(controller.needs_tick)
        self.assertEqual(controller.location(), (path, 2))
        event = controller.step()
        self.assertEqual(event.state, PAUSED)
        self.assertEqual(event.report.pc, 0x3001)
        self.assertEqual(event.report.instruction_count, 1)
        self.assertEqual(controller.location(), (path, 3))
        self.assertTrue(event.trace.startswith("[instrucción 1] x3000 (c.asm:2) → PC=x3001"))
        self.assertIn("R1=x0000", event.trace)
        self.assertIn("CC=Z", event.trace)
        event = controller.step()
        self.assertEqual(event.report.registers[1], 1)
        self.assertIn("CC=P", event.trace)
        controller.step()
        event = controller.step()                            # HALT
        self.assertEqual(event.state, HALTED)
        self.assertTrue(event.finished)
        self.assertEqual(event.report.registers[1], 2)
        with self.assertRaises(SessionError):
            controller.step()

    def test_location_of_an_unsaved_document(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_COUNT, None, name="Nuevo", paused=True)
        self.assertEqual(controller.location(), (None, 2))
        self.assertIn("(Nuevo:2)", controller.step().trace)

    def test_location_outside_the_image(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_COUNT, None, paused=True)
        self.assertIsNone(controller.location(0x5000))

    def test_step_equals_toolchain_run(self):
        toolchain = toolchain_for(Architecture.LC3)
        expected = toolchain.run(toolchain.build(LC3_STARS))
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_STARS, None, paused=True)
        output = []
        while controller.active:
            output.append(controller.step().output)
        self.assertEqual("".join(output), expected.output)
        self.assertEqual(controller.report().registers, expected.registers)
        self.assertEqual(controller.report().instruction_count, expected.instruction_count)

    def test_step_into_runtime_error(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_RESERVED, None, paused=True)
        controller.step()
        event = controller.step()
        self.assertEqual(event.state, ERROR)
        self.assertTrue(event.trace.startswith("[sin avanzar] x3001"))
        self.assertIn("IllegalOpcodeError", event.summary)

    def test_step_while_running_is_rejected(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ENDLESS, None)
        with self.assertRaises(SessionError):
            controller.step()

    def test_step_while_waiting_is_rejected(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ECHO2, None, paused=True)
        controller.step()
        with self.assertRaises(SessionError):
            controller.step()

    def test_step_limit_by_steps(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ENDLESS, None, paused=True, max_steps=2)
        self.assertEqual(controller.step().state, PAUSED)
        event = controller.step()                    # agota el límite total
        self.assertEqual(event.state, STEP_LIMIT)
        self.assertEqual(event.report.instruction_count, 2)
        toolchain = toolchain_for(Architecture.LC3)
        expected = toolchain.run(toolchain.build(LC3_ENDLESS), max_steps=2)
        self.assertEqual(expected.stop_reason, STEP_LIMIT)
        self.assertEqual(expected.instruction_count, 2)

    def test_resume_after_steps(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_HELLO, None, paused=True)
        controller.step()
        controller.resume()
        output, _ = run_to_end(controller)
        self.assertEqual(controller.report().output, "hola")


# ======================================================================
# Nativo
# ======================================================================
class TestNative(unittest.TestCase):
    def assert_same_as_ide_core_run(self, text, input_text=""):
        build_result = toolchain_for(Architecture.NATIVE).build(text).original
        expected = native_run.run_build(build_result, input_text).result
        controller = controller_for(Architecture.NATIVE)
        self.assertTrue(controller.start(text, None, input_text=input_text).ok)
        self.assertTrue(controller.needs_tick)
        event = controller.tick()                        # una sola ejecución completa
        self.assertTrue(event.finished)
        self.assertFalse(controller.needs_tick)
        report = controller.report()
        self.assertEqual(event.output, expected.output)
        self.assertEqual(report.output, expected.output)
        self.assertEqual(report.instruction_count, expected.instruction_count)
        self.assertEqual(report.pc, expected.pc)
        self.assertEqual(report.registers, tuple(expected.registers))
        self.assertIsNone(report.condition)
        return event

    def test_hello(self):
        event = self.assert_same_as_ide_core_run(NATIVE_HELLO)
        self.assertEqual(event.state, HALTED)
        self.assertIn("Finalizado (HALT)", event.summary)

    def test_input_is_given_completely_before_running(self):
        event = self.assert_same_as_ide_core_run(NATIVE_ECHO, "abc")
        self.assertEqual(event.output, "abc")

    def test_without_input_getc_gets_xffff(self):
        event = self.assert_same_as_ide_core_run(NATIVE_ECHO, "")
        self.assertEqual(event.state, HALTED)
        self.assertEqual(event.output, "")

    def test_runtime_error(self):
        event = self.assert_same_as_ide_core_run(NATIVE_ODD_JUMP)
        self.assertEqual(event.state, ERROR)
        self.assertIn("MisalignedAddressError", event.summary)
        self.assertIn("Error en x", event.summary)

    def test_step_limit(self):
        event = self.assert_same_as_ide_core_run(NATIVE_ENDLESS)
        self.assertEqual(event.state, STEP_LIMIT)
        self.assertEqual(event.report.instruction_count, native_run.DEFAULT_MAX_STEPS)

    def test_unsupported_operations(self):
        controller = controller_for(Architecture.NATIVE)
        controller.start(NATIVE_ENDLESS, None)
        for operation in (controller.step, controller.pause, controller.resume,
                          lambda: controller.feed("a"), lambda: controller.submit_line("a")):
            with self.assertRaises(UnsupportedOperation):
                operation()
        with self.assertRaises(SessionError):
            controller.start(NATIVE_HELLO, None)                 # una sola sesión

    def test_cannot_start_paused(self):
        controller = controller_for(Architecture.NATIVE)
        with self.assertRaises(UnsupportedOperation):
            controller.start(NATIVE_HELLO, None, paused=True)
        self.assertIsNone(controller.session)

    def test_cannot_stop_while_running(self):
        controller = controller_for(Architecture.NATIVE)
        controller.start(NATIVE_ENDLESS, None)
        work = controller.begin_work()
        self.assertTrue(controller.busy)
        with self.assertRaises(UnsupportedOperation):
            controller.stop()
        work()
        event = controller.end_work(work)
        self.assertEqual(event.state, STEP_LIMIT)

    def test_work_runs_in_another_thread(self):
        controller = controller_for(Architecture.NATIVE)
        controller.start(NATIVE_ECHO, None, input_text="hey")
        work = controller.begin_work()
        thread = threading.Thread(target=work)
        thread.start()
        thread.join(timeout=30)
        self.assertFalse(thread.is_alive())
        event = controller.end_work(work)
        self.assertEqual(event.output, "hey")
        self.assertEqual(event.state, HALTED)


# ======================================================================
# Trabajo en curso (begin_work / end_work)
# ======================================================================
class TestWork(unittest.TestCase):
    def test_everything_is_rejected_while_busy(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ENDLESS, None)
        work = controller.begin_work()
        self.assertTrue(controller.busy)
        self.assertFalse(controller.needs_tick)
        for operation in (controller.tick, controller.begin_work, controller.step,
                          controller.pause, controller.resume, controller.stop,
                          lambda: controller.feed("a")):
            with self.assertRaises(SessionError):
                operation()
        with self.assertRaises(SessionError):
            controller.start(LC3_HELLO, None)
        with self.assertRaises(SessionError):
            controller.end_work(work)                     # todavía no terminó
        work()
        controller.end_work(work)
        self.assertFalse(controller.busy)

    def test_end_work_requires_the_current_work(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ENDLESS, None)
        work = controller.begin_work()
        work()
        controller.end_work(work)
        with self.assertRaises(SessionError):
            controller.end_work(work)

    def test_unexpected_failure_ends_the_session(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ENDLESS, None)
        with mock.patch.object(controller.session, "advance",
                               side_effect=RuntimeError("defecto")):
            event = controller.tick()
        self.assertEqual(event.state, ERROR)
        self.assertEqual(event.failure.kind, "interno")
        self.assertIn("RuntimeError: defecto", event.summary)
        self.assertFalse(controller.active)
        self.assertFalse(controller.busy)

    def test_begin_work_only_while_running(self):
        controller = controller_for(Architecture.LC3)
        with self.assertRaises(SessionError):
            controller.begin_work()
        controller.start(LC3_HELLO, None, paused=True)
        with self.assertRaises(SessionError):
            controller.begin_work()


# ======================================================================
# Acciones habilitadas
# ======================================================================
class TestEnabledActions(unittest.TestCase):
    def test_without_document(self):
        for architecture in Architecture:
            controller = controller_for(architecture)
            self.assertEqual(controller.enabled_actions(has_document=False), frozenset())

    def test_idle_native(self):
        controller = controller_for(Architecture.NATIVE)
        self.assertEqual(controller.enabled_actions(), {"run", "run_with_input"})

    def test_idle_lc3(self):
        controller = controller_for(Architecture.LC3)
        self.assertEqual(controller.enabled_actions(), {"run", "step"})

    def test_idle_follows_the_selector(self):
        controller = controller_for(Architecture.LC3)
        controller.assembly.select(Architecture.NATIVE)
        self.assertEqual(controller.enabled_actions(), {"run", "run_with_input"})

    def test_lc3_running(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ENDLESS, None)
        self.assertEqual(controller.enabled_actions(), {"pause", "stop", "send_input"})

    def test_lc3_paused(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ENDLESS, None, paused=True)
        self.assertEqual(controller.enabled_actions(),
                         {"resume", "step", "stop", "send_input"})

    def test_lc3_waiting_input(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ECHO2, None)
        controller.tick()
        self.assertEqual(controller.enabled_actions(), {"pause", "stop", "send_input"})
        controller.pause()
        self.assertEqual(controller.enabled_actions(), {"resume", "stop", "send_input"})

    def test_lc3_busy(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ENDLESS, None)
        controller.begin_work()
        # Un tramo LC-3 dura milisegundos en el hilo de la interfaz: nada se dispara
        # mientras tanto, pero las acciones no cambian de aspecto.
        self.assertEqual(controller.enabled_actions(), {"pause", "stop", "send_input"})

    def test_native_running_disables_everything(self):
        controller = controller_for(Architecture.NATIVE)
        controller.start(NATIVE_ENDLESS, None)
        self.assertEqual(controller.enabled_actions(), frozenset())
        controller.begin_work()
        self.assertEqual(controller.enabled_actions(), frozenset())

    def test_after_finishing_run_is_enabled_again(self):
        for architecture, text in ((Architecture.LC3, LC3_HELLO),
                                   (Architecture.NATIVE, NATIVE_HELLO)):
            with self.subTest(architecture=architecture):
                controller = controller_for(architecture)
                controller.start(text, None)
                run_to_end(controller)
                self.assertIn("run", controller.enabled_actions())
                self.assertNotIn("stop", controller.enabled_actions())

    def test_actions_are_known(self):
        self.assertEqual(set(ACTIONS), {"run", "run_with_input", "step", "pause", "resume",
                                        "stop", "send_input"})
        for architecture in Architecture:
            for controller_state in (controller_for(architecture),):
                self.assertTrue(controller_state.enabled_actions() <= set(ACTIONS))

    def test_unavailable_reasons(self):
        native = controller_for(Architecture.NATIVE)
        for action in ("step", "pause", "resume", "stop", "send_input"):
            self.assertTrue(native.unavailable_reason(action))
        self.assertIsNone(native.unavailable_reason("run"))
        self.assertIn("paso a paso", native.unavailable_reason("step"))
        lc3 = controller_for(Architecture.LC3)
        self.assertIsNone(lc3.unavailable_reason("step"))
        self.assertIsNone(lc3.unavailable_reason("stop"))
        self.assertTrue(lc3.unavailable_reason("run_with_input"))
        self.assertEqual(lc3.unavailable_reason("step", Architecture.NATIVE),
                         UNAVAILABLE_REASONS[Architecture.NATIVE]["step"])

    def test_reason_follows_the_active_session(self):
        controller = controller_for(Architecture.LC3)
        controller.start(LC3_ENDLESS, None)
        controller.assembly.select(Architecture.NATIVE)
        self.assertIsNone(controller.unavailable_reason("step"))

    def test_reasons_match_capabilities(self):
        """Ninguna acción se declara no disponible si la arquitectura la permite."""
        for architecture in Architecture:
            capabilities = toolchain_for(architecture).capabilities
            reasons = UNAVAILABLE_REASONS[architecture]
            self.assertEqual("step" in reasons, not capabilities.step)
            self.assertEqual("pause" in reasons, not capabilities.pause)
            self.assertEqual("send_input" in reasons, not capabilities.interactive_input)


# ======================================================================
# Estructura
# ======================================================================
class TestStructure(unittest.TestCase):
    def test_no_qt_and_no_direct_simulator_imports(self):
        import ast
        import ide.ui.execution as module
        with open(module.__file__, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module)
        roots = {name.split(".")[0] for name in imported}
        self.assertFalse(roots & {"PySide6", "PyQt5", "PyQt6", "lc3", "simulator",
                                  "assembler", "threading"}, imported)
        self.assertEqual({name for name in imported if name.startswith("ide")},
                         {"ide.core.toolchains", "ide.ui.assembly"})

    def test_python_310_syntax(self):
        import ast
        import ide.ui.execution as module
        for path in (module.__file__, __file__):
            with open(path, encoding="utf-8") as handle:
                ast.parse(handle.read(), feature_version=(3, 10))


if __name__ == "__main__":
    unittest.main()
