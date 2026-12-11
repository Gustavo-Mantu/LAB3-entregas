"""
Pruebas de ide/core/run.py (etapa 1).

Comprueban que ejecutar desde el núcleo del IDE es EQUIVALENTE a `python3 -m simulator`:
misma salida del programa (stdout), mismo resumen (stderr) y mismo código de salida.
También que ejecutar un programa recién ensamblado, sin pasar por el archivo, da el
mismo resultado que ejecutar su .bin.
"""

import inspect
import os
import unittest

from ide.core.build import assemble_text, build_file
from ide.core.files import read_input_text
from ide.core.run import (
    DEFAULT_MAX_STEPS,
    Execution,
    program_from_build,
    run_binary_file,
    run_build,
    run_loaded,
)
from simulator.loader import LoadedProgram, read_binary
from simulator.runner import RunStatus, run_program
from tests._ide_support import (
    DEMO_PROGRAMS,
    ProtectRepositoryFilesMixin,
    TempDirTestCase,
    demo_binary,
    demo_source,
    run_simulator_cli,
)

# Mensaje, instrucciones y memoria escrita de cada demo (ver docs/PROGRAMAS.md).
EXPECTED_DEMO_RESULTS = {
    "01_aritmetica_logica": ("OK: ARITMETICA Y LOGICA", 43, 144),
    "02_desplazamientos": ("OK: DESPLAZAMIENTOS", 34, 129),
    "03_comparaciones_saltos": ("OK: CMP Y SALTOS", 28, 122),
    "04_memoria": ("OK: MEMORIA", 51, 159),
    "05_subrutinas": ("OK: SUBRUTINAS Y SALTOS", 30, 158),
    "06_booth": ("OK: BOOTH Q7.8 - 18 CASOS", 5336, 508),
    "insertion_sort": ("OK: INSERTION SORT - 10 CASOS", 3057, 638),
}

ECHO_SOURCE = """\
.ORIG x3000
LOOP:
    TRAP x20        ; GETC -> R0
    CMP R0, #-1     ; fin de entrada
    BRz FIN
    TRAP x21        ; OUT
    BRnzp LOOP
FIN:
    HALT
.END
"""

ODD_JUMP_SOURCE = ".ORIG x3000\n    LEA R1, #5\n    JMP R1\n    HALT\n.END\n"
ENDLESS_SOURCE = ".ORIG x3000\nL:  BRnzp L\n.END\n"
NO_NEWLINE_SOURCE = '.ORIG x3000\n    LEA R0, MSG\n    TRAP x22\n    HALT\nMSG: .STRINGZ "sin salto"\n.END\n'


class CliComparisonMixin:
    """Ejecuta un binario con el IDE y con la CLI, y compara todo."""

    def assert_same_as_cli(self, binary, input_text=None, max_steps=None):
        argv = [binary]
        kwargs = {}
        if input_text is not None:
            input_path = self.write_text("entrada.txt", input_text)
            argv += ["--input-file", input_path]
            kwargs["input_text"] = read_input_text(input_path)
        if max_steps is not None:
            argv += ["--max-steps", str(max_steps)]
            kwargs["max_steps"] = max_steps

        execution = run_binary_file(binary, **kwargs)
        code, out, err = run_simulator_cli(argv)

        self.assertEqual(execution.exit_code, code)
        self.assertEqual(execution.output, out)
        self.assertEqual(execution.report(), err)
        return execution

    def binary_for(self, name, text):
        result = build_file(self.write_text(name + ".asm", text))
        self.assertTrue(result.ok, result.report())
        return result.binary_path


class TestRunBinaryFileMatchesTheCli(CliComparisonMixin, ProtectRepositoryFilesMixin,
                                     TempDirTestCase):

    def test_every_demo_binary(self):
        for name in DEMO_PROGRAMS:
            with self.subTest(program=name):
                execution = self.assert_same_as_cli(demo_binary(name))
                message, instructions, memory = EXPECTED_DEMO_RESULTS[name]
                self.assertTrue(execution.ok)
                self.assertEqual(execution.output, message)
                self.assertEqual(execution.result.instruction_count, instructions)
                self.assertEqual(execution.result.memory_bytes_written, memory)
                self.assertEqual(execution.binary_path, demo_binary(name))

    def test_instruction_limit(self):
        execution = self.assert_same_as_cli(demo_binary("06_booth"), max_steps=100)
        self.assertEqual(execution.result.status, RunStatus.INSTRUCTION_LIMIT)
        self.assertEqual(execution.exit_code, 5)
        self.assertEqual(execution.result.pc, 0x30EC)

    def test_default_limit_without_halt(self):
        execution = self.assert_same_as_cli(self.binary_for("bucle", ENDLESS_SOURCE))
        self.assertEqual(execution.result.instruction_count, DEFAULT_MAX_STEPS)

    def test_execution_error(self):
        execution = self.assert_same_as_cli(self.binary_for("impar", ODD_JUMP_SOURCE))
        self.assertEqual(execution.result.status, RunStatus.ERROR)
        self.assertEqual(execution.result.error_type, "MisalignedAddressError")
        self.assertEqual(execution.result.instruction_count, 1)
        self.assertEqual(execution.result.pc, 0x3002)

    def test_input_for_getc(self):
        execution = self.assert_same_as_cli(self.binary_for("eco", ECHO_SOURCE),
                                            input_text="hola\n")
        self.assertEqual(execution.output, "hola\n")
        self.assertEqual(execution.result.instruction_count, 29)

    def test_input_with_crlf_and_non_ascii(self):
        execution = self.assert_same_as_cli(self.binary_for("eco", ECHO_SOURCE),
                                            input_text="ñ\r\n€")
        self.assertEqual(execution.output, "ñ\r\n?")

    def test_without_input_getc_receives_end_of_input(self):
        execution = self.assert_same_as_cli(self.binary_for("eco", ECHO_SOURCE))
        self.assertEqual(execution.output, "")
        self.assertTrue(execution.ok)

    def test_output_without_final_newline(self):
        execution = self.assert_same_as_cli(self.binary_for("msg", NO_NEWLINE_SOURCE))
        self.assertEqual(execution.output, "sin salto")
        self.assertTrue(execution.report().startswith("\n--- Resumen"))

    def test_load_errors(self):
        cases = {
            "no_existe.bin": None,
            "vacio.bin": b"",
            "un_byte.bin": b"\x00",
            "origen_impar.bin": b"\x01\x30\x00\xc0",
            "no_entra.bin": b"\xfe\xff\x00\xc0\x00\xc0",
            "demasiado_grande.bin": b"\x00\x00" + bytes(65537),
        }
        for name, content in cases.items():
            with self.subTest(case=name):
                path = self.tmp_path(name) if content is None else self.write_text(name, content)
                execution = self.assert_same_as_cli(path)
                self.assertFalse(execution.loaded)
                self.assertEqual(execution.exit_code, 3)
                self.assertEqual(execution.output, "")
                self.assertEqual(execution.summary(), "")
                self.assertIsNotNone(execution.load_error)

    def test_a_directory_is_a_load_error(self):
        path = self.tmp_path("carpeta.bin")
        os.mkdir(path)
        execution = self.assert_same_as_cli(path)
        self.assertEqual(execution.exit_code, 3)

    def test_an_assembly_file_is_loaded_as_bytes_like_the_cli(self):
        # Comportamiento documentado del simulador: el formato no tiene firma.
        execution = self.assert_same_as_cli(demo_source("01_aritmetica_logica"))
        self.assertEqual(execution.exit_code, 4)


class TestRunBuildMatchesTheBinary(ProtectRepositoryFilesMixin, TempDirTestCase):
    """Ejecutar desde memoria (run_build) ≡ ejecutar el .bin escrito (run_binary_file)."""

    def test_every_demo_program(self):
        for name in DEMO_PROGRAMS:
            with self.subTest(program=name):
                build = build_file(self.copy_demo(name))
                self.assertTrue(build.ok)
                from_memory = run_build(build)
                from_file = run_binary_file(build.binary_path)
                self.assertEqual(from_memory.result, from_file.result)
                self.assertEqual(from_memory.report(), from_file.report())
                self.assertEqual(from_memory.binary_path, build.binary_path)

    def test_text_build_without_files(self):
        with open(demo_source("06_booth"), encoding="utf-8") as handle:
            build = assemble_text(handle.read())
        execution = run_build(build)
        self.assertIsNone(execution.binary_path)
        self.assertEqual(execution.result, run_binary_file(demo_binary("06_booth")).result)

    def test_program_from_build_equals_the_loader(self):
        build = build_file(self.copy_demo("04_memoria"))
        self.assertEqual(program_from_build(build.program), read_binary(build.binary_path))

    def test_a_failed_build_cannot_be_run(self):
        with self.assertRaises(ValueError):
            run_build(assemble_text(".ORIG x3000\nFOO\n"))

    def test_input_and_limit_are_forwarded(self):
        build = assemble_text(ECHO_SOURCE)
        self.assertEqual(run_build(build, input_text="ab").output, "ab")
        limited = run_build(build, input_text="abcdef", max_steps=3)
        self.assertEqual(limited.result.status, RunStatus.INSTRUCTION_LIMIT)
        self.assertEqual(limited.exit_code, 5)


class TestRunLoaded(unittest.TestCase):

    def test_same_result_as_run_program(self):
        program = read_binary(demo_binary("05_subrutinas"))
        self.assertEqual(run_loaded(program).result, run_program(program))

    def test_registers_are_available(self):
        execution = run_loaded(read_binary(demo_binary("01_aritmetica_logica")))
        self.assertEqual(len(execution.result.registers), 8)

    def test_each_run_is_independent(self):
        program = read_binary(demo_binary("insertion_sort"))
        self.assertEqual(run_loaded(program).result, run_loaded(program).result)

    def test_usage_errors_propagate_like_run_program(self):
        program = LoadedProgram(0x3000, bytes.fromhex("00C0"))
        with self.assertRaises(ValueError):
            run_loaded(program, max_steps=0)
        with self.assertRaises(TypeError):
            run_loaded(program, input_text=b"x")

    def test_default_limit_is_the_simulator_default(self):
        default = inspect.signature(run_program).parameters["max_steps"].default
        self.assertEqual(DEFAULT_MAX_STEPS, default)
        self.assertEqual(DEFAULT_MAX_STEPS, 100000)

    def test_execution_is_immutable(self):
        execution = Execution(load_error="x")
        with self.assertRaises(Exception):
            execution.load_error = "y"


if __name__ == "__main__":
    unittest.main()
