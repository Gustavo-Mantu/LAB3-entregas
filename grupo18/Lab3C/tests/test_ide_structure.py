"""
Pruebas de estructura del IDE (etapa 0).

Verifican la separación de capas acordada:
  - ide/core no importa Qt ni ide.ui; solo la biblioteca estándar, assembler y simulator;
    lc3 solo en ide/core/toolchains.py (adaptador del toolchain LC-3, fase 7);
  - assembler/ y simulator/ no importan el IDE;
  - lc3/ no importa el IDE ni el sistema nativo (assembler, simulator);
  - solo ide/ui importa PySide6;
  - `python3 -m ide` no necesita PySide6 para --check ni para informar que falta.
"""

import ast
import io
import os
import subprocess
import sys
import unittest

import ide.__main__ as ide_main
from tests._ide_support import PROJECT_ROOT, project_path

QT_MODULES = {"PySide6", "PyQt5", "PyQt6", "PySide2", "shiboken6"}
PROJECT_PACKAGES = {"assembler", "simulator", "ide", "tests"}


def _python_files(directory):
    for root, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in sorted(files):
            if name.endswith(".py"):
                yield os.path.join(root, name)


def _imported_modules(path, module_level_only=False):
    """Nombres completos de los módulos importados en `path`."""
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), filename=path)
    nodes = tree.body if module_level_only else ast.walk(tree)
    names = set()
    for node in nodes:
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def _top(name):
    return name.split(".")[0]


# El único módulo de ide/ que puede importar lc3 (adaptador del toolchain LC-3, fase 7).
LC3_ADAPTER = os.path.join("ide", "core", "toolchains.py")


def _is_lc3_adapter(path):
    return os.path.relpath(path, PROJECT_ROOT) == LC3_ADAPTER


class TestCoreDependencies(unittest.TestCase):
    """ide/core: Python puro, sin Qt, sin la interfaz gráfica."""

    def core_files(self):
        files = list(_python_files(project_path("ide", "core")))
        self.assertTrue(files, "ide/core no tiene módulos")
        return files

    def test_core_does_not_import_qt(self):
        for path in self.core_files():
            with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                qt = {m for m in _imported_modules(path) if _top(m) in QT_MODULES}
                self.assertEqual(qt, set())

    def test_core_does_not_import_the_user_interface(self):
        for path in self.core_files():
            with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                ui = {m for m in _imported_modules(path) if m.startswith("ide.ui")}
                self.assertEqual(ui, set())

    def test_core_only_uses_the_standard_library_and_the_project(self):
        allowed = set(sys.stdlib_module_names) | {"assembler", "simulator", "ide"}
        for path in self.core_files():
            with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                permitted = allowed | ({"lc3"} if _is_lc3_adapter(path) else set())
                external = {m for m in _imported_modules(path) if _top(m) not in permitted}
                self.assertEqual(external, set())

    def test_importing_the_core_does_not_load_qt(self):
        code = ("import sys, ide.core, ide.__main__; "
                "loaded = sorted(m for m in sys.modules if m.split('.')[0] in %r); "
                "print(loaded)" % (sorted(QT_MODULES),))
        completed = subprocess.run([sys.executable, "-c", code], cwd=PROJECT_ROOT,
                                   capture_output=True, text=True, check=True)
        self.assertEqual(completed.stdout.strip(), "[]")


class TestArchitectureIsIndependentOfTheIde(unittest.TestCase):
    """assembler/ y simulator/ no conocen al IDE."""

    def test_assembler_and_simulator_do_not_import_ide(self):
        for package in ("assembler", "simulator"):
            for path in _python_files(project_path(package)):
                with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                    ide_imports = {m for m in _imported_modules(path) if _top(m) == "ide"}
                    self.assertEqual(ide_imports, set())

    def test_only_ide_ui_imports_qt(self):
        ui_dir = project_path("ide", "ui") + os.sep
        # tests/ queda afuera: las futuras pruebas de la interfaz importarán PySide6.
        for package in ("assembler", "simulator", "ide"):
            for path in _python_files(project_path(package)):
                if path.startswith(ui_dir):
                    continue
                with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                    qt = {m for m in _imported_modules(path) if _top(m) in QT_MODULES}
                    self.assertEqual(qt, set())

    def test_ide_entry_point_does_not_import_qt_at_module_level(self):
        names = _imported_modules(project_path("ide", "__main__.py"), module_level_only=True)
        self.assertEqual({m for m in names if _top(m) in QT_MODULES or m.startswith("ide.ui")},
                         set())

    def test_only_the_adapter_imports_lc3_in_the_ide(self):
        importers = set()
        for path in _python_files(project_path("ide")):
            if any(_top(m) == "lc3" for m in _imported_modules(path)):
                importers.add(os.path.relpath(path, PROJECT_ROOT))
        self.assertEqual(importers, {LC3_ADAPTER})

    def test_lc3_does_not_import_the_ide_or_the_native_system(self):
        forbidden = {"ide", "assembler", "simulator"}
        for path in _python_files(project_path("lc3")):
            with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                imports = {m for m in _imported_modules(path) if _top(m) in forbidden}
                self.assertEqual(imports, set())


class TestEntryPoint(unittest.TestCase):
    """`python3 -m ide` (ide/__main__.py)."""

    def run_main(self, argv, has_qt):
        stdout, stderr = io.StringIO(), io.StringIO()
        code = ide_main.main(argv, stdout=stdout, stderr=stderr, has_qt=lambda: has_qt)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_check_without_qt(self):
        code, out, err = self.run_main(["--check"], has_qt=False)
        self.assertEqual(code, ide_main.EXIT_OK)
        self.assertIn("--- Entorno del IDE ---", out)
        self.assertIn("Núcleo (ide.core): disponible", out)
        self.assertIn("PySide6:           no instalado", out)
        self.assertEqual(err, "")

    def test_check_with_qt_does_not_open_a_window(self):
        code, out, err = self.run_main(["--check"], has_qt=True)
        self.assertEqual(code, ide_main.EXIT_OK)
        self.assertIn("PySide6:           instalado", out)
        self.assertEqual(err, "")

    def test_without_qt_explains_how_to_install_it(self):
        code, out, err = self.run_main([], has_qt=False)
        self.assertEqual(code, ide_main.EXIT_MISSING_QT)
        self.assertEqual(out, "")
        self.assertIn("PySide6 no está instalado", err)
        self.assertIn("pip install -r requirements-gui.txt", err)
        self.assertIn("python3 -m assembler programa.asm", err)

    def test_invalid_argument_is_a_usage_error(self):
        code, _out, err = self.run_main(["--no-existe"], has_qt=False)
        self.assertEqual(code, ide_main.EXIT_USAGE)
        self.assertIn("usage:", err)

    def test_files_to_open_are_accepted(self):
        code, out, _err = self.run_main(["a.asm", "b.asm", "--check"], has_qt=False)
        self.assertEqual(code, ide_main.EXIT_OK)
        self.assertIn("--- Entorno del IDE ---", out)
        code, _out, err = self.run_main(["a.asm"], has_qt=False)
        self.assertEqual(code, ide_main.EXIT_MISSING_QT)
        self.assertIn("PySide6 no está instalado", err)

    def test_help_goes_to_stdout(self):
        code, out, err = self.run_main(["--help"], has_qt=False)
        self.assertEqual(code, ide_main.EXIT_OK)
        self.assertIn("--check", out)
        self.assertEqual(err, "")

    def test_qt_available_matches_the_environment(self):
        import importlib.util
        self.assertEqual(ide_main.qt_available(),
                         importlib.util.find_spec("PySide6") is not None)

    def test_check_as_a_real_process(self):
        completed = subprocess.run([sys.executable, "-m", "ide", "--check"],
                                   cwd=PROJECT_ROOT, capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("--- Entorno del IDE ---", completed.stdout)


class TestProjectFiles(unittest.TestCase):
    """Archivos de configuración agregados por el IDE."""

    def test_requirements_gui_lists_only_pyside6(self):
        with open(project_path("requirements-gui.txt"), encoding="utf-8") as handle:
            requirements = [line.strip() for line in handle
                            if line.strip() and not line.lstrip().startswith("#")]
        self.assertEqual(len(requirements), 1)
        self.assertTrue(requirements[0].startswith("PySide6"), requirements)

    def test_gitignore_excludes_the_virtual_environment(self):
        with open(project_path(".gitignore"), encoding="utf-8") as handle:
            entries = {line.strip() for line in handle}
        self.assertIn(".venv/", entries)


if __name__ == "__main__":
    unittest.main()
