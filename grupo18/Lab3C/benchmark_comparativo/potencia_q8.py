"""
potencia_q8.py - E11: POTENCIA Q7.8 por multiplicaciones sucesivas (g5 Mul_Sucesiva_POW).

Ejecutar desde la raíz del proyecto (imprime las tablas; no escribe archivos):

    python3 -B -m benchmark_comparativo.potencia_q8            # resumen
    python3 -B -m benchmark_comparativo.potencia_q8 --detalle  # + todas las ejecuciones

Pregunta de la etapa: ¿cuánto cuesta acceder a datos estáticos dentro de un bucle caliente
(la carga de -256 en la fase 2 de MULT) y cuánto de ese costo se evita trasladando los datos
al marco de pila? Tres implementaciones propias con el MISMO algoritmo (incluidas las
separaciones en base 256 por restas):

    LC-3       fiel al original: LD/ST relativos al PC.
    nativa A   datos estáticos con LEA + LDW/STW (no reentrante, como el original).
    nativa B   variables y constantes en el marco, LDW/STW relativos a R6 (reentrante).

Contratos (programas/*/potencia_q8*.asm; ver sus encabezados)
-------------------------------------------------------------
  POTENCIA: R0 = A (Q7.8), R1 = B (entero). B < 0 -> x8000 (error de entrada). B = 0: A = 0
  -> x8000, si no x0100 (incluido A = x8000). B >= 1: A = 0 -> 0; A = x8000 -> x8000; si no
  r = A y B - 1 veces r = MULT(r, A), cortando en el primer x8000. Dominio: 0 <= B <= 32767.
  Preserva R1-R6; R7 al salir = la dirección de retorno; NZP fuera del contrato.
  MULT (auxiliar): x8000 si un operando es x8000; si no q = floor(|a||b|/256), x8000 si
  q >= 32768, si no +-q (negativo si exactamente un operando es negativo). Preserva R1-R6.

Ejecuciones (medicion.py no se modifica)
-----------------------------------------
  Todos los casos, las tres implementaciones:
    A   VentanaLlamada(entrada): total; R0-R6.
    B   igual, y después copia R7 a R1: retorno. Mismos conteos que A.
    mu  VentanaRangos(MULT): instrucciones de MULT (POTENCIA = total - MULT).
    M   memoria, sin medir: todas las escrituras, comparadas con el modelo (marcos anidados,
        datos estáticos de LC-3 y A, ninguna escritura estática en B).
  Subconjunto detallado (SUBCONJUNTO, fijado por una regla antes de medir), además:
    bl  una ventana por bloque (deben sumar el total y coincidir con el modelo);
    da  una ventana con las instrucciones que acceden a datos y constantes.

Referencia del original (nivel 3, aparte): g5_Mul_Sucesiva_POW.asm enlazado tal cual desde
LC3_BENCHMARK_DIR, llamado con LD R5 / JSRR R5; R7 y la memoria no se verifican.
"""

import io
import os
import random
import sys
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List

from benchmark_comparativo.medicion import (
    Contadores, VentanaLlamada, VentanaRangos, construir_lc3, construir_nativo,
    medir_lc3, medir_nativo,
)

AQUI = os.path.dirname(os.path.abspath(__file__))
IMPLS = ("LC-3", "nativa A", "nativa B")
RUTINAS = {
    "LC-3": os.path.join(AQUI, "programas", "lc3", "potencia_q8.asm"),
    "nativa A": os.path.join(AQUI, "programas", "nativo", "potencia_q8.asm"),
    "nativa B": os.path.join(AQUI, "programas", "nativo", "potencia_q8_marco.asm"),
}
W = 0xFFFF
ERROR = 0x8000
UNO = 0x0100
MAX_PASOS = 400_000
PILA = 0x6000
CENTINELAS = {2: 0x2B2B, 3: 0x3C3C, 4: 0x4D4D, 5: 0x5E5E}
RETORNO = "PQ_DRV_RETORNO"
ENTRADAS = {"potencia": "POTENCIA", "mult": "PQ_MULT"}


def familia(impl):
    return "LC-3" if impl == "LC-3" else "nativa"


def paso(impl):
    return 1 if impl == "LC-3" else 2


def s16(v):
    v &= W
    return v - 0x10000 if v & 0x8000 else v


def validar(a, b):
    if not (isinstance(a, int) and not isinstance(a, bool) and 0 <= a <= W):
        raise ValueError(f"A = {a!r} no es una palabra de 16 bits")
    if not (isinstance(b, int) and not isinstance(b, bool) and -32768 <= b <= 32767):
        raise ValueError(f"B = {b!r} no es un entero de 16 bits con signo")


# ======================================================================
# Oráculos: aritmética entera, sin separaciones en base 256 ni bucles de sumas
# ======================================================================
def mult_oraculo(a, b):
    """Contrato de MULT (Q7.8, truncamiento hacia cero, x8000 = error)."""
    sa, sb = s16(a), s16(b)
    if sa == -32768 or sb == -32768:
        return ERROR
    q = abs(sa) * abs(sb) // 256
    if q >= 32768:
        return ERROR
    return (-q if (sa < 0) != (sb < 0) else q) & W


def oraculo(a, b):
    """Contrato de POTENCIA: (R0, llamadas a MULT, llamada en la que se cortó o None)."""
    validar(a, b)
    if b < 0:
        return ERROR, 0, None
    if b == 0:
        return (ERROR if a == 0 else UNO), 0, None
    if a == 0:
        return 0, 0, None
    if b == 1:
        return a, 0, None
    r = a
    for k in range(1, b):
        r = mult_oraculo(r, a)
        if r == ERROR:
            return ERROR, k, k
    return r, b - 1, None


# ======================================================================
# Modelo paso a paso (transliteración del control de las rutinas): conteo por bloque,
# accesos a datos, valores en los marcos; mutaciones opcionales. NO es el oráculo.
# ======================================================================
# Instrucciones de cada tramo que cambian entre implementaciones.
TRAMOS = {
    #                 LC-3  A  B
    "pot_p":          (5, 5, 6),     # ADD R6 + STR/STW x4
    "pot_k":          (0, 0, 4),     # copia de x8000 en el marco
    "pot_uno":        (2, 3, 4),     # x0100 y BRnzp
    "pot_chk":        (3, 4, 3),     # x8000, ADD, BRz tras cada MULT
    "pot_err":        (1, 2, 1),
    "pot_fin":        (6, 7, 7),
    "m_p":            (6, 7, 7),
    "m_k":            (0, 0, 4),     # copia de -256 en el marco
    "m_sgnset":       (1, 2, 1),
    "m_k256":         (1, 2, 1),     # carga de -256 antes de cada separación
    "m_bfst":         (1, 2, 1),
    "m_bfld":         (1, 2, 1),
    "m_neg":          (1, 2, 1),     # carga de -256 DENTRO de la fase 2
    "m_sgnld":        (1, 2, 1),
    "m_desb":         (1, 2, 3),
    "m_e":            (7, 8, 9),
}
# Cuántas de esas instrucciones son accesos a datos o constantes (ventana "da").
DATOS = {
    "pot_k": (0, 0, 4), "pot_uno": (1, 2, 3), "pot_chk": (1, 2, 1), "pot_err": (1, 2, 1),
    "m_k": (0, 0, 4), "m_sgnset": (1, 2, 1), "m_k256": (1, 2, 1), "m_bfst": (1, 2, 1),
    "m_bfld": (1, 2, 1), "m_neg": (1, 2, 1), "m_sgnld": (1, 2, 1), "m_desb": (1, 2, 3),
}
MUTACIONES = ("acarreo", "sin_corte", "signo", "sin_r7", "offset", "carga_fase2")


def _t(impl, nombre):
    return TRAMOS[nombre][IMPLS.index(impl)]


def _d(impl, nombre):
    return DATOS.get(nombre, (0, 0, 0))[IMPLS.index(impl)]


class _Cuenta:
    def __init__(self, impl):
        self.impl = impl
        self.bloques = Counter()
        self.datos = 0

    def add(self, bloque, n):
        self.bloques[bloque] += n

    def tramo(self, bloque, nombre):
        self.bloques[bloque] += _t(self.impl, nombre)
        self.datos += _d(self.impl, nombre)


def modelo_mult(impl, a, b, cuenta=None, mut=None):
    """Transliteración de MULT. Devuelve (R0, escribió SGN/BF?, SGN, BF)."""
    c = cuenta or _Cuenta(impl)
    c.tramo("PM_P", "m_p")
    c.tramo("PM_K", "m_k")
    c.add("PM_SGN", 2 + 1 + 2)              # copias, AND R5, ADD/BRzp de a
    r1, r2, neg = a & W, b & W, 0
    if s16(r1) < 0:
        r1 = (-r1) & W
        c.add("PM_SGN", 3)
        if s16(r1) < 0:
            c.tramo("PM_DESB", "m_desb")
            c.tramo("PM_E", "m_e")
            return ERROR, False, None, None
        neg += 1
        c.add("PM_SGN", 1)
    c.add("PM_SGN", 2)
    if s16(r2) < 0:
        r2 = (-r2) & W
        c.add("PM_SGN", 3)
        if s16(r2) < 0:
            c.tramo("PM_DESB", "m_desb")
            c.tramo("PM_E", "m_e")
            return ERROR, False, None, None
        neg += 1
        c.add("PM_SGN", 1)
    c.add("PM_SGN", 3)
    sgn = 1 if neg == 1 and mut != "signo" else 0
    c.add("PM_SGN", sgn)                   # ADD R0, R0, #1 (lo quita la mutación "signo")
    c.tramo("PM_SGN", "m_sgnset")
    bi, bf = r2 >> 8, r2 & 0xFF
    c.add("PM_DIVB", 2)
    c.tramo("PM_DIVB", "m_k256")
    c.add("PM_DIVB", 5 * bi + 2)
    c.tramo("PM_DIVB", "m_bfst")
    c.add("PM_F1", 3)
    r0 = 0
    for _ in range(bi):
        r0 = (r0 + r1) & W
        c.add("PM_F1", 2)
        if s16(r0) < 0:
            c.tramo("PM_DESB", "m_desb")
            c.tramo("PM_E", "m_e")
            return ERROR, True, sgn, bf
        c.add("PM_F1", 2)
    ai, af = r1 >> 8, r1 & 0xFF
    c.add("PM_DIVA", 2)
    c.tramo("PM_DIVA", "m_k256")
    c.add("PM_DIVA", 5 * ai + 2)
    c.add("PM_F2", 1)
    c.tramo("PM_F2", "m_bfld")
    c.add("PM_F2", 1)
    frac = 0
    k = bf if mut == "carga_fase2" else -256
    for _ in range(bf):
        r0 = (r0 + ai) & W
        c.add("PM_F2", 2)
        if s16(r0) < 0:
            c.tramo("PM_DESB", "m_desb")
            c.tramo("PM_E", "m_e")
            return ERROR, True, sgn, bf
        frac = (frac + af) & W
        c.add("PM_F2", 1)
        c.tramo("PM_F2", "m_neg")
        c.add("PM_F2", 2)
        if s16(frac + k) >= 0:
            frac = (frac + k) & W
            if mut != "acarreo":
                r0 = (r0 + 1) & W
            c.add("PM_F2", 2 if mut == "acarreo" else 3)
            if s16(r0) < 0:
                c.tramo("PM_DESB", "m_desb")
                c.tramo("PM_E", "m_e")
                return ERROR, True, sgn, bf
        c.add("PM_F2", 2)
    c.tramo("PM_FINM", "m_sgnld")
    c.add("PM_FINM", 1)
    if sgn:
        r0 = (-r0) & W
        c.add("PM_FINM", 3)
    c.tramo("PM_E", "m_e")
    return r0, True, sgn, bf


@dataclass
class Modelo:
    r0: int
    bloques: Counter
    datos: int
    llamadas: list = field(default_factory=list)   # (r0 de entrada, R2 al llamar, R3 al llamar)
    estaticos: dict = field(default_factory=dict)  # {"SGN": v, "BF": v} últimos escritos

    @property
    def total(self):
        return sum(self.bloques.values())

    @property
    def mult(self):
        return sum(v for k, v in self.bloques.items() if k.startswith("PM_"))


def modelo(impl, a, b, mut=None):
    """Transliteración de POTENCIA (y de cada MULT)."""
    validar(a, b)
    if mut not in (None,) + MUTACIONES:
        raise ValueError(mut)
    c = _Cuenta(impl)
    c.tramo("PQ_P", "pot_p")
    c.tramo("PQ_K", "pot_k")
    m = Modelo(0, c.bloques, 0)
    r2 = ERROR if impl == "nativa B" else CENTINELAS[2]     # B arma x8000 en R2
    c.add("PQ_CASOS", 4)
    if b < 0:
        c.tramo("PQ_ERR", "pot_err")
        r0 = ERROR
    else:
        c.add("PQ_CASOS", 1)
        if b == 0:
            c.add("PQ_CASOS", 2)
            if a == 0:
                c.tramo("PQ_ERR", "pot_err")
                r0 = ERROR
            else:
                c.tramo("PQ_CASOS", "pot_uno")
                r0 = UNO
        else:
            c.add("PQ_CASOS", 2)
            r0 = a
            if a != 0:
                c.add("PQ_CASOS", 2)
                r3 = b - 1
                if r3 > 0:
                    while True:
                        m.llamadas.append((r0, r2, r3))
                        c.add("PQ_BUC", 1)
                        r0, escribio, sgn, bf = modelo_mult(impl, r0, a, c, mut)
                        if escribio:
                            m.estaticos = {"SGN": sgn, "BF": bf}
                        c.tramo("PQ_BUC", "pot_chk")
                        r2 = (r0 + ERROR) & W
                        if r0 == ERROR and mut != "sin_corte":
                            break
                        c.add("PQ_BUC", 2)
                        r3 -= 1
                        if r3 <= 0:
                            c.add("PQ_BUC", 1)
                            break
    c.tramo("PQ_FIN", "pot_fin")
    m.r0, m.datos = r0, c.datos
    return m


def modelo_directo(impl, a, b):
    """MULT llamada directamente por el driver."""
    c = _Cuenta(impl)
    r0, escribio, sgn, bf = modelo_mult(impl, a, b, c)
    return Modelo(r0, c.bloques, c.datos, [], ({"SGN": sgn, "BF": bf} if escribio else {}))


# ----------------------------------------------------------------------
# Fórmulas cerradas (LC-3) y estimaciones nativas de la inspección
# ----------------------------------------------------------------------
def mult_formula_lc3(a, b):
    """MULT sin error: 43 + 4na + 4nb + 4s + 9BI + 5AI + 8BF + 3C (None si hay error)."""
    if mult_oraculo(a, b) == ERROR:
        return None
    sa, sb = s16(a), s16(b)
    na, nb = int(sa < 0), int(sb < 0)
    bi, bf, ai, af = abs(sb) >> 8, abs(sb) & 0xFF, abs(sa) >> 8, abs(sa) & 0xFF
    return 43 + 4 * na + 4 * nb + 4 * int(na != nb) + 9 * bi + 5 * ai + 8 * bf + 3 * (bf * af // 256)


def potencia_formula_lc3(a, b):
    """POTENCIA LC-3: 16 (B<0); 19/20 (B=0); 18 (A=0); 20 (B=1); 21 + sum(M+6) sin error;
    24 + sum_{k<j}(M_k+6) + M_j con corte en la llamada j (M_j por el modelo paso a paso)."""
    if b < 0:
        return 16
    if b == 0:
        return 19 if a == 0 else 20
    if a == 0:
        return 18
    if b == 1:
        return 20
    r, t = a, 0
    for k in range(1, b):
        nr = mult_oraculo(r, a)
        if nr == ERROR:
            mj = sum(modelo_directo("LC-3", r, a).bloques.values())
            return 24 + t + mj
        t += mult_formula_lc3(r, a) + 6
        r = nr
    return 21 + t


def estimacion_nativa(impl, a, b):
    """Estimación de la inspección para casos SIN corte y B >= 2:
    A: LC-3 + 1 + (B-1)(9 + BF);  B: LC-3 + 6 + 7(B-1). None si no aplica."""
    r0, llamadas, corte = oraculo(a, b)
    if corte is not None or llamadas == 0:
        return None
    lc3 = potencia_formula_lc3(a, b)
    bf = abs(s16(a)) & 0xFF
    if impl == "nativa A":
        return lc3 + 1 + llamadas * (9 + bf)
    return lc3 + 6 + 7 * llamadas


# ======================================================================
# Casos (mismos para las tres implementaciones)
# ======================================================================
def neg(v):
    return (-v) & W


SEMILLA = 2026
C5 = ((0x0200, 3), (0x0180, 2), (0xFE00, 5), (0x0300, 0), (0x0000, 0), (0x0200, -1),
      (0x0000, 5), (0x1000, 2))
_BASES = (0x100, 0x200, 0x300, 0xB00, 0x80, 0xC0, 0x180, 0x1, 0x101, 0xFF)
BASES_GRILLA = tuple(x for v in _BASES for x in (v, neg(v))) + (0x7FFF, 0x8001, 0x8000, 0x0000)
EXP_GRILLA = (0, 1, 2, 3, 5, 8)
BASES_TRUNC = (0x11A, 0xE6, neg(0x11A), 0x155, neg(0xAB), 0x101)


def base_minima_que_desborda(llamadas):
    """Menor base positiva >= x0100 cuya potencia B = llamadas + 1 desborda."""
    return next(x for x in range(0x100, 0x7FFF) if oraculo(x, llamadas + 1)[0] == ERROR)


def _generar():
    usados = set(C5)
    grupos = {"c5": C5}

    def agregar(nombre, candidatos):
        g = []
        for c in candidatos:
            if c not in usados:
                usados.add(c)
                g.append(c)
        grupos[nombre] = tuple(g)

    agregar("grilla", [(a, b) for a in BASES_GRILLA for b in EXP_GRILLA])
    agregar("truncamiento", [(a, b) for a in BASES_TRUNC for b in (2, 3, 4, 6)])
    minimas = [base_minima_que_desborda(j) for j in range(1, 8)]
    agregar("desborde", [c for j, a in enumerate(minimas, 1)
                         for c in ((a, j + 1), (neg(a), j + 1), (a - 1, j + 1))])
    agregar("error", [(0x0200, -32768)])
    agregar("largos", [(0x0100, 1000), (neg(0x0100), 999), (0x0080, 40), (0x0101, 200)])
    r = random.Random(SEMILLA)
    al = []
    while len(al) < 40:
        c = (r.randint(-0x300, 0x300) & W, r.randint(1, 8))
        if c not in usados:
            usados.add(c)
            al.append(c)
    grupos["aleatorios"] = tuple(al)
    agregar("corte", [(a, j + 3) for j, a in enumerate(minimas, 1)])
    return grupos


GRUPOS_DICT = _generar()
TITULOS = {
    "c5": "C5 (incluye el vector de C6)", "grilla": "Grilla 24 bases x B {0,1,2,3,5,8}",
    "truncamiento": "Truncamientos no exactos", "desborde": "Desborde en la llamada j = 1..7",
    "error": "Error de entrada (B = -32768)", "largos": "Largos (B <= 1000)",
    "aleatorios": f"Aleatorios (semilla {SEMILLA}, |A| <= 3.0, B 1..8)",
    "corte": "Corte temprano (desborde en j, B = j + 3)",
}
GRUPOS = tuple((k, TITULOS[k], v) for k, v in GRUPOS_DICT.items())
TODOS = tuple(c for _, _, casos in GRUPOS for c in casos)

# Subconjunto detallado, fijado por regla antes de medir (el mismo para las tres).
SUBCONJUNTO = tuple(dict.fromkeys(
    GRUPOS_DICT["c5"] + GRUPOS_DICT["grilla"][::6] + GRUPOS_DICT["truncamiento"][::3]
    + GRUPOS_DICT["desborde"][::3] + GRUPOS_DICT["error"] + GRUPOS_DICT["corte"]
    + GRUPOS_DICT["largos"][2:] + GRUPOS_DICT["aleatorios"][::5]))

# Batería auxiliar de MULT (reportada aparte).
MULT_DIRECTOS = (
    (0x8000, 0x0100), (0x0100, 0x8000), (0x8000, 0x8000), (0x8000, 0x0000), (0x0000, 0x8000),
    (neg(0x0180), neg(0x0200)), (0xFFFF, 0xFFFF), (neg(0x0101), neg(0x00FF)),
    (neg(0x0180), 0x0200), (0x0180, neg(0x0200)), (neg(0x0101), 0x0101),
    (0x0001, 0x00FF), (neg(0x0010), 0x000F), (0x00FF, neg(0x0001)),
    (0x7FFF, 0x0100), (neg(0x7FFF), 0x0100), (0x4000, 0x01FF),
    (0x4000, 0x0200), (neg(0x4000), 0x0200), (0x0B50, 0x0B50), (0x0B51, 0x0B51),
    (0x7FFF, 0x0200), (0x7FFF, 0x0180),
    (0x00FF, 0x00FF), (0x01FF, 0x01FF), (0x0180, 0x01FF), (0x0080, 0x00FF), (0x00FF, 0x7FFF),
)


# ======================================================================
# Fuentes en memoria
# ======================================================================
def _leer(ruta):
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


def rutina(impl):
    return _leer(RUTINAS[impl])


def entradas(a, b):
    return [a & W, b & W, CENTINELAS[2], CENTINELAS[3], CENTINELAS[4], CENTINELAS[5], PILA]


def fuente(impl, a, b, variante="A", destino="potencia"):
    if variante not in ("A", "B"):
        raise ValueError(variante)
    valores = entradas(a, b)
    entrada = ENTRADAS[destino]
    if familia(impl) == "LC-3":
        cargas = "\n".join(f"        LD R{r}, PQ_DRV_R{r}" for r in range(7))
        fin = "        HALT" if variante == "A" else "        ADD R1, R7, #0\n        HALT"
        datos = "\n".join(f"PQ_DRV_R{r} .FILL x{v:04X}" for r, v in enumerate(valores))
        return (f"        .ORIG x3000\n{cargas}\n        JSR {entrada}\n{RETORNO}\n{fin}\n"
                f"{datos}\n{rutina(impl)}\n        .END\n")
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * r}" for r in range(7))
    fin = "    HALT" if variante == "A" else "    ADD R1, R7, #0\n    HALT"
    datos = "\n".join(f"    .FILL x{v:04X}" for v in valores)
    return (f".ORIG x3000\n    LEA R6, PQ_DRV_DATOS\n{cargas}\n    JSR {entrada}\n"
            f"{RETORNO}:\n{fin}\nPQ_DRV_DATOS:\n{datos}\n{rutina(impl)}\n.END\n")


def construir(impl, texto):
    return construir_lc3(texto) if familia(impl) == "LC-3" else construir_nativo(texto)


DRIVER = {
    ("LC-3", "A"): {"LD": 7, "JSR": 1, "TRAP": 1},
    ("LC-3", "B"): {"LD": 7, "JSR": 1, "ADD": 1, "TRAP": 1},
    ("nativa", "A"): {"LEA": 1, "LDW": 7, "JSR": 1, "HALT": 1},
    ("nativa", "B"): {"LEA": 1, "LDW": 7, "JSR": 1, "ADD": 1, "HALT": 1},
}

# Bloques: nombre -> rangos [(inicio, fin, incluye_fin)]; PQ_K y PM_K solo en B.
_COMUNES = (
    ("PQ_P", (("POTENCIA", "PQ_CASOS", False),)),
    ("PQ_CASOS", (("PQ_CASOS", "PQ_BUC", False),)),
    ("PQ_BUC", (("PQ_BUC", "PQ_ERR", False),)),
    ("PQ_ERR", (("PQ_ERR", "PQ_FIN", False),)),
    ("PQ_FIN", (("PQ_FIN", "PQ_RET", True),)),
    ("PM_P", (("PQ_MULT", "PM_SGN", False),)),
    ("PM_SGN", (("PM_SGN", "PM_DIVB", False),)),
    ("PM_DIVB", (("PM_DIVB", "PM_F1", False),)),
    ("PM_F1", (("PM_F1", "PM_DIVA", False),)),
    ("PM_DIVA", (("PM_DIVA", "PM_F2", False),)),
    ("PM_F2", (("PM_F2", "PM_FINM", False),)),
    ("PM_FINM", (("PM_FINM", "PM_DESB", False),)),
    ("PM_DESB", (("PM_DESB", "PM_E", False),)),
    ("PM_E", (("PM_E", "PM_RET", True),)),
)


def bloques_de(impl):
    b = dict(_COMUNES)
    if impl == "nativa A":
        b["PM_DIVB"] = (("PM_DIVB", "PM_DATOS", False), ("PM_FINB", "PM_F1", False))
    if impl == "nativa B":
        b["PQ_P"] = (("POTENCIA", "PQ_K", False),)
        b["PQ_K"] = (("PQ_K", "PQ_CASOS", False),)
        b["PM_P"] = (("PQ_MULT", "PM_K", False),)
        b["PM_K"] = (("PM_K", "PM_SGN", False),)
    return b


NOMBRES_BLOQUES = ("PQ_P", "PQ_K", "PQ_CASOS", "PQ_BUC", "PQ_ERR", "PQ_FIN", "PM_P", "PM_K",
                   "PM_SGN", "PM_DIVB", "PM_F1", "PM_DIVA", "PM_F2", "PM_FINM", "PM_DESB", "PM_E")


def rangos_bloques(impl, programa):
    d, p = programa.direccion, paso(impl)
    return {n: tuple((d(i), d(f) + (p if inc else 0)) for i, f, inc in rs)
            for n, rs in bloques_de(impl).items()}


def rango_mult(impl, programa):
    return (programa.direccion("PQ_MULT"), programa.direccion("PM_RET") + paso(impl))


def _decodificar(impl, programa, pc):
    if familia(impl) == "LC-3":
        from lc3.simulator.decoder import decode
        return decode(programa.image.word_at(pc))
    from simulator.decoder import decode
    k = pc - programa.origin
    return decode(int.from_bytes(programa.data[k:k + 2], "little"))


def direcciones_de_datos(impl, programa):
    """Instrucciones que acceden a datos o constantes (ventana "da")."""
    out = []
    rangos = rangos_bloques(impl, programa)
    ini_mult = programa.direccion("PQ_MULT")
    for nombre, rs in rangos.items():
        for i, f in rs:
            for pc in range(i, f, paso(impl)):
                d = _decodificar(impl, programa, pc)
                mn = d.mnemonic
                if impl == "LC-3":
                    dato = mn in ("LD", "ST")
                elif impl == "nativa A":
                    dato = mn == "LEA" or (mn in ("LDW", "STW") and d.base != 6)
                else:
                    datos_r6 = (10, 12, 14) if pc >= ini_mult else (8,)
                    dato = (nombre in ("PQ_K", "PM_K", "PM_DESB")
                            or (mn in ("LDW", "STW") and d.base == 6 and d.offset in datos_r6))
                if dato:
                    out.append(pc)
    if impl == "nativa B":                         # x0100 armado en el registro (3 instr.)
        u = programa.direccion("PQ_UNOK")
        out += [u, u + 2, u + 4]
    return sorted(set(out))


# ======================================================================
# Estáticas
# ======================================================================
def _contar_instrucciones(impl, texto):
    if familia(impl) == "LC-3":
        from lc3.assembler.lexer import lex
        from lc3.assembler.parser import Instruction, parse
        lineas, diag_lex = lex(texto)
        programa, diag_parse = parse(lineas)
        errores = [d for d in tuple(diag_lex) + tuple(diag_parse) if d.severity.name == "ERROR"]
        if errores:
            raise ValueError(f"fuente LC-3 no analizable: {errores}")
    else:
        from assembler.parser import Instruction, parse_program
        programa = parse_program(texto)
    return sum(isinstance(l.statement, Instruction) for l in programa.lines)


def estaticas(impl):
    return _contar_instrucciones(impl, ".ORIG x3000\n" + rutina(impl) + "\n.END\n")


def estaticas_por_bloque(impl):
    programa = construir(impl, fuente(impl, 0, 0))
    return {n: sum((f - i) // paso(impl) for i, f in rs)
            for n, rs in rangos_bloques(impl, programa).items()}


def tamano_ensamblado(impl):
    if familia(impl) == "LC-3":
        p = construir_lc3(".ORIG x3000\n" + rutina(impl) + "\n.END\n")
        return p.image.end - p.image.origin
    return len(construir_nativo(".ORIG x3000\n" + rutina(impl) + "\n.END\n").data)


# ======================================================================
# Memoria (fuera de la medición)
# ======================================================================
ETIQUETAS_ESTATICAS = {"SGN": "PM_SGNV", "BF": "PM_BFV"}


def marcos(impl):
    """(tamaño del marco de POTENCIA, tamaño del de MULT, unidad): palabras o bytes."""
    return {"LC-3": (4, 5, 1), "nativa A": (8, 10, 2), "nativa B": (10, 16, 2)}[impl]


def memoria_esperada(impl, programa, a, b, destino="potencia"):
    """{dirección de palabra: valor final} de TODAS las escrituras previstas."""
    tp, tm, u = marcos(impl)
    esp = {}

    def marco_mult(base, r1, r2, r3, est):
        for k, v in enumerate((r1, r2, r3, CENTINELAS[4], CENTINELAS[5])):
            esp[base + u * k] = v & W
        if impl == "nativa B":
            esp[base + 14] = 0xFF00
            if est:
                esp[base + 10], esp[base + 12] = est["SGN"], est["BF"]
        elif est:
            for k, et in ETIQUETAS_ESTATICAS.items():
                esp[programa.direccion(et)] = est[k]

    if destino == "mult":
        m = modelo_directo(impl, a, b)
        marco_mult(PILA - tm, b, CENTINELAS[2], CENTINELAS[3], m.estaticos)
        return esp
    m = modelo(impl, a, b)
    p0 = PILA - tp
    for k, v in enumerate((b & W, CENTINELAS[2], CENTINELAS[3], programa.direccion(RETORNO))):
        esp[p0 + u * k] = v
    if impl == "nativa B":
        esp[p0 + 8] = ERROR
    if m.llamadas:
        _, r2, r3 = m.llamadas[-1]
        marco_mult(p0 - tm, a, r2, r3, m.estaticos)
    return esp


def cpu_cargada(impl, programa):
    if familia(impl) == "LC-3":
        from lc3.simulator.runner import create_cpu
        return create_cpu(programa.image, input_text="")
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    cpu = CPU(io=ConsoleIO(io.StringIO(""), io.StringIO()))
    cpu.load_program(programa.data, programa.origin)
    return cpu


def verificar_memoria(impl, programa, a, b, destino="potencia", max_pasos=MAX_PASOS):
    cpu = cpu_cargada(impl, programa)
    mem = cpu.memory
    palabras, bytes_ = [], []
    if familia(impl) == "LC-3":
        ow = mem.write

        def write(address, value):
            palabras.append(address)
            return ow(address, value)
        mem.write = write
        leer = mem.read
    else:
        ow, ob = mem.write_word, mem.write_byte

        def write_word(address, value):
            palabras.append(address)
            return ow(address, value)

        def write_byte(address, value):
            bytes_.append(address)
            return ob(address, value)
        mem.write_word, mem.write_byte = write_word, write_byte
        leer = mem.read_word
    pasos = 0
    try:
        while not cpu.halted and pasos < max_pasos:
            cpu.step()
            pasos += 1
    except Exception as exc:
        return [f"error de ejecución: {type(exc).__name__}: {exc}"]
    if not cpu.halted:
        return [f"sin HALT tras {pasos} pasos"]
    esperado = memoria_esperada(impl, programa, a, b, destino)
    problemas = []
    if bytes_:
        problemas.append(f"escrituras de byte: {sorted(set(bytes_))}")
    if set(palabras) != set(esperado):
        problemas.append(f"escrituras: sobran {[hex(x) for x in sorted(set(palabras) - set(esperado))]}"
                         f", faltan {[hex(x) for x in sorted(set(esperado) - set(palabras))]}")
    for d, v in sorted(esperado.items()):
        if leer(d) != v:
            problemas.append(f"x{d:04X} = x{leer(d):04X}, esperado x{v:04X}")
    return problemas


# ======================================================================
# Medición
# ======================================================================
def _medir(impl):
    return medir_lc3 if familia(impl) == "LC-3" else medir_nativo


def sumar(contadores):
    total = Contadores()
    for c in contadores:
        total.instrucciones += c.instrucciones
        total.por_mnemonico.update(c.por_mnemonico)
        total.saltos_br += c.saltos_br
        total.saltos_br_tomados += c.saltos_br_tomados
        total.lecturas_datos += c.lecturas_datos
        total.escrituras_datos += c.escrituras_datos
        total.traps.update(c.traps)
    return total


@dataclass
class Resultado:
    impl: str
    caso: tuple
    destino: str
    esperado: int
    obtenido: int
    valido: bool
    motivos: List[str]
    medicion: object
    medicion_b: object = None
    mult: object = None                       # Contadores de la ventana de MULT
    bloques: Dict[str, Contadores] = field(default_factory=dict)
    datos: object = None                      # Contadores de la ventana de datos
    memoria: List[str] = field(default_factory=list)
    memoria_verificada: bool = False

    @property
    def dentro(self):
        return self.medicion.dentro

    @property
    def motivo(self):
        return "; ".join(self.motivos)


def medir(impl, a, b, destino="potencia", con_b=True, con_mult=True, bloques=False,
          memoria=True, max_pasos=MAX_PASOS):
    esperado = oraculo(a, b)[0] if destino == "potencia" else mult_oraculo(a, b)
    valores = entradas(a, b)
    medir_isa = _medir(impl)
    fam = familia(impl)
    entrada = ENTRADAS[destino]
    prog = construir(impl, fuente(impl, a, b, "A", destino))
    ma = medir_isa(prog, VentanaLlamada(prog.direccion(entrada)), max_pasos=max_pasos)
    motivos, ejecuciones, mb = [], [("A", ma)], None
    if con_b:
        prog_b = construir(impl, fuente(impl, a, b, "B", destino))
        mb = medir_isa(prog_b, VentanaLlamada(prog_b.direccion(entrada)), max_pasos=max_pasos)
        ejecuciones.append(("B", mb))
        if mb.registros[1] != prog_b.direccion(RETORNO):
            motivos.append(f"B: R7 al volver = x{mb.registros[1]:04X}")
        if mb.registros[0] != esperado:
            motivos.append("B: R0 distinto del oráculo")
        if ma.dentro.como_dict() != mb.dentro.como_dict():
            motivos.append("A y B difieren dentro de la ventana")
    for nombre, m in ejecuciones:
        if m.estado != "HALTED":
            motivos.append(f"{nombre}: terminó en {m.estado} ({m.error})")
        if m.llamadas != 1:
            motivos.append(f"{nombre}: {m.llamadas} llamadas medidas")
        if dict(m.fuera.por_mnemonico) != DRIVER[(fam, nombre)]:
            motivos.append(f"{nombre}: fuera de la ventana {dict(m.fuera.por_mnemonico)}")
    if ma.registros[0] != esperado:
        motivos.append(f"A: R0 = x{ma.registros[0]:04X}, esperado x{esperado:04X}")
    for r in range(1, 7):
        if ma.registros[r] != valores[r]:
            motivos.append(f"A: R{r} = x{ma.registros[r]:04X}, esperado x{valores[r]:04X}")
    res = Resultado(impl, (a, b), destino, esperado, ma.registros[0], False, motivos, ma, mb)
    if con_mult and destino == "potencia":
        res.mult = medir_isa(prog, VentanaRangos((rango_mult(impl, prog),)),
                             max_pasos=max_pasos).dentro
    if bloques:
        for nombre, rs in rangos_bloques(impl, prog).items():
            mr = medir_isa(prog, VentanaRangos(rs), max_pasos=max_pasos)
            res.bloques[nombre] = mr.dentro
        if sumar(res.bloques.values()).como_dict() != ma.dentro.como_dict():
            motivos.append("la suma de los bloques no coincide con la medición total")
        rangos = tuple((d, d + paso(impl)) for d in direcciones_de_datos(impl, prog))
        res.datos = medir_isa(prog, VentanaRangos(rangos), max_pasos=max_pasos).dentro
    if memoria:
        res.memoria = verificar_memoria(impl, prog, a, b, destino, max_pasos)
        res.memoria_verificada = True
        motivos += [f"memoria: {p}" for p in res.memoria]
    res.valido = not motivos
    return res


_CACHE = {}


def medir_todos():
    """{caso: {impl: Resultado}}: todos los casos, medición completa (sin bloques)."""
    if "todos" not in _CACHE:
        _CACHE["todos"] = {c: {i: medir(i, *c) for i in IMPLS} for c in TODOS}
    return _CACHE["todos"]


def medir_subconjunto():
    """{caso: {impl: Resultado}}: el subconjunto detallado, con bloques y datos."""
    if "sub" not in _CACHE:
        _CACHE["sub"] = {c: {i: medir(i, *c, con_b=False, con_mult=False, bloques=True,
                                      memoria=False) for i in IMPLS} for c in SUBCONJUNTO}
    return _CACHE["sub"]


def medir_mult_directos():
    if "mult" not in _CACHE:
        _CACHE["mult"] = {c: {i: medir(i, *c, destino="mult") for i in IMPLS}
                          for c in MULT_DIRECTOS}
    return _CACHE["mult"]


# ======================================================================
# Referencia: el original g5, sin modificar ni copiar
# ======================================================================
MODULO_ORIGINAL = "g5_Mul_Sucesiva_POW"


def carpeta_original():
    base = os.environ.get("LC3_BENCHMARK_DIR", "/home/gregor/Escritorio/benchmark_actual")
    lib = os.path.join(base, "lib")
    return lib if os.path.isfile(os.path.join(lib, MODULO_ORIGINAL + ".asm")) else None


def fuente_original(a, b):
    valores = entradas(a, b)
    regs = (0, 1, 2, 3, 4, 6)
    cargas = "\n".join(f"        LD R{r}, PQ_DRV_R{r}" for r in regs)
    datos = "\n".join(f"PQ_DRV_R{r} .FILL x{valores[r]:04X}" for r in regs)
    return (f".EXTERNAL {MODULO_ORIGINAL}-Mul_Sucesiva_POW\n        .ORIG x3000\n{cargas}\n"
            f"        LD R5, PQ_DRV_PTR\n        JSRR R5\n{RETORNO}\n        HALT\n{datos}\n"
            f"PQ_DRV_PTR .FILL {MODULO_ORIGINAL}-Mul_Sucesiva_POW\n        .END\n")


def medir_original(a, b, carpeta=None):
    carpeta = carpeta or carpeta_original()
    if carpeta is None:
        return None
    programa = construir_lc3(fuente_original(a, b), library_dirs=(carpeta,), raiz="driver_e11")
    entrada = programa.image.address_of(MODULO_ORIGINAL, "Mul_Sucesiva_POW")
    m = medir_lc3(programa, VentanaLlamada(entrada), max_pasos=MAX_PASOS)
    valores = entradas(a, b)
    motivos = []
    if m.estado != "HALTED" or m.llamadas != 1:
        motivos.append(f"terminó en {m.estado}, {m.llamadas} llamadas")
    if m.registros[0] != oraculo(a, b)[0]:
        motivos.append("R0 distinto del oráculo")
    for r in (1, 2, 3, 4, 6):
        if m.registros[r] != valores[r]:
            motivos.append(f"R{r} no se conservó")
    if m.registros[5] != entrada:
        motivos.append("R5 no se conservó")
    return {"caso": (a, b), "valido": not motivos, "motivos": motivos, "medicion": m}


def medir_originales():
    if carpeta_original() is None:
        return None
    if "original" not in _CACHE:
        _CACHE["original"] = {c: medir_original(*c) for c in TODOS}
    return _CACHE["original"]


def estaticas_original(carpeta=None):
    carpeta = carpeta or carpeta_original()
    if carpeta is None:
        return None
    texto = _leer(os.path.join(carpeta, MODULO_ORIGINAL + ".asm"))
    return _contar_instrucciones("LC-3", ".ORIG x3000\n" + texto.replace(".END", "") + "\n.END\n")


# ======================================================================
# Tablas
# ======================================================================
def _media(v):
    return sum(v) / len(v) if v else 0.0


def tabla_resumen(medidos):
    out = [f"| Métrica ({len(medidos)} casos) | " + " | ".join(IMPLS) + " |",
           "|---|" + "---:|" * len(IMPLS)]
    filas = {}
    for i in IMPLS:
        v = [r[i] for r in medidos.values()]
        ins = [x.dentro.instrucciones for x in v]
        mu = sum(x.mult.instrucciones for x in v)
        mn = Counter()
        for x in v:
            mn.update(x.dentro.por_mnemonico)
        filas[i] = {
            "Ejecuciones válidas (R0, R1-R7, estructura, memoria)":
                f"{sum(x.valido for x in v)}/{len(v)}",
            "Instrucciones estáticas (parser)": str(estaticas(i)),
            "Tamaño ensamblado": (f"{tamano_ensamblado(i)} palabras" if i == "LC-3"
                                  else f"{tamano_ensamblado(i)} bytes"),
            "Dinámicas: total / media": f"{sum(ins)} / {_media(ins):.2f}",
            "Dinámicas: mín / máx": f"{min(ins)} / {max(ins)}",
            "En MULT / en POTENCIA": f"{mu} / {sum(ins) - mu}",
            "BR ejecutados / tomados": f"{sum(x.dentro.saltos_br for x in v)} / "
                                       f"{sum(x.dentro.saltos_br_tomados for x in v)}",
            "Lecturas / escrituras de datos": f"{sum(x.dentro.lecturas_datos for x in v)} / "
                                              f"{sum(x.dentro.escrituras_datos for x in v)}",
            "Por mnemónico": ", ".join(f"{k} {n}" for k, n in sorted(mn.items())),
        }
    for k in filas["LC-3"]:
        out.append(f"| {k} | " + " | ".join(filas[i][k] for i in IMPLS) + " |")
    return "\n".join(out)


def tabla_grupos(medidos):
    out = ["| Grupo | Casos | Válidas (LC-3 / A / B) | LC-3 total | A total (A - LC-3) | "
           "B total (B - LC-3) |", "|---|---:|---|---:|---:|---:|"]
    for _, titulo, casos in GRUPOS:
        t = {i: sum(medidos[c][i].dentro.instrucciones for c in casos) for i in IMPLS}
        v = " / ".join(str(sum(medidos[c][i].valido for c in casos)) for i in IMPLS)
        out.append(f"| {titulo} | {len(casos)} | {v} | {t['LC-3']} | {t['nativa A']} "
                   f"({t['nativa A'] - t['LC-3']:+d}) | {t['nativa B']} "
                   f"({t['nativa B'] - t['LC-3']:+d}) |")
    tot = {i: sum(r[i].dentro.instrucciones for r in medidos.values()) for i in IMPLS}
    out.append(f"| **Total** | {len(medidos)} | | {tot['LC-3']} | {tot['nativa A']} "
               f"({tot['nativa A'] - tot['LC-3']:+d}) | {tot['nativa B']} "
               f"({tot['nativa B'] - tot['LC-3']:+d}) |")
    return "\n".join(out)


def tabla_bloques(sub):
    est = {i: estaticas_por_bloque(i) for i in IMPLS}
    out = [f"| Bloque | Estáticas LC-3 / A / B | Dinámicas LC-3 | A | B |",
           "|---|---|---:|---:|---:|"]
    for n in NOMBRES_BLOQUES:
        e = " / ".join(str(est[i].get(n, 0)) for i in IMPLS)
        d = [sum(r[i].bloques[n].instrucciones for r in sub.values() if n in r[i].bloques)
             for i in IMPLS]
        out.append(f"| {n} | {e} | {d[0]} | {d[1]} | {d[2]} |")
    tot = [sum(r[i].dentro.instrucciones for r in sub.values()) for i in IMPLS]
    datos = [sum(r[i].datos.instrucciones for r in sub.values()) for i in IMPLS]
    out.append(f"| **Total** | | {tot[0]} | {tot[1]} | {tot[2]} |")
    out.append(f"| Accesos a datos y constantes (ventana aparte) | | {datos[0]} | {datos[1]} | "
               f"{datos[2]} |")
    return "\n".join(out)


CATEGORIAS = (
    ("Prólogo y epílogo de POTENCIA y MULT", ("PQ_P", "PQ_FIN", "PM_P", "PM_E")),
    ("Constantes armadas en el marco (B)", ("PQ_K", "PM_K")),
    ("Separaciones en base 256", ("PM_DIVB", "PM_DIVA")),
    ("Fase 1", ("PM_F1",)),
    ("Fase 2", ("PM_F2",)),
    ("Signo, casos y bucle de llamadas", ("PM_SGN", "PM_FINM", "PQ_CASOS", "PQ_BUC")),
    ("Errores", ("PQ_ERR", "PM_DESB")),
)


def tabla_categorias(sub):
    out = ["| Categoría (subconjunto) | LC-3 | A | B |", "|---|---:|---:|---:|"]
    for nombre, bloques in CATEGORIAS:
        v = [sum(r[i].bloques[b].instrucciones for r in sub.values() for b in bloques
                 if b in r[i].bloques) for i in IMPLS]
        out.append(f"| {nombre} | {v[0]} | {v[1]} | {v[2]} |")
    j = [sum(r[i].dentro.por_mnemonico.get("JSR", 0) for r in sub.values()) for i in IMPLS]
    out.append(f"| Llamadas internas JSR (incluidas arriba) | {j[0]} | {j[1]} | {j[2]} |")
    return "\n".join(out)


def tabla_formulas(medidos, sub, directos):
    def f(xs):
        return f"{sum(xs)}/{len(xs)}"
    out = ["| Comprobación | LC-3 | A | B |", "|---|---:|---:|---:|"]
    filas = [
        ("Total = modelo paso a paso (todos)", lambda i, c, r: r.dentro.instrucciones
         == modelo(i, *c).total, medidos),
        ("MULT = modelo (todos)", lambda i, c, r: r.mult.instrucciones == modelo(i, *c).mult,
         medidos),
        ("Bloques = modelo (subconjunto)", lambda i, c, r: all(
            r.bloques[n].instrucciones == modelo(i, *c).bloques.get(n, 0) for n in r.bloques),
         sub),
        ("Accesos a datos = modelo (subconjunto)", lambda i, c, r: r.datos.instrucciones
         == modelo(i, *c).datos, sub),
        ("MULT directa = modelo", lambda i, c, r: r.dentro.instrucciones
         == modelo_directo(i, *c).total, directos),
    ]
    for etiqueta, fn, dat in filas:
        out.append(f"| {etiqueta} | " + " | ".join(
            f([fn(i, c, r[i]) for c, r in dat.items()]) for i in IMPLS) + " |")
    lc3 = [medidos[c]["LC-3"].dentro.instrucciones == potencia_formula_lc3(*c) for c in medidos]
    out.append(f"| Fórmula cerrada de POTENCIA LC-3 | {f(lc3)} | — | — |")
    for i in ("nativa A", "nativa B"):
        ok = [medidos[c][i].dentro.instrucciones == estimacion_nativa(i, *c)
              for c in medidos if estimacion_nativa(i, *c) is not None]
        out.append(f"| Estimación de la inspección ({i}, casos sin corte con B >= 2) | — | "
                   + (f"{f(ok)} | — |" if i == "nativa A" else f"— | {f(ok)} |"))
    return "\n".join(out)


def tabla_directos(directos):
    out = ["| a | b | Esperado | LC-3 | A | B | Instr. LC-3 / A / B |",
           "|---|---|---|---|---|---|---|"]
    for c, r in directos.items():
        celdas = [f"x{r[i].obtenido:04X}" if r[i].valido else "ERROR" for i in IMPLS]
        ins = " / ".join(str(r[i].dentro.instrucciones) for i in IMPLS)
        out.append(f"| x{c[0]:04X} | x{c[1]:04X} | x{mult_oraculo(*c):04X} | "
                   + " | ".join(celdas) + f" | {ins} |")
    return "\n".join(out)


def tabla_original(medidos):
    refs = medir_originales()
    if refs is None:
        return "No se encontró g5_Mul_Sucesiva_POW.asm (LC3_BENCHMARK_DIR): no se midió."
    out = ["| Grupo | Casos | Válidas | Total (original) | Conteos idénticos a la LC-3 propia |",
           "|---|---:|---:|---:|---:|"]
    for _, titulo, casos in GRUPOS:
        rs = [refs[c] for c in casos]
        ig = sum(refs[c]["medicion"].dentro.como_dict() == medidos[c]["LC-3"].dentro.como_dict()
                 for c in casos)
        out.append(f"| {titulo} | {len(casos)} | {sum(r['valido'] for r in rs)} | "
                   f"{sum(r['medicion'].dentro.instrucciones for r in rs)} | {ig}/{len(casos)} |")
    out.append(f"\nInstrucciones estáticas del original: {estaticas_original()}. Se comprobaron "
               f"R0, R1-R4, R5 (dirección de entrada) y R6; no R7 ni la memoria.")
    return "\n".join(out)


def tabla_casos(casos, medidos):
    out = ["| A | B | Esperado | LC-3 | A | B | Instr. LC-3 / A / B |",
           "|---|---:|---|---|---|---|---|"]
    for c in casos:
        r = medidos[c]
        celdas = [f"x{r[i].obtenido:04X}" if r[i].valido else "ERROR" for i in IMPLS]
        ins = " / ".join(str(r[i].dentro.instrucciones) for i in IMPLS)
        out.append(f"| x{c[0]:04X} | {c[1]} | x{oraculo(*c)[0]:04X} | " + " | ".join(celdas)
                   + f" | {ins} |")
    return "\n".join(out)


def informe(detalle=False):
    medidos = medir_todos()
    sub = medir_subconjunto()
    directos = medir_mult_directos()
    tam = ", ".join(f"{t}: {len(c)}" for _, t, c in GRUPOS)
    partes = [
        "## E11: POTENCIA Q7.8 por multiplicaciones sucesivas (g5), nivel 1",
        "Ventana: la llamada a POTENCIA, retorno incluido, con todas las llamadas a MULT. "
        f"Cantidades de instrucciones, no tiempo ni ciclos. Casos ({len(TODOS)} únicos): {tam}. "
        f"Subconjunto detallado: {len(SUBCONJUNTO)} casos.",
        "### Resumen (todos los casos)", tabla_resumen(medidos),
        "### Por grupo", tabla_grupos(medidos),
        "### Por bloque (subconjunto)", tabla_bloques(sub),
        "### Por categoría (subconjunto)", tabla_categorias(sub),
        "### Modelos y fórmulas contra la medición", tabla_formulas(medidos, sub, directos),
        "### MULT llamada directamente (batería auxiliar)", tabla_directos(directos),
        "### Referencia: el original g5 (nivel 3; no entra en las comparaciones)",
        tabla_original(medidos),
        "### C5, largos y corte temprano",
        tabla_casos(GRUPOS_DICT["c5"] + GRUPOS_DICT["largos"] + GRUPOS_DICT["corte"], medidos),
    ]
    if detalle:
        for _, titulo, casos in GRUPOS:
            partes += [f"### {titulo}", tabla_casos(casos, medidos)]
    return "\n\n".join(partes)


if __name__ == "__main__":
    print(informe(detalle="--detalle" in sys.argv[1:]))
