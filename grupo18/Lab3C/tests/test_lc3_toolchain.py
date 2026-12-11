"""
Pruebas de lc3/toolchain.py (fase 7, etapa 1): construcción con bibliotecas bajo
demanda, diagnósticos y ejecución.

Los programas se escriben en carpetas temporales. Las pruebas con el benchmark real
usan LC3_BENCHMARK_DIR o /home/gregor/Escritorio/benchmark_actual (solo lectura) y se
omiten si no existe. Ninguna prueba usa benchmark_lc3.
"""

import ast
import glob
import os
import tempfile
import unittest

from lc3.assembler.assembler import assemble_file
from lc3.linker import Linker
from lc3.simulator.result import StopReason
from lc3.toolchain import (
    STAGE_ASSEMBLY,
    STAGE_LIBRARY,
    STAGE_LINK,
    STAGE_READ,
    BuildOutcome,
    build,
    build_file,
    default_library_dirs,
    library_catalog,
    run,
)
from tests._lc3_support import BENCHMARK_DIR

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MINIMAL = ".ORIG x3000\n        HALT\n.END\n"

# Raíz que duplica R0 con DOBLE del módulo `math` (o el que se indique).
def caller(module="MATH", label="DOBLE", value=21):
    return (f".ORIG x3000\n"
            f".EXTERNAL {module}-{label}\n"
            f"        LD R0 VALOR\n"
            f"        LD R1 FUNC\n"
            f"        JSRR R1\n"
            f"        HALT\n"
            f"VALOR   .FILL #{value}\n"
            f"FUNC    .FILL {module}-{label}\n"
            f".END\n")


DOBLE = "DOBLE   ADD R0 R0 R0\n        RET\n.END\n"


class TreeTestCase(unittest.TestCase):
    """Una carpeta temporal con ayuda para escribir archivos."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.addCleanup(self._tmp.cleanup)

    def write(self, relative, text):
        path = os.path.join(self.root, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def dir(self, relative):
        path = os.path.join(self.root, relative)
        os.makedirs(path, exist_ok=True)
        return path

    def names(self, outcome):
        return [m.name for m in outcome.modules]


# ======================================================================
# Construcción
# ======================================================================
class TestBuild(TreeTestCase):

    def test_minimal_program_without_dependencies(self):
        outcome = build(MINIMAL)
        self.assertTrue(outcome.ok)
        self.assertEqual(outcome.diagnostics, ())
        self.assertEqual(self.names(outcome), ["programa"])
        self.assertEqual(outcome.image.origin, 0x3000)
        self.assertEqual(run(outcome).stop_reason, StopReason.HALTED)

    def test_one_external_dependency(self):
        lib = self.dir("lib")
        self.write("lib/math.asm", DOBLE)
        outcome = build(caller(), library_dirs=[lib])
        self.assertTrue(outcome.ok, [str(d) for d in outcome.diagnostics])
        self.assertEqual(self.names(outcome), ["programa", "math"])
        self.assertEqual(outcome.modules[1].path, os.path.join(lib, "math.asm"))
        self.assertEqual(run(outcome).state.registers[0], 42)

    def test_transitive_dependencies_across_folders(self):
        a, b = self.dir("a"), self.dir("b")
        self.write("a/math.asm", ".EXTERNAL BASE-SUMA\n"
                                 "DOBLE   ST R7 GUARDA\n"
                                 "        LD R1 F\n"
                                 "        JSRR R1\n"
                                 "        LD R7 GUARDA\n"
                                 "        RET\n"
                                 "GUARDA  .FILL #0\n"
                                 "F       .FILL BASE-SUMA\n.END\n")
        self.write("b/base.asm", "SUMA    ADD R0 R0 R0\n        RET\n.END\n")
        outcome = build(caller(), library_dirs=[a, b])
        self.assertTrue(outcome.ok, [str(d) for d in outcome.diagnostics])
        self.assertEqual(self.names(outcome), ["programa", "math", "base"])
        self.assertEqual(run(outcome).state.registers[0], 42)

    def test_alias_without_group_prefix(self):
        lib = self.dir("lib")
        self.write("lib/g5_math.asm", DOBLE)
        outcome = build(caller("MATH"), library_dirs=[lib])
        self.assertTrue(outcome.ok)
        self.assertEqual(self.names(outcome), ["programa", "g5_math"])

    def test_full_name_wins_over_alias_like_the_linker(self):
        lib = self.dir("lib")
        self.write("lib/math.asm", DOBLE)
        self.write("lib/g5_math.asm", "DOBLE   AND R0 R0 #0\n        RET\n.END\n")
        outcome = build(caller("MATH"), library_dirs=[lib])
        self.assertTrue(outcome.ok)
        self.assertEqual(self.names(outcome), ["programa", "math"])
        self.assertEqual(run(outcome).state.registers[0], 42)

    def test_module_names_are_case_insensitive_labels_are_not(self):
        lib = self.dir("lib")
        self.write("lib/Math.asm", DOBLE)
        self.assertTrue(build(caller("MATH"), library_dirs=[lib]).ok)
        outcome = build(caller("MATH", "doble"), library_dirs=[lib])
        self.assertFalse(outcome.ok)
        self.assertEqual(outcome.failed_stage, STAGE_LINK)

    def test_root_inside_the_library_folder_is_excluded(self):
        lib = self.dir("lib")
        self.write("lib/math.asm", DOBLE)
        root = self.write("lib/principal.asm", caller())
        outcome = build_file(root, [lib])
        self.assertTrue(outcome.ok, [str(d) for d in outcome.diagnostics])
        self.assertEqual(self.names(outcome), ["principal", "math"])
        self.assertEqual(outcome.warnings, ())

    def test_root_inside_the_library_folder_can_be_a_dependency_of_nobody_else(self):
        lib = self.dir("lib")
        root = self.write("lib/math.asm", ".ORIG x3000\n        HALT\n.END\n")
        catalog = library_catalog([lib], exclude=root, exclude_name="math")
        self.assertEqual(catalog.files, {})
        self.assertTrue(build_file(root, [lib]).ok)

    def test_a_library_file_with_the_root_name_is_shadowed_with_a_warning(self):
        other = self.dir("otra")
        self.write("otra/principal.asm", "X .FILL #0\n.END\n")
        root = self.write("principal.asm", MINIMAL)
        outcome = build_file(root, [other])
        self.assertTrue(outcome.ok)
        self.assertEqual(len(outcome.warnings), 1)
        self.assertEqual(outcome.warnings[0].stage, STAGE_LIBRARY)
        self.assertIn("mismo nombre", outcome.warnings[0].message)

    def test_missing_module_is_reported_by_the_linker_with_its_line(self):
        lib = self.dir("lib")
        self.write("lib/math.asm", DOBLE)
        root = self.write("p.asm", caller("NOEXISTE"))
        outcome = build_file(root, [lib])
        self.assertFalse(outcome.ok)
        error = outcome.errors[0]
        self.assertEqual((error.stage, error.filename, error.line), (STAGE_LINK, root, 8))
        self.assertIn("NOEXISTE", error.message)
        self.assertEqual(self.names(outcome), ["p"])           # no se cargó nada

    def test_ambiguous_alias_is_reported_and_nothing_is_chosen(self):
        lib = self.dir("lib")
        self.write("lib/g1_math.asm", DOBLE)
        self.write("lib/g2_math.asm", DOBLE)
        root = self.write("p.asm", caller("MATH"))
        outcome = build_file(root, [lib])
        self.assertFalse(outcome.ok)
        error = outcome.errors[0]
        self.assertEqual((error.stage, error.filename, error.line), (STAGE_LIBRARY, root, 8))
        self.assertIn("g1_math", error.message)
        self.assertIn("g2_math", error.message)
        self.assertEqual(self.names(outcome), ["p"])

    def test_same_module_in_two_folders_is_ambiguous(self):
        a, b = self.dir("a"), self.dir("b")
        first = self.write("a/math.asm", DOBLE)
        second = self.write("b/math.asm", DOBLE)
        outcome = build(caller(), library_dirs=[a, b])
        self.assertFalse(outcome.ok)
        self.assertEqual(outcome.errors[0].stage, STAGE_LIBRARY)
        self.assertIn(first, outcome.errors[0].message)
        self.assertIn(second, outcome.errors[0].message)

    def test_unused_broken_library_file_is_never_assembled(self):
        lib = self.dir("lib")
        self.write("lib/math.asm", DOBLE)
        self.write("lib/roto.asm", "ESTO NO ES ASSEMBLY @@@\n")
        self.write("lib/binario.asm", "")
        with open(os.path.join(lib, "latin1.asm"), "wb") as handle:
            handle.write(b"\xff\xfe\x00 basura")
        outcome = build(caller(), library_dirs=[lib])
        self.assertTrue(outcome.ok, [str(d) for d in outcome.diagnostics])
        self.assertEqual(self.names(outcome), ["programa", "math"])

    def test_unused_external_declaration_loads_nothing(self):
        lib = self.dir("lib")
        self.write("lib/math.asm", "ESTO NO ES ASSEMBLY @@@\n")
        outcome = build(".ORIG x3000\n.EXTERNAL MATH-DOBLE\n        HALT\n.END\n",
                        library_dirs=[lib])
        self.assertTrue(outcome.ok)
        self.assertEqual(self.names(outcome), ["programa"])

    def test_broken_library_file_that_is_used_reports_its_file_and_line(self):
        lib = self.dir("lib")
        broken = self.write("lib/math.asm", "DOBLE   ADD R0 R0 R0\n        XYZ R1\n        RET\n.END\n")
        outcome = build(caller(), library_dirs=[lib])
        self.assertFalse(outcome.ok)
        error = outcome.errors[0]
        self.assertEqual((error.stage, error.filename, error.line), (STAGE_ASSEMBLY, broken, 2))
        self.assertEqual(error.source.strip(), "XYZ R1")

    def test_syntax_error_in_the_root(self):
        root = self.write("p.asm", ".ORIG x3000\n        ADD R0 R0\n        HALT\n.END\n")
        outcome = build_file(root, [])
        self.assertFalse(outcome.ok)
        error = outcome.errors[0]
        self.assertEqual((error.stage, error.filename, error.line, error.severity),
                         (STAGE_ASSEMBLY, root, 2, "error"))
        self.assertTrue(error.detail)
        self.assertIn("p.asm:2: ensamblado: error:", str(error))
        self.assertIsNone(outcome.image)

    def test_link_error_label_missing_in_an_existing_module(self):
        lib = self.dir("lib")
        self.write("lib/math.asm", DOBLE)
        root = self.write("p.asm", caller("MATH", "TRIPLE"))
        outcome = build_file(root, [lib])
        self.assertFalse(outcome.ok)
        error = outcome.errors[0]
        self.assertEqual((error.stage, error.filename, error.line), (STAGE_LINK, root, 8))
        self.assertIn("TRIPLE", error.message)

    def test_unreadable_root(self):
        outcome = build_file(os.path.join(self.root, "no_existe.asm"), [])
        self.assertFalse(outcome.ok)
        self.assertEqual(outcome.failed_stage, STAGE_READ)
        path = self.write("x.asm", "")
        with open(path, "wb") as handle:
            handle.write(b"\xff\xfe\xfa")
        self.assertEqual(build_file(path, []).failed_stage, STAGE_READ)

    def test_missing_library_folder_is_a_usage_error(self):
        with self.assertRaises(NotADirectoryError):
            build(MINIMAL, library_dirs=[os.path.join(self.root, "no_existe")])

    def test_default_library_folder_is_lib_next_to_the_root(self):
        self.write("lib/math.asm", DOBLE)
        root = self.write("p.asm", caller())
        self.assertEqual(default_library_dirs(root), [os.path.join(self.root, "lib")])
        self.assertTrue(build_file(root).ok)
        alone = self.write("sola/q.asm", MINIMAL)
        self.assertEqual(default_library_dirs(alone), [])
        self.assertEqual(default_library_dirs(None), [])

    def test_editor_text_and_disk_file_give_the_same_result(self):
        lib = self.dir("lib")
        self.write("lib/math.asm", DOBLE)
        root = self.write("p.asm", caller())
        with open(root, encoding="utf-8") as handle:
            text = handle.read()
        from_text, from_disk = build(text, root, [lib]), build_file(root, [lib])
        self.assertEqual(from_text.image, from_disk.image)
        self.assertEqual(from_text.diagnostics, from_disk.diagnostics)
        self.assertEqual(from_text.modules, from_disk.modules)
        unsaved = build(caller(value=5), root, [lib])           # texto sin guardar
        self.assertEqual(run(unsaved).state.registers[0], 10)

    def test_build_never_raises_for_program_errors_and_rejects_bad_types(self):
        self.assertIsInstance(build("basura @@@"), BuildOutcome)
        with self.assertRaises(TypeError):
            build(b".ORIG x3000\n")


# ======================================================================
# Ejecución
# ======================================================================
ECHO = (".ORIG x3000\n"
        "        GETC\n        OUT\n        GETC\n        OUT\n        HALT\n.END\n")


class TestRun(unittest.TestCase):

    def test_successful_execution(self):
        result = run(build(".ORIG x3000\n        LEA R0 T\n        PUTS\n        HALT\n"
                           "T .STRINGZ \"hola\"\n.END\n"))
        self.assertEqual(result.stop_reason, StopReason.HALTED)
        self.assertEqual(result.output, "hola")

    def test_program_input(self):
        result = run(build(ECHO), input_text="ab")
        self.assertEqual((result.stop_reason, result.output), (StopReason.HALTED, "ab"))
        short = run(build(ECHO), input_text="a")
        self.assertEqual((short.stop_reason, short.output), (StopReason.INPUT_EXHAUSTED, "a"))

    def test_step_limit(self):
        result = run(build(".ORIG x3000\nBUCLE BR BUCLE\n.END\n"), max_steps=100)
        self.assertEqual(result.stop_reason, StopReason.STEP_LIMIT)
        self.assertEqual(result.state.instruction_count, 100)

    def test_execution_error(self):
        result = run(build(".ORIG x3000\n        .FILL xD000\n.END\n"))
        self.assertEqual(result.stop_reason, StopReason.ERROR)
        self.assertEqual(result.error.pc, 0x3000)

    def test_failed_build_cannot_run(self):
        with self.assertRaises(ValueError):
            run(build("basura @@@"))


# ======================================================================
# Independencia
# ======================================================================
class TestIndependence(unittest.TestCase):

    def imports(self, relative):
        with open(os.path.join(PROJECT_ROOT, relative), encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module)
        return {n.split(".")[0] for n in names}

    def test_toolchain_and_cli_only_use_lc3_and_the_standard_library(self):
        for relative in ("lc3/toolchain.py", "lc3/__main__.py"):
            outside = {n for n in self.imports(relative)
                       if n not in ("lc3", "__future__") and n not in _stdlib()}
            self.assertEqual(outside, set(), relative)


def _stdlib():
    import sys
    return set(getattr(sys, "stdlib_module_names", ())) or {
        "argparse", "ast", "contextlib", "dataclasses", "os", "sys", "typing"}


# ======================================================================
# Benchmark real
# ======================================================================
@unittest.skipUnless(os.path.isdir(BENCHMARK_DIR), f"no se encontró el benchmark en {BENCHMARK_DIR}")
class TestBenchmark(unittest.TestCase):

    def test_main_builds_the_same_image_as_linking_all_38_modules(self):
        outcome = build_file(os.path.join(BENCHMARK_DIR, "main_grupo27.asm"))
        self.assertTrue(outcome.ok)
        self.assertEqual(len(outcome.modules), 38)
        self.assertEqual(len(outcome.warnings), 2)               # .ORIG de g19 y g21
        paths = ([os.path.join(BENCHMARK_DIR, "main_grupo27.asm")]
                 + sorted(glob.glob(os.path.join(BENCHMARK_DIR, "lib", "*.asm"))))
        reference = Linker().link([assemble_file(p) for p in paths], root="main_grupo27")
        self.assertEqual(outcome.image.words, reference.words)
        self.assertEqual(outcome.image.origin, reference.origin)
        result = run(outcome)
        self.assertEqual(result.stop_reason, StopReason.HALTED)
        self.assertEqual(result.state.instruction_count, 357505)

    def test_only_needed_modules_are_loaded(self):
        """Cada archivo como raíz carga exactamente su clausura de dependencias, la misma
        que calcula el linker sobre el benchmark completo."""
        lib = os.path.join(BENCHMARK_DIR, "lib")
        full = build_file(os.path.join(BENCHMARK_DIR, "main_grupo27.asm")).image.dependencies

        def closure(name):
            seen, stack = {name}, [name]
            while stack:
                for child in full.get(stack.pop(), ()):
                    if child not in seen:
                        seen.add(child)
                        stack.append(child)
            return seen

        for path in sorted(glob.glob(os.path.join(lib, "*.asm"))):
            name = os.path.splitext(os.path.basename(path))[0]
            with self.subTest(root=name):
                outcome = build_file(path, [lib])
                self.assertTrue(outcome.ok, [str(d) for d in outcome.errors])
                self.assertEqual({m.name for m in outcome.modules}, closure(name))
        dq16 = build_file(os.path.join(lib, "g9_sqrt_nr_dq16.asm"), [lib])
        self.assertEqual(sorted(m.name for m in dq16.modules),
                         ["g9_sq9_math_helpers", "g9_sqrt_nr_dq16", "g9_sqrt_nr_q8"])

    def test_g19_and_g21_as_roots_inside_their_library_folder(self):
        lib = os.path.join(BENCHMARK_DIR, "lib")
        g19 = build_file(os.path.join(lib, "g19_cordic_multiplicacion.asm"), [lib])
        self.assertTrue(g19.ok)
        self.assertEqual(g19.image.origin, 0x3000)
        self.assertEqual(g19.warnings, ())
        self.assertIn("Resultado en formato Q7.8: 1536",
                      run(g19, input_text="512\n768\n").output)
        g21 = build_file(os.path.join(lib, "g21_senotaylor_subrutina.asm"), [lib])
        result = run(g21, input_text="60\n")
        self.assertEqual((result.stop_reason, result.output), (StopReason.HALTED, "60"))


if __name__ == "__main__":
    unittest.main()
