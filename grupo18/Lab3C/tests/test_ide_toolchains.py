"""
Pruebas de ide/core/toolchains.py (fase 7, etapa 2): la capa común del IDE para el
toolchain nativo y el LC-3. Sin Qt.

Se usan programas pequeños escritos en memoria y bibliotecas en carpetas temporales;
el benchmark de la cátedra no hace falta.
"""

import os
import tempfile
import unittest

from ide.core import run as native_run
from ide.core.build import BuildResult, assemble_text
from ide.core.toolchains import (
    ERROR,
    HALTED,
    PAUSED,
    READY,
    STAGE_ASSEMBLY,
    STAGE_LIBRARY,
    STAGE_LINK,
    STEP_LIMIT,
    STOPPED,
    WAITING_INPUT,
    Architecture,
    LC3Toolchain,
    NativeToolchain,
    SessionError,
    UnsupportedOperation,
    toolchain_for,
)
from lc3.linker.image import LinkedImage
from lc3.simulator.result import ExecutionResult, StopReason
from lc3.toolchain import BuildOutcome
from lc3.toolchain import build as lc3_build
from lc3.toolchain import run as lc3_run
from simulator.runner import RunResult, RunStatus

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
LC3_RESERVED = ".ORIG x3000\n        .FILL xD000\n.END\n"
LC3_COUNT = ".ORIG x3000\n        AND R1 R1 #0\n        ADD R1 R1 #1\n        ADD R1 R1 #1\n        HALT\n.END\n"
LC3_CALLER = (".ORIG x3000\n.EXTERNAL MATH-DOBLE\n        LD R0 V\n        LD R1 F\n"
              "        JSRR R1\n        HALT\nV .FILL #21\nF .FILL MATH-DOBLE\n.END\n")
DOBLE_VIA_BASE = (".EXTERNAL BASE-SUMA\nDOBLE   ST R7 G\n        LD R1 F\n        JSRR R1\n"
                  "        LD R7 G\n        RET\nG .FILL #0\nF .FILL BASE-SUMA\n.END\n")
SUMA = "SUMA    ADD R0 R0 R0\n        RET\n.END\n"


class TreeMixin:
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
# Selección
# ======================================================================
class TestSelection(unittest.TestCase):

    def test_native(self):
        toolchain = toolchain_for(Architecture.NATIVE)
        self.assertIsInstance(toolchain, NativeToolchain)
        self.assertIs(toolchain.build(NATIVE_HELLO).architecture, Architecture.NATIVE)

    def test_lc3_by_value_and_options(self):
        toolchain = toolchain_for("lc3", library_dirs=["/x"])
        self.assertIsInstance(toolchain, LC3Toolchain)
        self.assertEqual(toolchain.effective_library_dirs("/a/b.asm"), ["/x"])

    def test_unknown_architecture(self):
        with self.assertRaises(ValueError):
            toolchain_for("arm")


# ======================================================================
# Construcción
# ======================================================================
class TestNativeBuild(TreeMixin, unittest.TestCase):

    def test_build_from_memory_keeps_the_original_result(self):
        report = NativeToolchain().build(NATIVE_HELLO)
        self.assertTrue(report.ok)
        self.assertIsInstance(report.original, BuildResult)
        self.assertEqual(report.artifact, assemble_text(NATIVE_HELLO).program)
        self.assertEqual(report.diagnostics, ())

    def test_unsaved_document_is_built_from_the_given_text_not_from_disk(self):
        path = self.write("p.asm", NATIVE_BROKEN)            # en disco, roto
        report = NativeToolchain().build(NATIVE_HELLO, path)  # en el editor, correcto
        self.assertTrue(report.ok)
        self.assertEqual(report.path, path)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "p.bin")))  # no escribe nada

    def test_build_error_keeps_phase_line_source_and_document_path(self):
        report = NativeToolchain().build(NATIVE_BROKEN, "/proyecto/p.asm")
        self.assertFalse(report.ok)
        self.assertIsNone(report.artifact)
        diagnostic = report.errors[0]
        self.assertEqual((diagnostic.stage, diagnostic.severity, diagnostic.filename,
                          diagnostic.line, diagnostic.detail),
                         (STAGE_ASSEMBLY, "error", "/proyecto/p.asm", 2, "sintaxis"))
        self.assertEqual(diagnostic.source.strip(), "ADD R0, R0")
        self.assertIs(diagnostic.original, report.original.diagnostics[0])
        self.assertEqual(report.warnings, ())
        self.assertEqual(report.failed_stage, STAGE_ASSEMBLY)


class TestLC3Build(TreeMixin, unittest.TestCase):

    def test_build_from_memory_keeps_the_original_outcome(self):
        report = LC3Toolchain().build(LC3_HELLO)
        self.assertTrue(report.ok)
        self.assertIsInstance(report.original, BuildOutcome)
        self.assertIsInstance(report.artifact, LinkedImage)
        self.assertEqual(report.artifact, lc3_build(LC3_HELLO).image)

    def test_unsaved_document_uses_the_editor_text(self):
        path = self.write("p.asm", "basura @@@\n")
        report = LC3Toolchain(library_dirs=[]).build(LC3_HELLO, path)
        self.assertTrue(report.ok)
        self.assertEqual(report.original.root, "p")              # nombre desde la ruta

    def test_library_folders_and_transitive_dependencies(self):
        a = os.path.dirname(self.write("a/math.asm", DOBLE_VIA_BASE))
        b = os.path.dirname(self.write("b/base.asm", SUMA))
        self.write("a/roto.asm", "no es assembly @@@\n")
        report = LC3Toolchain(library_dirs=[a, b]).build(LC3_CALLER)
        self.assertTrue(report.ok, [d.message for d in report.diagnostics])
        self.assertEqual([m.name for m in report.original.modules], ["programa", "math", "base"])
        result = LC3Toolchain(library_dirs=[a, b]).run(report)
        self.assertEqual(result.registers[0], 42)

    def test_default_library_folder_comes_from_the_document_path(self):
        self.write("lib/math.asm", DOBLE_VIA_BASE)
        self.write("lib/base.asm", SUMA)
        root = os.path.join(self.tmp, "nuevo.asm")             # no existe en disco
        toolchain = LC3Toolchain()
        self.assertEqual(toolchain.effective_library_dirs(root), [os.path.join(self.tmp, "lib")])
        self.assertTrue(toolchain.build(LC3_CALLER, root).ok)
        self.assertFalse(toolchain.build(LC3_CALLER).ok)          # sin ruta no hay lib/

    def test_root_inside_its_library_folder_is_excluded(self):
        lib = os.path.dirname(self.write("lib/base.asm", SUMA))
        self.write("lib/math.asm", DOBLE_VIA_BASE)
        root = self.write("lib/principal.asm", LC3_CALLER)
        report = LC3Toolchain(library_dirs=[lib]).build(LC3_CALLER, root)
        self.assertTrue(report.ok)
        self.assertEqual(report.warnings, ())

    def test_errors_keep_their_stage(self):
        syntax = LC3Toolchain(library_dirs=[]).build(".ORIG x3000\n ADD R0 R0\n.END\n", "/d/p.asm")
        self.assertEqual((syntax.failed_stage, syntax.errors[0].filename, syntax.errors[0].line),
                         (STAGE_ASSEMBLY, "/d/p.asm", 2))
        self.assertTrue(syntax.errors[0].detail)
        link = LC3Toolchain(library_dirs=[]).build(LC3_CALLER, "/d/p.asm")
        self.assertEqual((link.failed_stage, link.errors[0].line), (STAGE_LINK, 8))
        a = os.path.dirname(self.write("a/math.asm", SUMA))
        b = os.path.dirname(self.write("b/math.asm", SUMA))
        ambiguous = LC3Toolchain(library_dirs=[a, b]).build(LC3_CALLER, "/d/p.asm")
        self.assertEqual(ambiguous.failed_stage, STAGE_LIBRARY)
        self.assertIs(ambiguous.errors[0].original, ambiguous.original.errors[0])

    def test_warnings_are_kept(self):
        report = LC3Toolchain().build(".ORIG x3000\n.EXTERNAL X-Y\n        HALT\n.END\n")
        self.assertTrue(report.ok)
        self.assertEqual(len(report.warnings), 1)
        self.assertEqual(report.warnings[0].severity, "advertencia")
        self.assertEqual(report.warnings[0].stage, STAGE_ASSEMBLY)
        self.assertEqual(len(report.original.warnings), 1)

    def test_missing_library_folder_is_a_configuration_error(self):
        with self.assertRaises(NotADirectoryError):
            LC3Toolchain(library_dirs=[os.path.join(self.tmp, "no")]).build(LC3_HELLO)


class TestNoMixing(unittest.TestCase):

    def test_a_report_only_runs_in_its_own_architecture(self):
        native, lc3 = NativeToolchain(), LC3Toolchain()
        with self.assertRaises(ValueError):
            lc3.run(native.build(NATIVE_HELLO))
        with self.assertRaises(ValueError):
            native.run(lc3.build(LC3_HELLO))
        with self.assertRaises(ValueError):
            native.start(lc3.build(LC3_HELLO))

    def test_failed_build_cannot_run(self):
        with self.assertRaises(ValueError):
            NativeToolchain().run(NativeToolchain().build(NATIVE_BROKEN))
        with self.assertRaises(ValueError):
            LC3Toolchain().start(LC3Toolchain().build("basura @@@"))

    def test_same_text_is_different_in_each_architecture(self):
        # La sintaxis nativa (etiquetas con ':' , comas) y la LC-3 no son la misma ISA.
        self.assertTrue(NativeToolchain().build(NATIVE_ECHO).ok)
        self.assertFalse(LC3Toolchain().build("CMP R0, #-1\n.END\n").ok)


# ======================================================================
# Ejecución completa
# ======================================================================
class TestRun(unittest.TestCase):

    def test_native_simple_program_output_and_final_state(self):
        toolchain = NativeToolchain()
        report = toolchain.run(toolchain.build(NATIVE_HELLO))
        expected = native_run.run_build(assemble_text(NATIVE_HELLO)).result
        self.assertTrue(report.ok)
        self.assertEqual(report.stop_reason, HALTED)
        self.assertEqual(report.output, "hola")
        self.assertEqual((report.instruction_count, report.pc, report.registers),
                         (expected.instruction_count, expected.pc, tuple(expected.registers)))
        self.assertIsNone(report.condition)                 # la ISA nativa no lo informa
        self.assertIsInstance(report.original, RunResult)
        self.assertEqual(report.original, expected)

    def test_lc3_simple_program_output_and_final_state(self):
        toolchain = LC3Toolchain()
        build = toolchain.build(LC3_HELLO)
        report = toolchain.run(build)
        expected = lc3_run(build.original)
        self.assertEqual((report.stop_reason, report.output), (HALTED, "hola"))
        self.assertEqual(report.instruction_count, expected.state.instruction_count)
        self.assertEqual(report.pc, expected.state.pc)
        self.assertEqual(report.registers, tuple(expected.state.registers))
        self.assertIn(report.condition, ("N", "Z", "P"))
        self.assertIsInstance(report.original, ExecutionResult)
        self.assertEqual(report.original.stop_reason, StopReason.HALTED)

    def test_input_is_passed_through(self):
        native = NativeToolchain()
        self.assertEqual(native.run(native.build(NATIVE_ECHO), "abc").output, "abc")
        lc3 = LC3Toolchain()
        self.assertEqual(lc3.run(lc3.build(LC3_ECHO2), "xy").output, "xy")
        exhausted = lc3.run(lc3.build(LC3_ECHO2), "x")
        self.assertEqual((exhausted.stop_reason, exhausted.output), (WAITING_INPUT, "x"))

    def test_step_limit(self):
        native = NativeToolchain()
        report = native.run(native.build(NATIVE_ENDLESS), max_steps=25)
        self.assertEqual((report.stop_reason, report.instruction_count), (STEP_LIMIT, 25))
        self.assertIs(report.original.status, RunStatus.INSTRUCTION_LIMIT)
        lc3 = LC3Toolchain()
        report = lc3.run(lc3.build(LC3_ENDLESS), max_steps=25)
        self.assertEqual((report.stop_reason, report.instruction_count), (STEP_LIMIT, 25))
        self.assertFalse(report.ok)

    def test_execution_errors(self):
        native = NativeToolchain()
        report = native.run(native.build(NATIVE_ODD_JUMP))
        self.assertEqual(report.stop_reason, ERROR)
        self.assertEqual(report.error.type, report.original.error_type)
        self.assertEqual(report.error.pc, report.original.pc)
        self.assertIsNone(report.error.address)
        lc3 = LC3Toolchain()
        report = lc3.run(lc3.build(LC3_RESERVED))
        self.assertEqual(report.stop_reason, ERROR)
        self.assertEqual((report.error.type, report.error.pc),
                         (report.original.error.type, 0x3000))


# ======================================================================
# Sesiones
# ======================================================================
class TestLC3Session(unittest.TestCase):

    def start(self, source, input_text="", max_steps=None):
        toolchain = LC3Toolchain()
        return toolchain.start(toolchain.build(source), input_text, max_steps)

    def test_start_and_state(self):
        session = self.start(LC3_COUNT)
        self.assertEqual(session.state, READY)
        self.assertTrue(session.capabilities.step and session.capabilities.interactive_input)
        report = session.report()
        self.assertEqual((report.stop_reason, report.instruction_count, report.pc),
                         (READY, 0, 0x3000))

    def test_step_by_step(self):
        session = self.start(LC3_COUNT)
        self.assertEqual(session.step(), PAUSED)
        self.assertEqual(session.step(), PAUSED)
        self.assertEqual(session.report().registers[1], 1)
        self.assertEqual(session.step(), PAUSED)
        self.assertEqual(session.step(), HALTED)
        report = session.report()
        self.assertEqual((report.registers[1], report.instruction_count), (2, 4))
        with self.assertRaises(SessionError):
            session.step()

    def test_advance_in_chunks_equals_a_full_run(self):
        toolchain = LC3Toolchain()
        build = toolchain.build(LC3_ECHO2)
        session = toolchain.start(build, "ab")
        states = [session.advance(2) for _ in range(3)]
        self.assertEqual(states, [PAUSED, PAUSED, HALTED])
        full = toolchain.run(build, "ab")
        self.assertEqual(session.report().output, full.output)
        self.assertEqual(session.report().instruction_count, full.instruction_count)

    def test_interactive_input(self):
        session = self.start(LC3_ECHO2)
        self.assertEqual(session.advance(), WAITING_INPUT)
        with self.assertRaises(SessionError):
            session.advance()                              # primero hay que dar entrada
        session.feed("a")
        self.assertEqual(session.state, PAUSED)
        self.assertEqual(session.advance(), WAITING_INPUT)
        self.assertEqual(session.take_output(), "a")
        session.feed("b")
        self.assertEqual(session.advance(), HALTED)
        self.assertEqual(session.take_output(), "b")
        self.assertEqual(session.report().output, "ab")

    def test_total_step_limit(self):
        session = self.start(LC3_ENDLESS, max_steps=10)
        self.assertEqual(session.advance(4), PAUSED)
        self.assertEqual(session.advance(100), STEP_LIMIT)
        self.assertEqual(session.report().instruction_count, 10)

    def test_stop(self):
        session = self.start(LC3_ENDLESS)
        session.advance(50)
        self.assertEqual(session.stop(), STOPPED)
        self.assertTrue(session.finished)
        self.assertEqual(session.report().stop_reason, STOPPED)
        self.assertEqual(session.report().instruction_count, 50)
        with self.assertRaises(SessionError):
            session.advance()
        with self.assertRaises(SessionError):
            session.feed("x")

    def test_execution_error_ends_the_session(self):
        session = self.start(LC3_RESERVED)
        self.assertEqual(session.step(), ERROR)
        self.assertEqual(session.report().error.pc, 0x3000)
        self.assertTrue(session.finished)


class TestNativeSession(unittest.TestCase):

    def start(self, source, input_text=""):
        toolchain = NativeToolchain()
        return toolchain.start(toolchain.build(source), input_text)

    def test_capabilities_are_honest(self):
        session = self.start(NATIVE_HELLO)
        caps = session.capabilities
        self.assertEqual((caps.step, caps.pause, caps.interactive_input), (False, False, False))
        self.assertEqual(session.state, READY)
        self.assertIsNone(session.report().instruction_count)

    def test_runs_completely_in_one_advance(self):
        session = self.start(NATIVE_ECHO, "xyz")
        self.assertEqual(session.advance(), HALTED)
        self.assertEqual(session.take_output(), "xyz")
        self.assertEqual(session.take_output(), "")
        self.assertIsInstance(session.report().original, RunResult)
        with self.assertRaises(SessionError):
            session.advance()

    def test_unsupported_operations_are_rejected_clearly(self):
        session = self.start(NATIVE_ECHO)
        with self.assertRaises(UnsupportedOperation):
            session.step()
        with self.assertRaises(UnsupportedOperation):
            session.feed("a")
        with self.assertRaises(UnsupportedOperation):
            session.advance(10)                            # tramos parciales
        self.assertEqual(session.state, READY)             # nada se ejecutó

    def test_stop_only_before_running(self):
        session = self.start(NATIVE_HELLO)
        self.assertEqual(session.stop(), STOPPED)
        with self.assertRaises(SessionError):
            session.advance()
        finished = self.start(NATIVE_HELLO)
        finished.advance()
        self.assertEqual(finished.stop(), HALTED)          # ya terminó: no cambia


if __name__ == "__main__":
    unittest.main()
