"""
_ide_qt_support.py - Utilidades para las pruebas de la interfaz gráfica (tests/test_ide_ui_*.py).

  - Si PySide6 no está instalado, HAS_QT es False y las clases de prueba se omiten
    (skip): la suite sigue pasando en un entorno sin Qt.
  - Se usa la plataforma "offscreen" (sin ventanas en pantalla) salvo que
    QT_QPA_PLATFORM ya esté definida.
  - FakePrompter reemplaza los diálogos con respuestas preparadas: ninguna prueba queda
    esperando un diálogo modal. Una pregunta sin respuesta preparada hace fallar la
    prueba, así también se detectan las preguntas que NO deberían hacerse.
"""

import importlib.util
import os
import time
import unittest

from ide.ui.prompts import Prompter
from tests._ide_support import TempDirTestCase

HAS_QT = importlib.util.find_spec("PySide6") is not None
SKIP_REASON = "PySide6 no está instalado (pip install -r requirements-gui.txt)"

if HAS_QT:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication


def qt_application():
    """La QApplication del proceso (se crea una sola vez)."""
    app = QApplication.instance() or QApplication(["lab3c-tests"])
    app.setQuitOnLastWindowClosed(False)     # cerrar ventanas en las pruebas no termina nada
    return app


class FakePrompter(Prompter):
    """Prompter con respuestas preparadas; registra cada pregunta en `calls`."""

    def __init__(self):
        self.unsaved_answers = []
        self.save_paths = []
        self.open_paths = []
        self.overwrite_answers = []
        self.reload_answers = []
        self.program_inputs = []             # texto o None (cancelar)
        self.errors = []
        self.infos = []
        self.calls = []

    def _next(self, queue, question):
        if not queue:
            raise AssertionError(f"pregunta inesperada al usuario: {question}")
        return queue.pop(0)

    def ask_unsaved_changes(self, name):
        self.calls.append(("unsaved", name))
        return self._next(self.unsaved_answers, f"cambios sin guardar en {name}")

    def ask_save_path(self, suggested_path):
        self.calls.append(("save_path", suggested_path))
        return self._next(self.save_paths, f"guardar como (sugerido {suggested_path})")

    def ask_open_paths(self, directory):
        self.calls.append(("open_paths", directory))
        return self._next(self.open_paths, "abrir archivos")

    def confirm_overwrite_external(self, name):
        self.calls.append(("overwrite", name))
        return self._next(self.overwrite_answers, f"sobrescribir {name}")

    def ask_reload(self, name, has_local_changes):
        self.calls.append(("reload", name, has_local_changes))
        return self._next(self.reload_answers, f"recargar {name}")

    def ask_program_input(self, name):
        self.calls.append(("program_input", name))
        return self._next(self.program_inputs, f"entrada para ejecutar {name}")

    def show_error(self, title, message):
        self.calls.append(("error", title))
        self.errors.append((title, message))

    def show_info(self, title, message):
        self.calls.append(("info", title))
        self.infos.append((title, message))


@unittest.skipUnless(HAS_QT, SKIP_REASON)
class QtTestCase(TempDirTestCase):
    """Caso de prueba con QApplication y directorio temporal."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.app = qt_application()

    def process_events(self):
        self.app.processEvents()

    def wait_until(self, predicate, timeout=5.0):
        """Procesa eventos hasta que `predicate()` sea verdadero (o falla por tiempo)."""
        deadline = time.monotonic() + timeout
        while not predicate():
            if time.monotonic() > deadline:
                self.fail("se agotó el tiempo de espera")
            self.app.processEvents()
            time.sleep(0.01)

    def dispose(self, widget):
        """Destruye `widget` al terminar la prueba.

        Se usa hide() y no close(): close() dispararía closeEvent, que en la ventana
        principal pregunta por los cambios sin guardar.
        """
        def cleanup():
            widget.hide()
            widget.deleteLater()
            self.app.processEvents()
        self.addCleanup(cleanup)
        return widget
