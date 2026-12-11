"""
app.py - Arranque de la aplicación Qt.
"""

from PySide6.QtWidgets import QApplication

from ide.ui.main_window import APPLICATION_TITLE, MainWindow

APPLICATION_NAME = APPLICATION_TITLE


def run_app(argv, files=()):
    """Crea la aplicación, muestra la ventana principal y devuelve el código de salida.

    files  archivos .asm a abrir al iniciar
    """
    app = QApplication.instance() or QApplication(list(argv))
    app.setApplicationName(APPLICATION_NAME)
    window = MainWindow()
    window.open_files(files)
    window.show()
    return app.exec()
