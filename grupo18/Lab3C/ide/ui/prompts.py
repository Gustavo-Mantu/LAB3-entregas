"""
prompts.py - Preguntas al usuario que necesita el gestor de pestañas.

El gestor de pestañas (ide/ui/tabs.py) no abre diálogos directamente: le pregunta a un
objeto Prompter. La aplicación usa QtPrompter (ide/ui/dialogs.py), con diálogos reales;
las pruebas usan uno con respuestas preparadas, así nunca queda un diálogo modal
esperando en modo offscreen. Este módulo no importa Qt.
"""

__all__ = ["CANCEL", "DISCARD", "SAVE", "Prompter"]

# Respuestas a "hay cambios sin guardar".
SAVE = "guardar"
DISCARD = "descartar"
CANCEL = "cancelar"


class Prompter:
    """Interfaz de las preguntas al usuario. Las subclases implementan cada método."""

    def ask_unsaved_changes(self, name):
        """«name» tiene cambios sin guardar: devuelve SAVE, DISCARD o CANCEL."""
        raise NotImplementedError

    def ask_save_path(self, suggested_path):
        """Ruta para «Guardar como» (sugerida: suggested_path), o None si se cancela."""
        raise NotImplementedError

    def ask_open_paths(self, directory):
        """Archivos a abrir (lista, posiblemente vacía)."""
        raise NotImplementedError

    def confirm_overwrite_external(self, name):
        """Otro programa modificó «name»: True para sobrescribirlo igual al guardar."""
        raise NotImplementedError

    def ask_reload(self, name, has_local_changes):
        """«name» cambió en disco: True para recargarlo (se pierden los cambios locales)."""
        raise NotImplementedError

    def ask_program_input(self, name):
        """Entrada completa para ejecutar «name» con la ISA nativa (texto de varias
        líneas, tal cual se escribió), o None si se cancela."""
        raise NotImplementedError

    def show_error(self, title, message):
        raise NotImplementedError

    def show_info(self, title, message):
        raise NotImplementedError
