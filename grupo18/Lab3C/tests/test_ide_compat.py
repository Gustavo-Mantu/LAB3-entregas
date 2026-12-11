"""
Compatibilidad del IDE con Python 3.10 (etapa 2).

El entorno de desarrollo usa Python 3.10. Esta prueba se puede ejecutar con cualquier
versión posterior y aun así detectar:
  - sintaxis posterior a 3.10 (por ejemplo, `except*` o `type X = ...`), con
    ast.parse(feature_version=(3, 10));
  - módulos y nombres de la biblioteca estándar agregados en 3.11 o después.
Con Python 3.10 real, además, toda la suite se ejecuta en esa versión.
"""

import ast
import os
import sys
import unittest

from tests._ide_support import PROJECT_ROOT, project_path

MINIMUM_VERSION = (3, 10)

# Agregados en Python 3.11 o posteriores (no existen en 3.10).
NEWER_MODULES = {"tomllib", "wsgiref.types"}
NEWER_NAMES = {
    ("typing", "Self"), ("typing", "LiteralString"), ("typing", "Never"),
    ("typing", "assert_never"), ("typing", "reveal_type"), ("typing", "TypeVarTuple"),
    ("typing", "Unpack"), ("typing", "Required"), ("typing", "NotRequired"),
    ("typing", "override"), ("enum", "StrEnum"), ("datetime", "UTC"),
    ("asyncio", "TaskGroup"), ("asyncio", "timeout"), ("contextlib", "chdir"),
}
NEWER_BUILTINS = {"ExceptionGroup", "BaseExceptionGroup"}


def ide_python_files():
    paths = []
    for root, dirs, files in os.walk(project_path("ide")):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        paths += [os.path.join(root, f) for f in files if f.endswith(".py")]
    tests_dir = project_path("tests")
    paths += [os.path.join(tests_dir, f) for f in os.listdir(tests_dir)
              if f.endswith(".py") and (f.startswith("test_ide") or f.startswith("_ide"))]
    return sorted(paths)


class TestPython310Compatibility(unittest.TestCase):

    def setUp(self):
        self.files = ide_python_files()
        self.assertGreater(len(self.files), 20)

    def parse(self, path):
        with open(path, encoding="utf-8") as handle:
            return ast.parse(handle.read(), filename=path, feature_version=MINIMUM_VERSION)

    def test_syntax_is_valid_for_python_3_10(self):
        for path in self.files:
            with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                self.parse(path)

    def test_no_standard_library_features_newer_than_3_10(self):
        for path in self.files:
            with self.subTest(path=os.path.relpath(path, PROJECT_ROOT)):
                found = set()
                for node in ast.walk(self.parse(path)):
                    if isinstance(node, ast.Import):
                        found |= {a.name for a in node.names} & NEWER_MODULES
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        found |= {node.module} & NEWER_MODULES
                        found |= {f"{node.module}.{a.name}" for a in node.names
                                  if (node.module, a.name) in NEWER_NAMES}
                    elif (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                          and (node.value.id, node.attr) in NEWER_NAMES):
                        found.add(f"{node.value.id}.{node.attr}")
                    elif isinstance(node, ast.Name) and node.id in NEWER_BUILTINS:
                        found.add(node.id)
                self.assertEqual(found, set())

    def test_the_running_version_is_supported(self):
        self.assertGreaterEqual(sys.version_info[:2], MINIMUM_VERSION)


if __name__ == "__main__":
    unittest.main()
