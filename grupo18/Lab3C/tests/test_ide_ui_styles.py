"""
Pruebas sin Qt de la capa de interfaz (etapa 2): estilos y contrato de los diálogos.

ide/ui/styles.py e ide/ui/prompts.py no importan PySide6, así que se prueban siempre.
"""

import re
import unittest

from ide.core.syntax import TOKEN_KINDS
from ide.ui import prompts, styles
from tests._ide_qt_support import FakePrompter

_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")


class TestStyles(unittest.TestCase):

    def test_every_token_kind_has_a_style(self):
        self.assertEqual(set(styles.TOKEN_STYLES), set(TOKEN_KINDS))

    def test_colors_are_valid(self):
        colors = [style.color for style in styles.TOKEN_STYLES.values()]
        colors += [styles.CURRENT_LINE_BACKGROUND, styles.LINE_NUMBER_BACKGROUND,
                   styles.LINE_NUMBER_COLOR, styles.CURRENT_LINE_NUMBER_COLOR]
        for color in colors:
            with self.subTest(color=color):
                self.assertRegex(color, _COLOR)

    def test_styles_are_immutable(self):
        style = next(iter(styles.TOKEN_STYLES.values()))
        with self.assertRaises(Exception):
            style.color = "#000000"

    def test_comments_and_code_look_different(self):
        from ide.core import syntax
        self.assertTrue(styles.TOKEN_STYLES[syntax.COMMENT].italic)
        self.assertNotEqual(styles.TOKEN_STYLES[syntax.COMMENT].color,
                            styles.TOKEN_STYLES[syntax.INSTRUCTION].color)


class TestPrompter(unittest.TestCase):

    def test_answers_are_distinct(self):
        self.assertEqual(len({prompts.SAVE, prompts.DISCARD, prompts.CANCEL}), 3)

    def test_the_base_class_must_be_implemented(self):
        base = prompts.Prompter()
        calls = [lambda: base.ask_unsaved_changes("a"), lambda: base.ask_save_path("a"),
                 lambda: base.ask_open_paths("a"), lambda: base.confirm_overwrite_external("a"),
                 lambda: base.ask_reload("a", False), lambda: base.show_error("t", "m"),
                 lambda: base.show_info("t", "m")]
        for call in calls:
            with self.assertRaises(NotImplementedError):
                call()

    def test_the_fake_prompter_implements_every_question(self):
        public = {name for name in vars(prompts.Prompter) if not name.startswith("_")}
        implemented = {name for name in vars(FakePrompter) if not name.startswith("_")}
        self.assertLessEqual(public, implemented)

    def test_the_fake_prompter_rejects_unexpected_questions(self):
        with self.assertRaises(AssertionError):
            FakePrompter().ask_unsaved_changes("x.asm")

    def test_the_qt_prompter_implements_every_question(self):
        # Se comprueba leyendo el código: importar ide.ui.dialogs requiere PySide6.
        import ast
        import os
        from tests._ide_support import project_path
        with open(project_path("ide", "ui", "dialogs.py"), encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        qt_class = next(node for node in tree.body
                        if isinstance(node, ast.ClassDef) and node.name == "QtPrompter")
        methods = {node.name for node in qt_class.body if isinstance(node, ast.FunctionDef)}
        public = {name for name in vars(prompts.Prompter) if not name.startswith("_")}
        self.assertLessEqual(public, methods)
        self.assertTrue(os.path.exists(project_path("ide", "ui", "dialogs.py")))


if __name__ == "__main__":
    unittest.main()
