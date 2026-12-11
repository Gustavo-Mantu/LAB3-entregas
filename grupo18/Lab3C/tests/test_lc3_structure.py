"""
Pruebas de estructura del modo LC-3.

Verifican la separación acordada entre los dos modos y la política de reutilización
del código nativo (fase 3):

  módulo nativo          política
  simulator.registers    se permite (Registers, to_signed16), nombre por nombre
  simulator.isa          no importar
  simulator.decoder      no importar
  simulator.memory       no importar
  assembler/             no importar
  ide/                   no importar

Además: assembler/, simulator/ e ide/ no importan el paquete lc3, y lc3 no depende de
nada fuera de la biblioteca estándar y del proyecto. Única excepción (fase 7, etapa 2):
ide/core/toolchains.py, el adaptador del IDE para el toolchain LC-3.
"""

import ast
import os
import subprocess
import sys
import unittest

from tests._ide_support import PROJECT_ROOT, project_path

# Lo único que lc3 puede tomar del modo nativo: el banco de registros (fase 5).
ALLOWED_NATIVE_NAMES = {
    "simulator.registers": {"Registers", "to_signed16"},
}
FORBIDDEN_NATIVE_MODULES = ("simulator.isa", "simulator.decoder", "simulator.memory")
NATIVE_PACKAGES = {"assembler", "simulator", "ide"}


def _python_files(directory):
    for root, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in sorted(files):
            if name.endswith(".py"):
                yield os.path.join(root, name)


def _imports(path):
    """Lista de (módulo, nombres importados o None si es `import módulo`)."""
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), filename=path)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((alias.name, None) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.append((node.module, {alias.name for alias in node.names}))
    return found


def _top(name):
    return name.split(".")[0]


# El único módulo fuera de lc3/ que puede importar lc3 (adaptador del IDE, fase 7).
LC3_INTEGRATION_MODULE = os.path.join("ide", "core", "toolchains.py")


class TestNativeModeDoesNotKnowLc3(unittest.TestCase):

    def test_native_packages_do_not_import_lc3(self):
        for package in sorted(NATIVE_PACKAGES):
            for path in _python_files(project_path(package)):
                if os.path.relpath(path, PROJECT_ROOT) == LC3_INTEGRATION_MODULE:
                    continue
                with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                    lc3 = {m for m, _ in _imports(path) if _top(m) == "lc3"}
                    self.assertEqual(lc3, set())

    def test_the_integration_module_exists_and_is_the_only_exception(self):
        path = project_path(*LC3_INTEGRATION_MODULE.split(os.sep))
        self.assertTrue(os.path.isfile(path))
        self.assertIn("lc3", {_top(m) for m, _ in _imports(path)})


class TestLc3Dependencies(unittest.TestCase):

    def lc3_files(self):
        files = list(_python_files(project_path("lc3")))
        self.assertTrue(files, "lc3 no tiene módulos")
        return files

    def test_only_allowed_native_names(self):
        for path in self.lc3_files():
            for module, names in _imports(path):
                if _top(module) not in NATIVE_PACKAGES:
                    continue
                with self.subTest(path=os.path.relpath(path, PROJECT_ROOT), module=module):
                    self.assertIn(module, ALLOWED_NATIVE_NAMES)
                    self.assertIsNotNone(names, "debe importarse nombre por nombre")
                    self.assertLessEqual(names, ALLOWED_NATIVE_NAMES[module])

    def test_forbidden_native_modules_are_never_imported(self):
        for path in self.lc3_files():
            with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                modules = {m for m, _ in _imports(path)}
                self.assertFalse(modules & set(FORBIDDEN_NATIVE_MODULES))
                self.assertNotIn("simulator", modules)          # ni `import simulator`

    def test_importing_lc3_does_not_load_the_native_isa(self):
        code = ("import sys, lc3.isa, lc3.bits, lc3.simulator.decoder, "
                "lc3.simulator.memory; import lc3.assembler.assembler; "
                "print(sorted(m for m in sys.modules if m.split('.')[0] in "
                "('assembler', 'simulator', 'ide')))")
        completed = subprocess.run([sys.executable, "-c", code], cwd=PROJECT_ROOT,
                                   capture_output=True, text=True, check=True)
        self.assertEqual(completed.stdout.strip(), "[]")

    def test_never_imports_the_ide_or_the_native_assembler(self):
        for path in self.lc3_files():
            with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                tops = {_top(m) for m, _ in _imports(path)}
                self.assertFalse(tops & {"ide", "assembler"})

    def test_only_the_standard_library_and_the_project(self):
        allowed = set(sys.stdlib_module_names) | NATIVE_PACKAGES | {"lc3"}
        for path in self.lc3_files():
            with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                external = {m for m, _ in _imports(path) if _top(m) not in allowed}
                self.assertEqual(external, set())


if __name__ == "__main__":
    unittest.main()
