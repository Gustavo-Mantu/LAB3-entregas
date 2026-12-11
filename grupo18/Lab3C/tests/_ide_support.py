"""
_ide_support.py - Utilidades compartidas por las pruebas del IDE (tests/test_ide_*.py).

No es un módulo de pruebas (su nombre no empieza con `test`): unittest no lo descubre.

Las pruebas de equivalencia ejecutan las CLI REALES en el mismo proceso, con
`assembler.__main__.main` y `simulator.__main__.main`, que devuelven el código y
aceptan los flujos por parámetro. Así se compara el núcleo del IDE con la terminal sin
depender de un shell.
"""

import hashlib
import io
import os
import shutil
import tempfile
import unittest

from assembler.__main__ import main as assembler_main
from simulator.__main__ import main as simulator_main

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Los siete programas de demostración, sin extensión.
DEMO_PROGRAMS = (
    "01_aritmetica_logica",
    "02_desplazamientos",
    "03_comparaciones_saltos",
    "04_memoria",
    "05_subrutinas",
    "06_booth",
    "insertion_sort",
)


def project_path(*parts):
    return os.path.join(PROJECT_ROOT, *parts)


def demo_source(name):
    return project_path(name + ".asm")


def demo_binary(name):
    return project_path(name + ".bin")


def sha256_of(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def run_assembler_cli(argv):
    """(código, stdout, stderr) de `python3 -m assembler` ejecutado en el proceso."""
    stdout, stderr = io.StringIO(), io.StringIO()
    code = assembler_main(list(argv), stdout=stdout, stderr=stderr)
    return code, stdout.getvalue(), stderr.getvalue()


def run_simulator_cli(argv, stdin_text=""):
    """(código, stdout, stderr) de `python3 -m simulator` ejecutado en el proceso."""
    stdout, stderr = io.StringIO(), io.StringIO()
    code = simulator_main(list(argv), stdin=io.StringIO(stdin_text), stdout=stdout,
                          stderr=stderr)
    return code, stdout.getvalue(), stderr.getvalue()


class TempDirTestCase(unittest.TestCase):
    """Caso con un directorio temporal propio en self.tmp (se borra al terminar)."""

    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp(prefix="lab3c_ide_")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def tmp_path(self, *parts):
        return os.path.join(self.tmp, *parts)

    def write_text(self, name, text, encoding="utf-8"):
        path = self.tmp_path(name)
        with open(path, "wb") as handle:
            handle.write(text.encode(encoding) if isinstance(text, str) else text)
        return path

    def copy_demo(self, name, directory=None):
        """Copia el .asm de una demo a un directorio temporal y devuelve la ruta."""
        target_dir = directory or self.tmp
        target = os.path.join(target_dir, name + ".asm")
        shutil.copyfile(demo_source(name), target)
        return target


def guard_repository_writes(test_case):
    """Impide escribir los .asm y .bin de las demos durante una prueba.

    Intercepta la escritura atómica de ide.core.documents: si una regresión desactivara
    la protección, la prueba falla ANTES de tocar el archivo real.
    """
    from unittest import mock
    from ide.core import documents

    protected = {os.path.realpath(path)
                 for name in DEMO_PROGRAMS for path in (demo_source(name), demo_binary(name))}
    original = documents._atomic_write

    def guarded(target, data):
        if os.path.realpath(target) in protected:
            raise AssertionError(f"intento de escribir un programa de demostración: {target}")
        return original(target, data)

    patcher = mock.patch.object(documents, "_atomic_write", side_effect=guarded)
    patcher.start()
    test_case.addCleanup(patcher.stop)


class ProtectRepositoryFilesMixin:
    """Comprueba que los .asm y .bin del repositorio no cambian durante la clase."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._repository_hashes = {
            path: sha256_of(path)
            for name in DEMO_PROGRAMS
            for path in (demo_source(name), demo_binary(name))
            if os.path.exists(path)
        }

    @classmethod
    def tearDownClass(cls):
        changed = [path for path, digest in cls._repository_hashes.items()
                   if sha256_of(path) != digest]
        super().tearDownClass()
        if changed:
            raise AssertionError(f"las pruebas modificaron archivos del repositorio: {changed}")
