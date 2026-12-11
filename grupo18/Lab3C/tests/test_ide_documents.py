"""
Pruebas de ide/core/documents.py y ide/core/project.py (etapa 2).

Cubren, sin Qt: crear documentos, abrir y guardar conservando el formato (BOM y saltos
de línea), «Guardar como», detección de cambios externos y la protección de los
programas de demostración.
"""

import os
import stat
import sys
import unittest
from unittest import mock

from assembler.assembler import assemble
from ide.core import documents
from ide.core.documents import (
    DISK_MISSING,
    DISK_MODIFIED,
    DISK_UNCHANGED,
    NEW_DOCUMENT_TEXT,
    NEWLINE_CR,
    NEWLINE_CRLF,
    NEWLINE_LF,
    DocumentSaveError,
    DocumentState,
    UntitledCounter,
    detect_newline,
    disk_status,
    encode_document,
    fingerprint_of,
    from_editor_text,
    load_document,
    normalize_save_path,
    same_document_path,
    save_document,
    suggested_copy_path,
    to_editor_text,
)
from ide.core.files import FileAccessError, read_source_file
from ide.core.project import DEMO_PROGRAM_NAMES, PROJECT_ROOT, is_protected, protected_paths
from tests._ide_support import (
    DEMO_PROGRAMS,
    PROJECT_ROOT as TESTS_PROJECT_ROOT,
    ProtectRepositoryFilesMixin,
    TempDirTestCase,
    demo_binary,
    demo_source,
    guard_repository_writes,
    read_bytes,
)

PROGRAM = ".ORIG x3000\n    HALT\n.END\n"


class TestNewlines(unittest.TestCase):

    def test_detect(self):
        cases = {
            "": (NEWLINE_LF, False),
            "sin salto": (NEWLINE_LF, False),
            "a\nb\n": (NEWLINE_LF, False),
            "a\r\nb\r\n": (NEWLINE_CRLF, False),
            "a\rb\r": (NEWLINE_CR, False),
            "a\r\nb\r\nc\n": (NEWLINE_CRLF, True),
            "a\nb\r\n": (NEWLINE_LF, True),          # empate: se prefiere LF
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(detect_newline(text), expected)

    def test_round_trip_for_each_style(self):
        editor = "L1\nL2\n\nL4"
        for style in (NEWLINE_LF, NEWLINE_CRLF, NEWLINE_CR):
            with self.subTest(style=repr(style)):
                on_disk = from_editor_text(editor, style)
                self.assertEqual(to_editor_text(on_disk), editor)
                self.assertEqual(detect_newline(on_disk), (style, False))

    def test_to_editor_text_uses_the_parser_line_breaks(self):
        self.assertEqual(to_editor_text("a\r\nb\rc\nd"), "a\nb\nc\nd")

    def test_invalid_style(self):
        with self.assertRaises(ValueError):
            from_editor_text("a", "\n\r")

    def test_encode_with_bom(self):
        self.assertEqual(encode_document("a\nñ", NEWLINE_CRLF, has_bom=True),
                         b"\xef\xbb\xbfa\r\n\xc3\xb1")


class TestNewDocument(unittest.TestCase):

    def test_the_template_is_a_valid_program(self):
        program = assemble(NEW_DOCUMENT_TEXT)
        self.assertEqual(program.origin, 0x3000)
        self.assertEqual(bytes(program.data), bytes.fromhex("00C0"))

    def test_untitled_numbering(self):
        counter = UntitledCounter()
        self.assertEqual([counter.next(), counter.next(), counter.next()], [1, 2, 3])

    def test_untitled_state(self):
        state = DocumentState.untitled(2)
        self.assertTrue(state.is_untitled)
        self.assertTrue(state.needs_save_as)
        self.assertEqual(state.display_name, "sin_titulo_2.asm")
        self.assertEqual(state.tab_title(False), "sin_titulo_2.asm")
        self.assertEqual(state.tab_title(True), "sin_titulo_2.asm*")
        self.assertEqual(state.disk_status(), DISK_UNCHANGED)
        self.assertIn("sin guardar", state.tooltip())

    def test_a_document_without_path_needs_a_number(self):
        with self.assertRaises(ValueError):
            DocumentState()


class TestLoadAndSave(TempDirTestCase):

    def test_load_uses_the_cli_reading_rules(self):
        path = self.write_text("p.asm", "﻿" + PROGRAM.replace("\n", "\r\n"))
        loaded = load_document(path)
        self.assertEqual(loaded.text, PROGRAM)
        self.assertEqual(loaded.newline, NEWLINE_CRLF)
        self.assertTrue(loaded.has_bom)
        self.assertFalse(loaded.mixed_newlines)
        self.assertFalse(loaded.read_only)
        self.assertEqual(loaded.fingerprint, fingerprint_of(read_bytes(path)))
        self.assertEqual(read_source_file(path).text, PROGRAM.replace("\n", "\r\n"))

    def test_load_errors_are_the_cli_errors(self):
        with self.assertRaises(FileAccessError):
            load_document(self.tmp_path("no_existe.asm"))
        with self.assertRaises(FileAccessError):
            load_document(self.write_text("mal.asm", b"\xff"))

    def test_saving_unchanged_text_reproduces_the_exact_bytes(self):
        variants = {
            "lf.asm": PROGRAM.encode(),
            "crlf.asm": PROGRAM.replace("\n", "\r\n").encode(),
            "cr.asm": PROGRAM.replace("\n", "\r").encode(),
            "bom.asm": b"\xef\xbb\xbf" + PROGRAM.encode(),
            "sin_salto_final.asm": b".ORIG x3000\nHALT",
            "acentos.asm": "; ñandú\n.ORIG x3000\nHALT\n".encode(),
        }
        for name, raw in variants.items():
            with self.subTest(file=name):
                path = self.write_text(name, raw)
                loaded = load_document(path)
                fingerprint = save_document(path, loaded.text, loaded.newline, loaded.has_bom)
                self.assertEqual(read_bytes(path), raw)
                self.assertEqual(fingerprint, loaded.fingerprint)

    def test_save_keeps_the_original_style_after_editing(self):
        path = self.write_text("p.asm", PROGRAM.replace("\n", "\r\n"))
        loaded = load_document(path)
        edited = loaded.text.replace("HALT", "NOP\n    HALT")
        save_document(path, edited, loaded.newline, loaded.has_bom)
        self.assertEqual(read_bytes(path),
                         b".ORIG x3000\r\n    NOP\r\n    HALT\r\n.END\r\n")

    def test_mixed_newlines_are_saved_with_the_most_common_style(self):
        path = self.write_text("p.asm", b"a\r\nb\r\nc\n")
        loaded = load_document(path)
        self.assertTrue(loaded.mixed_newlines)
        save_document(path, loaded.text, loaded.newline)
        self.assertEqual(read_bytes(path), b"a\r\nb\r\nc\r\n")

    def test_save_creates_a_new_file(self):
        path = self.tmp_path("nuevo.asm")
        fingerprint = save_document(path, NEW_DOCUMENT_TEXT)
        self.assertEqual(read_bytes(path), NEW_DOCUMENT_TEXT.encode())
        self.assertEqual(fingerprint, fingerprint_of(NEW_DOCUMENT_TEXT.encode()))

    @unittest.skipIf(sys.platform == "win32", "permisos POSIX")
    def test_a_new_file_gets_the_normal_permissions(self):
        path = self.tmp_path("nuevo.asm")
        save_document(path, PROGRAM)
        mask = os.umask(0)
        os.umask(mask)
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o666 & ~mask)

    @unittest.skipIf(sys.platform == "win32", "permisos POSIX")
    def test_the_permissions_of_an_existing_file_are_kept(self):
        path = self.write_text("p.asm", PROGRAM)
        os.chmod(path, 0o640)
        save_document(path, PROGRAM + "; fin\n")
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o640)

    def test_no_temporary_files_are_left(self):
        path = self.tmp_path("p.asm")
        save_document(path, PROGRAM)
        save_document(path, PROGRAM + "; otra vez\n")
        self.assertEqual(os.listdir(self.tmp), ["p.asm"])

    def test_a_failed_write_keeps_the_previous_file(self):
        path = self.write_text("p.asm", PROGRAM)
        with mock.patch.object(documents.os, "replace", side_effect=OSError(28, "Sin espacio")):
            with self.assertRaises(DocumentSaveError) as caught:
                save_document(path, "otro contenido\n")
        self.assertIn("Sin espacio", caught.exception.message)
        self.assertEqual(read_bytes(path), PROGRAM.encode())
        self.assertEqual(os.listdir(self.tmp), ["p.asm"])

    def test_save_into_a_missing_directory(self):
        with self.assertRaises(DocumentSaveError) as caught:
            save_document(self.tmp_path("no_existe", "p.asm"), PROGRAM)
        self.assertIn("no se pudo guardar", caught.exception.message)

    def test_save_onto_a_directory(self):
        folder = self.tmp_path("carpeta.asm")
        os.mkdir(folder)
        with self.assertRaises(DocumentSaveError):
            save_document(folder, PROGRAM)
        self.assertTrue(os.path.isdir(folder))

    @unittest.skipIf(sys.platform == "win32" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "los permisos POSIX no se aplican en Windows ni al usuario root")
    def test_a_read_only_file_is_not_replaced(self):
        path = self.write_text("p.asm", PROGRAM)
        os.chmod(path, 0o444)
        with self.assertRaises(DocumentSaveError):
            save_document(path, "otro\n")
        self.assertEqual(read_bytes(path), PROGRAM.encode())

    def test_saving_through_a_symbolic_link_writes_the_target(self):
        target = self.write_text("real.asm", PROGRAM)
        link = self.tmp_path("enlace.asm")
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"el sistema no permite crear enlaces simbólicos: {error}")
        save_document(link, PROGRAM + "; editado\n")
        self.assertTrue(os.path.islink(link))
        self.assertEqual(read_bytes(target), (PROGRAM + "; editado\n").encode())


class TestExternalChanges(TempDirTestCase):

    def setUp(self):
        super().setUp()
        self.path = self.write_text("p.asm", PROGRAM)
        self.state = DocumentState.from_loaded(load_document(self.path))

    def test_unchanged(self):
        self.assertEqual(self.state.disk_status(), DISK_UNCHANGED)

    def test_modified_by_another_program(self):
        self.write_text("p.asm", PROGRAM + "; otro editor\n")
        self.assertEqual(self.state.disk_status(), DISK_MODIFIED)

    def test_same_content_rewritten_is_not_a_change(self):
        self.write_text("p.asm", PROGRAM)
        self.assertEqual(self.state.disk_status(), DISK_UNCHANGED)

    def test_deleted(self):
        os.remove(self.path)
        self.assertEqual(self.state.disk_status(), DISK_MISSING)

    def test_our_own_save_is_not_an_external_change(self):
        fingerprint = save_document(self.path, PROGRAM + "; mío\n")
        self.state.mark_saved(self.path, fingerprint)
        self.assertEqual(self.state.disk_status(), DISK_UNCHANGED)

    def test_disk_status_function(self):
        self.assertEqual(disk_status(self.path, self.state.fingerprint), DISK_UNCHANGED)
        self.assertEqual(disk_status(self.path, "otra"), DISK_MODIFIED)
        self.assertEqual(disk_status(self.tmp_path("x.asm"), "otra"), DISK_MISSING)


class TestSaveAs(TempDirTestCase):

    def test_normalize_save_path(self):
        self.assertEqual(normalize_save_path("/a/prog"), "/a/prog.asm")
        self.assertEqual(normalize_save_path("/a/prog.asm"), "/a/prog.asm")
        self.assertEqual(normalize_save_path("/a/prog.txt"), "/a/prog.txt")

    def test_suggested_copy_path_avoids_existing_files(self):
        source = self.write_text("prog.asm", PROGRAM)
        first = suggested_copy_path(source)
        self.assertEqual(first, self.tmp_path("prog_copia.asm"))
        self.write_text("prog_copia.asm", PROGRAM)
        self.assertEqual(suggested_copy_path(source), self.tmp_path("prog_copia2.asm"))
        self.assertEqual(suggested_copy_path(source, directory="/x"), "/x/prog_copia.asm")

    def test_save_as_moves_the_document_to_the_new_path(self):
        source = self.write_text("prog.asm", PROGRAM)
        state = DocumentState.from_loaded(load_document(source))
        target = self.tmp_path("otro.asm")
        state.mark_saved(target, save_document(target, PROGRAM + "; copia\n"))
        self.assertEqual(state.path, target)
        self.assertEqual(state.display_name, "otro.asm")
        self.assertEqual(read_bytes(source), PROGRAM.encode())       # el original no cambia
        self.assertEqual(state.disk_status(), DISK_UNCHANGED)

    def test_same_document_path(self):
        source = self.write_text("prog.asm", PROGRAM)
        self.assertTrue(same_document_path(source, os.path.join(self.tmp, ".", "prog.asm")))
        self.assertFalse(same_document_path(source, self.tmp_path("otro.asm")))
        self.assertFalse(same_document_path(None, source))


class TestDemoProtection(ProtectRepositoryFilesMixin, TempDirTestCase):
    """Los siete programas de demostración se abren en solo lectura y no se guardan."""

    def setUp(self):
        super().setUp()
        guard_repository_writes(self)

    def test_project_root_and_demo_list(self):
        self.assertEqual(PROJECT_ROOT, TESTS_PROJECT_ROOT)
        self.assertEqual(DEMO_PROGRAM_NAMES, DEMO_PROGRAMS)
        self.assertEqual(len(protected_paths()), 14)

    def test_demo_sources_and_binaries_are_protected(self):
        for name in DEMO_PROGRAMS:
            with self.subTest(program=name):
                self.assertTrue(is_protected(demo_source(name)))
                self.assertTrue(is_protected(demo_binary(name)))

    def test_protection_follows_relative_paths_and_links(self):
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(PROJECT_ROOT)
        self.assertTrue(is_protected("06_booth.asm"))
        self.assertTrue(is_protected(os.path.join(".", "docs", "..", "06_booth.asm")))
        link = self.tmp_path("booth.asm")
        try:
            os.symlink(demo_source("06_booth"), link)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"el sistema no permite crear enlaces simbólicos: {error}")
        self.assertTrue(is_protected(link))

    def test_other_files_are_not_protected(self):
        self.assertFalse(is_protected(self.write_text("06_booth.asm", PROGRAM)))
        self.assertFalse(is_protected(os.path.join(PROJECT_ROOT, "06_booth.asm.save")))
        self.assertFalse(is_protected(os.path.join(PROJECT_ROOT, "README.md")))
        self.assertFalse(is_protected(None))

    def test_a_demo_opens_read_only(self):
        for name in DEMO_PROGRAMS:
            with self.subTest(program=name):
                loaded = load_document(demo_source(name))
                self.assertTrue(loaded.read_only)
                state = DocumentState.from_loaded(loaded)
                self.assertTrue(state.needs_save_as)
                self.assertTrue(state.tab_title(False).endswith("(solo lectura)"))
                self.assertIn("solo lectura", state.tooltip())

    def test_a_demo_cannot_be_saved(self):
        for path in (demo_source("06_booth"), demo_binary("06_booth")):
            with self.subTest(path=os.path.basename(path)):
                with self.assertRaises(DocumentSaveError) as caught:
                    save_document(path, "; reemplazo\n")
                self.assertIn("Guardar como", caught.exception.message)

    def test_a_demo_can_be_saved_as_a_copy(self):
        loaded = load_document(demo_source("insertion_sort"))
        state = DocumentState.from_loaded(loaded)
        target = suggested_copy_path(demo_source("insertion_sort"), directory=self.tmp)
        state.mark_saved(target, save_document(target, loaded.text, loaded.newline,
                                               loaded.has_bom))
        self.assertFalse(state.read_only)
        self.assertFalse(state.needs_save_as)
        self.assertEqual(read_bytes(target), read_bytes(demo_source("insertion_sort")))

    def test_loading_a_demo_does_not_write_it(self):
        before = os.stat(demo_source("01_aritmetica_logica")).st_mtime_ns
        load_document(demo_source("01_aritmetica_logica"))
        self.assertEqual(os.stat(demo_source("01_aritmetica_logica")).st_mtime_ns, before)


if __name__ == "__main__":
    unittest.main()
