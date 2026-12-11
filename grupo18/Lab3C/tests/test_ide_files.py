"""
Pruebas de ide/core/files.py (etapa 1).

Cada regla se compara con la CLI real: el mismo archivo debe dar el mismo texto o el
mismo mensaje de error que `python3 -m assembler` o `python3 -m simulator`.
"""

import os
import unittest

from ide.core.files import (
    FileAccessError,
    default_binary_path,
    is_same_file,
    read_input_text,
    read_source,
)
from tests._ide_support import TempDirTestCase, run_assembler_cli, run_simulator_cli

HALT_PROGRAM = ".ORIG x3000\nHALT\n.END\n"


class TestReadSource(TempDirTestCase):

    def test_plain_utf8(self):
        path = self.write_text("p.asm", "; ñandú\n" + HALT_PROGRAM)
        self.assertEqual(read_source(path), "; ñandú\n" + HALT_PROGRAM)

    def test_a_bom_is_removed(self):
        path = self.write_text("p.asm", "﻿" + HALT_PROGRAM)
        self.assertEqual(read_source(path), HALT_PROGRAM)

    def test_line_endings_are_not_translated(self):
        text = ".ORIG x3000\r\nHALT\r.END\n"
        path = self.write_text("p.asm", text)
        self.assertEqual(read_source(path), text)

    def test_invalid_utf8_has_the_cli_message(self):
        path = self.write_text("p.asm", b".ORIG x3000\n\xff\n")
        with self.assertRaises(FileAccessError) as caught:
            read_source(path)
        code, _out, err = run_assembler_cli([path])
        self.assertEqual(code, 3)
        self.assertEqual(err, f"error: {caught.exception.message}\n")
        self.assertEqual(caught.exception.path, path)

    def test_missing_file_has_the_cli_message(self):
        path = self.tmp_path("no_existe.asm")
        with self.assertRaises(FileAccessError) as caught:
            read_source(path)
        code, _out, err = run_assembler_cli([path])
        self.assertEqual(code, 3)
        self.assertEqual(err, f"error: {caught.exception.message}\n")

    def test_a_directory_has_the_cli_message(self):
        path = self.tmp_path("carpeta.asm")
        os.mkdir(path)
        with self.assertRaises(FileAccessError) as caught:
            read_source(path)
        code, _out, err = run_assembler_cli([path, "-o", self.tmp_path("x.bin")])
        self.assertEqual(code, 3)
        self.assertEqual(err, f"error: {caught.exception.message}\n")


class TestDefaultBinaryPath(TempDirTestCase):

    def test_examples(self):
        cases = {
            "prog.asm": "prog.bin",
            os.path.join("dir", "prog.asm"): os.path.join("dir", "prog.bin"),
            "prog": "prog.bin",
            "prog.v2.asm": "prog.v2.bin",
            "prog.ASM": "prog.bin",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(default_binary_path(source), expected)

    def test_same_file_as_the_cli_writes(self):
        for name in ("prog.asm", "sin_extension", "dos.puntos.asm"):
            with self.subTest(name=name):
                source = self.write_text(name, HALT_PROGRAM)
                code, _out, _err = run_assembler_cli([source])
                self.assertEqual(code, 0)
                self.assertTrue(os.path.isfile(default_binary_path(source)))


class TestIsSameFile(TempDirTestCase):

    def setUp(self):
        super().setUp()
        self.source = self.write_text("p.asm", HALT_PROGRAM)

    def test_the_same_path(self):
        self.assertTrue(is_same_file(self.source, self.source))

    def test_relative_and_absolute_paths(self):
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(self.tmp)
        self.assertTrue(is_same_file("p.asm", self.source))
        self.assertTrue(is_same_file("./p.asm", self.source))

    def test_a_different_file(self):
        self.assertFalse(is_same_file(self.source, self.tmp_path("p.bin")))

    def test_a_symbolic_link(self):
        link = self.tmp_path("enlace.bin")
        try:
            os.symlink(self.source, link)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"el sistema no permite crear enlaces simbólicos: {error}")
        self.assertTrue(is_same_file(self.source, link))

    def test_a_hard_link(self):
        link = self.tmp_path("duro.bin")
        try:
            os.link(self.source, link)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"el sistema no permite crear enlaces duros: {error}")
        self.assertTrue(is_same_file(self.source, link))

    def test_agrees_with_the_cli(self):
        code, _out, _err = run_assembler_cli([self.source, "-o", self.source])
        self.assertEqual(code, 2)
        self.assertTrue(is_same_file(self.source, self.source))


class TestReadInputText(TempDirTestCase):

    def setUp(self):
        super().setUp()
        source = self.write_text("halt.asm", HALT_PROGRAM)
        code, _out, _err = run_assembler_cli([source])
        self.assertEqual(code, 0)
        self.binary = default_binary_path(source)

    def test_text_is_returned_unchanged(self):
        text = "hola\r\nmundo\n"
        path = self.write_text("in.txt", text)
        self.assertEqual(read_input_text(path), text)

    def test_a_bom_is_kept_like_the_simulator_cli(self):
        path = self.write_text("in.txt", "﻿A")
        self.assertEqual(read_input_text(path), "﻿A")

    def test_invalid_utf8_has_the_cli_message(self):
        path = self.write_text("in.txt", b"\xff")
        with self.assertRaises(FileAccessError) as caught:
            read_input_text(path)
        code, _out, err = run_simulator_cli([self.binary, "--input-file", path])
        self.assertEqual(code, 3)
        self.assertEqual(err, f"error: {caught.exception.message}\n")

    def test_missing_file_has_the_cli_message(self):
        path = self.tmp_path("no_existe.txt")
        with self.assertRaises(FileAccessError) as caught:
            read_input_text(path)
        code, _out, err = run_simulator_cli([self.binary, "--input-file", path])
        self.assertEqual(code, 3)
        self.assertEqual(err, f"error: {caught.exception.message}\n")


if __name__ == "__main__":
    unittest.main()
