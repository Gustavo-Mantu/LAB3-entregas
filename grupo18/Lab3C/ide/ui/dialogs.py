"""
dialogs.py - Diálogos reales de la aplicación (implementación Qt de Prompter).
"""

from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from ide.ui.prompts import CANCEL, DISCARD, SAVE, Prompter

__all__ = ["QtPrompter"]

ASM_FILE_FILTER = "Assembly (*.asm);;Todos los archivos (*)"


class QtPrompter(Prompter):
    """Preguntas con QMessageBox y QFileDialog, en español."""

    def __init__(self, parent=None):
        self._parent = parent

    def _choose(self, icon, title, text, informative, buttons, default, escape):
        """Muestra un QMessageBox con botones propios; devuelve la clave elegida."""
        box = QMessageBox(self._parent)
        box.setIcon(icon)
        box.setWindowTitle(title)
        box.setText(text)
        if informative:
            box.setInformativeText(informative)
        created = {}
        for key, (label, role) in buttons.items():
            created[key] = box.addButton(label, role)
        box.setDefaultButton(created[default])
        box.setEscapeButton(created[escape])
        box.exec()
        clicked = box.clickedButton()
        for key, button in created.items():
            if button == clicked:
                return key
        return escape

    def ask_unsaved_changes(self, name):
        return self._choose(
            QMessageBox.Icon.Warning, "Cambios sin guardar",
            f"«{name}» tiene cambios sin guardar.",
            "¿Desea guardarlos antes de cerrar?",
            {SAVE: ("Guardar", QMessageBox.ButtonRole.AcceptRole),
             DISCARD: ("No guardar", QMessageBox.ButtonRole.DestructiveRole),
             CANCEL: ("Cancelar", QMessageBox.ButtonRole.RejectRole)},
            default=SAVE, escape=CANCEL)

    def ask_save_path(self, suggested_path):
        path, _selected = QFileDialog.getSaveFileName(
            self._parent, "Guardar como", suggested_path, ASM_FILE_FILTER)
        return path or None

    def ask_open_paths(self, directory):
        paths, _selected = QFileDialog.getOpenFileNames(
            self._parent, "Abrir archivo", directory, ASM_FILE_FILTER)
        return list(paths)

    def confirm_overwrite_external(self, name):
        answer = self._choose(
            QMessageBox.Icon.Warning, "Archivo modificado externamente",
            f"Otro programa modificó «{name}» desde que se abrió.",
            "Si guarda, se reemplazarán esos cambios por los del editor.",
            {"si": ("Sobrescribir", QMessageBox.ButtonRole.AcceptRole),
             "no": ("Cancelar", QMessageBox.ButtonRole.RejectRole)},
            default="no", escape="no")
        return answer == "si"

    def ask_reload(self, name, has_local_changes):
        informative = ("Si lo recarga, se perderán los cambios sin guardar del editor."
                       if has_local_changes else "¿Desea cargar la versión del disco?")
        answer = self._choose(
            QMessageBox.Icon.Question, "Archivo modificado externamente",
            f"«{name}» cambió en disco.", informative,
            {"si": ("Recargar", QMessageBox.ButtonRole.AcceptRole),
             "no": ("Mantener la versión del editor", QMessageBox.ButtonRole.RejectRole)},
            default="no" if has_local_changes else "si", escape="no")
        return answer == "si"

    def ask_program_input(self, name):
        text, accepted = QInputDialog.getMultiLineText(
            self._parent, "Ejecutar con entrada",
            f"Entrada completa para «{name}».\n"
            "GETC la lee carácter por carácter; al agotarse recibe xFFFF.",
            "")
        return text if accepted else None

    def show_error(self, title, message):
        QMessageBox.warning(self._parent, title, message)

    def show_info(self, title, message):
        QMessageBox.information(self._parent, title, message)
