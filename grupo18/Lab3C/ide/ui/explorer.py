"""
explorer.py - Explorador de archivos del proyecto (solo navegación).

Muestra el árbol del proyecto y abre los .asm con doble clic. Es de SOLO LECTURA: el
modelo no permite renombrar, mover ni borrar, no hay arrastrar y soltar ni edición en
el lugar. Abrir un archivo no lo modifica.

Se ocultan las carpetas __pycache__. Los archivos y carpetas ocultos (.git, .venv) no
se muestran porque el filtro no incluye QDir.Hidden.
"""

import os

from PySide6.QtCore import QDir, QSortFilterProxyModel, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QTreeView

try:                                    # Qt 6 movió QFileSystemModel a QtGui
    from PySide6.QtGui import QFileSystemModel
except ImportError:                     # pragma: no cover - versiones anteriores
    from PySide6.QtWidgets import QFileSystemModel

from ide.core.documents import ASM_EXTENSION
from ide.core.project import PROJECT_ROOT

__all__ = ["FileExplorer"]

HIDDEN_NAMES = frozenset({"__pycache__"})


class _HideNamesProxy(QSortFilterProxyModel):
    """Oculta las entradas cuyo nombre está en HIDDEN_NAMES. No reordena."""

    def filterAcceptsRow(self, source_row, source_parent):
        model = self.sourceModel()
        index = model.index(source_row, 0, source_parent)
        return model.fileName(index) not in HIDDEN_NAMES


class FileExplorer(QTreeView):
    """Árbol de archivos de `root`. Emite asmFileActivated(ruta) al abrir un .asm."""

    asmFileActivated = Signal(str)
    statusMessage = Signal(str)

    def __init__(self, root=PROJECT_ROOT, parent=None):
        super().__init__(parent)
        self._root = os.path.abspath(root)

        self._model = QFileSystemModel(self)
        self._model.setReadOnly(True)
        self._model.setFilter(QDir.Filter.AllDirs | QDir.Filter.Files
                              | QDir.Filter.NoDotAndDotDot)
        source_root = self._model.setRootPath(self._root)
        self._model.sort(0, Qt.SortOrder.AscendingOrder)   # carpetas primero, por nombre

        self._proxy = _HideNamesProxy(self)
        self._proxy.setSourceModel(self._model)
        self.setModel(self._proxy)
        self.setRootIndex(self._proxy.mapFromSource(source_root))

        for column in range(1, self._model.columnCount()):
            self.hideColumn(column)              # solo el nombre
        self.setHeaderHidden(True)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setDragEnabled(False)
        self.setAcceptDrops(False)
        self.setDragDropMode(QAbstractItemView.DragDropMode.NoDragDrop)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

        self.doubleClicked.connect(self._on_double_clicked)

    # ------------------------------------------------------------------
    @property
    def root_path(self):
        return self._root

    def is_read_only(self):
        return self._model.isReadOnly()

    def path_at(self, index):
        """Ruta del elemento `index` (índice de la vista)."""
        return self._model.filePath(self._proxy.mapToSource(index))

    def index_for(self, path):
        """Índice de la vista para `path` (inválido si no está en el árbol)."""
        return self._proxy.mapFromSource(self._model.index(path))

    def open_path(self, path):
        """Abre `path` como si se hubiera hecho doble clic sobre él."""
        if os.path.isdir(path):
            return
        if path.lower().endswith(ASM_EXTENSION):
            self.asmFileActivated.emit(path)
        else:
            self.statusMessage.emit(
                f"{os.path.basename(path)}: el editor solo abre archivos {ASM_EXTENSION}")

    def _on_double_clicked(self, index):
        if index.isValid():
            self.open_path(self.path_at(index))
