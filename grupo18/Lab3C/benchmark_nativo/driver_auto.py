"""
driver_auto.py - Driver automático nativo, primera integración (etapa N5).

Reproduce en la ISA nativa el recorrido automático del menú del grupo 27 (MAIN_MENU con un
vector de operaciones, como main_grupo27.asm) para las operaciones que tienen una traducción
nativa validada, y lo compara con el MAIN_MENU LC-3 ORIGINAL ejecutando el MISMO bloque.

Piezas
------
  nativa  principal (este archivo: R6, LEA R0 bloque, JSRR a MENU_AUTO, HALT)
          + programas/menu_auto.asm (camino automático de MAIN_MENU; ver su encabezado)
          + rutinas de las operaciones integradas (sin modificar):
              op 1   Reduccion_Argumento  benchmark_nativo/programas/reduccion_argumento.asm
                                    (traducción de g20_Cordic_reduccion_de_argumento)
              op 2   CALCULAR_SENO  benchmark_nativo/programas/seno_taylor.asm (S1 N-D)
              op 3, op 5  SENO_TABLA / COSENO_TABLA  benchmark_nativo/programas/tabla_sin_cos.asm
                                    (traducción de g22_Tabla_SIN_y_COS; un módulo para ambas)
              op 4   SEN_CHEB_PADE  benchmark_nativo/programas/seno_cheb_pade.asm
                                    (traducción de g30_seno_cheb_pade)
              op 6   SUB_BASE_HEX   N4 benchmark_nativo/programas/conversor_base.asm
              op 7   SUB_BASE_BIN   N4 (el mismo módulo: se incluye una sola vez)
              op 8   SQRT_NR        E6  programas/nativo/raiz_nonrestoring.asm
              op 10  EXP_Q3_12      benchmark_nativo/programas/exp_q3_12.asm (traducción de g6_EXP)
              op 11  POTENCIA       E11 programas/nativo/potencia_q8.asm (variante A)
              op 12  EXP_RAPIDA     E10 programas/nativo/exp_rapida.asm
              op 15  MULT_BOOTH     E9  programas/nativo/booth.asm
              op 16  DIV_LONG       benchmark_nativo/programas/div_long_adapter.asm, que llama a
                                    DIVIDIR de E5 (programas/nativo/division_restoring.asm)
              op 21  MCD_G7         benchmark_nativo/programas/mcd_adapter.asm, que llama a MCD
                                    de E2 (programas/nativo/mcd_resta.asm) y preserva R1
              op 22  MCM            benchmark_nativo/programas/mcm.asm (traducción de g7_mcm)
              op 23  G15_Q312_Q78   benchmark_nativo/programas/q312_q78.asm (traducción de
                                    g15_G15_Q312_Q78)
          + módulos de N4 (impresion.modulos_impresion(): OUTVAL, TODEC, SUMOVER E8, FROM_QM_N,
            CIRCLSH, BUFFER y conversor_base)
          Todo unido con el constructor de N1.
  LC-3    driver como los de C6 (LEA R0 bloque, LD R1 MAIN_MENU, JSRR R1, HALT) enlazado con
          el MAIN_MENU original y los módulos de <benchmark>/lib.

Las operaciones sin traducción nativa validada quedan PENDIENTES: el menú nativo no las
ejecuta, no imprime nada por ellas ni escribe su resultado, y anota su índice en una lista en
memoria (mm_pend_lista). Por eso la referencia LC-3 se ejecuta con el bloque FILTRADO a las
operaciones integradas: la salida comparada es la de esas operaciones, no la de las 23.

Bloque real: programa_del_menu_completo de main_grupo27.asm (solo lectura).

Instrucciones (cantidades, no tiempos ni ciclos), por arquitectura:
  total      programa completo (N2).
  impresion  PC dentro de los módulos de la cadena de impresión (VentanaRangos).
  rutinas    PC dentro de los módulos de las rutinas de las operaciones (VentanaRangos).
  driver     total - impresion - rutinas: driver exterior + motor del menú (incluye los TRAP
             PUTS de títulos y prefijos).
"""

import io
import os
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from benchmark_comparativo.medicion import (
    ProgramaLC3, ProgramaNativo, VentanaRangos, medir_lc3, medir_nativo,
)
from benchmark_nativo import impresion
from benchmark_nativo.arnes import Comparacion, construir_lc3, ejecutar_y_comparar
from benchmark_nativo.construir import Imagen, Modulo, construir, rutina

__all__ = [
    "CAPACIDAD_PENDIENTES", "EstadoNativo", "INTEGRADAS", "OPERACIONES", "OperacionMenu",
    "ResultadoDriver", "bloque_real", "carpeta_benchmark", "comparar_driver",
    "ejecutar_nativo", "fuente_driver_lc3", "fuente_principal_nativo", "imagen_driver",
    "pendientes_en_memoria", "programa_driver_lc3", "seleccionar",
]

M16 = 0xFFFF
AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMAS = os.path.join(AQUI, "programas")
MENU_AUTO = os.path.join(AQUI, "programas", "menu_auto.asm")
DIV_LONG_ADAPTADOR = os.path.join(AQUI, "programas", "div_long_adapter.asm")
DIV_NEWTON_NATIVO = os.path.join(AQUI, "programas", "div_newton.asm")
CORDIC_DIV_NATIVO = os.path.join(AQUI, "programas", "cordic_division.asm")
LOG_BORCHARDT_NATIVO = os.path.join(AQUI, "programas", "log_borchardt_q8_7.asm")
CORDIC_LOG_NATIVO = os.path.join(AQUI, "programas", "cordic_log.asm")
CORDIC_MULT_NATIVO = os.path.join(AQUI, "programas", "cordic_multiplicacion.asm")
MULT_BASIC_ADAPTADOR = os.path.join(AQUI, "programas", "mult_basic_adapter.asm")
MCD_ADAPTADOR = os.path.join(AQUI, "programas", "mcd_adapter.asm")
MCM_NATIVO = os.path.join(AQUI, "programas", "mcm.asm")
Q312_Q78_NATIVO = os.path.join(AQUI, "programas", "q312_q78.asm")
REDUCCION_NATIVO = os.path.join(AQUI, "programas", "reduccion_argumento.asm")
TABLA_SIN_COS_NATIVO = os.path.join(AQUI, "programas", "tabla_sin_cos.asm")
SENO_TAYLOR_NATIVO = os.path.join(AQUI, "programas", "seno_taylor.asm")
SENO_CHEB_PADE_NATIVO = os.path.join(AQUI, "programas", "seno_cheb_pade.asm")
SQRT_NR_DQ16_NATIVO = os.path.join(AQUI, "programas", "sqrt_nr_dq16.asm")
EXP_NATIVO = os.path.join(AQUI, "programas", "exp_q3_12.asm")
PILA_NATIVA = 0xFE00
RAIZ_LC3 = "driver_menu"
MAX_INSTRUCCIONES = 2_000_000
PRESERVA = ("R1", "R2", "R3", "R4", "R5")
CAPACIDAD_PENDIENTES = 24       # lugares de mm_pend_lista (ver D1 en menu_auto.asm)


def _leer(ruta: str) -> str:
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


@dataclass(frozen=True)
class OperacionMenu:
    """Una operación del vector del menú.

    indice     índice en main_menu_op_table
    titulo     texto del nodo (sin los saltos de línea)
    modulo     módulo LC-3 original de la rutina llamada
    funcion    etiqueta de la rutina en ese módulo
    nativa     None si está pendiente; si no, (nombre del módulo nativo, etiqueta exportada,
               función que devuelve el texto del módulo, origen). La función es None cuando el
               módulo ya lo aporta impresion.modulos_impresion() (conversor_base, de N4), que
               se incluye una sola vez con sus propios contratos.
    motivo     por qué está pendiente (None si está integrada)
    """
    indice: int
    titulo: str
    modulo: str
    funcion: str
    nativa: Optional[Tuple[str, str, object, str]] = None
    motivo: Optional[str] = None
    dependencias: Tuple[str, ...] = ()      # módulos nativos que la rutina importa
    preserva: Tuple[str, ...] = PRESERVA
    destruye: Tuple[str, ...] = ("R0",)


    @property
    def integrada(self) -> bool:
        return self.nativa is not None


def _archivo(nombre):
    return lambda: _leer(os.path.join(PROGRAMAS, nombre))


SIN_NATIVA = "sin traducción nativa"
OPERACIONES = {op.indice: op for op in (
    OperacionMenu(1, "REDUCCION DE ARGUMENTO (CORDIC)", "g20_Cordic_reduccion_de_argumento",
                  "Reduccion_Argumento",
                  ("reduccion_g20", "Reduccion_Argumento", lambda: _leer(REDUCCION_NATIVO),
                   "benchmark_nativo/programas/reduccion_argumento.asm (traducción de g20)")),
    OperacionMenu(2, "SENO TRIGONOMETRICO (TAYLOR)", "g21_senotaylor_subrutina",
                  "CALCULAR_SENO", ("seno_nd", "CALCULAR_SENO", lambda: _leer(SENO_TAYLOR_NATIVO),
                                    "benchmark_nativo/programas/seno_taylor.asm (S1 N-D)")),
    OperacionMenu(3, "SENO TRIGONOMETRICO (TABLE)", "g22_Tabla_SIN_y_COS", "SENO_TABLA",
                  ("tabla_sin_cos_g22", "SENO_TABLA", lambda: _leer(TABLA_SIN_COS_NATIVO),
                   "benchmark_nativo/programas/tabla_sin_cos.asm (traducción de g22)")),
    OperacionMenu(4, "SENO TRIGONOMETRICO (CHEVYSHEV-PADE)", "g30_seno_cheb_pade",
                  "SEN_CHEB_PADE",
                  ("seno_cheb_pade_g30", "SEN_CHEB_PADE", lambda: _leer(SENO_CHEB_PADE_NATIVO),
                   "benchmark_nativo/programas/seno_cheb_pade.asm (traducción de g30)")),
    OperacionMenu(5, "COSENO TRIGONOMETRICO (TABLE)", "g22_Tabla_SIN_y_COS", "COSENO_TABLA",
                  ("tabla_sin_cos_g22", "COSENO_TABLA", lambda: _leer(TABLA_SIN_COS_NATIVO),
                   "benchmark_nativo/programas/tabla_sin_cos.asm (traducción de g22)")),
    OperacionMenu(6, "EXPRESION CON BASE (HEX)", "g24_conversor_lc3_max", "SUB_BASE_HEX",
                  ("conversor_base", "SUB_BASE_HEX", None,
                   "N4 benchmark_nativo/programas/conversor_base.asm")),
    OperacionMenu(7, "EXPRESION CON BASE (BIN)", "g24_conversor_lc3_max", "SUB_BASE_BIN",
                  ("conversor_base", "SUB_BASE_BIN", None,
                   "N4 benchmark_nativo/programas/conversor_base.asm")),
    OperacionMenu(8, "RAIZ CUADRADA (NON RESTORING)", "g23_modulo_sqrt_nr", "SQRT_NR",
                  ("raiz_e6", "SQRT_NR", _archivo("raiz_nonrestoring.asm"),
                   "benchmark_nativo/programas/raiz_nonrestoring.asm (E6)")),
    OperacionMenu(9, "RAIZ CUADRADA (NEWTON-RAPHSON)", "g9_sqrt_nr_dq16", "SQRT_NR_DQ16",
                  ("sqrt_nr_dq16_g9", "SQRT_NR_DQ16", lambda: _leer(SQRT_NR_DQ16_NATIVO),
                   "benchmark_nativo/programas/sqrt_nr_dq16.asm (traducción de g9)"),
                  preserva=("R2", "R3", "R4", "R5"),
                  destruye=("R0", "R1")),
    OperacionMenu(10, "EXPONENCIACION", "g6_EXP", "EXP_Q3_12",
                  ("exp_g6", "EXP_Q3_12", lambda: _leer(EXP_NATIVO),
                   "benchmark_nativo/programas/exp_q3_12.asm (traducción de g6_EXP)")),
    OperacionMenu(11, "POTENCIACION (MULTIPLICACIONES SUCESIVAS)", "g5_Mul_Sucesiva_POW",
                  "Mul_Sucesiva_POW", ("potencia_e11", "POTENCIA", _archivo("potencia_q8.asm"),
                                       "benchmark_nativo/programas/potencia_q8.asm (E11 variante A)")),
    OperacionMenu(12, "POTENCIACION (EXPONENCIACION BINARIA)", "g4_potencia", "EXP_RAPIDA",
                  ("exp_rapida_e10", "EXP_RAPIDA", _archivo("exp_rapida.asm"),
                   "benchmark_nativo/programas/exp_rapida.asm (E10)")),
    OperacionMenu(13, "MULTIPLICACION (CORDIC)", "g19_cordic_multiplicacion", "CORDIC_MUL",
                  ("cordic_mult_g19", "CORDIC_MUL", lambda: _leer(CORDIC_MULT_NATIVO),
                   "benchmark_nativo/programas/cordic_multiplicacion.asm (traducción de g19)"),
                  preserva=("R2", "R3", "R4", "R5"),
                  destruye=("R0", "R1")),
    OperacionMenu(14, "MULTIPLICACION (BASIC)", "g3_MultiplicacionSHIFTandADD",
                  "MULTIPLICARSHIFTANDADD",
                  ("mult_basic_adapter", "MULTIPLICARSHIFTANDADD",
                   lambda: _leer(MULT_BASIC_ADAPTADOR),
                   "benchmark_nativo/programas/mult_basic_adapter.asm + E4a"),
                  dependencias=("multiplicacion_e4a",),
                  preserva=("R2", "R3", "R4", "R5"),
                  destruye=("R0", "R1")),
    OperacionMenu(15, "MULTIPLICACION (BOOTH)", "g18_booth", "MULT_BOOTH",
                  ("booth_e9", "MULT_BOOTH", _archivo("booth.asm"),
                   "benchmark_nativo/programas/booth.asm (E9)")),
    OperacionMenu(16, "DIVISION (LONG DIVISION)", "g10_division_larga", "DIV_LONG",
                  ("div_long_adapter", "DIV_LONG", lambda: _leer(DIV_LONG_ADAPTADOR),
                   "benchmark_nativo/programas/div_long_adapter.asm + E5"),
                  dependencias=("division_e5",)),
    OperacionMenu(17, "DIVISION (NEWTON-RAPHSON)", "g12_subrutina_grupo_12", "DIV_NEWTON",
                  ("div_newton_g12", "DIV_NEWTON", lambda: _leer(DIV_NEWTON_NATIVO),
                   "benchmark_nativo/programas/div_newton.asm (traducción de g12)")),
    OperacionMenu(18, "DIVISION (CORDIC)", "g1_cordic_division", "CORDIC_DIV",
                  ("cordic_div_g1", "CORDIC_DIV", lambda: _leer(CORDIC_DIV_NATIVO),
                   "benchmark_nativo/programas/cordic_division.asm (traducción de g1)")),
    OperacionMenu(19, "LOGARITMO (BORCHARDT)", "g14_log_borchardt_q8_7", "LN_GENERAL_Q8_7",
                  ("log_borchardt_g14", "LN_GENERAL_Q8_7", lambda: _leer(LOG_BORCHARDT_NATIVO),
                   "benchmark_nativo/programas/log_borchardt_q8_7.asm (traducción de g14)")),
    OperacionMenu(20, "LOGARITMO (CORDIC)", "g11_CORDICLog", "CORDIC_LOG_BASE",
                  ("cordic_log_g11", "CORDIC_LOG_BASE", lambda: _leer(CORDIC_LOG_NATIVO),
                   "benchmark_nativo/programas/cordic_log.asm (traducción de g11)")),
    OperacionMenu(21, "MAXIMO COMUN DIVISOR", "g7_mcd", "MCD",
                  ("mcd_adapter", "MCD_G7", lambda: _leer(MCD_ADAPTADOR),
                   "benchmark_nativo/programas/mcd_adapter.asm + E2"),
                  dependencias=("mcd_e2",)),
    OperacionMenu(22, "MINIMO COMUN MULTIPLO", "g7_mcm", "MCM",
                  ("mcm_g7", "MCM", lambda: _leer(MCM_NATIVO),
                   "benchmark_nativo/programas/mcm.asm (traducción de g7_mcm)")),
    OperacionMenu(23, "Q3.12 -> Q7.8", "g15_G15_Q312_Q78", "G15_Q312_Q78",
                  ("q312_q78_g15", "G15_Q312_Q78", lambda: _leer(Q312_Q78_NATIVO),
                   "benchmark_nativo/programas/q312_q78.asm (traducción de g15_G15_Q312_Q78)")),
)}
INTEGRADAS = tuple(i for i, op in sorted(OPERACIONES.items()) if op.integrada)

# Módulos nativos de los que dependen rutinas integradas (se incluyen una sola vez).
DEPENDENCIAS = {
    "division_e5": lambda: Modulo(
        "division_e5", _archivo("division_restoring.asm")(),
        exporta={"DIVIDIR": rutina("DIVIDIR", preserva=PRESERVA, destruye=("R0",))}),
    # E2 destruye R1 (y no usa R2-R7): el adaptador mcd_adapter lo preserva.
    "mcd_e2": lambda: Modulo(
        "mcd_e2", _archivo("mcd_resta.asm")(),
        exporta={"MCD": rutina("MCD", preserva=("R2", "R3", "R4", "R5"),
                               destruye=("R0", "R1"))}),
    # E4a destruye R2-R5 (y preserva R6): el adaptador mult_basic_adapter los preserva.
    "multiplicacion_e4a": lambda: Modulo(
        "multiplicacion_e4a", _archivo("multiplicacion_n1.asm")(),
        exporta={"MUL_E4A": rutina("MUL_E4A", preserva=(),
                                   destruye=("R0", "R1", "R2", "R3", "R4", "R5"))}),
}

# Módulos LC-3 y nativos de la cadena de impresión (para separar costos).
IMPRESION_LC3 = tuple(m for m, _ in impresion.MODULOS_CADENA)
IMPRESION_NATIVA = tuple(n for _, n in impresion.MODULOS_CADENA)


# ======================================================================
# Bloque del recorrido automático
# ======================================================================
def carpeta_benchmark() -> Optional[str]:
    """Copia local del benchmark (LC3_BENCHMARK_DIR) con main_grupo27.asm y lib/."""
    base = impresion.carpeta_benchmark()
    if base is None or not os.path.isfile(os.path.join(base, "main_grupo27.asm")):
        return None
    return base


def _valor_fill(texto: str) -> int:
    texto = texto.strip()
    if texto[0] == "#":
        return int(texto[1:]) & M16
    if texto[0] in "xX":
        return int(texto[1:], 16) & M16
    return int(texto) & M16


def bloque_real(carpeta: str) -> Tuple[int, List[Tuple[int, int, int]]]:
    """(verbosidad, [(índice, a, b), ...]) de programa_del_menu_completo, en orden.

    Verifica la forma: cinco .FILL por operación y un índice 0 final."""
    with open(os.path.join(carpeta, "main_grupo27.asm"), encoding="utf-8-sig") as handle:
        lineas = handle.read().splitlines()
    inicio = [n for n, l in enumerate(lineas)
              if l.split(";")[0].strip() == "programa_del_menu_completo"]
    if len(inicio) != 1:
        raise ValueError("no se encontró programa_del_menu_completo en main_grupo27.asm")
    valores = []
    for linea in lineas[inicio[0] + 1:]:
        codigo = linea.split(";")[0].strip()
        if not codigo:
            continue
        m = re.fullmatch(r"\.FILL\s+(\S+)", codigo, re.IGNORECASE)
        if not m:
            break
        valores.append(_valor_fill(m.group(1)))
    verbosidad, resto = valores[0], valores[1:]
    operaciones = []
    while resto and resto[0] != 0:
        if len(resto) < 5:
            raise ValueError("bloque incompleto")
        operaciones.append((resto[0], resto[1], resto[2]))
        resto = resto[5:]
    if resto != [0]:
        raise ValueError("el bloque no termina con un único índice 0")
    return verbosidad, operaciones


def seleccionar(operaciones: Sequence[Tuple[int, int, int]], indices: Sequence[int]):
    """Las operaciones del bloque cuyo índice está en `indices`, en el orden del bloque."""
    return [op for op in operaciones if op[0] in set(indices)]


def _filas_bloque(verbosidad: int, operaciones, centinela=None) -> str:
    """Palabras del bloque. Los dos campos de resultado valen 0, como en el bloque original,
    salvo que se pase centinela = (r0, r1) para probar qué campos se escriben."""
    r0, r1 = (0, 0) if centinela is None else centinela
    filas = [f"x{verbosidad & M16:04X}"]
    for indice, a, b in operaciones:
        filas += [f"#{indice}", f"x{a & M16:04X}", f"x{b & M16:04X}",
                  f"x{r0 & M16:04X}", f"x{r1 & M16:04X}"]
    filas.append("#0")
    return filas


# ======================================================================
# Drivers e imágenes
# ======================================================================
def fuente_driver_lc3(verbosidad: int, operaciones) -> str:
    """Driver LC-3 con la forma de los drivers C6: LEA R0 bloque; LD R1 MAIN_MENU; JSRR R1."""
    datos = "\n".join(f"        .FILL {v}" for v in _filas_bloque(verbosidad, operaciones))
    return f"""\
.EXTERNAL G27_MAIN_MENU_PROGRESO-MAIN_MENU
        .ORIG x3000
        LEA R0, BLOQUE
        LD R1, MENU
        JSRR R1
        HALT
MENU    .FILL G27_MAIN_MENU_PROGRESO-MAIN_MENU
BLOQUE
{datos}
        .END
"""


def fuente_principal_nativo(verbosidad: int, operaciones, centinela=None) -> str:
    """Módulo principal nativo: R6 = xFE00; LEA R0 bloque; LEA/LDW R1 MENU_AUTO; JSRR R1."""
    datos = "\n".join(f"    .FILL {v}"
                      for v in _filas_bloque(verbosidad, operaciones, centinela))
    return f"""\
.EXTERNAL MENU_AUTO
    LEA R6, PR_PILA
    LDW R6, R6, #0
    LEA R0, BLOQUE
    LEA R1, PR_MENU
    LDW R1, R1, #0
    JSRR R1
    HALT
PR_PILA:
    .FILL x{PILA_NATIVA:04X}
PR_MENU:
    .FILL MENU_AUTO
BLOQUE:
{datos}
"""


def modulos_menu() -> List[Modulo]:
    """menu_auto + rutinas integradas + módulos de N4 (cadena de impresión y conversor_base).

    Cada módulo aparece una sola vez: las operaciones cuyo módulo ya aporta N4 (6 y 7, en
    conversor_base) no agregan otro, y las que comparten módulo nativo (3 y 5, en
    tabla_sin_cos_g22, N13) lo agregan una vez con todos sus exportados."""
    todos = ("R0",) + PRESERVA
    modulos = [Modulo("menu_auto", _leer(MENU_AUTO),
                      exporta={"MENU_AUTO": rutina("MENU_AUTO", preserva=todos, destruye=())})]
    de_n4 = impresion.modulos_impresion()
    nombres_n4 = {m.nombre for m in de_n4}
    propios = {}                                  # nombre -> (texto, exporta), en orden
    for indice in INTEGRADAS:
        nombre, etiqueta, texto, _ = OPERACIONES[indice].nativa
        if texto is None:
            if nombre not in nombres_n4:
                raise ValueError(f"operación {indice}: el módulo {nombre} no lo aporta N4")
            continue
        if nombre not in propios:
            propios[nombre] = (texto(), {})
        op = OPERACIONES[indice]
        propios[nombre][1][etiqueta] = rutina(etiqueta, preserva=op.preserva, destruye=op.destruye)
    for nombre, (texto, exporta) in propios.items():
        modulos.append(Modulo(nombre, texto, exporta=exporta))
    for dependencia in sorted({d for i in INTEGRADAS for d in OPERACIONES[i].dependencias}):
        modulos.append(DEPENDENCIAS[dependencia]())
    modulos += de_n4
    return modulos


def imagen_driver(verbosidad: int, operaciones, centinela=None) -> Imagen:
    return construir([Modulo("principal",
                             fuente_principal_nativo(verbosidad, operaciones, centinela))]
                     + modulos_menu())


def programa_driver_lc3(verbosidad: int, operaciones, carpeta: str):
    return construir_lc3(fuente_driver_lc3(verbosidad, operaciones),
                         carpetas_biblioteca=(os.path.join(carpeta, "lib"),),
                         nombre_raiz=RAIZ_LC3)


# ======================================================================
# Ejecución con lectura de memoria (resultados guardados y pendientes)
# ======================================================================
def _memoria_lc3(imagen_lc3, max_instrucciones):
    from lc3.simulator.runner import create_cpu
    cpu = create_cpu(imagen_lc3)
    cpu.run(max_instrucciones)
    return cpu


def _memoria_nativa(imagen: Imagen, max_instrucciones):
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    cpu = CPU(io=ConsoleIO(io.StringIO(""), io.StringIO()))
    cpu.load_program(imagen.datos, imagen.origen)
    cpu.run(max_instrucciones)
    return cpu


def pendientes_en_memoria(imagen: Imagen, memoria) -> Tuple[Tuple[int, ...], int]:
    """(índices registrados en mm_pend_lista, total de pendientes encontradas).

    `memoria` es la memoria de la CPU nativa después de MENU_AUTO (cpu.memory). Las direcciones
    salen de las etiquetas mm_pend_lista, mm_pend_fin y mm_pend_cursor del módulo menu_auto.
    Se registran como máximo CAPACIDAD_PENDIENTES; el total incluye las no registradas."""
    lista = imagen.direccion("menu_auto", "mm_pend_lista")
    fin = imagen.direccion("menu_auto", "mm_pend_fin")
    cursor = memoria.read_word(imagen.direccion("menu_auto", "mm_pend_cursor"))
    registrados = tuple(memoria.read_word(d) for d in range(lista, min(cursor, fin), 2))
    return registrados, (cursor - lista) // 2


@dataclass(frozen=True)
class EstadoNativo:
    """Estado final de una ejecución nativa del driver (para inspeccionar memoria).

    halted       la CPU terminó con HALT
    salida       texto escrito
    campos       (R0, R1) de cada operación del bloque, en orden (integradas y pendientes)
    pendientes   índices registrados en mm_pend_lista; pendientes_total incluye los que no
                 entraron
    """
    imagen: Imagen
    cpu: object
    halted: bool
    salida: str
    campos: Tuple[Tuple[int, int], ...]
    pendientes: Tuple[int, ...]
    pendientes_total: int


def ejecutar_nativo(verbosidad: int, operaciones, centinela=None,
                    max_instrucciones: int = MAX_INSTRUCCIONES) -> EstadoNativo:
    """Ejecuta el driver nativo y devuelve su estado final de memoria."""
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    imagen = imagen_driver(verbosidad, operaciones, centinela)
    salida = io.StringIO()
    cpu = CPU(io=ConsoleIO(io.StringIO(""), salida))
    cpu.load_program(imagen.datos, imagen.origen)
    cpu.run(max_instrucciones)
    base = imagen.direccion("principal", "BLOQUE")
    campos = tuple((cpu.memory.read_word(base + 2 + 10 * k + 6),
                    cpu.memory.read_word(base + 2 + 10 * k + 8))
                   for k in range(len(operaciones)))
    pendientes, total = pendientes_en_memoria(imagen, cpu.memory)
    return EstadoNativo(imagen, cpu, cpu.halted, salida.getvalue(), campos, pendientes, total)


@dataclass(frozen=True)
class ResultadoDriver:
    """Resultado de ejecutar el mismo bloque en LC-3 y en la ISA nativa.

    ejecutadas     operaciones del bloque nativo ejecutadas (índice, a, b), en orden
    pendientes     índices que el menú nativo registró en mm_pend_lista, en orden (como
                   máximo CAPACIDAD_PENDIENTES)
    pendientes_total  pendientes encontradas, registradas o no
    resultados_*   {índice: (R0, R1)} guardados por el menú en el bloque
    """
    comparacion: Comparacion
    ejecutadas: Tuple[Tuple[int, int, int], ...]
    pendientes: Tuple[int, ...]
    resultados_lc3: Dict[int, Tuple[int, int]]
    resultados_nativos: Dict[int, Tuple[int, int]]
    impresion_lc3: int
    impresion_nativa: int
    rutinas_lc3: int
    rutinas_nativas: int
    pendientes_total: int = 0

    @property
    def pendientes_sin_registrar(self) -> int:
        return self.pendientes_total - len(self.pendientes)

    @property
    def coinciden(self) -> bool:
        return (self.comparacion.coinciden
                and self.resultados_lc3 == self.resultados_nativos)

    @property
    def driver_lc3(self) -> int:
        return self.comparacion.lc3.instrucciones - self.impresion_lc3 - self.rutinas_lc3

    @property
    def driver_nativo(self) -> int:
        return self.comparacion.nativa.instrucciones - self.impresion_nativa - self.rutinas_nativas

    def informe(self) -> str:
        c = self.comparacion
        ejecutadas = ", ".join(str(i) for i, _, _ in self.ejecutadas) or "ninguna"
        if self.pendientes_total:
            registradas = ", ".join(str(i) for i in self.pendientes)
            if self.pendientes_sin_registrar:
                registradas += f"; {self.pendientes_sin_registrar} sin lugar en la lista"
            primera = (f"Operaciones ejecutadas: {len(self.ejecutadas)} ({ejecutadas}); "
                       f"pendientes: {self.pendientes_total} ({registradas}). "
                       f"NO es el recorrido completo de 23 operaciones.")
        else:
            primera = (f"Operaciones ejecutadas: {len(self.ejecutadas)} ({ejecutadas}); "
                       f"pendientes: ninguna.")
        lineas = [
            primera,
            c.informe(),
            f"Resultados guardados iguales: {self.resultados_lc3 == self.resultados_nativos}",
            "Instrucciones   total   driver  impresión  rutinas",
            f"LC-3          {c.lc3.instrucciones:7d}  {self.driver_lc3:7d}  "
            f"{self.impresion_lc3:9d}  {self.rutinas_lc3:7d}",
            f"nativa        {c.nativa.instrucciones:7d}  {self.driver_nativo:7d}  "
            f"{self.impresion_nativa:9d}  {self.rutinas_nativas:7d}",
        ]
        return "\n".join(lineas)


def _rangos_lc3(imagen_lc3, nombres):
    return tuple((m.base, m.end) for m in imagen_lc3.modules if m.name in nombres)


def _rangos_nativos(imagen: Imagen, nombres):
    return tuple((m.origen, m.fin) for m in imagen.modulos if m.nombre in nombres)


def comparar_driver(operaciones, carpeta: str, verbosidad: int = 1,
                    max_instrucciones: int = MAX_INSTRUCCIONES,
                    medir_costos: bool = True) -> ResultadoDriver:
    """Ejecuta el bloque `operaciones` [(índice, a, b)] en el menú nativo y el bloque filtrado
    a las operaciones integradas en el MAIN_MENU LC-3 original, y los compara.

    medir_costos=False omite la separación driver/impresión/rutinas (los cuatro campos quedan
    en 0): ahorra cuatro ejecuciones."""
    integradas = [op for op in operaciones if op[0] in INTEGRADAS]
    lc3 = programa_driver_lc3(verbosidad, integradas, carpeta)
    nativa = imagen_driver(verbosidad, operaciones)
    comparacion = ejecutar_y_comparar(lc3, nativa, max_instrucciones=max_instrucciones)

    # Resultados guardados en el bloque y lista de pendientes.
    cpu_lc3 = _memoria_lc3(lc3, max_instrucciones)
    cpu_nat = _memoria_nativa(nativa, max_instrucciones)
    base_lc3 = lc3.address_of(RAIZ_LC3, "BLOQUE")
    base_nat = nativa.direccion("principal", "BLOQUE")
    res_lc3 = {}
    for k, (indice, _, _) in enumerate(integradas):
        d = base_lc3 + 1 + 5 * k
        res_lc3[indice] = (cpu_lc3.memory.read(d + 3), cpu_lc3.memory.read(d + 4))
    res_nat = {}
    for k, (indice, _, _) in enumerate(operaciones):
        if indice in INTEGRADAS:
            d = base_nat + 2 + 10 * k
            res_nat[indice] = (cpu_nat.memory.read_word(d + 6), cpu_nat.memory.read_word(d + 8))
    pendientes, pendientes_total = pendientes_en_memoria(nativa, cpu_nat.memory)

    # Costos separados (una medición por grupo de módulos).
    programa_lc3 = ProgramaLC3(lc3, RAIZ_LC3)
    programa_nat = ProgramaNativo(nativa.origen, bytes(nativa.datos), {})
    modulos_lc3 = {OPERACIONES[i].modulo for i in INTEGRADAS}
    modulos_nat = ({OPERACIONES[i].nativa[0] for i in INTEGRADAS}
                   | {d for i in INTEGRADAS for d in OPERACIONES[i].dependencias})

    def dentro_lc3(nombres):
        rangos = _rangos_lc3(lc3, nombres)
        if not rangos or not medir_costos:
            return 0
        return medir_lc3(programa_lc3, VentanaRangos(rangos),
                         max_pasos=max_instrucciones).dentro.instrucciones

    def dentro_nat(nombres):
        rangos = _rangos_nativos(nativa, nombres)
        if not rangos or not medir_costos:
            return 0
        return medir_nativo(programa_nat, VentanaRangos(rangos),
                            max_pasos=max_instrucciones).dentro.instrucciones

    return ResultadoDriver(
        comparacion=comparacion,
        ejecutadas=tuple(integradas),
        pendientes=pendientes,
        resultados_lc3=res_lc3, resultados_nativos=res_nat,
        impresion_lc3=dentro_lc3(set(IMPRESION_LC3)),
        impresion_nativa=dentro_nat(set(IMPRESION_NATIVA)),
        rutinas_lc3=dentro_lc3(modulos_lc3),
        rutinas_nativas=dentro_nat(modulos_nat),
        pendientes_total=pendientes_total,
    )
