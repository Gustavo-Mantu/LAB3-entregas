#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
interfaz.py - Interfaz gráfica del ensamblador y simulador de la ISA-NZP.

Usa solo la librería estándar (Tkinter). Paleta: negro, rosa y naranja.

    python interfaz.py                  # abre un programa de ejemplo
    python interfaz.py programa.asm     # abre un fuente
    python interfaz.py programa.bin     # carga un binario ya ensamblado (.bin/.hex)

Teclas:  F5 ensamblar    F6 ejecutar    F7 paso    F8 pausar    F9 reiniciar
         Ctrl+N nuevo    Ctrl+O abrir   Ctrl+S guardar
En el panel de desensamblado, un clic sobre una instrucción pone/quita un
breakpoint (●).
"""
import os
import re
import sys
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

import ensamblador                                      # noqa: E402
import isa                                              # noqa: E402
from simulador import ErrorSimulador, SimuladorLC3Exp   # noqa: E402

BENCH = os.path.join(AQUI, "benchmark")
BINARIO = os.path.join(AQUI, "binario")

# --------------------------------------------------------------------- colores
NEGRO = "#0b0b0e"
PANEL = "#15151b"
PANEL2 = "#1e1e27"
BORDE = "#2c2c38"
ROSA = "#ff4fa3"
ROSA_SUAVE = "#ff9fcd"
ROSA_OSC = "#40163a"
NARANJA = "#ff8a1f"
NARANJA_SUAVE = "#ffb566"
NARANJA_OSC = "#3a2208"
TEXTO = "#f3e9ef"
APAGADO = "#8b8494"

EJEMPLO = """\
; Programa de ejemplo para la ISA-NZP: suma 1..10 y saluda.
; F5 = ensamblar   F6 = ejecutar   F7 = paso a paso

        .ORIG x3000
        LEA   R0, MSG           ; R0 = dirección del texto
        PUTS                    ; lo imprime
        AND   R1, R1, #0        ; suma = 0
        ADD   R2, R1, #10       ; contador = 10
LOOP    ADD   R1, R1, R2        ; suma += contador
        ADD   R2, R2, #-1
        BRp   LOOP              ; mientras contador > 0
        ST    R1, RESULT        ; guarda el resultado (55)
        HALT

MSG     .STRINGZ "Hola, ISA-NZP!\\n"
RESULT  .BLKW #1
        .END
"""

VELOCIDADES = [          # (texto, instrucciones/s, ms entre ticks, pasos por tick)
    ("1 instr/s", 1, 1000, 1),
    ("5 instr/s", 5, 200, 1),
    ("30 instr/s", 30, 33, 1),
    ("200 instr/s", 200, 20, 4),
    ("Máxima", None, 1, 0),
]

FILAS_DIS = 22          # filas del desensamblado
FILAS_ANTES = 6         # cuántas quedan sobre el PC
FILAS_MEM = 11          # filas (de 16 bytes) del volcado de memoria

TOKEN = re.compile(
    r"(?P<com>;.*)"
    r"|(?P<str>\"(?:[^\"\\]|\\.)*\"?)"
    r"|(?P<dir>\.[A-Za-z]+)"
    r"|(?P<reg>\b[Rr][0-7]\b)"
    r"|(?P<num>#[+-]?\d+|0?[xX][0-9A-Fa-f]+|\b\d+\b)"
    r"|(?P<id>[A-Za-z_][A-Za-z_0-9]*)")
BR_VARIANTES = re.compile(r"^BR[NZP]{0,3}$")


# ------------------------------------------------------------------ simulador
class EsperaEntrada(Exception):
    """El programa pidió un carácter (GETC/IN) y todavía no hay entrada."""


class SimuladorGUI(SimuladorLC3Exp):
    """Igual que el simulador, pero en lugar de fallar cuando se acaba la
    entrada avisa a la interfaz para que espere lo que escribe la persona.
    La excepción se lanza antes de tocar nada, así que la instrucción se
    puede reintentar tal cual."""

    def _trap(self, vect):
        if vect in (0x20, 0x23) and not self.entrada:
            raise EsperaEntrada()
        super()._trap(vect)


def mezcla(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def elegir_fuente(familias, defecto):
    disponibles = set(tkfont.families())
    for f in familias:
        if f in disponibles:
            return f
    return defecto


def a_signado(v):
    return v - 0x10000 if v & 0x8000 else v


# ------------------------------------------------------------------------ app
class App(tk.Tk):
    def __init__(self, archivo=None):
        super().__init__()
        self.title("ISA-NZP · Ensamblador y simulador")
        ancho = min(1400, max(1180, self.winfo_screenwidth() - 60))
        alto = min(880, max(640, self.winfo_screenheight() - 90))
        self.geometry(f"{ancho}x{alto}+20+20")
        self.minsize(1180, 640)
        self.configure(bg=NEGRO)

        # estado
        self.ruta = None            # archivo abierto en el editor
        self.sucio = False          # editor modificado desde el último guardado
        self.fuente_sucio = True    # el fuente cambió desde el último ensamblado
        self.asm = None
        self.binario = None
        self.sim = None
        self.etq = {}               # dirección -> etiqueta
        self.mapa = {}              # dirección -> Linea del fuente
        self.dato = set()           # direcciones de palabras que son datos
        self.bps = set()
        self.ejecutando = False
        self.reanudar = False
        self.esperando = False
        self.salida_idx = 0
        self.dis_off = 0
        self.mem_base = 0x3000
        self.dis_filas = []
        self.prev_regs = [0] * 8
        self.prev_mem = None
        self.entrada_previa = ""
        self._job = None
        self._hl_job = None
        self._ultimo_estado = ("LISTO", APAGADO)

        self._fuentes()
        self._estilos()
        self._construir()
        self._atajos()
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self._habilitar_botones()

        if archivo:
            self.abrir_ruta(archivo)
        else:
            self.nuevo(EJEMPLO)
        self._refrescar()
        self.editor.focus_set()

    # ------------------------------------------------------------ apariencia
    def _fuentes(self):
        mono = elegir_fuente(("Cascadia Mono", "Consolas", "DejaVu Sans Mono",
                              "Menlo", "Liberation Mono", "Courier New"),
                             "TkFixedFont")
        ui = elegir_fuente(("Segoe UI", "Helvetica Neue", "DejaVu Sans",
                            "Arial"), "TkDefaultFont")
        self.f_ed = tkfont.Font(family=mono, size=11)
        self.f_mono = tkfont.Font(family=mono, size=10)
        self.f_mono_b = tkfont.Font(family=mono, size=10, weight="bold")
        self.f_ui = tkfont.Font(family=ui, size=10)
        self.f_ui_b = tkfont.Font(family=ui, size=10, weight="bold")
        self.f_ed_i = tkfont.Font(family=mono, size=11, slant="italic")
        self.f_ed_b = tkfont.Font(family=mono, size=11, weight="bold")
        self.f_chico = tkfont.Font(family=ui, size=9)
        self.f_logo = tkfont.Font(family=ui, size=19, weight="bold")

    def _estilos(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        for o in ("Vertical", "Horizontal"):
            st.configure(f"{o}.TScrollbar", background=PANEL2, troughcolor=NEGRO,
                         bordercolor=NEGRO, lightcolor=PANEL2, darkcolor=PANEL2,
                         arrowcolor=NARANJA, relief="flat", gripcount=0)
            st.map(f"{o}.TScrollbar", background=[("active", ROSA)])

    def _btn(self, padre, texto, cmd, tipo="sec"):
        colores = {"pri": (ROSA, NEGRO, ROSA_SUAVE),
                   "nar": (NARANJA, NEGRO, NARANJA_SUAVE),
                   "sec": (PANEL2, NARANJA_SUAVE, "#2d2d3b")}
        bg, fg, hov = colores[tipo]
        b = tk.Button(padre, text=texto, command=cmd, bg=bg, fg=fg,
                      activebackground=hov, activeforeground=fg, relief="flat",
                      bd=0, padx=12, pady=6, font=self.f_ui_b, cursor="hand2",
                      highlightthickness=0, disabledforeground="#6a6472")
        b._col = (bg, hov)
        b.bind("<Enter>", lambda e, b=b: b["state"] == "normal"
               and b.configure(bg=b._col[1]))
        b.bind("<Leave>", lambda e, b=b: b.configure(
            bg=b._col[0] if b["state"] == "normal" else PANEL2))
        return b

    def _set_btn(self, b, on):
        b.configure(state="normal" if on else "disabled",
                    bg=b._col[0] if on else PANEL2,
                    cursor="hand2" if on else "arrow")

    def _menubtn(self, padre, texto):
        mb = tk.Menubutton(padre, text=texto, bg=PANEL2, fg=NARANJA_SUAVE,
                           activebackground="#2d2d3b", activeforeground=NARANJA_SUAVE,
                           relief="flat", bd=0, padx=12, pady=6, font=self.f_ui_b,
                           cursor="hand2", highlightthickness=0)
        m = tk.Menu(mb, tearoff=0, bg=PANEL, fg=TEXTO, activebackground=ROSA,
                    activeforeground=NEGRO, bd=0, relief="flat", font=self.f_ui)
        mb.configure(menu=m)
        return mb, m

    def _panel(self, padre, titulo):
        marco = tk.Frame(padre, bg=PANEL, highlightthickness=1,
                         highlightbackground=BORDE, highlightcolor=BORDE)
        cab = tk.Frame(marco, bg=PANEL)
        cab.pack(fill="x")
        tk.Frame(cab, bg=ROSA, width=3).pack(side="left", fill="y")
        tk.Label(cab, text=titulo.upper(), bg=PANEL, fg=NARANJA, font=self.f_ui_b,
                 padx=8, pady=4).pack(side="left")
        cuerpo = tk.Frame(marco, bg=PANEL)
        cuerpo.pack(fill="both", expand=True)
        return marco, cab, cuerpo

    def _degradado(self, canvas, _ev=None):
        w = canvas.winfo_width()
        canvas.delete("all")
        for x in range(0, w, 2):
            canvas.create_line(x, 0, x, 4, width=2,
                               fill=mezcla(ROSA, NARANJA, x / max(1, w - 1)))

    def _texto(self, padre, **kw):
        """Text de solo lectura con la paleta de la interfaz."""
        opc = dict(bg=NEGRO, fg=TEXTO, font=self.f_mono, bd=0,
                   highlightthickness=0, wrap="none", padx=8, pady=4,
                   state="disabled", cursor="arrow", takefocus=0,
                   selectbackground=ROSA_OSC, selectforeground=TEXTO,
                   inactiveselectbackground=ROSA_OSC)
        opc.update(kw)
        return tk.Text(padre, **opc)

    # --------------------------------------------------------- construcción
    def _construir(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # --- cabecera
        cab = tk.Frame(self, bg=NEGRO)
        cab.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 6))
        logo = tk.Frame(cab, bg=NEGRO)
        logo.pack(side="left", padx=(0, 18))
        tk.Label(logo, text="ISA", bg=NEGRO, fg=ROSA, font=self.f_logo).pack(side="left")
        tk.Label(logo, text="-NZP", bg=NEGRO, fg=NARANJA, font=self.f_logo).pack(side="left")

        mb, m = self._menubtn(cab, "Archivo ▾")
        m.add_command(label="Nuevo            Ctrl+N", command=self.nuevo)
        m.add_command(label="Abrir…            Ctrl+O", command=self.abrir)
        m.add_command(label="Guardar          Ctrl+S", command=self.guardar)
        m.add_command(label="Guardar como…", command=lambda: self.guardar(True))
        m.add_separator()
        m.add_command(label="Exportar .bin .hex .lst .sym…", command=self.exportar)
        m.add_separator()
        m.add_command(label="Salir", command=self._cerrar)
        mb.pack(side="left", padx=(0, 6))
        self.menu_archivo = m

        mb, m = self._menubtn(cab, "Ejemplos ▾")
        m.add_command(label="Programa de ejemplo (suma 1..10)",
                      command=lambda: self.nuevo(EJEMPLO))
        m.add_separator()
        m.add_command(label="Benchmark automático (main_grupo27.asm)",
                      command=lambda: self.abrir_ruta(os.path.join(BENCH, "main_grupo27.asm")))
        m.add_command(label="Calculadora interactiva (main_interactivo.asm)",
                      command=lambda: self.abrir_ruta(os.path.join(BENCH, "main_interactivo.asm")))
        m.add_separator()
        m.add_command(label="Benchmark ya ensamblado (.bin)",
                      command=lambda: self.abrir_ruta(os.path.join(BINARIO, "main_grupo27.bin")))
        m.add_command(label="Calculadora ya ensamblada (.bin)",
                      command=lambda: self.abrir_ruta(os.path.join(BINARIO, "main_interactivo.bin")))
        mb.pack(side="left", padx=(0, 18))

        self.b_asm = self._btn(cab, "⚙  Ensamblar", self.ensamblar, "sec")
        self.b_run = self._btn(cab, "▶  Ejecutar", self.ejecutar, "pri")
        self.b_paso = self._btn(cab, "⏭  Paso", self.paso, "nar")
        self.b_stop = self._btn(cab, "⏸  Pausar", self.pausar, "sec")
        self.b_reset = self._btn(cab, "⟲  Reiniciar", self.reiniciar, "sec")
        for b in (self.b_asm, self.b_run, self.b_paso, self.b_stop, self.b_reset):
            b.pack(side="left", padx=3)

        vel = tk.Frame(cab, bg=NEGRO)
        vel.pack(side="left", padx=(16, 0))
        self.lbl_vel = tk.Label(vel, text="", bg=NEGRO, fg=NARANJA_SUAVE, font=self.f_chico,
                                width=19, anchor="w")
        self.lbl_vel.pack(side="top", anchor="w")
        self.vel = tk.IntVar(value=len(VELOCIDADES) - 1)
        tk.Scale(vel, from_=0, to=len(VELOCIDADES) - 1, orient="horizontal",
                 variable=self.vel, showvalue=False, length=130, bg=ROSA,
                 troughcolor=PANEL2, activebackground=ROSA_SUAVE, highlightthickness=0,
                 bd=0, sliderrelief="flat", sliderlength=16, width=10,
                 command=self._cambia_vel).pack(side="top")
        self._cambia_vel()

        self.pill = tk.Label(cab, text="● LISTO", bg=PANEL2, fg=APAGADO, font=self.f_ui_b,
                             padx=14, pady=6)
        self.pill.pack(side="right")

        self.grad = tk.Canvas(self, height=4, bg=NEGRO, highlightthickness=0, bd=0)
        self.grad.grid(row=1, column=0, sticky="ew")
        self.grad.bind("<Configure>", lambda e: self._degradado(self.grad))

        # --- cuerpo
        cuerpo = tk.PanedWindow(self, orient="horizontal", bg=NEGRO, bd=0, sashwidth=6,
                                sashrelief="flat", opaqueresize=True)
        cuerpo.grid(row=2, column=0, sticky="nsew", padx=10, pady=8)

        izq = tk.PanedWindow(cuerpo, orient="vertical", bg=NEGRO, bd=0, sashwidth=6,
                             sashrelief="flat")
        der = tk.PanedWindow(cuerpo, orient="vertical", bg=NEGRO, bd=0, sashwidth=6,
                             sashrelief="flat")
        cuerpo.add(izq, minsize=380, stretch="always")
        cuerpo.add(der, minsize=480, stretch="always")

        self._construir_editor(izq)
        self._construir_inferior(izq)
        self._construir_registros(der)
        self._construir_desensamblado(der)
        self._construir_memoria(der)

        # --- barra de estado
        barra = tk.Frame(self, bg=PANEL)
        barra.grid(row=3, column=0, sticky="ew")
        self.lbl_msg = tk.Label(barra, text="Listo.", bg=PANEL, fg=TEXTO, font=self.f_chico,
                                anchor="w", padx=12, pady=4)
        self.lbl_msg.pack(side="left", fill="x", expand=True)
        self.lbl_cont = tk.Label(barra, text="", bg=PANEL, fg=NARANJA_SUAVE, font=self.f_chico,
                                 padx=12)
        self.lbl_cont.pack(side="right")
        self.lbl_pos = tk.Label(barra, text="", bg=PANEL, fg=APAGADO, font=self.f_chico, padx=12)
        self.lbl_pos.pack(side="right")

        self.after(50, lambda: izq.sash_place(0, 0, int(izq.winfo_height() * 0.64)))
        self.after(50, lambda: der.sash_place(0, 0, 150))
        self.after(60, lambda: der.sash_place(1, 0, 150 + int((der.winfo_height() - 150) * 0.62)))
        self.after(60, lambda: cuerpo.sash_place(0, int(cuerpo.winfo_width() * 0.45), 0))

    def _construir_editor(self, izq):
        marco, cab, cuerpo = self._panel(izq, "Código fuente")
        self.lbl_archivo = tk.Label(cab, text="sin título", bg=PANEL, fg=APAGADO,
                                    font=self.f_chico, padx=8)
        self.lbl_archivo.pack(side="right")
        izq.add(marco, minsize=160, stretch="always")

        cuerpo.rowconfigure(0, weight=1)
        cuerpo.columnconfigure(1, weight=1)
        self.gutter = tk.Text(cuerpo, width=5, padx=6, pady=4, bg=PANEL, fg=APAGADO,
                              bd=0, highlightthickness=0, font=self.f_ed, state="disabled",
                              cursor="arrow", takefocus=0, wrap="none")
        self.gutter.tag_configure("der", justify="right")
        self.editor = tk.Text(cuerpo, bg=NEGRO, fg=TEXTO, insertbackground=ROSA,
                              selectbackground=ROSA_OSC, selectforeground=TEXTO,
                              inactiveselectbackground=ROSA_OSC, font=self.f_ed, bd=0,
                              highlightthickness=0, wrap="none", undo=True, padx=8, pady=4,
                              insertwidth=2, tabs=(self.f_ed.measure("0") * 8,))
        self.sb_y = ttk.Scrollbar(cuerpo, orient="vertical", command=self._yview)
        self.sb_x = ttk.Scrollbar(cuerpo, orient="horizontal", command=self.editor.xview)
        self.editor.configure(yscrollcommand=self._yscroll, xscrollcommand=self.sb_x.set)
        self.gutter.grid(row=0, column=0, sticky="ns")
        self.editor.grid(row=0, column=1, sticky="nsew")
        self.sb_y.grid(row=0, column=2, sticky="ns")
        self.sb_x.grid(row=1, column=0, columnspan=2, sticky="ew")

        for t, color in (("com", "#7f6b78"), ("str", ROSA_SUAVE), ("dir", NARANJA),
                         ("reg", ROSA_SUAVE), ("num", NARANJA_SUAVE), ("sim", "#d9cdd5")):
            self.editor.tag_configure(t, foreground=color)
        self.editor.tag_configure("com", font=self.f_ed_i)
        self.editor.tag_configure("mn", foreground=ROSA, font=self.f_ed_b)
        self.editor.tag_configure("etq", foreground=NARANJA, font=self.f_ed_b)
        self.editor.tag_configure("actual", background=ROSA_OSC)
        self.editor.tag_configure("error", background="#5a1030", underline=True)
        self.editor.tag_configure("aviso", background=NARANJA_OSC)
        self.editor.tag_raise("sel")

        self.editor.bind("<<Modified>>", self._modificado)
        self.editor.bind("<KeyRelease>", self._pos)
        self.editor.bind("<ButtonRelease-1>", self._pos)
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>", "<Button-1>", "<B1-Motion>"):
            self.gutter.bind(ev, lambda e: "break")

    def _construir_inferior(self, izq):
        marco = tk.Frame(izq, bg=PANEL, highlightthickness=1, highlightbackground=BORDE)
        izq.add(marco, minsize=120, stretch="never")
        marco.rowconfigure(1, weight=1)
        marco.columnconfigure(0, weight=1)

        tabs = tk.Frame(marco, bg=PANEL)
        tabs.grid(row=0, column=0, sticky="ew")
        tk.Frame(tabs, bg=ROSA, width=3).pack(side="left", fill="y")
        self.tab_lbl = {}
        for clave, texto in (("salida", "SALIDA DEL PROGRAMA"), ("msgs", "MENSAJES DEL ENSAMBLADOR")):
            l = tk.Label(tabs, text=texto, bg=PANEL, fg=APAGADO, font=self.f_ui_b,
                         padx=10, pady=4, cursor="hand2")
            l.pack(side="left")
            l.bind("<Button-1>", lambda e, c=clave: self._pestana(c))
            self.tab_lbl[clave] = l
        tk.Button(tabs, text="Limpiar", command=self._limpiar_consola, bg=PANEL, fg=APAGADO,
                  activebackground=PANEL2, activeforeground=NARANJA, relief="flat", bd=0,
                  font=self.f_chico, cursor="hand2", highlightthickness=0).pack(side="right", padx=6)

        pila = tk.Frame(marco, bg=PANEL)
        pila.grid(row=1, column=0, sticky="nsew")
        pila.rowconfigure(0, weight=1)
        pila.columnconfigure(0, weight=1)

        # consola
        self.f_cons = tk.Frame(pila, bg=NEGRO)
        self.f_cons.grid(row=0, column=0, sticky="nsew")
        self.f_cons.rowconfigure(0, weight=1)
        self.f_cons.columnconfigure(0, weight=1)
        self.consola = self._texto(self.f_cons, wrap="char", fg=ROSA_SUAVE, cursor="xterm",
                                   takefocus=1)
        self.consola.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(self.f_cons, orient="vertical", command=self.consola.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.consola.configure(yscrollcommand=sb.set)
        self.consola.tag_configure("eco", foreground=NARANJA)
        self.consola.tag_configure("fin", foreground=NARANJA, font=self.f_ui_b)
        self.consola.tag_configure("err", foreground=ROSA, font=self.f_ui_b)
        self.consola.tag_configure("dim", foreground=APAGADO)

        ent = tk.Frame(self.f_cons, bg=PANEL)
        ent.grid(row=1, column=0, columnspan=2, sticky="ew")
        tk.Label(ent, text="ENTRADA ›", bg=PANEL, fg=NARANJA, font=self.f_ui_b,
                 padx=8).pack(side="left")
        self.ent = tk.Entry(ent, bg=NEGRO, fg=TEXTO, insertbackground=ROSA, relief="flat",
                            font=self.f_mono, highlightthickness=1, highlightbackground=BORDE,
                            highlightcolor=ROSA, bd=0)
        self.ent.pack(side="left", fill="x", expand=True, pady=5, ipady=3)
        self.ent.bind("<Return>", self.enviar)
        self.nl = tk.BooleanVar(value=True)
        tk.Checkbutton(ent, text="↵ al final", variable=self.nl, bg=PANEL, fg=NARANJA_SUAVE,
                       selectcolor=NEGRO, activebackground=PANEL, activeforeground=NARANJA,
                       font=self.f_chico, bd=0, highlightthickness=0).pack(side="left", padx=6)
        self._btn(ent, "Enviar", self.enviar, "pri").pack(side="left", padx=(0, 6), pady=4)

        # mensajes
        self.f_msgs = tk.Frame(pila, bg=NEGRO)
        self.f_msgs.grid(row=0, column=0, sticky="nsew")
        self.f_msgs.rowconfigure(0, weight=1)
        self.f_msgs.columnconfigure(0, weight=1)
        self.msgs = self._texto(self.f_msgs, wrap="word", cursor="arrow")
        self.msgs.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(self.f_msgs, orient="vertical", command=self.msgs.yview)
        sb2.grid(row=0, column=1, sticky="ns")
        self.msgs.configure(yscrollcommand=sb2.set)
        self.msgs.tag_configure("ok", foreground=NARANJA, font=self.f_mono_b)
        self.msgs.tag_configure("err", foreground=ROSA, font=self.f_mono_b)
        self.msgs.tag_configure("adv", foreground=NARANJA_SUAVE)
        self.msgs.tag_configure("dim", foreground=APAGADO)
        self.msgs.bind("<Double-Button-1>", self._ir_a_mensaje)
        self._pestana("salida")

    def _construir_registros(self, der):
        marco, cab, cuerpo = self._panel(der, "Registros")
        der.add(marco, minsize=130, stretch="never")
        cuerpo.columnconfigure((0, 1), weight=1)
        self.r_hex, self.r_dec, self.r_nom = [], [], []
        for bloque in range(2):
            f = tk.Frame(cuerpo, bg=PANEL)
            f.grid(row=0, column=bloque, sticky="nsew", padx=(10, 4), pady=(6, 2))
            for k in range(4):
                i = bloque * 4 + k
                n = tk.Label(f, text=f"R{i}", bg=PANEL, fg=ROSA, font=self.f_mono_b, width=3, anchor="w")
                h = tk.Label(f, text="x0000", bg=PANEL, fg=TEXTO, font=self.f_mono, width=6, anchor="w")
                d = tk.Label(f, text="0", bg=PANEL, fg=APAGADO, font=self.f_mono, width=7, anchor="e")
                n.grid(row=k, column=0)
                h.grid(row=k, column=1)
                d.grid(row=k, column=2)
                self.r_nom.append(n)
                self.r_hex.append(h)
                self.r_dec.append(d)
        pie = tk.Frame(cuerpo, bg=PANEL)
        pie.grid(row=1, column=0, columnspan=2, sticky="ew", padx=10, pady=(2, 6))
        tk.Label(pie, text="PC", bg=PANEL, fg=NARANJA, font=self.f_mono_b).pack(side="left")
        self.lbl_pc = tk.Label(pie, text="x3000", bg=PANEL, fg=TEXTO, font=self.f_mono_b, padx=8)
        self.lbl_pc.pack(side="left")
        self.flags = {}
        for f, color in (("N", ROSA), ("Z", NARANJA), ("P", ROSA_SUAVE)):
            l = tk.Label(pie, text=f, bg=PANEL2, fg=APAGADO, font=self.f_mono_b, width=3, pady=1)
            l.pack(side="left", padx=3)
            self.flags[f] = (l, color)

    def _construir_desensamblado(self, der):
        marco, cab, cuerpo = self._panel(der, "Desensamblado")
        der.add(marco, minsize=160, stretch="always")
        tk.Label(cab, text="clic = breakpoint ●", bg=PANEL, fg=APAGADO, font=self.f_chico,
                 padx=8).pack(side="right")
        tk.Button(cab, text="⌖ PC", command=self._ir_al_pc, bg=PANEL, fg=NARANJA_SUAVE,
                  activebackground=PANEL2, activeforeground=NARANJA, relief="flat", bd=0,
                  font=self.f_chico, cursor="hand2", highlightthickness=0).pack(side="right")
        self.lbl_fuente = tk.Label(cuerpo, text="—", bg=PANEL2, fg=NARANJA_SUAVE,
                                   font=self.f_mono, anchor="w", padx=8, pady=3)
        self.lbl_fuente.pack(side="bottom", fill="x")
        self.dis = self._texto(cuerpo, cursor="hand2")
        self.dis.pack(side="left", fill="both", expand=True)
        for t, kw in (("pc", dict(background=ROSA, foreground=NEGRO)),
                      ("bp", dict(foreground=ROSA)),
                      ("dir", dict(foreground=APAGADO)),
                      ("mn", dict(foreground=TEXTO)),
                      ("etq", dict(foreground=NARANJA)),
                      ("dim", dict(foreground=APAGADO))):
            self.dis.tag_configure(t, **kw)
        self.dis.tag_configure("pcmn", background=ROSA, foreground=NEGRO, font=self.f_mono_b)
        self.dis.bind("<Button-1>", self._clic_dis)
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.dis.bind(ev, self._rueda_dis)

    def _construir_memoria(self, der):
        marco, cab, cuerpo = self._panel(der, "Memoria")
        der.add(marco, minsize=150, stretch="never")
        self.ent_mem = tk.Entry(cab, width=9, bg=NEGRO, fg=TEXTO, insertbackground=ROSA,
                                relief="flat", font=self.f_mono, highlightthickness=1,
                                highlightbackground=BORDE, highlightcolor=ROSA, bd=0)
        for texto, cmd in (("Pila", lambda: self._mem_en("R6")), ("PC", lambda: self._mem_en("PC")),
                           ("Imagen", self._mem_imagen)):
            tk.Button(cab, text=texto, command=cmd, bg=PANEL, fg=NARANJA_SUAVE,
                      activebackground=PANEL2, activeforeground=NARANJA, relief="flat", bd=0,
                      font=self.f_chico, cursor="hand2", highlightthickness=0).pack(side="right", padx=2)
        tk.Button(cab, text="Ir", command=self._mem_ir, bg=ROSA, fg=NEGRO, activebackground=ROSA_SUAVE,
                  relief="flat", bd=0, font=self.f_chico, padx=8, cursor="hand2",
                  highlightthickness=0).pack(side="right", padx=(2, 4))
        self.ent_mem.pack(side="right", ipady=2)
        tk.Label(cab, text="dir / Rn / etiqueta ›", bg=PANEL, fg=APAGADO, font=self.f_chico).pack(side="right", padx=4)
        self.ent_mem.bind("<Return>", lambda e: self._mem_ir())
        self.mem = self._texto(cuerpo)
        self.mem.pack(fill="both", expand=True)
        self.mem.tag_configure("dir", foreground=ROSA)
        self.mem.tag_configure("asc", foreground=APAGADO)
        self.mem.tag_configure("cambio", foreground=NEGRO, background=NARANJA)
        self.mem.tag_configure("cero", foreground="#5d5866")
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.mem.bind(ev, self._rueda_mem)

    def _atajos(self):
        for tecla, f in (("<F5>", self.ensamblar), ("<F6>", self.ejecutar), ("<F7>", self.paso),
                         ("<F8>", self.pausar), ("<F9>", self.reiniciar),
                         ("<Control-o>", self.abrir), ("<Control-s>", self.guardar),
                         ("<Control-n>", self.nuevo)):
            self.bind(tecla, lambda e, f=f: (f(), "break")[1])

    # -------------------------------------------------------- editor y resaltado
    def _yview(self, *a):
        self.editor.yview(*a)
        self.gutter.yview(*a)

    def _yscroll(self, a, b):
        self.sb_y.set(a, b)
        self.gutter.yview_moveto(a)

    def _modificado(self, _ev=None):
        if self.editor.edit_modified():
            self.sucio = True
            self.fuente_sucio = True
            self._titulo()
            if self._hl_job:
                self.after_cancel(self._hl_job)
            self._hl_job = self.after(120, self._resaltar)
            self.editor.edit_modified(False)

    def _pos(self, _ev=None):
        l, c = self.editor.index("insert").split(".")
        self.lbl_pos.configure(text=f"Ln {l}, Col {int(c) + 1}")

    def _numerar(self):
        n = int(self.editor.index("end-1c").split(".")[0])
        self.gutter.configure(state="normal")
        self.gutter.delete("1.0", "end")
        self.gutter.insert("1.0", "\n".join(str(i) for i in range(1, n + 1)), "der")
        self.gutter.configure(state="disabled", width=max(4, len(str(n)) + 1))
        self.gutter.yview_moveto(self.editor.yview()[0])

    def _resaltar(self):
        self._hl_job = None
        ed = self.editor
        for t in ("com", "str", "dir", "reg", "num", "sim", "mn", "etq"):
            ed.tag_remove(t, "1.0", "end")
        mnem = ensamblador.MNEMONICOS
        for nro, linea in enumerate(ed.get("1.0", "end-1c").split("\n"), 1):
            visto_mn = False
            for m in TOKEN.finditer(linea):
                clase = m.lastgroup
                if clase == "id":
                    up = m.group().upper()
                    es_mn = up in mnem or BR_VARIANTES.match(up)
                    if m.start() == 0 and not es_mn:
                        clase = "etq"
                    elif es_mn and not visto_mn:
                        clase, visto_mn = "mn", True
                    else:
                        clase = "sim"
                ed.tag_add(clase, f"{nro}.{m.start()}", f"{nro}.{m.end()}")
        self._numerar()

    def _titulo(self):
        nombre = os.path.basename(self.ruta) if self.ruta else "sin título"
        self.lbl_archivo.configure(text=nombre + (" ●" if self.sucio else ""))
        self.title(f"{'*' if self.sucio else ''}{nombre} — ISA-NZP · Ensamblador y simulador")

    # ---------------------------------------------------------------- archivos
    def _confirmar_perdida(self):
        if not self.sucio:
            return True
        r = messagebox.askyesnocancel("ISA-NZP", "El fuente tiene cambios sin guardar. ¿Guardarlos?")
        if r is None:
            return False
        return self.guardar() if r else True

    def _poner_texto(self, texto):
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", texto)
        self.editor.edit_reset()
        self.editor.edit_modified(False)
        self.editor.mark_set("insert", "1.0")
        self.editor.yview_moveto(0)
        self.sucio = False
        self.fuente_sucio = True
        self._resaltar()
        self._titulo()
        self._pos()

    def nuevo(self, texto=""):
        if isinstance(texto, tk.Event) or not isinstance(texto, str):
            texto = ""
        if not self._confirmar_perdida():
            return
        self.ruta = None
        self._poner_texto(texto)
        self._descargar()
        self._mensaje("Nuevo programa." if not texto else "Programa de ejemplo cargado.  F5 ensamblar · F6 ejecutar · F7 paso · F8 pausar · F9 reiniciar.")

    def abrir(self):
        if not self._confirmar_perdida():
            return
        r = filedialog.askopenfilename(
            title="Abrir", initialdir=BENCH if os.path.isdir(BENCH) else AQUI,
            filetypes=[("Fuentes y binarios", "*.asm *.bin *.hex"), ("Fuentes", "*.asm"),
                       ("Binarios", "*.bin *.hex"), ("Todos", "*.*")])
        if r:
            self.abrir_ruta(r, confirmado=True)

    def abrir_ruta(self, ruta, confirmado=False):
        ruta = os.path.abspath(ruta)
        if not os.path.isfile(ruta):
            messagebox.showerror("ISA-NZP", f"No existe el archivo:\n{ruta}")
            return
        if ruta.lower().endswith((".bin", ".hex")):
            self.cargar_binario(ruta)
            return
        if not confirmado and not self._confirmar_perdida():
            return
        try:
            texto = ensamblador.leer_texto(ruta)
        except OSError as e:
            messagebox.showerror("ISA-NZP", f"No se pudo leer el archivo:\n{e}")
            return
        self.ruta = ruta
        self._poner_texto(texto)
        self._descargar()
        self._mensaje(f"Abierto {ruta}. Pulse F5 para ensamblar.")

    def guardar(self, como=False):
        ruta = self.ruta
        if como or not ruta:
            ruta = filedialog.asksaveasfilename(
                title="Guardar fuente", defaultextension=".asm",
                initialdir=os.path.dirname(self.ruta) if self.ruta else AQUI,
                filetypes=[("Fuente ISA-NZP", "*.asm"), ("Todos", "*.*")])
            if not ruta:
                return False
        try:
            with open(ruta, "w", encoding="utf-8", newline="\n") as f:
                f.write(self.editor.get("1.0", "end-1c") + "\n")
        except OSError as e:
            messagebox.showerror("ISA-NZP", f"No se pudo guardar:\n{e}")
            return False
        self.ruta = ruta
        self.sucio = False
        self._titulo()
        self._mensaje(f"Guardado en {ruta}")
        return True

    def exportar(self):
        if self.asm is None or self.fuente_sucio:
            if not self.ensamblar():
                return
        base = filedialog.asksaveasfilename(
            title="Exportar binario (nombre base)",
            initialfile=os.path.splitext(os.path.basename(self.ruta or "programa"))[0],
            initialdir=os.path.dirname(self.ruta) if self.ruta else AQUI)
        if not base:
            return
        base = os.path.splitext(base)[0]
        try:
            rutas = ensamblador.escribir_salidas(self.asm, base)
        except OSError as e:
            messagebox.showerror("ISA-NZP", f"No se pudo exportar:\n{e}")
            return
        self._mensaje("Exportado: " + ", ".join(os.path.basename(r) for r in rutas.values()))

    def _cerrar(self):
        if self._confirmar_perdida():
            self.destroy()

    # --------------------------------------------------------------- ensamblado
    def _ruta_efectiva(self):
        return self.ruta or os.path.join(AQUI, "sin_titulo.asm")

    def _descargar(self):
        """Descarta el programa cargado (cuando se cambia de fuente)."""
        self._detener()
        self.sim = self.binario = self.asm = None
        self.etq, self.mapa, self.dato = {}, {}, set()
        self.prev_mem = None
        self.bps.clear()
        self.salida_idx = 0
        self._limpiar_consola()
        self.msgs_limpiar()
        self._estado("LISTO", APAGADO)
        self._habilitar_botones()
        self._refrescar()

    def ensamblar(self):
        self._detener()
        texto = self.editor.get("1.0", "end-1c")
        for t in ("error", "aviso", "actual"):
            self.editor.tag_remove(t, "1.0", "end")
        asm = ensamblador.Ensamblador("nuevo", [BENCH, os.path.join(BENCH, "lib")])
        self.msgs_limpiar()
        try:
            binario = asm.ensamblar(texto.split("\n"), nombre=self._ruta_efectiva())
        except ensamblador.ErrorEnsamblador as e:
            self._errores_asm(e.errores, asm.advertencias)
            return False
        except Exception as e:      # error interno: se muestra, no se cae la interfaz
            self._errores_asm([f"{self._ruta_efectiva()}:1: error: excepción interna "
                               f"({type(e).__name__}): {e}"], [])
            return False
        self.asm, self.binario = asm, binario
        self.fuente_sucio = False
        self.etq = {}
        for nombre, a in sorted(asm.todos_simbolos, key=lambda x: (x[1], len(x[0]))):
            self.etq.setdefault(a, nombre)
        self.mapa = {it.addr: it.linea for it in asm.items if it.linea is not None
                     and it.tipo != "pad"}
        self.dato = set()           # palabras que son datos (.FILL, .STRINGZ, .BLKW…)
        for it in asm.items:
            if it.tipo in ensamblador.DIRECTIVAS or it.tipo == "pad":
                self.dato.update(range(it.addr & ~1, it.addr + max(it.size, 1), 2))
        self._nuevo_sim()
        n = len(asm.codigo)
        self._msgs_ok(f"✔ Ensamblado correctamente: {n} bytes ({n // 2} palabras) en "
                      f"x{asm.origen:04X}..x{asm.origen + n - 1:04X}, {len(asm.todos_simbolos)} símbolos.")
        for a in asm.advertencias:
            self._msgs_linea(a, "adv")
        self._pestana("msgs" if asm.advertencias else "salida")
        self._mensaje(f"Ensamblado: {n} bytes en x{asm.origen:04X}. Listo para ejecutar.")
        self._estado("LISTO", ROSA_SUAVE)
        self._habilitar_botones()
        self._refrescar()
        return True

    def _errores_asm(self, errores, avisos):
        self._pestana("msgs")
        self._msgs_linea(f"✖ {len(errores)} error(es) al ensamblar:", "err")
        mia = os.path.normcase(os.path.abspath(self._ruta_efectiva()))
        primero = None
        for e in errores:
            self._msgs_linea(e, "err")
            m = re.match(r"^(.*?):(\d+): (error|aviso): ", e)
            if m and os.path.normcase(os.path.abspath(m.group(1))) == mia:
                nro = int(m.group(2))
                self.editor.tag_add("error", f"{nro}.0", f"{nro}.0 lineend+1c")
                primero = primero or nro
        for a in avisos:
            self._msgs_linea(a, "adv")
        if primero:
            self.editor.see(f"{primero}.0")
        self._mensaje(f"{len(errores)} error(es) de ensamblado.")
        self._estado("ERROR", ROSA)
        self._habilitar_botones()

    def cargar_binario(self, ruta):
        try:
            datos = SimuladorLC3Exp._leer_archivo(ruta)
            sim = SimuladorGUI(eco=False, max_instrucciones=100_000_000)
            sim.cargar_bytes(datos)
        except (ErrorSimulador, OSError) as e:
            messagebox.showerror("ISA-NZP", f"No se pudo cargar el binario:\n{e}")
            return
        self._detener()
        self.asm, self.binario, self.mapa, self.etq, self.dato = None, datos, {}, {}, set()
        base = re.sub(r"\.(bin|hex)$", "", ruta, flags=re.I)
        try:
            with open(base + ".sym", encoding="utf-8") as f:
                for linea in f:
                    p = linea.split()
                    if len(p) == 2:
                        self.etq.setdefault(int(p[1], 16), p[0])
        except (OSError, ValueError):
            pass
        self.fuente_sucio = False
        self.msgs_limpiar()
        self._nuevo_sim()
        self._msgs_ok(f"✔ Binario cargado: {os.path.basename(ruta)} — {len(datos) - 2} bytes en "
                      f"x{self.sim.imagen_origen:04X}" + (f", {len(self.etq)} símbolos." if self.etq else "."))
        self._pestana("salida")
        self._mensaje(f"Binario {os.path.basename(ruta)} cargado. F6 para ejecutar.")
        self._estado("LISTO", ROSA_SUAVE)
        self._habilitar_botones()
        self._refrescar()

    def _nuevo_sim(self):
        sim = SimuladorGUI(eco=False, max_instrucciones=100_000_000)
        sim.cargar_bytes(self.binario)
        if self.entrada_previa:
            sim.entrada.extend(self.entrada_previa)
            self.entrada_previa = ""
        self.sim = sim
        self.salida_idx = 0
        self.prev_regs = list(sim.registros)
        self.prev_mem = None
        self.mem_base = sim.imagen_origen
        self.dis_off = 0
        self.esperando = self.reanudar = False
        self._limpiar_consola()

    # --------------------------------------------------------------- ejecución
    def _habilitar_botones(self):
        corre = self.ejecutando
        self._set_btn(self.b_asm, not corre)
        self._set_btn(self.b_run, not corre)
        self._set_btn(self.b_paso, not corre)
        self._set_btn(self.b_stop, corre or self.esperando)
        self._set_btn(self.b_reset, self.binario is not None and not corre)

    def _listo_para_correr(self):
        if self.fuente_sucio or self.sim is None:
            return self.ensamblar()
        return True

    def ejecutar(self):
        if self.ejecutando:
            return
        if not self._listo_para_correr():
            return
        if not self.sim.corriendo:
            self.reiniciar()
        self.ejecutando = self.reanudar = True
        self._pestana("salida")
        self._estado("EJECUTANDO", ROSA)
        self._habilitar_botones()
        self._tick()

    def paso(self):
        if self.ejecutando:
            return
        if not self._listo_para_correr():
            return
        if not self.sim.corriendo:
            return
        self.reanudar = False
        r = self._un_paso()
        self._tras_paso(r)

    def pausar(self):
        if not (self.ejecutando or self.esperando):
            return
        self._detener()
        self._estado("PAUSADO", NARANJA)
        self._habilitar_botones()
        self._refrescar()

    def reiniciar(self):
        if self.binario is None:
            self.ensamblar()
            return
        self._detener()
        self._nuevo_sim()
        self._estado("LISTO", ROSA_SUAVE)
        self._mensaje("Simulador reiniciado.")
        self._habilitar_botones()
        self._refrescar()

    def _detener(self):
        self.ejecutando = self.reanudar = self.esperando = False
        if self._job:
            self.after_cancel(self._job)
            self._job = None

    def _un_paso(self):
        """0 = sigue, 1 = terminó (HALT), 2 = error, 3 = espera entrada."""
        sim = self.sim
        try:
            sim.step()
        except EsperaEntrada:
            return 3
        except ErrorSimulador as e:
            sim.error = f"{e}  [PC=x{sim.pc:04X}]"
            sim.corriendo = False
            sim.motivo = "EXCEPCION"
            return 2
        if not sim.corriendo:
            return 1
        if sim.instrucciones >= sim.max_instrucciones:
            sim.error = f"límite de {sim.max_instrucciones} instrucciones"
            sim.corriendo = False
            sim.motivo = "EXCEPCION"
            return 2
        return 0

    def _tick(self):
        self._job = None
        if not self.ejecutando:
            return
        sim = self.sim
        _, tasa, demora, n = VELOCIDADES[self.vel.get()]
        r = 0
        if tasa is None:
            limite = time.perf_counter() + 0.014
            while True:
                r = self._un_paso()
                if r or sim.pc in self.bps or time.perf_counter() > limite:
                    break
        else:
            for _ in range(n):
                r = self._un_paso()
                if r or sim.pc in self.bps:
                    break
        if r == 0 and sim.pc in self.bps:
            self._detener()
            self._estado("BREAKPOINT", NARANJA)
            self._mensaje(f"Breakpoint en x{sim.pc:04X}.")
            self._habilitar_botones()
            self._refrescar()
            return
        if r:
            self._tras_paso(r)
            return
        self._refrescar()
        self._job = self.after(demora, self._tick)

    def _vaciar_salida(self):
        sim = self.sim
        nuevo = sim.salida[self.salida_idx:]
        if nuevo:
            self.salida_idx = len(sim.salida)
            self._consola("".join(nuevo))

    def _tras_paso(self, r):
        sim = self.sim
        self._vaciar_salida()
        if r == 0:
            self._estado("EN PASO", NARANJA)
        elif r == 1:
            self._detener()
            self._consola(f"\n── HALT · {sim.instrucciones:,} instrucciones ──\n".replace(",", "."), "fin")
            self._estado("HALT", ROSA_SUAVE)
            self._mensaje(f"El programa terminó con HALT tras {sim.instrucciones:,} instrucciones.".replace(",", "."))
        elif r == 2:
            self._detener()
            self._refrescar()
            self._consola(f"\n── ERROR: {sim.error} ──\n", "err")
            self._estado("ERROR", ROSA)
            self._mensaje(f"Error de ejecución: {sim.error}")
        elif r == 3:
            self.esperando = True
            self.ejecutando = False
            if self._job:
                self.after_cancel(self._job)
                self._job = None
            self._estado("ESPERA ENTRADA", NARANJA)
            self._mensaje("El programa espera una tecla: escríbala en «Entrada» y pulse Enter.")
            self.ent.focus_set()
        self._habilitar_botones()
        self._refrescar()

    def enviar(self, _ev=None):
        txt = self.ent.get()
        if self.nl.get():
            txt += "\n"
        if not txt:
            return
        self.ent.delete(0, "end")
        self._consola(txt, "eco")
        if self.sim is not None:
            self.sim.entrada.extend(txt)
        else:
            self.entrada_previa += txt
        if self.esperando:
            self.esperando = False
            if self.reanudar:
                self.ejecutando = True
                self._estado("EJECUTANDO", ROSA)
                self._habilitar_botones()
                self._tick()
            else:
                self._estado("PAUSADO", NARANJA)
                self._habilitar_botones()

    def _cambia_vel(self, _v=None):
        self.lbl_vel.configure(text="Velocidad: " + VELOCIDADES[self.vel.get()][0])

    # ------------------------------------------------------------- consola/msgs
    def _consola(self, texto, tag=None):
        c = self.consola
        c.configure(state="normal")
        c.insert("end", texto, tag or ())
        if int(c.index("end-1c").split(".")[0]) > 5000:
            c.delete("1.0", "1000.0")
        c.configure(state="disabled")
        c.see("end")

    def _limpiar_consola(self):
        self.consola.configure(state="normal")
        self.consola.delete("1.0", "end")
        self.consola.configure(state="disabled")

    def msgs_limpiar(self):
        self.msgs.configure(state="normal")
        self.msgs.delete("1.0", "end")
        self.msgs.configure(state="disabled")

    def _msgs_linea(self, texto, tag):
        self.msgs.configure(state="normal")
        self.msgs.insert("end", texto + "\n", tag)
        self.msgs.configure(state="disabled")
        self.msgs.see("end")

    def _msgs_ok(self, texto):
        self._msgs_linea(texto, "ok")

    def _ir_a_mensaje(self, ev):
        linea = self.msgs.get("current linestart", "current lineend")
        m = re.match(r"^(.*?):(\d+): (error|aviso): ", linea)
        if m and os.path.normcase(os.path.abspath(m.group(1))) == \
                os.path.normcase(os.path.abspath(self._ruta_efectiva())):
            nro = int(m.group(2))
            self.editor.see(f"{nro}.0")
            self.editor.mark_set("insert", f"{nro}.0")
            self.editor.focus_set()
            self._pos()

    def _pestana(self, clave):
        for k, l in self.tab_lbl.items():
            l.configure(fg=ROSA if k == clave else APAGADO,
                        bg=PANEL2 if k == clave else PANEL)
        (self.f_cons if clave == "salida" else self.f_msgs).tkraise()

    def _estado(self, texto, color):
        self._ultimo_estado = (texto, color)
        self.pill.configure(text=f"● {texto}", fg=color)

    def _mensaje(self, texto):
        self.lbl_msg.configure(text=texto)

    # ------------------------------------------------------------------ vistas
    def _refrescar(self):
        sim = self.sim
        if sim is None:
            for i in range(8):
                self.r_hex[i].configure(text="x----", fg=APAGADO)
                self.r_dec[i].configure(text="")
            self.lbl_pc.configure(text="x----")
            for l, _ in self.flags.values():
                l.configure(bg=PANEL2, fg=APAGADO)
            self.lbl_cont.configure(text="")
            self.lbl_fuente.configure(text="—")
            self.editor.tag_remove("actual", "1.0", "end")
            self.prev_mem = None
            self._dibujar_dis()
            self._dibujar_mem()
            return
        for i, v in enumerate(sim.registros):
            cambio = v != self.prev_regs[i]
            self.r_hex[i].configure(text=f"x{v:04X}", fg=NARANJA if cambio else TEXTO)
            self.r_dec[i].configure(text=str(a_signado(v)), fg=NARANJA_SUAVE if cambio else APAGADO)
        self.prev_regs = list(sim.registros)
        self.lbl_pc.configure(text=f"x{sim.pc:04X}")
        for f, valor in (("N", sim.n), ("Z", sim.z), ("P", sim.p)):
            l, color = self.flags[f]
            l.configure(bg=color if valor else PANEL2, fg=NEGRO if valor else APAGADO)
        self._dibujar_dis()
        self._dibujar_mem()
        self._vaciar_salida()
        self._linea_actual()
        pila = max(0, sim.pila_inicial - sim.sp_min)
        self.lbl_cont.configure(
            text=f"{sim.instrucciones:,} instrucciones   ·   pila máx {pila} B".replace(",", "."))

    def _linea_actual(self):
        ed = self.editor
        ed.tag_remove("actual", "1.0", "end")
        sim = self.sim
        ln = self.mapa.get(sim.pc) if sim else None
        if ln is None:
            self.lbl_fuente.configure(text="(sin fuente para esta dirección)" if sim else "—")
            return
        self.lbl_fuente.configure(text=f"{os.path.basename(ln.archivo)}:{ln.nro}   {ln.crudo.strip()}")
        mia = os.path.normcase(os.path.abspath(self._ruta_efectiva()))
        if os.path.normcase(os.path.abspath(ln.archivo)) == mia:
            ed.tag_add("actual", f"{ln.nro}.0", f"{ln.nro}.0 lineend+1c")
            ed.see(f"{ln.nro}.0")

    def _dibujar_dis(self):
        t = self.dis
        t.configure(state="normal")
        t.delete("1.0", "end")
        self.dis_filas = []
        sim = self.sim
        if sim is None:
            t.insert("end", "Sin programa cargado.\n\nPulse «Ensamblar» (F5) para ensamblar el fuente\n"
                            "o abra un binario (.bin / .hex) desde Archivo.", "dim")
            t.configure(state="disabled")
            return
        base = (sim.pc - 2 * FILAS_ANTES + self.dis_off) & 0xFFFE
        base = max(0, min(base, 0x10000 - 2 * FILAS_DIS))
        for k in range(FILAS_DIS):
            a = base + 2 * k
            w = isa.unpack_word(sim.memoria[a], sim.memoria[a + 1])
            es_dato = a in self.dato
            if es_dato:
                c = "".join(chr(b) if 32 <= b < 127 else "·" for b in sim.memoria[a:a + 2])
                texto = f".FILL x{w:04X}   ; {c}"
            else:
                try:
                    texto = isa.desensamblar(w, a).split(";")[0].strip()
                except Exception:
                    texto = f".FILL x{w:04X}"
            marca = "●" if a in self.bps else " "
            flecha = "▶" if a == sim.pc else " "
            ini = t.index("end-1c")
            t.insert("end", marca, "bp")
            t.insert("end", flecha)
            t.insert("end", f" {a:04X}  ", "dir")
            t.insert("end", f"{w:04X}  ", "dir")
            t.insert("end", f"{texto:<26}", "dim" if es_dato else "mn")
            if a in self.etq:
                t.insert("end", f" ‹{self.etq[a]}›", "etq")
            t.insert("end", "\n")
            if a == sim.pc:
                t.tag_add("pc", f"{ini}+1c", f"{ini} lineend")
                t.tag_add("pcmn", f"{ini}+1c", f"{ini} lineend")
            self.dis_filas.append(a)
        t.tag_raise("pc")
        t.tag_raise("pcmn")
        t.configure(state="disabled")

    def _clic_dis(self, ev):
        if not self.dis_filas:
            return
        fila = int(self.dis.index(f"@{ev.x},{ev.y}").split(".")[0]) - 1
        if 0 <= fila < len(self.dis_filas):
            a = self.dis_filas[fila]
            self.bps.symmetric_difference_update({a})
            self._dibujar_dis()

    def _rueda_dis(self, ev):
        d = -1 if (getattr(ev, "delta", 0) > 0 or ev.num == 4) else 1
        self.dis_off += 2 * 3 * d
        self._dibujar_dis()
        return "break"

    def _ir_al_pc(self):
        self.dis_off = 0
        self._dibujar_dis()

    def _bytes_vista(self):
        base = max(0, min(self.mem_base & 0xFFF0, 0x10000 - 16 * FILAS_MEM))
        if self.sim is None:
            return base, bytes(16 * FILAS_MEM)
        return base, bytes(self.sim.memoria[base:base + 16 * FILAS_MEM])

    def _dibujar_mem(self):
        t = self.mem
        base, datos = self._bytes_vista()
        ant = self.prev_mem[1] if self.prev_mem and self.prev_mem[0] == base else None
        t.configure(state="normal")
        t.delete("1.0", "end")
        for r in range(FILAS_MEM):
            fila = datos[16 * r:16 * r + 16]
            ini = f"{r + 1}.0"
            t.insert("end", f"{base + 16 * r:04X}  ", "dir")
            for i, b in enumerate(fila):
                t.insert("end", f"{b:02X} ", "cero" if b == 0 else ())
                if ant is not None and ant[16 * r + i] != b:
                    t.tag_add("cambio", f"{r + 1}.{6 + 3 * i}", f"{r + 1}.{8 + 3 * i}")
            t.insert("end", " " + "".join(chr(b) if 32 <= b < 127 else "·" for b in fila) + "\n", "asc")
        t.configure(state="disabled")
        self.prev_mem = (base, datos)

    def _mem_ir(self):
        self._mem_en(self.ent_mem.get().strip())

    def _mem_en(self, expr):
        sim = self.sim
        e = expr.strip()
        if not e:
            return
        try:
            if e.upper() == "PC" and sim:
                v = sim.pc
            elif re.fullmatch(r"[Rr][0-7]", e) and sim:
                v = sim.registros[int(e[1])]
            else:
                inv = {n.lower(): a for a, n in self.etq.items()}
                if e.lower() in inv:
                    v = inv[e.lower()]
                else:
                    v = int(re.sub(r"^(0?[xX]|\$)", "", e), 16)
        except ValueError:
            self._mensaje(f"No entiendo la dirección «{expr}» (use hex, Rn, PC o una etiqueta).")
            return
        self.mem_base = v & 0xFFF0
        self.ent_mem.delete(0, "end")
        self.ent_mem.insert(0, f"x{v & 0xFFFF:04X}")
        self.prev_mem = None
        self._dibujar_mem()

    def _mem_imagen(self):
        self.mem_base = self.sim.imagen_origen if self.sim else 0x3000
        self.prev_mem = None
        self._dibujar_mem()

    def _rueda_mem(self, ev):
        d = -1 if (getattr(ev, "delta", 0) > 0 or ev.num == 4) else 1
        self.mem_base = max(0, min(0x10000 - 16 * FILAS_MEM, self.mem_base + 16 * 2 * d))
        self.prev_mem = None
        self._dibujar_mem()
        return "break"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)      # texto nítido en pantallas HiDPI
        except Exception:
            pass
    App(argv[0] if argv else None).mainloop()


if __name__ == "__main__":
    main()
