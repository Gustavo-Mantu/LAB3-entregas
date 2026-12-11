"""
seno_taylor.py - S1: seno por serie de Taylor (CALCULAR_SENO de g21), LC-3 y ISA nativa.

ESTADO: etapa 4 (diseño 2x2 completo). Etapa 1: modelo aritmético, modelo de costo y
equivalencia con el original. Etapa 2: L-F, copia fiel de la rutina original
(programas/lc3/seno_taylor.asm). Etapa 3: N-F, traducción fiel a la ISA nativa
(programas/nativo/seno_taylor.asm), con la precondición aprobada de R6 = pila. Etapa 4: L-D y
N-D, las mismas rutinas con las cuatro divisiones por 4096 reemplazadas por el cálculo directo
Q = 8*R5 + floor(R4/4096). L-D y N-D NO tienen archivo propio: se generan en memoria a partir
de L-F y N-F (rutina_ld, rutina_nd), sustituyendo SOLO esos cuatro tramos; así queda probado
que el resto del texto es idéntico.

    | Variante | ISA    | División por 4096 |
    | L-F      | LC-3   | restas sucesivas (original) |
    | L-D      | LC-3   | directa: 8*R5 (tres ADD) + bits 14-12 de R4 (AND con máscaras) |
    | N-F      | nativa | restas sucesivas (traducción fiel) |
    | N-D      | nativa | directa: (R5 SHL 3) OR (R4 SHR 12) |

Ejecutar desde la raíz del proyecto (imprime; no escribe archivos):

    LC3_BENCHMARK_DIR=/ruta/al/benchmark python3 -B -m benchmark_comparativo.seno_taylor

Especificación: CALCULAR_SENO de lib/g21_senotaylor_subrutina.asm (benchmark original, que no
se modifica: se enlaza tal cual desde LC3_BENCHMARK_DIR/lib y se llama con LD R5 / JSRR R5).

Contrato observado en el fuente (no hay contrato escrito en g21)
-----------------------------------------------------------------
  Entrada  R0 = ángulo en décimas de grado (entero con signo de 16 bits), válido 0..3600.
           R0 < 0 o R0 > 3600 -> R0 = xFFFF (-1) y registros restaurados.
  Salida   R0 = seno en Q3.12 (4096 = 1.0), complemento a dos, con truncamientos.
  Registros  guarda R1-R5 y R7 en un bloque estático (GUARDADO_R1..R7) y los restaura; R3 es
           el puntero a ese bloque durante la rutina; R6 no se usa.
  Memoria  solo variables estáticas (no es reentrante).

Algoritmo (ver modelo_aritmetico): cuadrante -> ángulo reducido a [0, 900] décimas y signo;
x = a·12868/1800 (Q3.12); x2 = x·x/4096; x3 = x2·x/4096; T2 = -(x3/6); x5 = x3·x2/4096;
T3 = x5/120; T4 = (T3·x2/4096)/42; S = x + T2 + T3 - T4, con el signo del cuadrante.
Todos los productos son SUMAS SUCESIVAS con dos "limbs" en base 32768 (R4 < 32768, R5 = cuenta
de desbordes) y todas las divisiones son RESTAS SUCESIVAS (con préstamo de R5 cuando hace falta).
"""

import os
import random
import sys
import time

from benchmark_comparativo.medicion import (
    VentanaLlamada, VentanaRangos, construir_lc3, medir_lc3,
)

MODULO_ORIGINAL = "g21_senotaylor_subrutina"
ENTRADA = "CALCULAR_SENO"
M16 = 0xFFFF
BASE = 32768
ERROR_R0 = 0xFFFF

# Registros del driver: R0 = ángulo; R1-R4 y R6 con centinelas; R5 = puntero de la llamada.
CENTINELAS = {1: 0x1B1B, 2: 0x2C2C, 3: 0x3D3D, 4: 0x4E4E, 6: 0x6A6A}

# Bloques: rangos [etiqueta, etiqueta siguiente) del fuente original, en orden.
BLOQUES = (
    ("B1_PRO", "CALCULAR_SENO", "CONTINUAR"),      # guardar, validar (y camino de error)
    ("B2_CUAD", "CONTINUAR", "CONVERSION"),         # cuadrante y signo
    ("B3_CONV", "CONVERSION", "BUCLE_CUADRADO"),    # x = a*12868/1800 (+ preparación de x2)
    ("B4_X2", "BUCLE_CUADRADO", "BUCLE_CUBO"),      # x*x, /4096 (+ preparación de x3)
    ("B5_X3", "BUCLE_CUBO", "BUCLE_DIV_T2"),        # x2*x, /4096 (+ preparación de T2)
    ("B6_T2", "BUCLE_DIV_T2", "BUCLE_QUINTO"),      # /6, negación (+ preparación de x5)
    ("B7_X5", "BUCLE_QUINTO", "INICIO_DIV_T3"),     # x3*x2, /4096, separación de x5
    ("B8_T3", "INICIO_DIV_T3", "BUCLE_T4_MULT"),    # /120 (+ preparación de T4)
    ("B9_T4", "BUCLE_T4_MULT", "BUCLE_DIV42"),      # T3*x2, /4096 (+ preparación de /42)
    ("B10_FIN", "BUCLE_DIV42", "T2_Q12"),           # /42, suma, signo, restaurar, RET
)

# Variables del original que se leen al final (valores intermedios).
INTERMEDIOS = ("ENTRADA_ANGULO", "SIGNO_CUADRANTE", "ANGULO_Q12", "CUADRADO_Q12", "CUBO_BAJO",
               "CUBO_ALTO", "CUBO_Q12", "T2_Q12", "QUINTA_BAJO", "QUINTA_ALTO", "QUINTA_Q12",
               "T3_Q12", "T4_Q12", "SENO_Q12")

AQUI = os.path.dirname(os.path.abspath(__file__))
RUTINA_LF = os.path.join(AQUI, "programas", "lc3", "seno_taylor.asm")
RUTINA_NF = os.path.join(AQUI, "programas", "nativo", "seno_taylor.asm")
PILA_NF = 0x6000                # R6 del driver nativo: pila válida (precondición de N-F)

# Bloques de N-F: las mismas fases que BLOQUES, con las etiquetas de N-F (mismos nombres; el
# último límite es NF_FIN porque los datos de N-F no van al final).
BLOQUES_NF = BLOQUES[:-1] + (("B10_FIN", "BUCLE_DIV42", "NF_FIN"),)
# Grupos de datos de N-F que están DENTRO de la rutina: [primera etiqueta, etiqueta siguiente).
GRUPOS_NF = (
    ("A", "MULTIPLICADOR", "FIN_MULT"),
    ("B", "BASE32768_B", "FIN_CUADRADO"),
    ("C", "BASE32768_C", "FIN_CUBO"),
    ("D", "BASE32768_D", "FIN_QUINTO"),
    ("E", "BASE32768_E", "PRESTAR_T3"),
    ("F", "BASE32768_F", "FIN_T4_MULT"),
)

# Casos funcionales de L-F (etapa 2): entradas como palabras de 16 bits.
SEMILLA = 20261203
ALEATORIO = random.Random(SEMILLA).randrange(0, 3601)
CASOS = {
    "cuadrantes": (0, 1, 2, 899, 900, 901, 1799, 1800, 1801, 2699, 2700, 2701, 3599, 3600),
    "frontera_x5": (868, 869, 870, 2730, 2731, 2732),
    "representativos": (300, 455, 1350, 2250, 3150),
    "invalidos": (0xFFFF, 3601, 0x8000, 0x7FFF),
    "aleatorio": (ALEATORIO,),
}
TODOS = tuple(e for grupo in CASOS.values() for e in grupo)
# Casos en los que se contrasta L-F con el original (y, en un subconjunto, por bloque).
CASOS_ORIGINAL = (600, 869, 2250, 2731)
CASOS_BLOQUES = (600, 2250)

# Ángulos de la etapa 1 (décimas de grado) y por qué.
ANGULOS_ETAPA1 = (
    (600, "cuadrante 1; el ángulo del menú (C6 op. 2) y de R-g21-1 (resultado registrado x0DDB)"),
    (868, "cuadrante 1; último ángulo con x5 < 32768 (sin rama de préstamo en T3)"),
    (869, "cuadrante 1; primer ángulo con x5 >= 32768 (rama sin signo y préstamo en T3)"),
    (2250, "cuadrante 3; resultado negativo (225°)"),
    (2731, "cuadrante 4; reducido = 869: x5 >= 32768 y resultado negativo"),
)


# ======================================================================
# Modelo aritmético
# ======================================================================
def _s16(v):
    v &= M16
    return v - 0x10000 if v & 0x8000 else v


def _cuadrante(a):
    """(cuadrante, ángulo reducido, signo) según CONTINUAR / CUADRANTE1..4."""
    if a <= 900:
        return 1, a, 1
    if a <= 1800:
        return 2, 1800 - a, 1
    if a <= 2700:
        return 3, a - 1800, -1
    return 4, 3600 - a, -1


def modelo_aritmetico(entrada):
    """Valores que deja CALCULAR_SENO, operación por operación (enteros de 16 bits).

    `entrada` es la palabra de 16 bits de R0. Devuelve un dict con R0 y las variables del
    original. Con entrada fuera de [0, 3600] solo se escribe ENTRADA_ANGULO (y el bloque de
    registros) y R0 = xFFFF."""
    e = entrada & M16
    a = _s16(e)
    v = {"ENTRADA_ANGULO": e}
    if a < 0 or a > 3600:
        v["R0"] = ERROR_R0
        v["error"] = True
        return v
    cuad, x_dec, signo = _cuadrante(a)
    v.update(error=False, cuadrante=cuad, reducido=x_dec, SIGNO_CUADRANTE=signo & M16)
    # Conversión: producto por sumas (dos limbs) y división por 1800 (restas con préstamo).
    p = 12868 * x_dec
    xq = p // 1800
    p2 = xq * xq
    x2 = p2 // 4096
    p3 = x2 * xq
    x3 = p3 // 4096
    t2 = (-(x3 // 6)) & M16
    p5 = x3 * x2
    x5 = p5 // 4096                     # puede ser >= 32768: se guarda como palabra sin signo
    t3 = x5 // 120                      # BUCLE_DIV_T3 separa x5 en base 32768 si es >= 32768
    p7 = t3 * x2
    t4 = (p7 // 4096) // 42
    s = (xq + _s16(t2) + t3 - t4) & M16
    if signo < 0:
        s = (-s) & M16
    for nombre, valor in (("conversión", p), ("x2", p2), ("x3", p3), ("x5", p5)):
        if valor // BASE > 0x7FFF:      # R5 (cuenta de desbordes) no puede pasar de 32767
            raise ValueError(f"{nombre}: el contador de desbordes no entra en 15 bits")
    for nombre, valor in (("ANGULO_Q12", xq), ("CUADRADO_Q12", x2), ("CUBO_Q12", x3)):
        if valor > 0x7FFF:
            raise ValueError(f"{nombre} = {valor} no entra en 15 bits (el modelo no lo cubre)")
    if x5 > M16:
        raise ValueError(f"QUINTA_Q12 = {x5} no entra en 16 bits")
    v.update(ANGULO_Q12=xq, CUADRADO_Q12=x2, CUBO_BAJO=p3 % BASE, CUBO_ALTO=p3 // BASE,
             CUBO_Q12=x3, T2_Q12=t2, QUINTA_BAJO=p5 % BASE, QUINTA_ALTO=p5 // BASE,
             QUINTA_Q12=x5, T3_Q12=t3, T4_Q12=t4, SENO_Q12=s, R0=s,
             _productos=dict(p=p, p2=p2, p3=p3, p5=p5, p7=p7))
    return v


# ======================================================================
# Modelo de costo (instrucciones dinámicas de la rutina, por bloque)
# ======================================================================
def _mult(sumando, veces, acarreo):
    """Bucle de sumas sucesivas: 6 por vuelta sin acarreo, `acarreo` con acarreo; 2 al salir.
    Hay un acarreo cada vez que la parte baja pasa de 32767: floor(P / 32768) veces."""
    return 6 * veces + (acarreo - 6) * ((sumando * veces) // BASE) + 2


def _div_limbs(p, d):
    """Restas sucesivas sobre dos limbs (BUCLE_DIV1800 / BUCLE_DIV4096 / _X3 / _X5 / _T4):
    5 por resta sin préstamo, 10 con préstamo (uno por cada unidad de R5), 4 al salir."""
    c = p // BASE
    q = p // d
    return 5 * (q - c) + 10 * c + 4


def modelo_costo(entrada):
    """Instrucciones dinámicas por bloque (dict nombre -> cantidad), derivadas del fuente."""
    v = modelo_aritmetico(entrada)
    a = _s16(entrada)
    if v["error"]:
        b1 = 10 + (2 if a < 0 else 7) + 3 + 7         # validación, ERROR, RESTAURAR_ERROR
        return {nombre: (b1 if nombre == "B1_PRO" else 0) for nombre, _, _ in BLOQUES}
    p = v["_productos"]
    xd, xq, x2, x3, x5, t3 = (v["reducido"], v["ANGULO_Q12"], v["CUADRADO_Q12"],
                              v["CUBO_Q12"], v["QUINTA_Q12"], v["T3_Q12"])
    b = 1 if x5 >= BASE else 0
    q6, q42 = x3 // 6, (p["p7"] // 4096) // 42
    return {
        "B1_PRO": 10 + 8,
        "B2_CUAD": {1: 10, 2: 20, 3: 23, 4: 25}[v["cuadrante"]],
        "B3_CONV": 3 + _mult(12868, xd, 9) + 2 + _div_limbs(p["p"], 1800) + 1 + 4,
        "B4_X2": _mult(xq, xq, 9) + 2 + _div_limbs(p["p2"], 4096) + 1 + 4,
        "B5_X3": _mult(x2, xq, 9) + 2 + 2 + _div_limbs(p["p3"], 4096) + 1 + 3,
        "B6_T2": 4 * q6 + 2 + 3 + 5,
        "B7_X5": _mult(x3, x2, 8) + 2 + 4 + _div_limbs(p["p5"], 4096) + 1 + 3 + 4 * b,
        "B8_T3": 2 + 4 * (t3 - b) + 9 * b + 4 + 1 + 5,
        "B9_T4": _mult(t3, x2, 8) + 2 + _div_limbs(p["p7"], 4096) + 2,
        "B10_FIN": 4 * q42 + 2 + 1 + 9 + 3 + (2 if v["SIGNO_CUADRANTE"] == M16 else 0) + 1 + 7,
    }


def modelo_costo_nativo(entrada):
    """Instrucciones dinámicas de N-F por bloque, derivadas del fuente NATIVO (no de L-F).

    Diferencias de forma con L-F que fijan las constantes (ver el encabezado del .asm):
    LD -> LEA + LDW (T1), ST -> LEA + STW (T2), restas con SUB (T5), ANGULO_Q12,
    CUADRADO_Q12 y T2_Q12 relativos a R3 (T6), ENTRADA_ANGULO en R6-2 (T7)."""
    def mult(sumando, veces, acarreo):          # 6 por vuelta; `acarreo` con acarreo; 2 al salir
        return 6 * veces + (acarreo - 6) * ((sumando * veces) // BASE) + 2

    def div(p, d):                              # 5 por resta; 11 con préstamo (LEA+LDW); 4 al salir
        c = p // BASE
        return 5 * (p // d - c) + 11 * c + 4

    v = modelo_aritmetico(entrada)
    a = _s16(entrada)
    if v["error"]:
        # prólogo 10; validación hasta el BR que falla (2 si a < 0; 6 si a > 3600 con LEA,
        # LDW, SUB); ERROR 3; RESTAURAR_ERROR 6 LDW + JMP.
        b1 = 10 + (2 if a < 0 else 6) + 3 + 7
        return {nombre: (b1 if nombre == "B1_PRO" else 0) for nombre, _, _ in BLOQUES_NF}
    p = v["_productos"]
    xd, xq, x2, x3, x5, t3 = (v["reducido"], v["ANGULO_Q12"], v["CUADRADO_Q12"],
                              v["CUBO_Q12"], v["QUINTA_Q12"], v["T3_Q12"])
    b = 1 if x5 >= BASE else 0
    q6, q42 = x3 // 6, (p["p7"] // 4096) // 42
    return {
        "B1_PRO": 10 + 7,                                   # prólogo + validación (con SUB)
        "B2_CUAD": {1: 9, 2: 15, 3: 19, 4: 19}[v["cuadrante"]],
        "B3_CONV": 4 + mult(12868, xd, 10) + 3 + div(p["p"], 1800) + 5,
        "B4_X2": mult(xq, xq, 10) + 3 + div(p["p2"], 4096) + 5,
        "B5_X3": mult(x2, xq, 10) + 4 + 3 + div(p["p3"], 4096) + 7,
        "B6_T2": 4 * q6 + 2 + 3 + 7,
        "B7_X5": mult(x3, x2, 8) + 4 + 4 + 3 + div(p["p5"], 4096) + 2 + 3 + 5 * b,
        "B8_T3": 3 + 4 * (t3 - b) + 10 * b + 4 + 9,
        "B9_T4": mult(t3, x2, 8) + 3 + div(p["p7"], 4096) + 3,
        "B10_FIN": (4 * q42 + 2 + 2 + 9 + 3 + (2 if v["SIGNO_CUADRANTE"] == M16 else 0)
                    + 2 + 7),
    }


def _k(p):
    """Bits 14-12 en 1 de la parte baja del producto (R4 = p mod 32768): sumas de L-D."""
    return bin((p % BASE) >> 12).count("1")


def modelo_costo_ld(entrada):
    """Instrucciones dinámicas de L-D por bloque, derivadas del fuente de L-D (rutina_ld).

    Igual a L-F salvo en las cuatro divisiones por 4096, que pasan de 2 instrucciones de
    preparación + bucle a: 3 ADD (8*R5) + 3 x (LD, AND, BR) + 1 ADD por cada bit 14-12 en 1."""
    def mult(sumando, veces, acarreo):          # 6 por vuelta; `acarreo` con acarreo; 2 al salir
        return 6 * veces + (acarreo - 6) * ((sumando * veces) // BASE) + 2

    def div(p, d):                              # restas: 5; con préstamo 10; 4 al salir
        c = p // BASE
        return 5 * (p // d - c) + 10 * c + 4

    def directa(p):                             # 3 ADD + 3 x (LD, AND, BR) + k ADD
        return 3 + 9 + _k(p)

    v = modelo_aritmetico(entrada)
    a = _s16(entrada)
    if v["error"]:
        b1 = 10 + (2 if a < 0 else 7) + 3 + 7
        return {nombre: (b1 if nombre == "B1_PRO" else 0) for nombre, _, _ in BLOQUES}
    p = v["_productos"]
    xd, xq, x2, x3, x5, t3 = (v["reducido"], v["ANGULO_Q12"], v["CUADRADO_Q12"],
                              v["CUBO_Q12"], v["QUINTA_Q12"], v["T3_Q12"])
    b = 1 if x5 >= BASE else 0
    q6, q42 = x3 // 6, (p["p7"] // 4096) // 42
    return {
        "B1_PRO": 10 + 8,
        "B2_CUAD": {1: 10, 2: 20, 3: 23, 4: 25}[v["cuadrante"]],
        "B3_CONV": 3 + mult(12868, xd, 9) + 2 + div(p["p"], 1800) + 1 + 4,
        "B4_X2": mult(xq, xq, 9) + directa(p["p2"]) + 1 + 4,
        "B5_X3": mult(x2, xq, 9) + 2 + directa(p["p3"]) + 1 + 3,
        "B6_T2": 4 * q6 + 2 + 3 + 5,
        "B7_X5": mult(x3, x2, 8) + 2 + 2 + directa(p["p5"]) + 1 + 3 + 4 * b,
        "B8_T3": 2 + 4 * (t3 - b) + 9 * b + 4 + 1 + 5,
        "B9_T4": mult(t3, x2, 8) + directa(p["p7"]) + 2,
        "B10_FIN": 4 * q42 + 2 + 1 + 9 + 3 + (2 if v["SIGNO_CUADRANTE"] == M16 else 0) + 1 + 7,
    }


def modelo_costo_nd(entrada):
    """Instrucciones dinámicas de N-D por bloque, derivadas del fuente de N-D (rutina_nd).

    Igual a N-F salvo en las cuatro divisiones por 4096, que pasan de 3 instrucciones de
    preparación (AND, LEA, LDW) + bucle a 3 instrucciones fijas: SHL, SHR y OR."""
    def mult(sumando, veces, acarreo):
        return 6 * veces + (acarreo - 6) * ((sumando * veces) // BASE) + 2

    def div(p, d):                              # restas: 5; con préstamo 11 (LEA+LDW); 4 al salir
        c = p // BASE
        return 5 * (p // d - c) + 11 * c + 4

    directa = 3                                 # SHL, SHR, OR
    v = modelo_aritmetico(entrada)
    a = _s16(entrada)
    if v["error"]:
        b1 = 10 + (2 if a < 0 else 6) + 3 + 7
        return {nombre: (b1 if nombre == "B1_PRO" else 0) for nombre, _, _ in BLOQUES_NF}
    p = v["_productos"]
    xd, xq, x2, x3, x5, t3 = (v["reducido"], v["ANGULO_Q12"], v["CUADRADO_Q12"],
                              v["CUBO_Q12"], v["QUINTA_Q12"], v["T3_Q12"])
    b = 1 if x5 >= BASE else 0
    q6, q42 = x3 // 6, (p["p7"] // 4096) // 42
    return {
        "B1_PRO": 10 + 7,
        "B2_CUAD": {1: 9, 2: 15, 3: 19, 4: 19}[v["cuadrante"]],
        "B3_CONV": 4 + mult(12868, xd, 10) + 3 + div(p["p"], 1800) + 5,
        "B4_X2": mult(xq, xq, 10) + directa + 5,
        "B5_X3": mult(x2, xq, 10) + 4 + directa + 7,
        "B6_T2": 4 * q6 + 2 + 3 + 7,
        "B7_X5": mult(x3, x2, 8) + 4 + 4 + directa + 2 + 3 + 5 * b,
        "B8_T3": 3 + 4 * (t3 - b) + 10 * b + 4 + 9,
        "B9_T4": mult(t3, x2, 8) + directa + 3,
        "B10_FIN": (4 * q42 + 2 + 2 + 9 + 3 + (2 if v["SIGNO_CUADRANTE"] == M16 else 0)
                    + 2 + 7),
    }


# ======================================================================
# Original: driver, medición e intermedios
# ======================================================================
def carpeta_original():
    base = os.environ.get("LC3_BENCHMARK_DIR", "/home/gregor/Escritorio/benchmark_actual")
    lib = os.path.join(base, "lib")
    return lib if os.path.isfile(os.path.join(lib, MODULO_ORIGINAL + ".asm")) else None


def fuente_original(entrada):
    """Driver LC-3: R0 = entrada, centinelas en R1-R4 y R6, LD R5 / JSRR R5, HALT."""
    valores = {0: entrada & M16, **CENTINELAS}
    regs = (0, 1, 2, 3, 4, 6)
    cargas = "\n".join(f"        LD R{r}, ST_DRV_R{r}" for r in regs)
    datos = "\n".join(f"ST_DRV_R{r} .FILL x{valores[r]:04X}" for r in regs)
    return (f".EXTERNAL {MODULO_ORIGINAL}-{ENTRADA}\n        .ORIG x3000\n{cargas}\n"
            f"        LD R5, ST_DRV_PTR\n        JSRR R5\n        HALT\n{datos}\n"
            f"ST_DRV_PTR .FILL {MODULO_ORIGINAL}-{ENTRADA}\n        .END\n")


def programa_original(entrada, carpeta):
    return construir_lc3(fuente_original(entrada), library_dirs=(carpeta,), raiz="driver_s1")


def _intermedios(programa, direccion=None):
    """Ejecuta otra vez la imagen (sin ventana) y lee las variables de la rutina.
    `direccion(etiqueta)`: dirección de una etiqueta de la rutina (por omisión, del original)."""
    from lc3.simulator.runner import create_cpu
    if direccion is None:
        def direccion(etiqueta):
            return programa.image.address_of(MODULO_ORIGINAL, etiqueta)
    cpu = create_cpu(programa.image, input_text="")
    while not cpu.halted:
        cpu.step()
    leido = {k: cpu.memory.read(direccion(k)) for k in INTERMEDIOS if k != "SIGNO_CUADRANTE"}
    # SIGNO_CUADRANTE se escribe con STR R1, R3, #6 (R3 = GUARDADO_R1); es la misma palabra.
    leido["SIGNO_CUADRANTE"] = cpu.memory.read(direccion("GUARDADO_R1") + 6)
    return leido


def medir_original(entrada, carpeta, bloques=False):
    programa = programa_original(entrada, carpeta)
    entrada_rutina = programa.image.address_of(MODULO_ORIGINAL, ENTRADA)
    t0 = time.perf_counter()
    m = medir_lc3(programa, VentanaLlamada(entrada_rutina))
    segundos = time.perf_counter() - t0
    r = {"medicion": m, "segundos": segundos, "entrada_rutina": entrada_rutina,
         "intermedios": _intermedios(programa)}
    if bloques:
        img = programa.image
        r["bloques"] = {}
        for nombre, ini, fin in BLOQUES:
            rango = (img.address_of(MODULO_ORIGINAL, ini), img.address_of(MODULO_ORIGINAL, fin))
            mb = medir_lc3(programa, VentanaRangos((rango,)))
            r["bloques"][nombre] = mb.dentro.instrucciones
    return r


def comparar(entrada, carpeta, bloques=False):
    """Compara el original con los dos modelos. Devuelve (resultado, lista de discrepancias)."""
    r = medir_original(entrada, carpeta, bloques=bloques)
    m = r["medicion"]
    va = modelo_aritmetico(entrada)
    costo = modelo_costo(entrada)
    problemas = []
    if m.estado != "HALTED" or m.llamadas != 1:
        problemas.append(f"terminó en {m.estado}, {m.llamadas} llamadas")
    if m.registros[0] != va["R0"]:
        problemas.append(f"R0 = x{m.registros[0]:04X}, modelo x{va['R0']:04X}")
    for reg, valor in CENTINELAS.items():
        if m.registros[reg] != valor:
            problemas.append(f"R{reg} no se conservó")
    if m.registros[5] != r["entrada_rutina"]:
        problemas.append("R5 no se conservó")
    claves = INTERMEDIOS if not va["error"] else ("ENTRADA_ANGULO",)
    for k in claves:
        if r["intermedios"][k] != va[k]:
            problemas.append(f"{k} = x{r['intermedios'][k]:04X}, modelo x{va[k]:04X}")
    if m.dentro.instrucciones != sum(costo.values()):
        problemas.append(f"dinámicas = {m.dentro.instrucciones}, modelo {sum(costo.values())}")
    if bloques:
        for nombre, _, _ in BLOQUES:
            if r["bloques"][nombre] != costo[nombre]:
                problemas.append(f"{nombre}: medido {r['bloques'][nombre]}, modelo {costo[nombre]}")
    r.update(modelo=va, costo=costo)
    return r, problemas


def palabras_original(carpeta):
    """Palabras ensambladas del original, desde ANGULO hasta SENO_Q12 inclusive."""
    p = programa_original(600, carpeta)
    ini = p.image.address_of(MODULO_ORIGINAL, "ANGULO")
    fin = p.image.address_of(MODULO_ORIGINAL, "SENO_Q12")
    return [p.image.word_at(d) for d in range(ini, fin + 1)]


# ======================================================================
# L-F: copia fiel de la rutina original (programas/lc3/seno_taylor.asm)
# ======================================================================
def rutina_lf():
    with open(RUTINA_LF, encoding="utf-8") as handle:
        return handle.read()


def fuente_lf(entrada, rutina=None):
    """Driver LC-3 + rutina (L-F por omisión; L-D con rutina=rutina_ld()).

    R0 = entrada, centinelas en R1-R6, JSR CALCULAR_SENO. Captura de R7 al volver, ANTES del
    HALT (que es TRAP x25 y escribe R7): LF_DRV_RET suma 2 a R7 y salta con JMP R7. Solo si
    R7 == LF_DRV_RET (el valor que dejó el JSR) el salto cae en LF_DRV_FIN (el HALT); con
    cualquier otro R7 se ejecuta otra cosa y cambian las instrucciones fuera de la ventana y
    el PC final, que verificar_lf comprueba."""
    valores = {0: entrada & M16, **CENTINELAS, 5: 0x5F5F}
    cargas = "\n".join(f"        LD R{r}, LF_DRV_R{r}" for r in range(7))
    datos = "\n".join(f"LF_DRV_R{r} .FILL x{valores[r]:04X}" for r in range(7))
    return (f"        .ORIG x3000\n{cargas}\n        JSR {ENTRADA}\n"
            f"LF_DRV_RET ADD R7, R7, #2\n        JMP R7\nLF_DRV_FIN HALT\n{datos}\n"
            f"{rutina if rutina is not None else rutina_lf()}\n        .END\n")


def programa_lf(entrada, rutina=None):
    return construir_lc3(fuente_lf(entrada, rutina))


def palabras_lf():
    """Palabras ensambladas de L-F, desde ANGULO hasta SENO_Q12 inclusive."""
    p = programa_lf(600)
    return [p.image.word_at(d) for d in range(p.direccion("ANGULO"), p.direccion("SENO_Q12") + 1)]


def estaticas_lf():
    """Instrucciones de L-F según el parser LC-3 (sin directivas, etiquetas ni datos)."""
    from lc3.assembler.lexer import lex
    from lc3.assembler.parser import Instruction, parse
    lineas, diag_lex = lex(".ORIG x3000\n" + rutina_lf() + "\n.END\n")
    programa, diag_parse = parse(lineas)
    errores = [d for d in tuple(diag_lex) + tuple(diag_parse) if d.severity.name == "ERROR"]
    if errores:
        raise ValueError(f"L-F no se pudo analizar: {errores}")
    return sum(isinstance(linea.statement, Instruction) for linea in programa.lines)


def medir_lf(entrada, intermedios=False, bloques=False, rutina=None):
    """Mide L-F (o L-D, con rutina=rutina_ld()) con VentanaLlamada(CALCULAR_SENO);
    opcionalmente lee los intermedios (otra ejecución) y mide cada bloque con VentanaRangos
    (una ejecución por bloque)."""
    programa = programa_lf(entrada, rutina)
    t0 = time.perf_counter()
    m = medir_lc3(programa, VentanaLlamada(programa.direccion(ENTRADA)))
    r = {"medicion": m, "segundos": time.perf_counter() - t0, "programa": programa}
    if intermedios:
        r["intermedios"] = _intermedios(programa, programa.direccion)
    if bloques:
        r["bloques"] = {}
        for nombre, ini, fin in BLOQUES:
            rango = (programa.direccion(ini), programa.direccion(fin))
            r["bloques"][nombre] = medir_lc3(programa, VentanaRangos((rango,))).dentro.instrucciones
    return r


FUERA_LC3 = {"LD": 7, "JSR": 1, "ADD": 1, "JMP": 1, "TRAP": 1}
FUERA_NATIVA = {"LEA": 1, "LDW": 7, "JSR": 1, "ADD": 1, "JMP": 1, "HALT": 1}


def verificar_lf(entrada, r, costo=None):
    """Discrepancias de una medición de L-F (o de L-D, con costo=modelo_costo_ld) frente al
    modelo aritmético, al contrato y al modelo de costo (lista vacía = OK)."""
    costo_fn = costo or modelo_costo
    m = r["medicion"]
    va = modelo_aritmetico(entrada)
    problemas = []
    if m.estado != "HALTED" or m.llamadas != 1:
        problemas.append(f"terminó en {m.estado}, {m.llamadas} llamadas")
    if m.registros[0] != va["R0"]:
        problemas.append(f"R0 = x{m.registros[0]:04X}, modelo x{va['R0']:04X}")
    for reg, valor in {**CENTINELAS, 5: 0x5F5F}.items():
        if m.registros[reg] != valor:
            problemas.append(f"R{reg} no se conservó")
    # R7: el valor final no sirve (el HALT es TRAP x25 y escribe R7). Se verifica con la
    # captura del driver: fuera de la ventana solo se ejecutan las cargas, el JSR, el
    # ADD R7 / JMP R7 de la captura y el HALT, y el PC final es el siguiente al HALT. Eso solo
    # ocurre si R7 == LF_DRV_RET al volver (el valor que tenía al entrar). Es una propiedad
    # distinta del cierre de la ventana, que solo prueba que la rutina volvió.
    programa = r["programa"]
    if dict(m.fuera.por_mnemonico) != FUERA_LC3:
        problemas.append(f"fuera de la ventana: {dict(m.fuera.por_mnemonico)} (R7 no se preservó)")
    if m.pc_final != programa.direccion("LF_DRV_FIN") + 1:
        problemas.append(f"PC final x{m.pc_final:04X} (R7 no se preservó)")
    if m.dentro.instrucciones != sum(costo_fn(entrada).values()):
        problemas.append(f"dinámicas = {m.dentro.instrucciones}, "
                         f"modelo {sum(costo_fn(entrada).values())}")
    if "intermedios" in r:
        for k in (INTERMEDIOS if not va["error"] else ("ENTRADA_ANGULO",)):
            if r["intermedios"][k] != va[k]:
                problemas.append(f"{k} = x{r['intermedios'][k]:04X}, modelo x{va[k]:04X}")
    if "bloques" in r:
        costo = costo_fn(entrada)
        for nombre, _, _ in BLOQUES:
            if r["bloques"][nombre] != costo[nombre]:
                problemas.append(f"{nombre}: medido {r['bloques'][nombre]}, modelo {costo[nombre]}")
    return problemas


# ======================================================================
# N-F: traducción fiel a la ISA nativa (programas/nativo/seno_taylor.asm)
# ======================================================================
def rutina_nf():
    with open(RUTINA_NF, encoding="utf-8") as handle:
        return handle.read()


def fuente_nf(entrada, rutina=None):
    """Driver nativo + rutina (N-F por omisión; N-D con rutina=rutina_nd()).

    R0 = entrada, centinelas en R1-R5, R6 = PILA_NF (pila válida), JSR CALCULAR_SENO. R6 se
    carga último (es la base de las cargas). Captura de R7 al volver, antes del HALT, como en
    fuente_lf: ADD R7, R7, #4 (dos instrucciones de 2 bytes) y JMP R7 caen en NF_DRV_FIN
    solo si R7 == NF_DRV_RET."""
    valores = [entrada & M16, 0x1B1B, 0x2C2C, 0x3D3D, 0x4E4E, 0x5F5F, PILA_NF]
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * r}" for r in range(7))
    datos = "\n".join(f"    .FILL x{v:04X}" for v in valores)
    return (f".ORIG x3000\n    LEA R6, NF_DRV_DATOS\n{cargas}\n    JSR {ENTRADA}\n"
            f"NF_DRV_RET:\n    ADD R7, R7, #4\n    JMP R7\nNF_DRV_FIN:\n    HALT\n"
            f"NF_DRV_DATOS:\n{datos}\n{rutina if rutina is not None else rutina_nf()}\n.END\n")


def programa_nf(entrada, rutina=None):
    from benchmark_comparativo.medicion import construir_nativo
    return construir_nativo(fuente_nf(entrada, rutina))


def estaticas_nf():
    """Instrucciones de N-F según el parser nativo (sin directivas, etiquetas ni datos)."""
    from assembler.parser import Instruction, parse_program
    programa = parse_program(".ORIG x3000\n" + rutina_nf() + "\n.END\n")
    return sum(isinstance(linea.statement, Instruction) for linea in programa.lines)


def _intermedios_nf(programa):
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    import io
    cpu = CPU(io=ConsoleIO(io.StringIO(""), io.StringIO()))
    cpu.load_program(programa.data, programa.origin)
    while not cpu.halted:
        cpu.step()
    leer = cpu.memory.read_word
    leido = {k: leer(programa.direccion(k)) for k in INTERMEDIOS
             if k not in ("ENTRADA_ANGULO", "SIGNO_CUADRANTE")}
    leido["ENTRADA_ANGULO"] = leer(PILA_NF - 2)                         # T7
    leido["SIGNO_CUADRANTE"] = leer(programa.direccion("GUARDADO_R1") + 12)
    return leido


def medir_nf(entrada, intermedios=False, bloques=False, rutina=None):
    """Como medir_lf, para N-F (o N-D, con rutina=rutina_nd())."""
    from benchmark_comparativo.medicion import medir_nativo
    programa = programa_nf(entrada, rutina)
    t0 = time.perf_counter()
    m = medir_nativo(programa, VentanaLlamada(programa.direccion(ENTRADA)))
    r = {"medicion": m, "segundos": time.perf_counter() - t0, "programa": programa}
    if intermedios:
        r["intermedios"] = _intermedios_nf(programa)
    if bloques:
        r["bloques"] = {}
        for nombre, ini, fin in BLOQUES_NF:
            rango = (programa.direccion(ini), programa.direccion(fin))
            r["bloques"][nombre] = medir_nativo(
                programa, VentanaRangos((rango,))).dentro.instrucciones
    return r


def verificar_nf(entrada, r, costo=None):
    """Discrepancias de N-F (o de N-D, con costo=modelo_costo_nd) frente al modelo
    aritmético, al contrato y al modelo de costo NATIVO (lista vacía = OK). R7 se verifica con
    la captura del driver (ver fuente_nf y verificar_lf)."""
    m = r["medicion"]
    va = modelo_aritmetico(entrada)
    costo = (costo or modelo_costo_nativo)(entrada)
    programa = r["programa"]
    problemas = []
    if dict(m.fuera.por_mnemonico) != FUERA_NATIVA:
        problemas.append(f"fuera de la ventana: {dict(m.fuera.por_mnemonico)} (R7 no se preservó)")
    if m.pc_final != programa.direccion("NF_DRV_FIN") + 2:
        problemas.append(f"PC final x{m.pc_final:04X} (R7 no se preservó)")
    if m.estado != "HALTED" or m.llamadas != 1:
        problemas.append(f"terminó en {m.estado}, {m.llamadas} llamadas")
    if m.registros[0] != va["R0"]:
        problemas.append(f"R0 = x{m.registros[0]:04X}, modelo x{va['R0']:04X}")
    for reg, valor in {1: 0x1B1B, 2: 0x2C2C, 3: 0x3D3D, 4: 0x4E4E, 5: 0x5F5F, 6: PILA_NF}.items():
        if m.registros[reg] != valor:
            problemas.append(f"R{reg} no se conservó")
    if m.dentro.instrucciones != sum(costo.values()):
        problemas.append(f"dinámicas = {m.dentro.instrucciones}, modelo {sum(costo.values())}")
    if "intermedios" in r:
        for k in (INTERMEDIOS if not va["error"] else ("ENTRADA_ANGULO",)):
            if r["intermedios"][k] != va[k]:
                problemas.append(f"{k} = x{r['intermedios'][k]:04X}, modelo x{va[k]:04X}")
    if "bloques" in r:
        for nombre, _, _ in BLOQUES_NF:
            if r["bloques"][nombre] != costo[nombre]:
                problemas.append(f"{nombre}: medido {r['bloques'][nombre]}, modelo {costo[nombre]}")
    return problemas


# ======================================================================
# L-D y N-D: división directa por 4096, generadas desde L-F y N-F
# ======================================================================
# Las cuatro divisiones por 4096 de la rutina: (sufijo, etiqueta del bucle, etiqueta de fin,
# grupo de datos de N-F que tiene su -4096).
DIVISIONES_4096 = (
    ("X2", "BUCLE_DIV4096", "FIN_DIV4096", "B"),
    ("X3", "BUCLE_DIV_X3", "FIN_DIV_X3", "C"),
    ("X5", "BUCLE_DIV_X5", "FIN_DIV_X5", "D"),
    ("T4", "BUCLE_DIV4096_T4", "FIN_DIV4096_T4", "F"),
)
# Constantes que agrega L-D (máscaras de los bits 12, 13 y 14), después de NEG1800.
MASCARAS_LD = "DD_M12 .FILL x1000\nDD_M13 .FILL x2000\nDD_M14 .FILL x4000"


def _codigo(linea):
    return " ".join(linea.split(";")[0].replace(",", " , ").split()).replace(" , ", ", ")


def _sustituir_division(texto, bucle, fin, previas, nuevo):
    """Reemplaza [preparación de la división .. etiqueta `fin`) por `nuevo`.

    `previas` son las instrucciones de preparación que deben preceder a la etiqueta `bucle`
    (se comprueban exactamente). La etiqueta `fin` y todo lo que sigue quedan iguales."""
    lineas = texto.split("\n")

    def etiqueta(linea):
        c = _codigo(linea)
        return c[:-1] if c.endswith(":") else c

    (i,) = [n for n, l in enumerate(lineas) if etiqueta(l) == bucle]
    (j,) = [n for n, l in enumerate(lineas) if etiqueta(l) == fin]
    encontradas, k = [], i
    while len(encontradas) < len(previas):
        k -= 1
        if _codigo(lineas[k]):
            encontradas.insert(0, (k, _codigo(lineas[k])))
    if [c for _, c in encontradas] != list(previas):
        raise ValueError(f"{bucle}: la preparación no es la esperada: {encontradas}")
    if not i < j:
        raise ValueError(f"{fin} no sigue a {bucle}")
    return "\n".join(lineas[:encontradas[0][0]] + nuevo.split("\n") + lineas[j:])


def division_directa_lc3(sufijo, fin):
    """L-D: R2 = 8*R5 + bits 14-12 de R4 (= floor((32768*R5 + R4) / 4096), con R4 < 32768).
    Usa R1 y R7 como temporales (no se leen después: ver el informe de la etapa 4)."""
    return "\n".join([
        f"; --- L-D: división directa por 4096 (Q = 8*R5 + bits 14-12 de R4) ---",
        "    ADD R2, R5, R5          ; 2*R5",
        "    ADD R2, R2, R2          ; 4*R5",
        "    ADD R2, R2, R2          ; 8*R5",
        "    LD R1, DD_M12           ; bit 12 de R4 -> +1",
        "    AND R7, R4, R1",
        f"    BRz DD_{sufijo}_13",
        "    ADD R2, R2, #1",
        f"DD_{sufijo}_13",
        "    LD R1, DD_M13           ; bit 13 de R4 -> +2",
        "    AND R7, R4, R1",
        f"    BRz DD_{sufijo}_14",
        "    ADD R2, R2, #2",
        f"DD_{sufijo}_14",
        "    LD R1, DD_M14           ; bit 14 de R4 -> +4",
        "    AND R7, R4, R1",
        f"    BRz {fin}",
        "    ADD R2, R2, #4",
    ])


def division_directa_nativa():
    """N-D: R2 = (R5 SHL 3) OR (R4 SHR 12). Los tres bits bajos de R5 SHL 3 son 0 y
    R4 SHR 12 <= 7, así que OR = suma. R7 es temporal (no se lee después)."""
    return "\n".join([
        "; --- N-D: división directa por 4096: Q = (R5 SHL 3) OR (R4 SHR 12) ---",
        "    SHL R2, R5, #3          ; 8*R5",
        "    SHR R7, R4, #12         ; floor(R4 / 4096): bits 14-12 (R4 < 32768)",
        "    OR R2, R2, R7",
    ])


def rutina_ld():
    """L-D: el texto de L-F con las cuatro divisiones por 4096 sustituidas y las máscaras."""
    t = rutina_lf()
    for sufijo, bucle, fin, _ in DIVISIONES_4096:
        t = _sustituir_division(t, bucle, fin, ("AND R2, R2, #0", "LD R1, NEG4096"),
                                division_directa_lc3(sufijo, fin))
    ancla = "NEG1800  .FILL #-1800"
    if t.count(ancla) != 1:
        raise ValueError("no se encontró NEG1800 en L-F")
    return t.replace(ancla, ancla + "\n" + MASCARAS_LD)


def rutina_nd():
    """N-D: el texto de N-F con las cuatro divisiones por 4096 sustituidas."""
    t = rutina_nf()
    for _, bucle, fin, grupo in DIVISIONES_4096:
        t = _sustituir_division(t, bucle, fin, ("AND R2, R2, #0", f"LEA R1, NEG4096_{grupo}",
                                                "LDW R1, R1, #0"), division_directa_nativa())
    return t


def estaticas_ld():
    from lc3.assembler.lexer import lex
    from lc3.assembler.parser import Instruction, parse
    lineas, diag_lex = lex(".ORIG x3000\n" + rutina_ld() + "\n.END\n")
    programa, diag_parse = parse(lineas)
    errores = [d for d in tuple(diag_lex) + tuple(diag_parse) if d.severity.name == "ERROR"]
    if errores:
        raise ValueError(f"L-D no se pudo analizar: {errores}")
    return sum(isinstance(linea.statement, Instruction) for linea in programa.lines)


def estaticas_nd():
    from assembler.parser import Instruction, parse_program
    programa = parse_program(".ORIG x3000\n" + rutina_nd() + "\n.END\n")
    return sum(isinstance(linea.statement, Instruction) for linea in programa.lines)


# Las cuatro variantes: medición, verificación, modelo de costo y bloques.
VARIANTES = {
    "L-F": dict(isa="LC-3", rutina=rutina_lf, costo=modelo_costo, bloques=BLOQUES),
    "L-D": dict(isa="LC-3", rutina=rutina_ld, costo=modelo_costo_ld, bloques=BLOQUES),
    "N-F": dict(isa="nativa", rutina=rutina_nf, costo=modelo_costo_nativo, bloques=BLOQUES_NF),
    "N-D": dict(isa="nativa", rutina=rutina_nd, costo=modelo_costo_nd, bloques=BLOQUES_NF),
}


def medir_variante(variante, entrada, intermedios=False, bloques=False):
    v = VARIANTES[variante]
    medir = medir_lf if v["isa"] == "LC-3" else medir_nf
    return medir(entrada, intermedios=intermedios, bloques=bloques, rutina=v["rutina"]())


def verificar_variante(variante, entrada, r):
    v = VARIANTES[variante]
    verificar = verificar_lf if v["isa"] == "LC-3" else verificar_nf
    return verificar(entrada, r, costo=v["costo"])


def division_directa_exhaustiva(isa, altos=(0, 1, 4895, 8191)):
    """Ejecuta en el simulador el tramo de división directa de x2 (B4) para TODOS los R4 de
    0 a 32767 y los R5 de `altos`, y devuelve los casos en que R2 != floor((32768*R5+R4)/4096)
    mod 2^16 (lista vacía = equivalente). El resto de la rutina no se ejecuta: se fijan R4, R5
    y el PC en el inicio del tramo y se avanza hasta FIN_DIV4096."""
    if isa == "LC-3":
        from lc3.simulator.runner import create_cpu
        programa = programa_lf(600, rutina_ld())

        def cpu_nueva():
            return create_cpu(programa.image, input_text="")
    else:
        import io
        from simulator.cpu import CPU
        from simulator.traps import ConsoleIO
        programa = programa_nf(600, rutina_nd())

        def cpu_nueva():
            c = CPU(io=ConsoleIO(io.StringIO(""), io.StringIO()))
            c.load_program(programa.data, programa.origin)
            return c
    inicio, fin = programa.direccion("FIN_CUADRADO"), programa.direccion("FIN_DIV4096")
    fallas = []
    cpu = cpu_nueva()
    for alto in altos:
        for bajo in range(BASE):
            cpu.registers.write(4, bajo)
            cpu.registers.write(5, alto)
            cpu.registers.pc = inicio
            pasos = 0
            while cpu.registers.pc != fin:
                cpu.step()
                pasos += 1
                if pasos > 32:
                    raise RuntimeError("el tramo no llegó a FIN_DIV4096")
            esperado = ((alto * BASE + bajo) // 4096) & M16
            if cpu.registers.values()[2] != esperado:
                fallas.append((alto, bajo, cpu.registers.values()[2], esperado))
    return fallas


def datos_ejecutados_lc3(entrada, rutina=None):
    """Instrucciones ejecutadas con el PC en los datos de L-F (o L-D): antes de CALCULAR_SENO
    y después del RET final (debe ser 0)."""
    programa = programa_lf(entrada, rutina)
    rangos = ((programa.direccion("ANGULO"), programa.direccion(ENTRADA)),
              (programa.direccion("T2_Q12"), programa.direccion("SENO_Q12") + 1))
    return medir_lc3(programa, VentanaRangos(rangos)).dentro.instrucciones


def datos_ejecutados_nf(entrada, rutina=None):
    """Instrucciones ejecutadas con el PC dentro de algún grupo de datos de N-F (o N-D)
    (debe ser 0)."""
    from benchmark_comparativo.medicion import medir_nativo
    programa = programa_nf(entrada, rutina)
    rangos = tuple((programa.direccion(a), programa.direccion(b)) for _, a, b in GRUPOS_NF)
    rangos += ((programa.direccion("T2_Q12"), programa.direccion(ENTRADA)),)   # datos previos
    return medir_nativo(programa, VentanaRangos(rangos)).dentro.instrucciones


def alcances_nf(rutina=None):
    """Offsets mínimo y máximo usados por N-F (o N-D), decodificando la imagen: LEA (bytes,
    límite -128..127), BR (palabras, -128..127) y LDW/STW (bytes, -16..15)."""
    from simulator.decoder import decode
    programa = programa_nf(600, rutina)
    ini, fin = programa.direccion(ENTRADA), programa.direccion("NF_FIN")
    datos = [(programa.direccion(a), programa.direccion(b)) for _, a, b in GRUPOS_NF]
    maximos = {}
    for d in range(ini, fin, 2):
        if any(a <= d < b for a, b in datos):
            continue
        k = d - programa.origin
        palabra = int.from_bytes(programa.data[k:k + 2], "little")
        ins = decode(palabra)
        if ins.mnemonic in ("LEA", "BR", "LDW", "STW"):
            off = ins.offset
            maximos.setdefault(ins.mnemonic, (0, 0))
            lo, hi = maximos[ins.mnemonic]
            maximos[ins.mnemonic] = (min(lo, off), max(hi, off))
    return maximos


# ======================================================================
# Informe de la etapa 1
# ======================================================================
def informe_etapa1(angulos=ANGULOS_ETAPA1, bloques=True):
    import math
    carpeta = carpeta_original()
    if carpeta is None:
        return "No se encontró g21_senotaylor_subrutina.asm (variable LC3_BENCHMARK_DIR)."
    lineas = ["| Ángulo | Motivo | R0 original | R0 modelo | Dinámicas medidas | Modelo | "
              "Segundos | Coincide |", "|---:|---|---|---|---:|---:|---:|---|"]
    detalles = []
    for a, motivo in angulos:
        r, problemas = comparar(a, carpeta, bloques=bloques)
        m = r["medicion"]
        lineas.append(f"| {a} | {motivo} | x{m.registros[0]:04X} | x{r['modelo']['R0']:04X} | "
                      f"{m.dentro.instrucciones} | {sum(r['costo'].values())} | "
                      f"{r['segundos']:.2f} | {'sí' if not problemas else 'NO'} |")
        inter = ", ".join(f"{k}=x{r['intermedios'][k]:04X}" for k in INTERMEDIOS)
        detalles.append(f"- {a}: {inter}")
        if bloques:
            detalles.append("  bloques medidos/modelo: " + ", ".join(
                f"{n} {r['bloques'][n]}/{r['costo'][n]}" for n, _, _ in BLOQUES))
        if not r["modelo"]["error"]:
            ideal = math.sin(math.radians(a / 10))
            detalles.append(f"  informativo: sin ideal {ideal:.6f}, obtenido "
                            f"{_s16(m.registros[0]) / 4096:.6f}, "
                            f"{(_s16(m.registros[0]) - ideal * 4096):+.2f} LSB")
        detalles.append(f"  ventana: total {m.total.instrucciones}, dentro {m.dentro.instrucciones}"
                        f", BR {m.dentro.saltos_br}/{m.dentro.saltos_br_tomados}, lect/escr "
                        f"{m.dentro.lecturas_datos}/{m.dentro.escrituras_datos}")
        for p in problemas:
            detalles.append(f"  DISCREPANCIA: {p}")
    return "\n".join(lineas + [""] + detalles)


def informe_lf():
    """Etapa 2: los casos funcionales de L-F frente al modelo (tabla)."""
    lineas = ["| Grupo | Entrada | R0 L-F | R0 modelo | Dinámicas | Modelo | Segundos | OK |",
              "|---|---|---|---|---:|---:|---:|---|"]
    total = 0.0
    for grupo, entradas in CASOS.items():
        for e in entradas:
            r = medir_lf(e)
            m = r["medicion"]
            problemas = verificar_lf(e, r)
            total += r["segundos"]
            lineas.append(f"| {grupo} | {_s16(e)} (x{e & M16:04X}) | x{m.registros[0]:04X} | "
                          f"x{modelo_aritmetico(e)['R0']:04X} | {m.dentro.instrucciones} | "
                          f"{sum(modelo_costo(e).values())} | {r['segundos']:.2f} | "
                          f"{'sí' if not problemas else 'NO: ' + '; '.join(problemas)} |")
    lineas.append(f"\nTiempo de medición de los {len(TODOS)} casos: {total:.1f} s "
                  f"(caso aleatorio, semilla {SEMILLA}: {ALEATORIO}).")
    return "\n".join(lineas)


def informe_nf():
    """Etapa 3: los 30 casos de N-F frente al modelo y a L-F (tabla)."""
    lineas = ["| Grupo | Entrada | R0 N-F | R0 L-F | Dinámicas N-F | Modelo nativo | L-F | "
              "N-F − L-F | Seg. N-F | OK |", "|---|---|---|---|---:|---:|---:|---:|---:|---|"]
    total = 0.0
    for grupo, entradas in CASOS.items():
        for e in entradas:
            rn, rl = medir_nf(e), medir_lf(e)
            mn, ml = rn["medicion"], rl["medicion"]
            problemas = verificar_nf(e, rn) + [f"L-F: {x}" for x in verificar_lf(e, rl)]
            if mn.registros[0] != ml.registros[0]:
                problemas.append("R0 distinto de L-F")
            total += rn["segundos"]
            dn, dl = mn.dentro.instrucciones, ml.dentro.instrucciones
            lineas.append(f"| {grupo} | {_s16(e)} | x{mn.registros[0]:04X} | x{ml.registros[0]:04X} | "
                          f"{dn} | {sum(modelo_costo_nativo(e).values())} | {dl} | {dn - dl:+d} | "
                          f"{rn['segundos']:.2f} | {'sí' if not problemas else 'NO: ' + '; '.join(problemas)} |")
    lineas.append(f"\nTiempo de medición de N-F en los {len(TODOS)} casos: {total:.1f} s.")
    return "\n".join(lineas)


if __name__ == "__main__":
    if "--etapa1" in sys.argv[1:]:
        print(informe_etapa1(bloques="--sin-bloques" not in sys.argv[1:]))
    elif "--lf" in sys.argv[1:]:
        print(informe_lf())
    else:
        print(informe_nf())
