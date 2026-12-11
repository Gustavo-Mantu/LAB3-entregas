"""
impresion.py - Cadena de impresión nativa del benchmark (etapa N4).

Integra con el constructor de N1 las rutinas nativas que imprimen los valores del recorrido
automático del grupo 27, y las compara con las rutinas LC-3 ORIGINALES usando el arnés de N2.

Rutinas (módulos de benchmark_nativo.construir, sin .ORIG ni .END)
-----------------------------------------------------------------
  módulo          exporta              origen nativo
  outval          OUTVAL               programas/outval.asm       (traducción de g27_outval)
  todec           TODEC                programas/todec.asm        (traducción de g27_todec)
  sumover         SUMOVER              E8: benchmark_comparativo/programas/nativo/sumover.asm
                                       (reutilizado sin modificar)
  from_qm_n       FROM_QM_N            programas/from_qm_n.asm    (traducción de g27_from_qm_n)
  circlsh         CIRCLSH              programas/circlsh.asm      (traducción de g27_circlsh)
  getval_buffer   BUFFER (dato)        programas/getval_buffer.asm (como g27_getval_buffer)
  conversor_base  SUB_BASE_HEX/_BIN    programas/conversor_base.asm (traducción de g24)

Conexiones (las mismas que en LC-3):
  OUTVAL -> FROM_QM_N -> CIRCLSH      (n distinto de 0 y de 16)
  OUTVAL -> TODEC -> SUMOVER          (TODEC escribe en BUFFER; OUTVAL lo imprime con PUTS)
  SUB_BASE_HEX / SUB_BASE_BIN         (sin dependencias)
Cada llamada entre módulos es .EXTERNAL + .FILL + LDW + JSRR, como en N1.

Formatos usados por el recorrido automático (g27_main_menu_PROGRESO.asm): OUTVAL con
n = 0 (entero con signo), 7, 8, 9, 12, 14, 15 (Qm.n) y 16 (Q15.16); hexadecimal y binario solo
los imprimen SUB_BASE_HEX y SUB_BASE_BIN (operaciones 6 y 7). TODEC se usa siempre con formato
0 (OUTVAL pone R3 = 0). No se agregan otros formatos.

Comparación
-----------
Un driver por ISA recorre una tabla de llamadas y llama a la rutina por cada fila. LC-3: el
driver se enlaza con los módulos ORIGINALES desde <benchmark>/lib (lc3.toolchain resuelve
OUTVAL -> TODEC -> SUMOVER, FROM_QM_N -> CIRCLSH, BUFFER). Nativa: driver + módulos de arriba
con N1. N2 compara estado (HALT) y salida byte por byte, sin normalizar.

Instrucciones (son cantidades, no tiempos ni ciclos):
  total   programa completo según N2 (driver + todas las llamadas).
  rutina  dentro de las llamadas a la rutina probada, incluidas sus subrutinas
          (medicion.VentanaLlamada sobre OUTVAL, SUB_BASE_HEX o SUB_BASE_BIN).
"""

import os
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence, Tuple

from benchmark_comparativo.medicion import (
    ProgramaLC3, ProgramaNativo, VentanaLlamada, VentanaRangos, medir_lc3, medir_nativo,
)
from benchmark_nativo.arnes import Comparacion, construir_lc3, ejecutar_y_comparar
from benchmark_nativo.construir import Imagen, Modulo, construir, dato, rutina

__all__ = [
    "CASOS_BASE_RECORRIDO", "CASOS_OUTVAL_RECORRIDO", "FORMATOS_MENU", "ResultadoImpresion",
    "comparar_base", "comparar_outval", "desglose_por_modulo", "fuente_driver_base_lc3",
    "fuente_driver_base_nativo",
    "fuente_driver_outval_lc3", "fuente_driver_outval_nativo", "imagen_base", "imagen_outval",
    "modulos_impresion", "programa_base_lc3", "programa_outval_lc3", "carpeta_benchmark",
    "texto_esperado_recorrido", "HEX", "BIN", "MODULOS_CADENA",
]

M16 = 0xFFFF
AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMAS = os.path.join(AQUI, "programas")
SUMOVER_E8 = os.path.join(PROGRAMAS, "sumover.asm")
MAX_INSTRUCCIONES = 2_000_000
PILA_NATIVA = 0xFE00
RAIZ_LC3 = "driver_impresion"

# n que pasa el menú a OUTVAL (controladores de g27_main_menu_PROGRESO.asm).
FORMATOS_MENU = (0, 7, 8, 9, 12, 14, 15, 16)

# Selección de rutina del driver de conversión de base.
HEX, BIN = 0, 1

TODOS = ("R0", "R1", "R2", "R3", "R4", "R5")

# Las 54 llamadas a OUTVAL del recorrido automático y el texto que imprimió LC-3 (sin el prefijo
# "(Qm.n) " que imprime el menú). (operación, llamada, R0, R1, n, texto). Registros: entrada1 =
# (a, b), entrada2 = (b, 0), resultado = (R0, R1) de la rutina, como en main_menu_call_op.
# Fuente: benchmark_lc3/resultados/c6/opNN_*.md (operandos, resultado y salida verbosa).
CASOS_OUTVAL_RECORRIDO = (
    (1, "entrada1", 0x25B3, 0x0000, 12, "2.356201171"),
    (1, "resultado", 0xF370, 0x0000, 12, "-0.78515625"),
    (2, "entrada1", 0x0258, 0x0000, 0, "600"),
    (2, "resultado", 0x0DDB, 0x0000, 12, "0.865966796"),
    (3, "entrada1", 0x10C1, 0x0000, 12, "1.04711914"),
    (3, "resultado", 0x376C, 0x0000, 14, "0.865966796"),
    (4, "entrada1", 0x10C1, 0x0000, 12, "1.04711914"),
    (4, "resultado", 0x376B, 0x0000, 14, "0.865905761"),
    (5, "entrada1", 0x10C1, 0x0000, 12, "1.04711914"),
    (5, "resultado", 0x2001, 0x0000, 14, "0.500061035"),
    (6, "entrada1", 0x053E, 0x0000, 0, "1342"),
    (7, "entrada1", 0xFBCA, 0x0000, 0, "-1078"),
    (8, "entrada1", 0x045B, 0x0000, 8, "4.35546875"),
    (8, "resultado", 0x042D, 0x0000, 9, "2.087890625"),
    (9, "entrada1", 0x0004, 0x5B63, 16, "4.356979368"),
    (9, "resultado", 0x0002, 0x1700, 16, "2.08984375"),
    (10, "entrada1", 0x1000, 0x0000, 12, "1"),
    (10, "resultado", 0x02B8, 0x0000, 8, "2.71875"),
    (11, "entrada1", 0xFE00, 0x0005, 8, "-2"),
    (11, "entrada2", 0x0005, 0x0000, 0, "5"),
    (11, "resultado", 0xE000, 0x0000, 8, "-32"),
    (12, "entrada1", 0xFFFE, 0x0005, 0, "-2"),
    (12, "entrada2", 0x0005, 0x0000, 0, "5"),
    (12, "resultado", 0xFFE0, 0x0000, 0, "-32"),
    (13, "entrada1", 0x0DD4, 0xF8C3, 8, "13.828125"),
    (13, "entrada2", 0xF8C3, 0x0000, 8, "-7.23828125"),
    (13, "resultado", 0x9BE8, 0x0000, 8, "-100.09375"),
    (14, "entrada1", 0x0DD4, 0xF8C3, 8, "13.828125"),
    (14, "entrada2", 0xF8C3, 0x0000, 8, "-7.23828125"),
    (14, "resultado", 0xFF9A, 0xE87C, 16, "-101.09185791"),
    (15, "entrada1", 0x0DD4, 0xF8C3, 8, "13.828125"),
    (15, "entrada2", 0xF8C3, 0x0000, 8, "-7.23828125"),
    (15, "resultado", 0x9BE8, 0x0000, 8, "-100.09375"),
    (16, "entrada1", 0x065E, 0x033C, 8, "6.3671875"),
    (16, "entrada2", 0x033C, 0x0000, 8, "3.234375"),
    (16, "resultado", 0x01F7, 0x0000, 8, "1.96484375"),
    (17, "entrada1", 0x065E, 0x033C, 8, "6.3671875"),
    (17, "entrada2", 0x033C, 0x0000, 8, "3.234375"),
    (17, "resultado", 0x01F8, 0x0000, 8, "1.96875"),
    (18, "entrada1", 0x2000, 0x599A, 15, "0.25"),
    (18, "entrada2", 0x599A, 0x0000, 15, "0.700012206"),
    (18, "resultado", 0x2DB7, 0x0000, 15, "0.357147215"),
    (19, "entrada1", 0x0100, 0x0000, 7, "2"),
    (19, "resultado", 0x0059, 0x0000, 7, "0.6953125"),
    (20, "entrada1", 0x2000, 0x0000, 12, "2"),
    (20, "resultado", 0x0B18, 0x0000, 12, "0.693359375"),
    (21, "entrada1", 0x0030, 0x0012, 0, "48"),
    (21, "entrada2", 0x0012, 0x0000, 0, "18"),
    (21, "resultado", 0x0006, 0x0000, 0, "6"),
    (22, "entrada1", 0x0010, 0x0026, 0, "16"),
    (22, "entrada2", 0x0026, 0x0000, 0, "38"),
    (22, "resultado", 0x0130, 0x0000, 0, "304"),
    (23, "entrada1", 0x55DC, 0x0000, 12, "5.366210937"),
    (23, "resultado", 0x055D, 0x0000, 8, "5.36328125"),
)

# Hexadecimal y binario en el recorrido automático (operaciones 6 y 7).
CASOS_BASE_RECORRIDO = (
    (6, 0x053E, HEX, "Hexadecimal: 053E\n"),
    (7, 0xFBCA, BIN, "Binario: 1111101111001010\n"),
)


# ======================================================================
# Módulos nativos
# ======================================================================
def _leer(ruta: str) -> str:
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


def modulos_impresion() -> List[Modulo]:
    """Módulos nativos de la cadena de impresión, con sus contratos para N1."""
    def r(etiqueta, preserva):
        return rutina(etiqueta, preserva=preserva,
                      destruye=tuple(x for x in TODOS if x not in preserva))
    p = os.path.join
    return [
        Modulo("outval", _leer(p(PROGRAMAS, "outval.asm")),
               exporta={"OUTVAL": r("OUTVAL", TODOS)}),
        Modulo("todec", _leer(p(PROGRAMAS, "todec.asm")),
               exporta={"TODEC": r("TODEC", ("R0", "R1", "R3", "R4", "R5"))}),
        Modulo("sumover", _leer(SUMOVER_E8),
               exporta={"SUMOVER": r("SUMOVER", ("R1", "R3", "R4", "R5"))}),
        Modulo("from_qm_n", _leer(p(PROGRAMAS, "from_qm_n.asm")),
               exporta={"FROM_QM_N": r("FROM_QM_N", ("R2", "R3", "R4", "R5"))}),
        Modulo("circlsh", _leer(p(PROGRAMAS, "circlsh.asm")),
               exporta={"CIRCLSH": r("CIRCLSH", ("R2", "R3", "R4", "R5"))}),
        Modulo("getval_buffer", _leer(p(PROGRAMAS, "getval_buffer.asm")),
               exporta={"BUFFER": dato("BUFFER")}),
        Modulo("conversor_base", _leer(p(PROGRAMAS, "conversor_base.asm")),
               exporta={"SUB_BASE_HEX": r("SUB_BASE_HEX", TODOS),
                        "SUB_BASE_BIN": r("SUB_BASE_BIN", TODOS)}),
    ]


# ======================================================================
# Drivers
# ======================================================================
def _filas(valores: Iterable[Sequence[int]]) -> str:
    return "\n".join(f"        .FILL x{v & M16:04X}" for fila in valores for v in fila)


def fuente_driver_outval_lc3(casos: Sequence[Tuple[int, int, int]]) -> str:
    """Driver LC-3: por cada (R0, R1, n) llama a OUTVAL (LD R3 + JSRR R3, como el menú).
    La tabla termina con n = -1."""
    return f"""\
.EXTERNAL OUTVAL-OUTVAL
        .ORIG x3000
        LEA R5, DRV_TABLA
DRV_LAZO LDR R2, R5, #2
        BRn DRV_FIN
        LDR R0, R5, #0
        LDR R1, R5, #1
        LD R3, DRV_P
        JSRR R3
        ADD R5, R5, #3
        BR DRV_LAZO
DRV_FIN HALT
DRV_P   .FILL OUTVAL-OUTVAL
DRV_TABLA
{_filas(casos)}
        .FILL #0
        .FILL #0
        .FILL #-1
        .END
"""


def fuente_driver_outval_nativo(casos: Sequence[Tuple[int, int, int]]) -> str:
    """Módulo driver nativo: R6 = xFE00 y, por cada (R0, R1, n), LDW R3 + JSRR R3 a OUTVAL."""
    return f"""\
.EXTERNAL OUTVAL
    LEA R6, DRV_PILA
    LDW R6, R6, #0
    LEA R5, DRV_TABLA
DRV_LAZO:
    LDW R2, R5, #4
    BRn DRV_FIN
    LDW R0, R5, #0
    LDW R1, R5, #2
    LEA R3, DRV_P
    LDW R3, R3, #0
    JSRR R3
    ADD R5, R5, #6
    BR DRV_LAZO
DRV_FIN:
    HALT
DRV_PILA:
    .FILL x{PILA_NATIVA:04X}
DRV_P:
    .FILL OUTVAL
DRV_TABLA:
{_filas(casos)}
    .FILL #0
    .FILL #0
    .FILL #-1
"""


def fuente_driver_base_lc3(casos: Sequence[Tuple[int, int]]) -> str:
    """Driver LC-3: por cada (valor, HEX o BIN) llama a SUB_BASE_HEX o SUB_BASE_BIN de g24.
    La tabla termina con selector -1."""
    return f"""\
.EXTERNAL g24_conversor_lc3_max-SUB_BASE_HEX
.EXTERNAL g24_conversor_lc3_max-SUB_BASE_BIN
        .ORIG x3000
        LEA R5, DRV_TABLA
DRV_LAZO LDR R1, R5, #1
        BRn DRV_FIN
        LDR R0, R5, #0
        LD R3, DRV_HEX
        ADD R1, R1, #0
        BRz DRV_LLAMA
        LD R3, DRV_BIN
DRV_LLAMA JSRR R3
        ADD R5, R5, #2
        BR DRV_LAZO
DRV_FIN HALT
DRV_HEX .FILL g24_conversor_lc3_max-SUB_BASE_HEX
DRV_BIN .FILL g24_conversor_lc3_max-SUB_BASE_BIN
DRV_TABLA
{_filas(casos)}
        .FILL #0
        .FILL #-1
        .END
"""


def fuente_driver_base_nativo(casos: Sequence[Tuple[int, int]]) -> str:
    """Módulo driver nativo equivalente a fuente_driver_base_lc3."""
    return f"""\
.EXTERNAL SUB_BASE_HEX
.EXTERNAL SUB_BASE_BIN
    LEA R6, DRV_PILA
    LDW R6, R6, #0
    LEA R5, DRV_TABLA
DRV_LAZO:
    LDW R1, R5, #2
    BRn DRV_FIN
    LDW R0, R5, #0
    LEA R3, DRV_HEX
    LDW R3, R3, #0
    ADD R1, R1, #0
    BRz DRV_LLAMA
    LEA R3, DRV_BIN
    LDW R3, R3, #0
DRV_LLAMA:
    JSRR R3
    ADD R5, R5, #4
    BR DRV_LAZO
DRV_FIN:
    HALT
DRV_PILA:
    .FILL x{PILA_NATIVA:04X}
DRV_HEX:
    .FILL SUB_BASE_HEX
DRV_BIN:
    .FILL SUB_BASE_BIN
DRV_TABLA:
{_filas(casos)}
    .FILL #0
    .FILL #-1
"""


# ======================================================================
# Construcción
# ======================================================================
def _lib(carpeta: str) -> Tuple[str, ...]:
    return (os.path.join(carpeta, "lib"),)


def programa_outval_lc3(casos, carpeta: str):
    return construir_lc3(fuente_driver_outval_lc3(casos), carpetas_biblioteca=_lib(carpeta),
                         nombre_raiz=RAIZ_LC3)


def programa_base_lc3(casos, carpeta: str):
    return construir_lc3(fuente_driver_base_lc3(casos), carpetas_biblioteca=_lib(carpeta),
                         nombre_raiz=RAIZ_LC3)


def imagen_outval(casos) -> Imagen:
    return construir([Modulo("driver", fuente_driver_outval_nativo(casos))]
                     + modulos_impresion())


def imagen_base(casos) -> Imagen:
    return construir([Modulo("driver", fuente_driver_base_nativo(casos))]
                     + modulos_impresion())


# ======================================================================
# Comparación
# ======================================================================
@dataclass(frozen=True)
class ResultadoImpresion:
    """Comparación de una tabla de llamadas.

    comparacion        N2: estado y salida byte por byte del programa completo
    rutina_lc3/nativa  instrucciones dentro de las llamadas a las rutinas medidas
    llamadas_lc3/nativa entradas a esas rutinas (una por fila de la tabla)
    """
    comparacion: Comparacion
    rutina_lc3: int
    rutina_nativa: int
    llamadas_lc3: int
    llamadas_nativa: int
    total_medicion_lc3: int
    total_medicion_nativa: int

    @property
    def coinciden(self) -> bool:
        return self.comparacion.coinciden

    @property
    def mediciones_consistentes(self) -> bool:
        c = self.comparacion
        return (self.total_medicion_lc3 == c.lc3.instrucciones
                and self.total_medicion_nativa == c.nativa.instrucciones
                and self.llamadas_lc3 == self.llamadas_nativa)


def _medir(lc3, nativa: Imagen, entradas_lc3, entradas_nativas, comparacion,
           max_instrucciones) -> ResultadoImpresion:
    """Mide las llamadas a cada rutina (una VentanaLlamada por rutina) y suma."""
    rutina_lc3 = rutina_nat = llamadas_lc3 = llamadas_nat = 0
    total_lc3 = total_nat = None
    for e_lc3, e_nat in zip(entradas_lc3, entradas_nativas):
        m1 = medir_lc3(ProgramaLC3(lc3, RAIZ_LC3), VentanaLlamada(e_lc3),
                       max_pasos=max_instrucciones)
        m2 = medir_nativo(ProgramaNativo(nativa.origen, bytes(nativa.datos), {}),
                          VentanaLlamada(e_nat), max_pasos=max_instrucciones)
        rutina_lc3 += m1.dentro.instrucciones
        rutina_nat += m2.dentro.instrucciones
        llamadas_lc3 += m1.llamadas
        llamadas_nat += m2.llamadas
        total_lc3, total_nat = m1.total.instrucciones, m2.total.instrucciones
    return ResultadoImpresion(comparacion, rutina_lc3, rutina_nat, llamadas_lc3, llamadas_nat,
                              total_lc3, total_nat)


def comparar_outval(casos: Sequence[Tuple[int, int, int]], carpeta: str,
                    max_instrucciones: int = MAX_INSTRUCCIONES) -> ResultadoImpresion:
    """Llama a OUTVAL con cada (R0, R1, n) en LC-3 (original) y en la ISA nativa y compara."""
    lc3 = programa_outval_lc3(casos, carpeta)
    nativa = imagen_outval(casos)
    comparacion = ejecutar_y_comparar(lc3, nativa, max_instrucciones=max_instrucciones)
    return _medir(lc3, nativa, [lc3.address_of("g27_outval", "OUTVAL")],
                  [nativa.exportados["OUTVAL"]], comparacion, max_instrucciones)


def comparar_base(casos: Sequence[Tuple[int, int]], carpeta: str,
                  max_instrucciones: int = MAX_INSTRUCCIONES) -> ResultadoImpresion:
    """Llama a SUB_BASE_HEX / SUB_BASE_BIN con cada (valor, HEX o BIN) y compara."""
    lc3 = programa_base_lc3(casos, carpeta)
    nativa = imagen_base(casos)
    comparacion = ejecutar_y_comparar(lc3, nativa, max_instrucciones=max_instrucciones)
    modulo = "g24_conversor_lc3_max"
    return _medir(lc3, nativa,
                  [lc3.address_of(modulo, "SUB_BASE_HEX"), lc3.address_of(modulo, "SUB_BASE_BIN")],
                  [nativa.exportados["SUB_BASE_HEX"], nativa.exportados["SUB_BASE_BIN"]],
                  comparacion, max_instrucciones)


# Módulos de la cadena: nombre LC-3 original -> nombre del módulo nativo.
MODULOS_CADENA = (("g27_outval", "outval"), ("g27_todec", "todec"), ("g27_sumover", "sumover"),
                  ("g27_from_qm_n", "from_qm_n"), ("g27_circlsh", "circlsh"))


def desglose_por_modulo(casos: Sequence[Tuple[int, int, int]], carpeta: str,
                        max_instrucciones: int = MAX_INSTRUCCIONES):
    """Instrucciones ejecutadas dentro de cada módulo de la cadena (VentanaRangos sobre el rango
    de memoria del módulo), en LC-3 y en la nativa. Devuelve {modulo_lc3: (lc3, nativa)}."""
    lc3 = programa_outval_lc3(casos, carpeta)
    nativa = imagen_outval(casos)
    programa_nativo = ProgramaNativo(nativa.origen, bytes(nativa.datos), {})
    rangos_lc3 = {m.name: (m.base, m.end) for m in lc3.modules}
    resultado = {}
    for nombre_lc3, nombre_nativo in MODULOS_CADENA:
        m_nat = nativa.modulo(nombre_nativo)
        a = medir_lc3(ProgramaLC3(lc3, RAIZ_LC3), VentanaRangos((rangos_lc3[nombre_lc3],)),
                      max_pasos=max_instrucciones).dentro.instrucciones
        b = medir_nativo(programa_nativo, VentanaRangos(((m_nat.origen, m_nat.fin),)),
                         max_pasos=max_instrucciones).dentro.instrucciones
        resultado[nombre_lc3] = (a, b)
    return resultado


def texto_esperado_recorrido() -> bytes:
    """Salida esperada de OUTVAL para las 54 llamadas del recorrido (texto de LC-3 + '\\n')."""
    return "".join(t + "\n" for *_, t in CASOS_OUTVAL_RECORRIDO).encode("ascii")


def carpeta_benchmark() -> Optional[str]:
    """Copia local del benchmark (LC3_BENCHMARK_DIR), si tiene los módulos que se usan."""
    base = os.environ.get("LC3_BENCHMARK_DIR", "/home/gregor/Escritorio/benchmark_actual")
    necesarios = ("g27_outval", "g27_todec", "g27_sumover", "g27_from_qm_n", "g27_circlsh",
                  "g27_getval_buffer", "g24_conversor_lc3_max")
    ok = all(os.path.isfile(os.path.join(base, "lib", m + ".asm")) for m in necesarios)
    return base if ok else None
