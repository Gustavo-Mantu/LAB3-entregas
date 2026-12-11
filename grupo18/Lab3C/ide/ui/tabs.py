"""
tabs.py - Gestor de pestañas del editor.

Abre, crea, guarda y cierra documentos. Las decisiones de archivo (formato, guardado
seguro, protección de las demos, cambios externos) están en ide.core.documents; las
preguntas al usuario pasan por un Prompter (ide/ui/prompts.py). Este módulo solo
coordina pestañas y editores.

REGLAS
------
  - Un archivo se abre una sola vez: abrirlo de nuevo activa su pestaña.
  - Abrir nunca escribe el archivo.
  - «Guardar» de un documento sin cambios no escribe nada.
  - «Guardar» de un documento nuevo o protegido equivale a «Guardar como».
  - Los programas de demostración no se pueden sobrescribir, tampoco con «Guardar como».
  - Antes de guardar se comprueba si otro programa modificó el archivo.
  - Cerrar una pestaña modificada pide confirmación (guardar, descartar o cancelar).
"""

import os

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QTabWidget

from ide.core.documents import (
    DISK_MISSING,
    DISK_MODIFIED,
    NEW_DOCUMENT_TEXT,
    DocumentSaveError,
    DocumentState,
    UntitledCounter,
    disk_fingerprint,
    load_document,
    normalize_save_path,
    same_document_path,
    save_document,
    suggested_copy_path,
)
from ide.core.files import FileAccessError
from ide.core.project import PROJECT_ROOT, is_protected
from ide.ui.editor.document_editor import DocumentEditor
from ide.ui.prompts import DISCARD, SAVE

__all__ = ["EditorTabs"]


class EditorTabs(QTabWidget):
    """Pestañas de documentos. Emite currentEditorChanged y statusMessage."""

    currentEditorChanged = Signal(object)    # DocumentEditor o None
    documentStateChanged = Signal(object)    # el editor cuyo título o estado cambió
    statusMessage = Signal(str)

    def __init__(self, prompter, project_root=PROJECT_ROOT, parent=None):
        super().__init__(parent)
        self._prompter = prompter
        self._project_root = project_root
        self._untitled = UntitledCounter()
        self._checking_external_changes = False
        self.setTabsClosable(True)
        self.setMovable(True)
        self.setDocumentMode(True)
        self.tabCloseRequested.connect(self.close_tab)
        self.currentChanged.connect(self._on_current_changed)

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------
    def editors(self):
        return [self.widget(index) for index in range(self.count())]

    def current_editor(self):
        widget = self.currentWidget()
        return widget if isinstance(widget, DocumentEditor) else None

    def find_editor(self, path):
        for editor in self.editors():
            if same_document_path(editor.state.path, path):
                return editor
        return None

    def has_unsaved_changes(self):
        return any(editor.modified for editor in self.editors())

    # ------------------------------------------------------------------
    # Crear y abrir
    # ------------------------------------------------------------------
    def new_document(self):
        """Documento nuevo con la plantilla mínima. Devuelve su editor."""
        state = DocumentState.untitled(self._untitled.next())
        editor = DocumentEditor(state, NEW_DOCUMENT_TEXT)
        self._add_editor(editor)
        return editor

    def open_file(self, path):
        """Abre `path` (o activa su pestaña). Devuelve el editor, o None si falló."""
        existing = self.find_editor(path)
        if existing is not None:
            self.setCurrentWidget(existing)
            existing.setFocus()
            return existing
        try:
            loaded = load_document(path)
        except FileAccessError as error:
            self._prompter.show_error("No se pudo abrir el archivo", error.message)
            return None
        editor = DocumentEditor(DocumentState.from_loaded(loaded), loaded.text)
        self._add_editor(editor)
        if loaded.read_only:
            self.statusMessage.emit(
                f"{editor.state.display_name}: programa de demostración en solo lectura. "
                f"Use «Guardar como» para trabajar sobre una copia.")
        elif loaded.mixed_newlines:
            self.statusMessage.emit(
                f"{editor.state.display_name}: el archivo mezcla estilos de salto de línea; "
                f"al guardar se usará uno solo.")
        return editor

    def _add_editor(self, editor):
        index = self.addTab(editor, editor.state.tab_title(editor.modified))
        self.setTabToolTip(index, editor.state.tooltip())
        editor.document().modificationChanged.connect(
            lambda _modified, e=editor: self._refresh_tab(e))
        self.setCurrentIndex(index)
        editor.setFocus()

    def _refresh_tab(self, editor):
        index = self.indexOf(editor)
        if index >= 0:
            self.setTabText(index, editor.state.tab_title(editor.modified))
            self.setTabToolTip(index, editor.state.tooltip())
        self.documentStateChanged.emit(editor)

    def _on_current_changed(self, _index):
        self.currentEditorChanged.emit(self.current_editor())

    # ------------------------------------------------------------------
    # Guardar
    # ------------------------------------------------------------------
    def save(self, editor=None):
        """Guarda el documento. Devuelve True si quedó guardado."""
        editor = editor or self.current_editor()
        if editor is None:
            return False
        if editor.state.needs_save_as:
            return self.save_as(editor)
        if not editor.modified:
            self.statusMessage.emit(f"{editor.state.display_name}: no hay cambios para guardar")
            return True
        if (editor.state.disk_status() == DISK_MODIFIED
                and not self._prompter.confirm_overwrite_external(editor.state.display_name)):
            return False
        return self._write(editor, editor.state.path)

    def save_as(self, editor=None):
        """Pide una ruta y guarda el documento ahí. Devuelve True si quedó guardado."""
        editor = editor or self.current_editor()
        if editor is None:
            return False
        target = self._prompter.ask_save_path(self._suggested_path(editor))
        if not target:
            return False
        target = normalize_save_path(target)
        if is_protected(target):
            self._prompter.show_error(
                "No se puede guardar",
                f"{os.path.basename(target)!r} es un programa de demostración protegido. "
                f"Elija otro nombre para la copia.")
            return False
        other = self.find_editor(target)
        if other is not None and other is not editor:
            self._prompter.show_error(
                "No se puede guardar",
                f"{os.path.basename(target)!r} está abierto en otra pestaña. "
                f"Ciérrela o elija otro nombre.")
            return False
        return self._write(editor, target)

    def _suggested_path(self, editor):
        state = editor.state
        if state.read_only:
            return suggested_copy_path(state.path, directory=self._project_root)
        if state.path is not None:
            return state.path
        return os.path.join(self._project_root, state.display_name)

    def _write(self, editor, path):
        try:
            fingerprint = save_document(path, editor.text(), editor.state.newline,
                                        editor.state.has_bom)
        except DocumentSaveError as error:
            self._prompter.show_error("No se pudo guardar", error.message)
            return False
        editor.state.mark_saved(path, fingerprint)
        editor.dismissed_disk_fingerprint = None
        editor.setReadOnly(False)
        editor.document().setModified(False)
        self._refresh_tab(editor)
        if editor is self.current_editor():
            self.currentEditorChanged.emit(editor)
        self.statusMessage.emit(f"Guardado: {path}")
        return True

    # ------------------------------------------------------------------
    # Cerrar
    # ------------------------------------------------------------------
    def maybe_save(self, editor):
        """Si hay cambios, pregunta qué hacer. True si se puede cerrar el documento."""
        if not editor.modified:
            return True
        self.setCurrentWidget(editor)
        answer = self._prompter.ask_unsaved_changes(editor.state.display_name)
        if answer == SAVE:
            return self.save(editor)
        return answer == DISCARD

    def close_tab(self, index):
        """Cierra la pestaña `index` (pide confirmación si hay cambios). True si se cerró."""
        editor = self.widget(index)
        if editor is None:
            return False
        if not self.maybe_save(editor):
            return False
        self.removeTab(self.indexOf(editor))
        editor.deleteLater()
        return True

    def close_current(self):
        index = self.currentIndex()
        return index >= 0 and self.close_tab(index)

    def confirm_close_all(self):
        """Antes de salir: pregunta por cada documento modificado. False si se cancela."""
        return all(self.maybe_save(editor) for editor in self.editors())

    # ------------------------------------------------------------------
    # Cambios externos
    # ------------------------------------------------------------------
    def check_external_changes(self):
        """Revisa si otro programa modificó o borró los archivos abiertos.

        Se ignora si ya hay una revisión en curso: un diálogo puede reactivar la
        aplicación y volver a disparar la revisión.
        """
        if self._checking_external_changes:
            return
        self._checking_external_changes = True
        try:
            self._check_external_changes()
        finally:
            self._checking_external_changes = False

    def _check_external_changes(self):
        for editor in self.editors():
            state = editor.state
            if state.path is None:
                continue
            status = state.disk_status()
            if status == DISK_MODIFIED:
                self._handle_external_modification(editor)
            elif status == DISK_MISSING and editor.dismissed_disk_fingerprint != DISK_MISSING:
                editor.dismissed_disk_fingerprint = DISK_MISSING
                self._prompter.show_info(
                    "Archivo eliminado",
                    f"«{state.display_name}» ya no existe en disco. Su contenido sigue en "
                    f"el editor; guárdelo para conservarlo.")
                if not state.read_only:
                    editor.document().setModified(True)

    def _handle_external_modification(self, editor):
        current = disk_fingerprint(editor.state.path)
        if current is None or current == editor.dismissed_disk_fingerprint:
            return
        self.setCurrentWidget(editor)
        if self._prompter.ask_reload(editor.state.display_name, editor.modified):
            try:
                loaded = load_document(editor.state.path)
            except FileAccessError as error:
                self._prompter.show_error("No se pudo recargar el archivo", error.message)
                return
            editor.reload(DocumentState.from_loaded(loaded), loaded.text)
            self._refresh_tab(editor)
            self.statusMessage.emit(f"Recargado: {editor.state.path}")
        else:
            editor.dismissed_disk_fingerprint = current
