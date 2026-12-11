"""
piloto.py - Piloto de integración del benchmark nativo (etapa N3): g4 EXP_RAPIDA y g21 Seno Taylor.

Para cada operación y cada caso (R0, R1):

  1. Referencia LC-3: el módulo ORIGINAL del benchmark (lib/g4_potencia.asm o
     lib/g21_senotaylor_subrutina.asm), enlazado tal cual con lc3.toolchain desde la copia
     local del benchmark, llamado por un driver LC-3.
  2. Versión nativa: la rutina nativa existente, unida a un driver nativo con el constructor
     de N1 (benchmark_nativo.construir):
       g4   E10, benchmark_comparativo/programas/nativo/exp_rapida.asm (sin modificar).
       g21  S1: N-F (seno_taylor.rutina_nf(), el archivo nativo sin modificar) y N-D
            (seno_taylor.rutina_nd(), generada en memoria por S1 a partir de N-F).
  3. Las dos se ejecutan con los mismos registros de entrada y se comparan con el arnés de N2
     (estado y salida byte por byte).
  4. Además se mide la llamada a la rutina con benchmark_comparativo.medicion (VentanaLlamada),
     sin modificar esa infraestructura, y se contrasta el resultado con el oráculo existente
     (exp_rapida.oraculo, seno_taylor.modelo_aritmetico).

Entradas del recorrido automático
---------------------------------
Se leen del bloque `programa_del_menu_completo` de main_grupo27.asm (sin modificarlo): por cada
operación, cinco palabras (índice, a, b, resultado, resultado). El controlador del menú
(main_menu_call_op_exec en g27_main_menu_PROGRESO.asm) llama a la rutina con R0 = a y R1 = b.

  op 2   g21 CALCULAR_SENO   R0 = x0258 (600), R1 = x0000
  op 12  g4  EXP_RAPIDA      R0 = xFFFE (-2),  R1 = x0005

Salida comparada
----------------
Los dos drivers, después de la llamada, imprimen exactamente

    R0=xHHHH R1=xHHHH\\n

(los dos registros que el menú guarda como resultado), con 4 dígitos hexadecimales en
mayúsculas. Es una salida del piloto, no la del menú: la cadena de impresión del benchmark
(outval, todec, ...) es la etapa N4. Las rutinas no se modifican ni se elige ningún algoritmo
para forzar coincidencias.

Instrucciones
-------------
  total    lo que informa N2: el programa completo (driver + rutina + impresión).
  rutina   la llamada, desde la entrada de la rutina hasta la vuelta al driver, medida con
           medicion.VentanaLlamada. Es el número comparable con E10 y S1.
Son cantidades de instrucciones, no tiempos ni ciclos.

Variante de g21
---------------
seleccionar_variante_g21() compara N-F y N-D con la referencia LC-3 en los casos indicados y
devuelve las variantes equivalentes en TODOS. La elegida es N-D (optimizada) solo si es
equivalente en todos los casos; si no, N-F si lo es; si ninguna lo es, ninguna.

Ejecutar desde la raíz del proyecto (imprime; no escribe archivos):

    LC3_BENCHMARK_DIR=/ruta/al/benchmark python3 -B -m benchmark_nativo.piloto
    python3 -B -m benchmark_nativo.piloto --casos       # más casos (E10 C5 y S1)
"""

import os
import re
import sys
from dataclasses import dataclass
from typing import Dict, Optional, Sequence, Tuple

from benchmark_comparativo import exp_rapida, seno_taylor
from benchmark_comparativo.medicion import (
    ProgramaLC3, ProgramaNativo, VentanaLlamada, medir_lc3, medir_nativo,
)
from benchmark_nativo.arnes import Comparacion, construir_lc3, ejecutar_y_comparar
from benchmark_nativo.construir import Imagen, Modulo, construir, rutina

__all__ = [
    "CASOS_G21", "CASOS_G4", "OPERACIONES", "Operacion", "ResultadoCaso",
    "carpeta_benchmark", "ejecutar_caso", "fuente_driver_lc3", "fuente_driver_nativo",
    "imagen_nativa", "operandos_del_menu", "programa_lc3", "salida_esperada",
    "seleccionar_variante_g21",
]

M16 = 0xFFFF
CARPETA_PREDETERMINADA = "/home/gregor/Escritorio/benchmark_actual"
MAX_INSTRUCCIONES = 2_000_000
RAIZ_LC3 = "piloto"
PILA_NATIVA = 0xFE00              # tope de la zona de pila predeterminada de N1
GLOBAL_RUTINA = "RUTINA"          # nombre global con el que el driver nativo importa la rutina
REGISTROS_PRESERVADOS = ("R1", "R2", "R3", "R4", "R5")


@dataclass(frozen=True)
class Operacion:
    """Una operación del recorrido automático.

    indice     número de operación en el menú (bloque programa_del_menu_completo)
    modulo     módulo LC-3 original (lib/<modulo>.asm)
    etiqueta   rutina llamada por el menú
    variantes  nombre de variante nativa -> función que devuelve el texto del módulo nativo
    """
    clave: str
    indice: int
    modulo: str
    etiqueta: str
    variantes: Dict[str, object]


def _rutina_e10():
    with open(exp_rapida.RUTINAS["nativa"], encoding="utf-8") as handle:
        return handle.read()


OPERACIONES = {
    "g4": Operacion("g4", 12, "g4_potencia", "EXP_RAPIDA", {"E10": _rutina_e10}),
    "g21": Operacion("g21", 2, "g21_senotaylor_subrutina", "CALCULAR_SENO",
                     {"N-F": seno_taylor.rutina_nf, "N-D": seno_taylor.rutina_nd}),
}

# Casos existentes (además del caso del menú): C5 de g4 (los de benchmark_lc3 y E10) y los
# ángulos que S1 contrasta con el original, más dos entradas inválidas de S1.
CASOS_G4 = tuple((b & M16, e & M16) for b, e in exp_rapida.C5)
CASOS_G21 = tuple((a, 0) for a in seno_taylor.CASOS_ORIGINAL) + ((3601, 0), (0xFFFF, 0))


# ======================================================================
# Benchmark original (solo lectura)
# ======================================================================
def carpeta_benchmark() -> Optional[str]:
    """Carpeta de la copia local del benchmark (LC3_BENCHMARK_DIR), o None si no está."""
    base = os.environ.get("LC3_BENCHMARK_DIR", CARPETA_PREDETERMINADA)
    ok = all(os.path.isfile(os.path.join(base, "lib", op.modulo + ".asm"))
             for op in OPERACIONES.values())
    return base if ok and os.path.isfile(os.path.join(base, "main_grupo27.asm")) else None


def _valor_fill(texto: str) -> int:
    texto = texto.strip()
    if texto[0] in "#":
        return int(texto[1:]) & M16
    if texto[0] in "xX":
        return int(texto[1:], 16) & M16
    return int(texto) & M16


def operandos_del_menu(indice: int, carpeta: str) -> Tuple[int, int]:
    """(a, b) de la operación `indice` en programa_del_menu_completo de main_grupo27.asm.

    El bloque es: modo verboso y, por operación, cinco .FILL (índice, a, b, resultado,
    resultado). Lanza ValueError si la operación no está o el bloque no tiene esa forma.
    """
    with open(os.path.join(carpeta, "main_grupo27.asm"), encoding="utf-8-sig") as handle:
        lineas = handle.read().splitlines()
    inicio = [n for n, l in enumerate(lineas) if l.split(";")[0].strip()
              == "programa_del_menu_completo"]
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
    grupos = valores[1:]
    for n in range(0, len(grupos) - 4, 5):
        if grupos[n] == indice:
            return grupos[n + 1], grupos[n + 2]
    raise ValueError(f"la operación {indice} no está en programa_del_menu_completo")


# ======================================================================
# Drivers
# ======================================================================
def salida_esperada(r0: int, r1: int) -> bytes:
    """Lo que imprimen los drivers para R0 y R1 al volver de la rutina."""
    return f"R0=x{r0 & M16:04X} R1=x{r1 & M16:04X}\n".encode("ascii")


def fuente_driver_lc3(operacion: Operacion, r0: int, r1: int) -> str:
    """Driver LC-3: R0, R1 = entrada; LD R5 / JSRR R5 a la rutina original (como el menú usa
    JSRR); guarda R0 y R1 e imprime "R0=xHHHH R1=xHHHH\\n"."""
    externo = f"{operacion.modulo}-{operacion.etiqueta}"
    return f"""\
.EXTERNAL {externo}
        .ORIG x3000
        LD R0, PIL_A
        LD R1, PIL_B
        LD R5, PIL_P_RUTINA
        JSRR R5
        ST R0, PIL_RES0
        ST R1, PIL_RES1
        LEA R0, PIL_TXT_R0
        PUTS
        LD R0, PIL_RES0
        JSR PIL_HEX
        LEA R0, PIL_TXT_R1
        PUTS
        LD R0, PIL_RES1
        JSR PIL_HEX
        LD R0, PIL_NL
        OUT
        HALT
; PIL_HEX: imprime R0 con 4 dígitos hexadecimales. Destruye R0-R4.
PIL_HEX ST R7, PIL_R7
        ADD R1, R0, #0
        AND R4, R4, #0
        ADD R4, R4, #4
PIL_DIG AND R3, R3, #0
        AND R2, R2, #0
        ADD R2, R2, #4
PIL_BIT ADD R3, R3, R3
        ADD R1, R1, #0
        BRzp PIL_CERO
        ADD R3, R3, #1
PIL_CERO ADD R1, R1, R1
        ADD R2, R2, #-1
        BRp PIL_BIT
        ADD R0, R3, #-10
        BRzp PIL_LETRA
        LD R0, PIL_ASCII_0
        ADD R0, R0, R3
        BR PIL_SALE
PIL_LETRA LD R2, PIL_ASCII_A
        ADD R0, R0, R2
PIL_SALE OUT
        ADD R4, R4, #-1
        BRp PIL_DIG
        LD R7, PIL_R7
        RET
PIL_A   .FILL x{r0 & M16:04X}
PIL_B   .FILL x{r1 & M16:04X}
PIL_RES0 .FILL #0
PIL_RES1 .FILL #0
PIL_R7  .FILL #0
PIL_P_RUTINA .FILL {externo}
PIL_ASCII_0 .FILL #48
PIL_ASCII_A .FILL #65
PIL_NL  .FILL x000A
PIL_TXT_R0 .STRINGZ "R0=x"
PIL_TXT_R1 .STRINGZ " R1=x"
        .END
"""


def fuente_driver_nativo(r0: int, r1: int) -> str:
    """Módulo driver nativo (sin .ORIG; lo ubica el constructor de N1): R6 = xFE00 (pila de la
    ABI de N1), R0, R1 = entrada; LEA/LDW R5 + JSRR R5 a la rutina; guarda R0 y R1 e imprime
    "R0=xHHHH R1=xHHHH\\n"."""
    return f"""\
.EXTERNAL {GLOBAL_RUTINA}
    LEA R2, PIL_DATOS
    LDW R6, R2, #0
    LDW R0, R2, #2
    LDW R1, R2, #4
    LEA R5, PIL_P_RUTINA
    LDW R5, R5, #0
    JSRR R5
    LEA R2, PIL_RES
    STW R0, R2, #0
    STW R1, R2, #2
    LEA R0, PIL_TXT_R0
    TRAP x22
    LEA R2, PIL_RES
    LDW R0, R2, #0
    JSR PIL_HEX
    LEA R0, PIL_TXT_R1
    TRAP x22
    LEA R2, PIL_RES
    LDW R0, R2, #2
    JSR PIL_HEX
    LEA R0, PIL_NL
    LDW R0, R0, #0
    TRAP x21
    HALT
PIL_DATOS:
    .FILL x{PILA_NATIVA:04X}
    .FILL x{r0 & M16:04X}
    .FILL x{r1 & M16:04X}
PIL_RES:
    .FILL #0
    .FILL #0
PIL_P_RUTINA:
    .FILL {GLOBAL_RUTINA}
PIL_NL:
    .FILL x000A
PIL_TXT_R0:
    .STRINGZ "R0=x"
PIL_TXT_R1:
    .STRINGZ " R1=x"
    .FILL #0
; PIL_HEX: imprime R0 con 4 dígitos hexadecimales. Destruye R0-R4; R7 en la pila.
PIL_HEX:
    ADD R6, R6, #-2
    STW R7, R6, #0
    ADD R1, R0, #0
    AND R4, R4, #0
    ADD R4, R4, #4
PIL_DIG:
    SHR R3, R1, #12
    SHL R1, R1, #4
    ADD R0, R3, #-8
    ADD R0, R0, #-2
    BRzp PIL_LETRA
    LEA R2, PIL_ASCII_0
    LDW R2, R2, #0
    ADD R0, R3, R2
    BR PIL_SALE
PIL_LETRA:
    LEA R2, PIL_ASCII_A
    LDW R2, R2, #0
    ADD R0, R0, R2
PIL_SALE:
    TRAP x21
    ADD R4, R4, #-1
    BRp PIL_DIG
    LDW R7, R6, #0
    ADD R6, R6, #2
    JMP R7
PIL_ASCII_0:
    .FILL #48
PIL_ASCII_A:
    .FILL #65
"""


# ======================================================================
# Construcción
# ======================================================================
def programa_lc3(operacion: Operacion, r0: int, r1: int, carpeta: str):
    """LinkedImage del driver LC-3 enlazado con el módulo original desde <carpeta>/lib."""
    return construir_lc3(fuente_driver_lc3(operacion, r0, r1),
                         carpetas_biblioteca=(os.path.join(carpeta, "lib"),),
                         nombre_raiz=RAIZ_LC3)


def imagen_nativa(operacion: Operacion, variante: str, r0: int, r1: int) -> Imagen:
    """Imagen de N1: driver + rutina nativa (sin modificar), exportada con la ABI de N1."""
    texto = operacion.variantes[variante]()
    exporta = {GLOBAL_RUTINA: rutina(operacion.etiqueta, preserva=REGISTROS_PRESERVADOS,
                                     destruye=("R0",))}
    return construir([Modulo("driver", fuente_driver_nativo(r0, r1)),
                      Modulo(f"{operacion.clave}_{variante}", texto, exporta=exporta)])


# ======================================================================
# Ejecución de un caso
# ======================================================================
def _oraculo(operacion: Operacion, r0: int, r1: int) -> int:
    """R0 del oráculo existente: exp_rapida.oraculo (E10) o seno_taylor.modelo_aritmetico (S1)."""
    if operacion.clave == "g4":
        return exp_rapida.oraculo(exp_rapida.s16(r0), exp_rapida.s16(r1))
    return seno_taylor.modelo_aritmetico(r0)["R0"]


@dataclass(frozen=True)
class ResultadoCaso:
    """Resultado de un caso.

    comparacion          Comparacion de N2 (programa completo)
    rutina_lc3/nativa    instrucciones de la llamada a la rutina (VentanaLlamada)
    llamadas_lc3/nativa  veces que se entró a la rutina (debe ser 1)
    oraculo              R0 esperado según el oráculo existente
    """
    operacion: str
    variante: str
    r0: int
    r1: int
    comparacion: Comparacion
    rutina_lc3: int
    rutina_nativa: int
    llamadas_lc3: int
    llamadas_nativa: int
    total_medicion_lc3: int
    total_medicion_nativa: int
    oraculo: int

    @property
    def coinciden(self) -> bool:
        return self.comparacion.coinciden

    @property
    def coincide_con_oraculo(self) -> bool:
        esperado = salida_esperada(self.oraculo, self.r1)
        return (self.comparacion.lc3.salida == esperado
                and self.comparacion.nativa.salida == esperado)

    @property
    def mediciones_consistentes(self) -> bool:
        """La medición del programa completo coincide con el contador de N2 y hubo una llamada."""
        c = self.comparacion
        return (self.total_medicion_lc3 == c.lc3.instrucciones
                and self.total_medicion_nativa == c.nativa.instrucciones
                and self.llamadas_lc3 == 1 and self.llamadas_nativa == 1)

    @property
    def equivalente(self) -> bool:
        return self.coinciden and self.coincide_con_oraculo and self.mediciones_consistentes

    def describir(self) -> str:
        c = self.comparacion
        partes = [f"{self.operacion} {self.variante} R0=x{self.r0:04X} R1=x{self.r1:04X}: "
                  f"{'COINCIDEN' if self.coinciden else 'NO COINCIDEN'}",
                  f"oráculo x{self.oraculo:04X} "
                  f"{'OK' if self.coincide_con_oraculo else 'DISTINTO'}",
                  f"rutina LC-3 {self.rutina_lc3} / nativa {self.rutina_nativa}",
                  f"total LC-3 {c.lc3.instrucciones} / nativa {c.nativa.instrucciones}"]
        if not self.coinciden:
            partes.append("; ".join(c.motivos))
        if not self.mediciones_consistentes:
            partes.append("mediciones inconsistentes")
        return " | ".join(partes)


def ejecutar_caso(clave: str, variante: str, r0: int, r1: int, carpeta: str,
                  max_instrucciones: int = MAX_INSTRUCCIONES) -> ResultadoCaso:
    """Construye la referencia LC-3 y la versión nativa, las ejecuta y las compara."""
    operacion = OPERACIONES[clave]
    r0, r1 = r0 & M16, r1 & M16
    lc3 = programa_lc3(operacion, r0, r1, carpeta)
    nativa = imagen_nativa(operacion, variante, r0, r1)
    comparacion = ejecutar_y_comparar(lc3, nativa, max_instrucciones=max_instrucciones)

    entrada_lc3 = lc3.address_of(operacion.modulo, operacion.etiqueta)
    m_lc3 = medir_lc3(ProgramaLC3(lc3, RAIZ_LC3), VentanaLlamada(entrada_lc3),
                      max_pasos=max_instrucciones)
    entrada_nativa = nativa.exportados[GLOBAL_RUTINA]
    m_nat = medir_nativo(ProgramaNativo(nativa.origen, bytes(nativa.datos), {}),
                         VentanaLlamada(entrada_nativa), max_pasos=max_instrucciones)
    return ResultadoCaso(
        operacion=clave, variante=variante, r0=r0, r1=r1, comparacion=comparacion,
        rutina_lc3=m_lc3.dentro.instrucciones, rutina_nativa=m_nat.dentro.instrucciones,
        llamadas_lc3=m_lc3.llamadas, llamadas_nativa=m_nat.llamadas,
        total_medicion_lc3=m_lc3.total.instrucciones,
        total_medicion_nativa=m_nat.total.instrucciones, oraculo=_oraculo(operacion, r0, r1))


def seleccionar_variante_g21(casos: Sequence[Tuple[int, int]], carpeta: str
                             ) -> Tuple[Optional[str], Dict[str, Tuple[ResultadoCaso, ...]]]:
    """Compara N-F y N-D con la referencia LC-3 en `casos`.

    Devuelve (elegida, resultados por variante). Elegida: N-D si es equivalente en todos los
    casos, si no N-F si lo es, si no None.
    """
    resultados = {v: tuple(ejecutar_caso("g21", v, r0, r1, carpeta) for r0, r1 in casos)
                  for v in ("N-F", "N-D")}
    equivalentes = [v for v, rs in resultados.items() if all(r.equivalente for r in rs)]
    elegida = "N-D" if "N-D" in equivalentes else ("N-F" if "N-F" in equivalentes else None)
    return elegida, resultados


# ======================================================================
# Programa
# ======================================================================
def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    carpeta = carpeta_benchmark()
    if carpeta is None:
        print("No se encontró la copia del benchmark (LC3_BENCHMARK_DIR).", file=sys.stderr)
        return 2
    mas = "--casos" in argv
    fallas = 0

    print("Piloto N3: g4 EXP_RAPIDA y g21 Seno Taylor (instrucciones, no tiempos ni ciclos)\n")
    casos_g4 = [operandos_del_menu(OPERACIONES["g4"].indice, carpeta)]
    if mas:
        casos_g4 += [c for c in CASOS_G4 if c not in casos_g4]
    for r0, r1 in casos_g4:
        r = ejecutar_caso("g4", "E10", r0, r1, carpeta)
        fallas += not r.equivalente
        print(r.describir())

    casos_g21 = [operandos_del_menu(OPERACIONES["g21"].indice, carpeta)]
    if mas:
        casos_g21 += [c for c in CASOS_G21 if c not in casos_g21]
    elegida, resultados = seleccionar_variante_g21(casos_g21, carpeta)
    for variante, rs in resultados.items():
        for r in rs:
            print(r.describir())
    equivalentes = [v for v, rs in resultados.items() if all(r.equivalente for r in rs)]
    print(f"\nVariante g21 elegida: {elegida or 'ninguna'} (equivalentes: {equivalentes})")
    fallas += elegida is None
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
