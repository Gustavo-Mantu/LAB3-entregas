"""
main_window.py - Ventana principal de Lab3C Studio.

Solo arma y conecta los componentes; la lógica está en ellos:

    explorador (izquierda)    ide/ui/explorer.py      FileExplorer
    editor (centro)           ide/ui/tabs.py          EditorTabs
    panel inferior            ide/ui/bottom_panel.py  BottomPanel
    diálogos                  ide/ui/dialogs.py       QtPrompter (reemplazable)

Etapa 2: menús Archivo, Editar, Ver y Ayuda; barra de herramientas; barra de estado.
Fase 7, etapa 3.1: selector de arquitectura (Nativo / LC-3), menú Programa con
«Ensamblar» y diagnósticos en el panel Problemas. La lógica está en
ide/ui/assembly.py (sin Qt); acá solo se conecta.
Fase 7, etapa 3.2b: «Ejecutar» (F5) y «Detener» (Shift+F5) para LC-3. La lógica está en
ide/ui/execution.py (sin Qt) y los tramos los programa ide/ui/run_driver.py (QTimer).
Fase 7, etapa 3.2c: entrada interactiva LC-3 desde el campo «Entrada» de la Consola.
Fase 7, etapa 3.2d: «Paso» (F10), «Pausar» (F6) y «Continuar» (F5) para LC-3.
Fase 7, etapa 3.2e: ejecución nativa en un QThread (run_driver.NativeRunDriver) y
«Ejecutar con entrada…». Todavía no hay panel de registros, puntos de parada ni
depuración.

ENSAMBLAR
---------
Se ensambla el TEXTO del editor activo (aunque no esté guardado) con la arquitectura
elegida en el selector: no se guarda el documento ni se escribe ningún binario. El
resultado queda en el editor (DocumentEditor.build_result): Problemas muestra siempre el
del documento activo, y un nuevo ensamblado reemplaza al anterior.

EJECUTAR
--------
Ejecutar vuelve a ensamblar el texto ACTUAL del editor activo (como Ensamblar) y, si se
construye, ejecuta en LC-3 por tramos: la salida va a la Consola a medida que se
produce y la ventana sigue respondiendo. Hay una sola ejecución a la vez, ligada a su
documento: cerrar ese documento o la ventana la detiene. Con la arquitectura Nativo se
avisa que la ejecución todavía no está disponible desde la interfaz.

ENTRADA (LC-3)
--------------
Cuando el programa espera entrada (GETC/IN sin datos) el temporizador se detiene y se
habilita el campo «Entrada», solo para ESA sesión. Enter/«Enviar» entrega el texto exacto
(ExecutionController.feed) y «Enviar línea» lo entrega con un salto de línea
(submit_line); luego el temporizador sigue. GETC e IN leen un carácter por vez: lo que
sobra queda para las lecturas siguientes. La interfaz no hace eco en la consola.
Si el usuario había pausado la ejecución, recibir entrada NO la reanuda.

EJECUCIÓN NATIVA
----------------
Ejecutar (F5) con Nativo reensambla el texto actual y lo ejecuta en un hilo de trabajo
con entrada vacía (GETC recibe xFFFF, como en la terminal); «Ejecutar con entrada…» pide
antes la entrada completa (texto de varias líneas, sin cambios). La ventana sigue
respondiendo y la salida llega toda junta al terminar. Mientras tanto están
deshabilitados Ejecutar, Ejecutar con entrada, Detener, Paso, Pausar, Continuar, la
entrada y el selector de arquitectura: el simulador nativo no permite interrumpir una
ejecución en curso; termina sola por HALT, error o límite de instrucciones.
Si se cierra el documento, la ejecución sigue y su resultado se muestra en la Consola
con «(documento cerrado)»; no se toca ninguna pestaña. Si se cierra la ventana, el
cierre se pospone hasta que termine (sin bloquear la interfaz).

PASO, PAUSAR Y CONTINUAR (LC-3)
-------------------------------
Paso sin ejecución activa reensambla el texto actual y crea la sesión PAUSADA, sin
ejecutar ninguna instrucción; cada Paso siguiente ejecuta exactamente una. Pausar frena
los tramos entre dos de ellos y Continuar los retoma desde donde quedó, en la misma
sesión. F5 es «Ejecutar» sin sesión y «Continuar» con una sesión pausada (nunca están
habilitadas a la vez). La traza del último paso va a la etiqueta «Último paso» de la
barra de estado (nunca a la Consola) y el cursor del editor va a la línea de la próxima
instrucción si pertenece al documento activo.
"""

import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDockWidget,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStyle,
)

from ide.core.documents import NEWLINE_CR, NEWLINE_CRLF, same_document_path
from ide.core.project import PROJECT_ROOT
from ide.core.toolchains import ERROR, PAUSED, STEP_LIMIT, WAITING_INPUT, Architecture
from ide.ui.assembly import ARCHITECTURE_LABELS, AssemblyController
from ide.ui.bottom_panel import BottomPanel
from ide.ui.dialogs import QtPrompter
from ide.ui.execution import (
    PAUSE,
    RESUME,
    RUN_WITH_INPUT,
    STEP,
    STOP,
    ExecutionController,
)
from ide.ui.explorer import FileExplorer
from ide.ui.run_driver import NativeRunDriver, RunDriver
from ide.ui.tabs import EditorTabs

__all__ = ["APPLICATION_TITLE", "ARCHITECTURES", "MainWindow"]

APPLICATION_TITLE = "Lab3C Studio"
DEFAULT_SIZE = (1200, 800)
STATUS_MESSAGE_MS = 6000

_NEWLINE_NAMES = {NEWLINE_CRLF: "CRLF", NEWLINE_CR: "CR"}

# Orden de las opciones del selector de arquitectura (la primera es la inicial).
ARCHITECTURES = (Architecture.NATIVE, Architecture.LC3)

ABOUT_TEXT = (
    "<b>Lab3C Studio</b><br>"
    "Entorno de desarrollo para la ISA de 16 bits de Lab3C "
    "(Arquitectura de Computadoras, UNaM).<br><br>"
    "Editor de código con resaltado de sintaxis de la ISA, ensamblado para la ISA "
    "nativa y para LC-3, ejecución nativa (con entrada inicial) y ejecución de "
    "programas LC-3 con entrada interactiva, paso a paso, pausa y continuación. La "
    "depuración desde la interfaz se agrega en las próximas etapas."
)

NATIVE_CLOSING_MESSAGE = ("La ejecución nativa está terminando: la ventana se cerrará "
                          "cuando finalice.")
WAITING_INPUT_MESSAGE = "El programa espera entrada:"


class MainWindow(QMainWindow):
    """Ventana principal. `prompter` permite reemplazar los diálogos (pruebas)."""

    def __init__(self, project_root=PROJECT_ROOT, prompter=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(APPLICATION_TITLE)
        self.resize(*DEFAULT_SIZE)
        self.project_root = project_root
        self.prompter = prompter if prompter is not None else QtPrompter(self)
        self.assembly = AssemblyController()             # arranca en Nativo
        self.execution = ExecutionController(self.assembly)
        self.run_driver = RunDriver(self.execution, self)             # LC-3 (QTimer)
        self.native_driver = NativeRunDriver(self.execution, self)    # Nativo (QThread)
        self._native_header = ""                         # encabezado de la ejecución
        self._native_mark = None                         # consola al empezar
        self._native_owner_closed = False                # se cerró su documento
        self._close_pending = False                      # cierre pospuesto
        self._owner_link = None                          # (editor, slot) de la ejecución
        self._input_session = None                       # sesión que pidió la entrada

        self.tabs = EditorTabs(self.prompter, project_root=project_root, parent=self)
        self.setCentralWidget(self.tabs)

        self.explorer = FileExplorer(project_root)
        self.explorer_dock = self._add_dock("Explorador", self.explorer,
                                            Qt.DockWidgetArea.LeftDockWidgetArea)
        self.bottom_panel = BottomPanel()
        self.bottom_dock = self._add_dock("Salida", self.bottom_panel,
                                          Qt.DockWidgetArea.BottomDockWidgetArea)

        self._create_actions()
        self._create_menus()
        self._create_toolbar()
        self._create_status_bar()

        self.explorer.asmFileActivated.connect(self.tabs.open_file)
        self.explorer.statusMessage.connect(self.show_status)
        self.tabs.statusMessage.connect(self.show_status)
        self.tabs.currentEditorChanged.connect(self._on_current_editor_changed)
        self.tabs.documentStateChanged.connect(self._on_document_state_changed)
        self.bottom_panel.problemActivated.connect(self.go_to_problem)
        self.run_driver.eventOccurred.connect(self._on_execution_event)
        self.native_driver.eventOccurred.connect(self._on_execution_event)
        self.bottom_panel.inputSubmitted.connect(self.send_input)
        application = QApplication.instance()
        if application is not None:
            application.applicationStateChanged.connect(self._on_application_state_changed)

        self._watched_editor = None
        self._on_current_editor_changed(None)

    # ------------------------------------------------------------------
    # Construcción
    # ------------------------------------------------------------------
    def _add_dock(self, title, widget, area):
        dock = QDockWidget(title, self)
        dock.setObjectName(title)
        dock.setWidget(widget)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable
                         | QDockWidget.DockWidgetFeature.DockWidgetMovable)
        self.addDockWidget(area, dock)
        return dock

    def _action(self, text, slot, shortcut=None, icon=None, tip=None):
        action = QAction(text, self)
        if shortcut is not None:
            action.setShortcut(QKeySequence(shortcut))
        if icon is not None:
            action.setIcon(self.style().standardIcon(icon))
        if tip:
            action.setStatusTip(tip)
        action.triggered.connect(slot)
        return action

    def _create_actions(self):
        keys = QKeySequence.StandardKey
        pixmaps = QStyle.StandardPixmap
        self.new_action = self._action("&Nuevo", self.tabs.new_document, keys.New,
                                       pixmaps.SP_FileIcon, "Crear un documento nuevo")
        self.open_action = self._action("&Abrir…", self.open_with_dialog, keys.Open,
                                        pixmaps.SP_DialogOpenButton, "Abrir un archivo .asm")
        self.save_action = self._action("&Guardar", lambda: self.tabs.save(), keys.Save,
                                        pixmaps.SP_DialogSaveButton, "Guardar el documento")
        self.save_as_action = self._action("Guardar &como…", lambda: self.tabs.save_as(),
                                           keys.SaveAs, tip="Guardar con otro nombre")
        self.close_action = self._action("&Cerrar pestaña", self.tabs.close_current, keys.Close)
        self.quit_action = self._action("&Salir", self.close, keys.Quit)

        def on_editor(method):
            def run():
                editor = self.tabs.current_editor()
                if editor is not None:
                    getattr(editor, method)()
            return run

        self.undo_action = self._action("&Deshacer", on_editor("undo"), keys.Undo)
        self.redo_action = self._action("&Rehacer", on_editor("redo"), keys.Redo)
        self.cut_action = self._action("Cor&tar", on_editor("cut"), keys.Cut)
        self.copy_action = self._action("&Copiar", on_editor("copy"), keys.Copy)
        self.paste_action = self._action("&Pegar", on_editor("paste"), keys.Paste)
        self.select_all_action = self._action("Seleccionar &todo", on_editor("selectAll"),
                                              keys.SelectAll)
        self.editor_actions = (self.save_action, self.save_as_action, self.close_action,
                               self.undo_action, self.redo_action, self.cut_action,
                               self.copy_action, self.paste_action, self.select_all_action)

        self.assemble_action = self._action(
            "&Ensamblar", self.assemble_current, "Ctrl+B",
            tip="Ensamblar el documento activo (su texto actual, sin guardarlo)")
        self.run_action = self._action(
            "E&jecutar", self.run_current, "F5", pixmaps.SP_MediaPlay,
            "Ensamblar el texto actual del documento activo y ejecutarlo")
        self.run_with_input_action = self._action(
            "Ejecutar con e&ntrada…", self.run_with_input_current)
        self.stop_action = self._action(
            "&Detener", self.stop_execution, "Shift+F5", pixmaps.SP_MediaStop,
            "Detener la ejecución en curso")
        self.step_action = self._action(
            "&Paso", self.step_current, "F10", pixmaps.SP_MediaSeekForward)
        self.pause_action = self._action(
            "P&ausar", self.pause_execution, "F6", pixmaps.SP_MediaPause)
        # F5 también: Continuar solo se habilita con una sesión pausada y Ejecutar solo
        # sin sesión activa, así que nunca compiten por el atajo.
        self.resume_action = self._action(
            "&Continuar", self.resume_execution, "F5", pixmaps.SP_MediaPlay)
        self._debug_tips = {
            STEP: (self.step_action, "Ejecutar una sola instrucción (sin ejecución activa: "
                                     "iniciar pausado en la primera)"),
            PAUSE: (self.pause_action, "Pausar la ejecución entre dos tramos"),
            RESUME: (self.resume_action, "Continuar la ejecución desde donde quedó"),
        }

        self.about_action = self._action("&Acerca de Lab3C Studio", self.show_about)

    def _create_menus(self):
        menu_bar = self.menuBar()
        file_menu = menu_bar.addMenu("&Archivo")
        for action in (self.new_action, self.open_action, None, self.save_action,
                       self.save_as_action, None, self.close_action, None, self.quit_action):
            file_menu.addSeparator() if action is None else file_menu.addAction(action)

        edit_menu = menu_bar.addMenu("&Editar")
        for action in (self.undo_action, self.redo_action, None, self.cut_action,
                       self.copy_action, self.paste_action, None, self.select_all_action):
            edit_menu.addSeparator() if action is None else edit_menu.addAction(action)

        view_menu = menu_bar.addMenu("&Ver")
        explorer_toggle = self.explorer_dock.toggleViewAction()
        explorer_toggle.setText("&Explorador")
        bottom_toggle = self.bottom_dock.toggleViewAction()
        bottom_toggle.setText("&Panel inferior")
        view_menu.addAction(explorer_toggle)
        view_menu.addAction(bottom_toggle)

        program_menu = menu_bar.addMenu("&Programa")
        program_menu.addAction(self.assemble_action)
        program_menu.addSeparator()
        program_menu.addAction(self.run_action)
        program_menu.addAction(self.run_with_input_action)
        program_menu.addAction(self.stop_action)
        program_menu.addSeparator()
        program_menu.addAction(self.step_action)
        program_menu.addAction(self.pause_action)
        program_menu.addAction(self.resume_action)

        help_menu = menu_bar.addMenu("A&yuda")
        help_menu.addAction(self.about_action)

    def _create_toolbar(self):
        toolbar = self.addToolBar("Archivo")
        toolbar.setObjectName("Archivo")
        toolbar.setMovable(False)
        for action in (self.new_action, self.open_action, self.save_action):
            toolbar.addAction(action)

        program_bar = self.addToolBar("Programa")
        program_bar.setObjectName("Programa")
        program_bar.setMovable(False)
        program_bar.addWidget(QLabel(" Arquitectura: "))
        self.architecture_combo = QComboBox()
        for architecture in ARCHITECTURES:
            self.architecture_combo.addItem(ARCHITECTURE_LABELS[architecture])
        self.architecture_combo.setToolTip("Arquitectura con la que se ensambla")
        self.architecture_combo.currentIndexChanged.connect(self._on_architecture_index)
        program_bar.addWidget(self.architecture_combo)
        program_bar.addAction(self.assemble_action)
        program_bar.addAction(self.run_action)
        program_bar.addAction(self.stop_action)
        program_bar.addAction(self.step_action)
        program_bar.addAction(self.pause_action)
        program_bar.addAction(self.resume_action)

    def _create_status_bar(self):
        self.position_label = QLabel()
        self.format_label = QLabel()
        self.mode_label = QLabel()
        self.architecture_label = QLabel()
        self.execution_label = QLabel()
        self.step_label = QLabel()
        self.step_label.setToolTip("Traza del último paso: instrucción ejecutada, registros "
                                   "y N/Z/P después de ejecutarla")
        for label in (self.step_label, self.execution_label, self.architecture_label,
                      self.mode_label, self.format_label, self.position_label):
            self.statusBar().addPermanentWidget(label)
        self.statusBar().showMessage("Listo", STATUS_MESSAGE_MS)
        self._update_architecture_label()
        self._update_execution_state()

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def open_with_dialog(self):
        for path in self.prompter.ask_open_paths(self.project_root):
            self.tabs.open_file(path)

    def open_files(self, paths):
        """Abre los archivos indicados (por ejemplo, desde la línea de comandos)."""
        for path in paths:
            self.tabs.open_file(path)

    def show_status(self, message):
        self.statusBar().showMessage(message, STATUS_MESSAGE_MS)

    def show_about(self):
        QMessageBox.about(self, "Acerca de Lab3C Studio", ABOUT_TEXT)

    # ------------------------------------------------------------------
    # Arquitectura y ensamblado
    # ------------------------------------------------------------------
    @property
    def architecture(self):
        return self.assembly.architecture

    def set_architecture(self, architecture):
        """Cambia la arquitectura activa. No toca los documentos ni sus resultados."""
        architecture = self.assembly.select(architecture)
        index = ARCHITECTURES.index(architecture)
        if index != self.architecture_combo.currentIndex():
            self.architecture_combo.setCurrentIndex(index)      # vuelve por la señal
        self._update_architecture_label()
        self._update_execution_state()
        return architecture

    def _on_architecture_index(self, index):
        if not 0 <= index < len(ARCHITECTURES):
            return
        architecture = ARCHITECTURES[index]
        if architecture is not self.assembly.architecture:
            self.set_architecture(architecture)

    def _update_architecture_label(self):
        self.architecture_label.setText(
            f"Arquitectura: {ARCHITECTURE_LABELS[self.assembly.architecture]}")

    def assemble_current(self):
        """Ensambla el texto del editor activo. Devuelve el AssemblyResult o None."""
        editor = self.tabs.current_editor()
        if editor is None:
            message = "No hay ningún documento abierto para ensamblar."
            self.show_status(message)
            self.prompter.show_info("Ensamblar", message)
            return None
        result = self.assembly.assemble(editor.text(), editor.state.path)
        editor.build_result = result
        self._show_build_result(editor)
        name = editor.state.display_name
        if result.failure is not None:
            text = (f"No se pudo ensamblar {name}: {result.failure.message}"
                    f" (error {result.failure.kind})")
            self.bottom_panel.append_console(text)
            self.prompter.show_error("Ensamblar", text)
        else:
            self.bottom_panel.append_console(f"--- {name} ---\n{result.summary}")
        self.show_status(result.status_text())
        self.bottom_dock.show()
        panel = self.bottom_panel
        panel.setCurrentWidget(panel.problems if result.rows else panel.console)
        return result

    # ------------------------------------------------------------------
    # Ejecución (LC-3)
    # ------------------------------------------------------------------
    @property
    def run_timer_active(self):
        """True mientras el temporizador programa tramos de ejecución."""
        return self.run_driver.active

    @property
    def native_running(self):
        """True mientras una ejecución nativa está en su hilo de trabajo."""
        return self.native_driver.active

    def run_current(self):
        """Reensambla y ejecuta el documento activo. Devuelve el StartResult o None.

        Con Nativo, la entrada es vacía (GETC recibe xFFFF): ver run_with_input_current.
        """
        return self._start_current(paused=False)

    def run_with_input_current(self):
        """Nativo: pide la entrada completa y ejecuta. Cancelar no ejecuta nada."""
        editor = self.tabs.current_editor()
        if editor is None:
            message = "No hay ningún documento abierto para ejecutar."
            self.show_status(message)
            self.prompter.show_info("Ejecutar con entrada", message)
            return None
        if RUN_WITH_INPUT not in self.execution.enabled_actions():
            self.show_status(self._run_unavailable_text(RUN_WITH_INPUT))
            return None
        text = self.prompter.ask_program_input(editor.state.display_name)
        if text is None:
            self.show_status("Ejecución cancelada: no se ejecutó nada.")
            return None
        return self._start_current(paused=False, input_text=text,
                                   title="Ejecutar con entrada")

    def _start_current(self, paused, input_text="", title=None):
        """Reensambla el documento activo y crea la sesión (pausada si `paused`)."""
        title = title or ("Paso" if paused else "Ejecutar")
        editor = self.tabs.current_editor()
        if editor is None:
            message = "No hay ningún documento abierto para ejecutar."
            self.show_status(message)
            self.prompter.show_info(title, message)
            return None
        if self.execution.active:
            self.show_status(f"Ya hay una ejecución activa ({self.execution.document_name}): "
                             "deténgala antes de ejecutar otra.")
            return None
        name = editor.state.display_name
        started = self.execution.start(editor.text(), editor.state.path, editor, name,
                                       input_text=input_text, paused=paused)
        assembly = started.assembly
        editor.build_result = assembly
        self._show_build_result(editor)
        panel = self.bottom_panel
        self.bottom_dock.show()
        if not started.ok:
            if assembly.failure is not None:
                text = (f"No se pudo ensamblar {name}: {assembly.failure.message}"
                        f" (error {assembly.failure.kind}). No se ejecutó.")
            elif started.failure is not None:
                text = (f"No se pudo iniciar la ejecución de {name}: "
                        f"{started.failure.message} (error {started.failure.kind}).")
            else:
                text = f"--- {name} ---\n{assembly.summary}\nNo se ejecutó."
            panel.append_message(text, error=True)
            if assembly.failure is not None or started.failure is not None:
                self.prompter.show_error(title, text)
            self.show_status(f"{assembly.status_text()}: no se ejecutó")
            panel.setCurrentWidget(panel.problems if assembly.rows else panel.console)
            self._update_execution_state()
            return started

        self._link_owner(editor)
        panel.clear_sent()
        self.step_label.clear()
        panel.append_message(started.header)
        if assembly.warning_count:
            panel.append_message(f"{assembly.warning_count} advertencia(s) de ensamblado: "
                                 "ver Problemas.")
        native = self.execution.architecture is Architecture.NATIVE
        if native and input_text:
            panel.append_message(f"Entrada inicial: {len(input_text)} carácter(es); al "
                                 "agotarse, GETC recibe xFFFF.")
        panel.begin_program_output()
        panel.setCurrentWidget(panel.console)
        if native:
            self._native_header = started.header
            self._native_owner_closed = False
            self._native_mark = panel.console.document().characterCount()
            self.native_driver.start()
        elif paused:
            self.step_label.setText(f"Listo para el primer paso: {self._next_text()}")
            self._show_next_location()
        else:
            self.run_driver.start()
        self._update_execution_state()
        self.show_status(self.execution.status_text())
        return started

    def step_current(self):
        """Paso: sin ejecución activa inicia una pausada (sin ejecutar nada); con una
        sesión pausada ejecuta UNA instrucción. Devuelve StartResult, evento o None."""
        if not self.execution.active:
            has_document = self.tabs.current_editor() is not None
            if has_document and STEP not in self.execution.enabled_actions():
                self.show_status(self.execution.unavailable_reason(STEP) or
                                 "No se puede avanzar paso a paso.")
                return None
            return self._start_current(paused=True)
        if STEP not in self.execution.enabled_actions():
            self.show_status(self.execution.unavailable_reason(STEP) or
                             "Para avanzar paso a paso, la ejecución debe estar pausada "
                             "(y sin esperar entrada).")
            return None
        return self.run_driver.step()

    def pause_execution(self):
        """Pausa la ejecución automática (LC-3). Devuelve el evento o None."""
        if not self.execution.active or PAUSE not in self.execution.enabled_actions():
            self.show_status(self.execution.unavailable_reason(PAUSE) or
                             "No hay una ejecución en curso para pausar.")
            return None
        return self.run_driver.pause()

    def resume_execution(self):
        """Continúa una ejecución pausada (LC-3). Devuelve el evento o None."""
        if not self.execution.active or RESUME not in self.execution.enabled_actions():
            self.show_status(self.execution.unavailable_reason(RESUME) or
                             "No hay una ejecución pausada para continuar.")
            return None
        return self.run_driver.resume()

    def _next_text(self):
        """«x3000 (p.asm:2)»: dirección y línea fuente de la próxima instrucción."""
        pc = self.execution.report().pc
        found = self.execution.location(pc)
        if found is None:
            return f"x{pc:04X}"
        filename, line = found
        name = (self.execution.document_name if filename is None
                else os.path.basename(filename))
        return f"x{pc:04X} ({name}:{line})"

    def _show_next_location(self):
        """Lleva el cursor a la línea de la próxima instrucción si es del documento
        activo (y ese documento es el que se ejecuta).

        La ubicación se compara con la ruta con la que se CONSTRUYÓ la sesión (None si
        el documento no estaba guardado), no con la ruta actual del documento: así
        sigue funcionando si se lo guarda por primera vez o con «Guardar como»
        durante la sesión. Una ubicación de otro archivo (una biblioteca) no mueve el
        cursor.
        """
        if self._owner_link is None:
            return None
        owner = self._owner_link[0]
        if owner is not self.tabs.current_editor():
            return None
        found = self.execution.location()
        if found is None:
            return None
        filename, line = found
        build_path = self.execution.session.build_report.path
        if filename is None:
            belongs = build_path is None
        else:
            belongs = build_path is not None and same_document_path(build_path, filename)
        if not belongs:
            return None
        owner.go_to_line(line)
        return line

    def stop_execution(self):
        """Detiene la ejecución LC-3 en curso (cooperativo: entre tramos). Una ejecución
        nativa no se puede interrumpir: no hace nada y lo informa."""
        if not self.execution.active:
            return None
        if self.native_running:
            self.show_status(self.execution.unavailable_reason(STOP))
            return None
        return self.run_driver.stop()

    def send_input(self, text, add_newline=False):
        """Entrega `text` (más un salto de línea si `add_newline`) al programa que espera
        entrada y retoma los tramos. Sin efecto si no hay una sesión esperando o si es
        otra sesión que la que habilitó el campo. Devuelve el evento o None."""
        execution = self.execution
        waiting = (execution.active and execution.state == WAITING_INPUT
                   and self._input_session is not None
                   and execution.session is self._input_session)
        if not waiting:
            self.show_status("No hay ningún programa esperando entrada.")
            return None
        if not add_newline and not text:
            self.show_status("No hay texto para enviar: escriba algo o use «Enviar línea».")
            return None
        event = execution.submit_line(text) if add_newline else execution.feed(text)
        self.bottom_panel.show_sent(text + "\n" if add_newline else text)
        self._on_execution_event(event)
        self.run_driver.start()
        self._update_execution_state()
        return event

    def _on_execution_event(self, event):
        panel = self.bottom_panel
        if event.finished and self.execution.architecture is Architecture.NATIVE:
            self._begin_native_result()
        panel.append_program_output(event.output)
        if event.trace:
            self.step_label.setText(f"Último paso: {event.trace}")
        if event.trace or event.state == PAUSED:
            self._show_next_location()
        if event.state == WAITING_INPUT and event.changed:
            self.bottom_dock.show()
            panel.setCurrentWidget(panel.console)
            self.show_status(self.execution.status_text())
        if event.finished:
            panel.append_message(event.summary, error=event.state in (ERROR, STEP_LIMIT))
            self._unlink_owner()
            self.show_status(self.execution.status_text())
        self._update_execution_state()
        if event.finished and self._close_pending:
            QTimer.singleShot(0, self.close)            # completa el cierre pospuesto

    def _begin_native_result(self):
        """La salida nativa llega toda junta al terminar. Si la Consola cambió desde el
        encabezado (u otro documento ensambló, o se cerró el documento), se repite el
        encabezado para que el resultado quede bajo el suyo."""
        panel = self.bottom_panel
        changed = panel.console.document().characterCount() != self._native_mark
        if changed or self._native_owner_closed:
            suffix = " (documento cerrado)" if self._native_owner_closed else ""
            panel.append_message(self._native_header + suffix)
            panel.begin_program_output()

    def _run_unavailable_text(self, action_name):
        if self.execution.active and self.execution.architecture is Architecture.NATIVE:
            return ("Hay una ejecución nativa en curso: termina sola por HALT, error o "
                    "límite de instrucciones.")
        if self.execution.active:
            return "Hay una ejecución activa: deténgala antes de ejecutar otra."
        return (self.execution.unavailable_reason(action_name)
                or "No hay ningún documento abierto para ejecutar.")

    def _update_execution_state(self):
        has_document = self.tabs.current_editor() is not None
        active = self.execution.active
        native_session = active and self.execution.architecture is Architecture.NATIVE
        enabled = self.execution.enabled_actions(has_document)
        self.run_action.setEnabled(has_document and not active)
        if has_document and not active:
            run_tip = ("Ensamblar el texto actual y ejecutarlo con la ISA nativa, sin "
                       "entrada (GETC recibe xFFFF)"
                       if self.assembly.architecture is Architecture.NATIVE else
                       "Ensamblar el texto actual del documento activo y ejecutarlo (LC-3)")
        elif active:
            run_tip = self._run_unavailable_text(RUN_WITH_INPUT)
        else:
            run_tip = "No hay ningún documento abierto para ejecutar."
        self.run_action.setStatusTip(run_tip)
        self.run_action.setToolTip(run_tip)
        with_input = RUN_WITH_INPUT in enabled
        self.run_with_input_action.setEnabled(with_input)
        input_tip = ("Pedir la entrada completa del programa y ejecutarlo con la ISA nativa"
                     if with_input else self._run_unavailable_text(RUN_WITH_INPUT))
        self.run_with_input_action.setStatusTip(input_tip)
        self.run_with_input_action.setToolTip(input_tip)
        self.stop_action.setEnabled(active and STOP in enabled)
        stop_tip = self.execution.unavailable_reason(STOP) or "Detener la ejecución en curso"
        self.stop_action.setStatusTip(stop_tip)
        self.stop_action.setToolTip(stop_tip)
        self.architecture_combo.setEnabled(not native_session)
        self.architecture_combo.setToolTip(
            "No se puede cambiar la arquitectura durante una ejecución nativa"
            if native_session else "Arquitectura con la que se ensambla")
        for action_name, (action, tip) in self._debug_tips.items():
            action.setEnabled(action_name in enabled)
            reason = self.execution.unavailable_reason(action_name)
            action.setStatusTip(reason or tip)
            action.setToolTip(reason or tip)
        self.execution_label.setText(self.execution.status_text())
        self._update_input()

    def _update_input(self):
        """El campo «Entrada» se habilita solo mientras la sesión espera entrada."""
        execution = self.execution
        panel = self.bottom_panel
        if execution.active and execution.state == WAITING_INPUT:
            if self._input_session is not execution.session or not panel.input_enabled:
                self._input_session = execution.session
                panel.set_input_enabled(True, WAITING_INPUT_MESSAGE)
        else:
            self._input_session = None
            if panel.input_enabled:
                panel.set_input_enabled(False)

    # --- documento dueño de la ejecución -----------------------------------
    def _link_owner(self, editor):
        """Si se destruye el documento que ejecuta, la ejecución se detiene."""
        self._unlink_owner()

        def on_destroyed(*_args):
            if self._owner_link is not None and self._owner_link[1] is on_destroyed:
                self._owner_link = None
                self._stop_for_closed_document()

        editor.destroyed.connect(on_destroyed)
        self._owner_link = (editor, on_destroyed)

    def _unlink_owner(self):
        link, self._owner_link = self._owner_link, None
        if link is None:
            return
        editor, slot = link
        try:
            editor.destroyed.disconnect(slot)
        except (RuntimeError, TypeError):           # el editor ya se destruyó
            pass

    def _owner_closed(self):
        """True si el documento dueño de la ejecución activa ya no está en las pestañas."""
        if not self.execution.active or self._owner_link is None:
            return False
        editor = self._owner_link[0]
        return not any(e is editor for e in self.tabs.editors())

    def _stop_for_closed_document(self):
        if not self.execution.active:
            return
        name = self.execution.document_name
        if self.native_running:
            # No se puede interrumpir: sigue hasta terminar y su resultado se muestra
            # en la Consola con «(documento cerrado)», sin tocar ninguna pestaña.
            self._native_owner_closed = True
            try:
                self.bottom_panel.append_message(
                    f"Se cerró {name}: la ejecución nativa continúa hasta terminar; su "
                    "resultado se mostrará en la Consola.")
            except RuntimeError:                    # la ventana se está destruyendo
                pass
            return
        try:
            self.run_driver.stop()
            self.bottom_panel.append_message(f"Se cerró {name}: la ejecución se detuvo.")
        except RuntimeError:
            # La ventana se está destruyendo (sus widgets o el temporizador ya no
            # existen): alcanza con terminar la sesión, sin mostrar nada.
            if self.execution.active and not self.execution.busy:
                self.execution.stop()

    def shutdown_execution(self):
        """Al cerrar la ventana: sin temporizador, sesión activa ni entrada habilitada."""
        self._unlink_owner()
        self.run_driver.shutdown()
        self._input_session = None
        try:
            self.bottom_panel.set_input_enabled(False)
        except RuntimeError:                        # el panel ya se destruyó
            pass

    def _show_build_result(self, editor):
        """Problemas muestra el último ensamblado de `editor` (o nada)."""
        result = editor.build_result if editor is not None else None
        if result is None or result.failure is not None:
            self.bottom_panel.clear_problems()
        else:
            self.bottom_panel.show_problems(result.rows, editor.state.display_name)

    def go_to_problem(self, row):
        """Activa el documento del diagnóstico y va a su línea (si la tiene)."""
        owner = self.tabs.current_editor()
        if owner is None:
            return None
        target = owner
        if row.filename is not None and not same_document_path(owner.state.path, row.filename):
            target = self.tabs.open_file(row.filename)      # abre o activa la pestaña
            if target is None:
                self.show_status(f"No se pudo abrir {row.filename}")
                return None
        if row.line is not None:
            target.go_to_line(row.line)
        return target

    # ------------------------------------------------------------------
    # Estado
    # ------------------------------------------------------------------
    def _on_current_editor_changed(self, editor):
        if self._watched_editor is not None:
            try:
                self._watched_editor.cursorPositionChanged.disconnect(self._update_position)
            except (RuntimeError, TypeError):       # el editor ya se destruyó
                pass
        self._watched_editor = editor
        if editor is not None:
            editor.cursorPositionChanged.connect(self._update_position)
        for action in self.editor_actions:
            action.setEnabled(editor is not None)
        self._show_build_result(editor)
        self._update_position()
        self._on_document_state_changed(editor)
        if self._owner_closed():
            self._unlink_owner()
            self._stop_for_closed_document()
        self._update_execution_state()

    def _on_document_state_changed(self, editor):
        if editor is not None and editor is not self.tabs.current_editor():
            return
        if editor is None:
            self.setWindowTitle(APPLICATION_TITLE)
            self.format_label.setText("")
            self.mode_label.setText("")
            return
        state = editor.state
        marker = "*" if editor.modified else ""
        self.setWindowTitle(f"{state.display_name}{marker} — {APPLICATION_TITLE}")
        newline = _NEWLINE_NAMES.get(state.newline, "LF")
        self.format_label.setText(f"UTF-8{' con BOM' if state.has_bom else ''} · {newline}")
        self.mode_label.setText("Solo lectura" if state.read_only else "")

    def _update_position(self):
        editor = self.tabs.current_editor()
        if editor is None:
            self.position_label.setText("")
            return
        line, column = editor.cursor_position()
        self.position_label.setText(f"Lín {line}, Col {column}")

    def _on_application_state_changed(self, state):
        if state == Qt.ApplicationState.ApplicationActive:
            self.tabs.check_external_changes()

    def closeEvent(self, event):
        if self._close_pending:                     # cierre ya confirmado y pospuesto
            if self.native_running:
                event.ignore()
                return
            self._close_pending = False
            self.shutdown_execution()
            event.accept()
            return
        if not self.tabs.confirm_close_all():
            event.ignore()
            return
        if self.native_running:
            # No se bloquea la interfaz esperando al hilo: el cierre se completa cuando
            # llega el resultado (_on_execution_event).
            self._close_pending = True
            self.show_status(NATIVE_CLOSING_MESSAGE)
            self.bottom_panel.append_message(NATIVE_CLOSING_MESSAGE)
            event.ignore()
            return
        self.shutdown_execution()
        event.accept()
