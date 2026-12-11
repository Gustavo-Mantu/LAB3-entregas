"""
Pruebas de la línea de comandos `python3 -m lc3` (fase 7, etapa 1).

main() se llama con flujos en memoria; una prueba ejecuta además el módulo como
proceso para comprobar el punto de entrada. Se verifica que la CLI produzca lo mismo
que lc3.toolchain.build + run con el mismo texto y las mismas carpetas.
"""

import io
import os
import subprocess
import sys
import tempfile
import unittest

from lc3 import __main__ as cli
from lc3.simulator.result import StopReason
from lc3.toolchain import build, build_file, run
from tests._lc3_support import BENCHMARK_DIR

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HELLO = ".ORIG x3000\n        LEA R0 T\n        PUTS\n        HALT\nT .STRINGZ \"hola\\n\"\n.END\n"
ECHO = ".ORIG x3000\n        GETC\n        OUT\n        GETC\n        OUT\n        HALT\n.END\n"
CALLER = (".ORIG x3000\n.EXTERNAL MATH-DOBLE\n        LD R0 V\n        LD R1 F\n"
          "        JSRR R1\n        ADD R0 R0 #0\n        BRz FIN\n        LEA R0 OK\n"
          "        PUTS\nFIN     HALT\nV .FILL #21\nF .FILL MATH-DOBLE\nOK .STRINGZ \"ok\"\n.END\n")
DOBLE = "DOBLE   ADD R0 R0 R0\n        RET\n.END\n"


class CliTestCase(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.addCleanup(self._tmp.cleanup)

    def write(self, relative, text, binary=False):
        path = os.path.join(self.root, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb" if binary else "w", **({} if binary else {"encoding": "utf-8"})) as h:
            h.write(text)
        return path

    def cli(self, *argv, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(list(argv), stdout=out, stderr=err, stdin=io.StringIO(stdin))
        return code, out.getvalue(), err.getvalue()


class TestExitCodes(CliTestCase):

    def test_0_halt_with_program_output_only_on_stdout(self):
        code, out, err = self.cli(self.write("p.asm", HELLO))
        self.assertEqual(code, cli.EXIT_OK)
        self.assertEqual(out, "hola\n")
        self.assertIn("--- Resumen LC-3 ---", err)
        self.assertIn("Estado:            HALTED", err)
        self.assertNotIn("Resumen", out)

    def test_2_usage_errors(self):
        program = self.write("p.asm", HELLO)
        self.assertEqual(self.cli()[0], cli.EXIT_USAGE)
        self.assertEqual(self.cli(program, "--max-steps", "0")[0], cli.EXIT_USAGE)
        self.assertEqual(self.cli(program, "--input", "a", "--input-file", "x")[0],
                         cli.EXIT_USAGE)
        code, _, err = self.cli(program, "--lib", os.path.join(self.root, "no_existe"))
        self.assertEqual(code, cli.EXIT_USAGE)
        self.assertIn("no existe la carpeta de biblioteca", err)

    def test_help_returns_0(self):
        code, out, _ = self.cli("--help")
        self.assertEqual(code, 0)
        self.assertIn("--lib", out)

    def test_3_unreadable_program_or_input(self):
        code, out, err = self.cli(os.path.join(self.root, "no_existe.asm"))
        self.assertEqual((code, out), (cli.EXIT_READ, ""))
        self.assertIn("lectura: error", err)
        latin = self.write("latin.asm", b"\xff\xfe\xfa", binary=True)
        self.assertEqual(self.cli(latin)[0], cli.EXIT_READ)
        program = self.write("p.asm", ECHO)
        self.assertEqual(self.cli(program, "--input-file",
                                  os.path.join(self.root, "nada.txt"))[0], cli.EXIT_READ)

    def test_4_syntax_error_shows_file_line_and_source(self):
        program = self.write("p.asm", ".ORIG x3000\n        ADD R0 R0\n        HALT\n.END\n")
        code, out, err = self.cli(program)
        self.assertEqual((code, out), (cli.EXIT_BUILD, ""))
        self.assertIn(f"{program}:2: ensamblado: error:", err)
        self.assertIn("    2 |         ADD R0 R0", err)
        self.assertIn("construcción fallida en la etapa de ensamblado", err)

    def test_4_link_error_missing_module(self):
        program = self.write("p.asm", CALLER)
        code, _, err = self.cli(program, "--no-lib")
        self.assertEqual(code, cli.EXIT_BUILD)
        self.assertIn(f"{program}:12: enlace: error:", err)

    def test_4_ambiguous_library_modules(self):
        self.write("a/math.asm", DOBLE)
        self.write("b/math.asm", DOBLE)
        program = self.write("p.asm", CALLER)
        code, _, err = self.cli(program, "--lib", os.path.join(self.root, "a"),
                                "--lib", os.path.join(self.root, "b"))
        self.assertEqual(code, cli.EXIT_BUILD)
        self.assertIn("biblioteca: error", err)
        self.assertIn("ambiguo", err)

    def test_5_execution_error(self):
        code, _, err = self.cli(self.write("p.asm", ".ORIG x3000\n        .FILL xD000\n.END\n"))
        self.assertEqual(code, cli.EXIT_EXECUTION)
        self.assertIn("error de ejecución:", err)
        self.assertIn("x3000", err)

    def test_6_step_limit(self):
        program = self.write("p.asm", ".ORIG x3000\nB BR B\n.END\n")
        code, _, err = self.cli(program, "--max-steps", "50")
        self.assertEqual(code, cli.EXIT_STEP_LIMIT)
        self.assertIn("Instrucciones:     50", err)

    def test_7_input_exhausted(self):
        code, out, err = self.cli(self.write("p.asm", ECHO), "--input", "a")
        self.assertEqual((code, out), (cli.EXIT_INPUT_EXHAUSTED, "a"))
        self.assertIn("INPUT_EXHAUSTED", err)


class TestInputAndLibraries(CliTestCase):

    def test_input_text_file_and_stdin(self):
        program = self.write("p.asm", ECHO)
        self.assertEqual(self.cli(program, "--input", "xy")[:2], (0, "xy"))
        data = self.write("entrada.txt", "zw")
        self.assertEqual(self.cli(program, "--input-file", data)[:2], (0, "zw"))
        self.assertEqual(self.cli(program, "--input-file", "-", stdin="qr")[:2], (0, "qr"))

    def test_default_library_folder_and_explicit_ones(self):
        self.write("lib/math.asm", DOBLE)
        program = self.write("p.asm", CALLER)
        self.assertEqual(self.cli(program)[:2], (0, "ok"))
        self.write("otra/g8_math.asm", DOBLE)
        code, out, err = self.cli(program, "--lib", os.path.join(self.root, "otra"))
        self.assertEqual((code, out), (0, "ok"))
        self.assertIn("g8_math", err)

    def test_unused_broken_library_file_does_not_matter(self):
        self.write("lib/math.asm", DOBLE)
        self.write("lib/roto.asm", "@@@ no es assembly\n")
        self.assertEqual(self.cli(self.write("p.asm", CALLER))[:2], (0, "ok"))


class TestEquivalenceWithTheToolchain(CliTestCase):

    def test_same_text_same_libraries_same_result(self):
        self.write("lib/math.asm", DOBLE)
        program = self.write("p.asm", CALLER)
        lib = os.path.join(self.root, "lib")
        with open(program, encoding="utf-8") as handle:
            text = handle.read()
        expected = run(build(text, program, [lib]))
        code, out, err = self.cli(program, "--lib", lib)
        self.assertEqual(out, expected.output)
        self.assertIn(f"Instrucciones:     {expected.state.instruction_count}", err)
        self.assertIn(f"PC final:          x{expected.state.pc:04X}", err)
        self.assertEqual(code, 0)

    def test_module_entry_point(self):
        program = self.write("p.asm", HELLO)
        done = subprocess.run([sys.executable, "-m", "lc3", program], cwd=PROJECT_ROOT,
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout, "hola\n")


@unittest.skipUnless(os.path.isdir(BENCHMARK_DIR), f"no se encontró el benchmark en {BENCHMARK_DIR}")
class TestBenchmarkCli(CliTestCase):

    def test_main_grupo27_matches_the_toolchain(self):
        program = os.path.join(BENCHMARK_DIR, "main_grupo27.asm")
        expected = run(build_file(program))
        code, out, err = self.cli(program)
        self.assertEqual(code, 0)
        self.assertEqual(out, expected.output)
        self.assertEqual(expected.state.instruction_count, 357505)
        self.assertIn("Instrucciones:     357505", err)
        self.assertIn("Módulos:           38", err)

    def test_g19_root_with_input(self):
        lib = os.path.join(BENCHMARK_DIR, "lib")
        code, out, _ = self.cli(os.path.join(lib, "g19_cordic_multiplicacion.asm"),
                                "--lib", lib, "--input", "512\n768\n")
        self.assertEqual(code, 0)
        self.assertIn("Resultado en formato Q7.8: 1536", out)
        self.assertEqual(expected_stop(lib), StopReason.HALTED)


def expected_stop(lib):
    outcome = build_file(os.path.join(lib, "g19_cordic_multiplicacion.asm"), [lib])
    return run(outcome, input_text="512\n768\n").stop_reason


if __name__ == "__main__":
    unittest.main()
