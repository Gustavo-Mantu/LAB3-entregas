"""
casos_c5.py - Drivers C5: una llamada aislada a una función pública por caso.

CÓMO SE OBTIENE CADA VALOR ESPERADO
-----------------------------------
Solo del CONTRATO ESCRITO en el propio módulo (encabezado o comentario del código,
citado en `fuente`) o de una fórmula exacta que ese contrato define (producto exacto,
truncamiento hacia cero, redondeo al más cercano). Nunca de ejecutar el programa. Si
el contrato no permite calcular un valor, el caso no se escribe y la falta queda en
SIN_CONTRATO.

alcance
  "total"    el caso comprueba el resultado principal de la función
  "parcial"  comprueba solo un borde (dominio inválido, preservación, un caso trivial):
             no alcanza para dar N5 por bueno

tolerancia
  Solo cuando el contrato la declara (p. ej. g1: "error típico: 1 LSB"); el informe
  marca esos casos como aprobados POR TOLERANCIA.

REGISTROS
---------
Los registros de entrada no usados reciben un centinela (harness.SENTINELS). El de
llamada (R5 por defecto) entra con la dirección de la función. `preserva` lista los
registros que el contrato dice conservar: se comparan con su valor de entrada. R7 no
se puede comprobar (lo escriben JSRR y HALT). `preserva_r6`: R6 vuelve igual (pila).
"""

from dataclasses import dataclass, field
from math import isqrt
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class CaseC5:
    id: str
    module: str
    function: str
    title: str
    contract: str
    source: str
    registers: Dict[int, object] = field(default_factory=dict)
    data: Tuple = ()
    input_text: str = ""
    call_register: int = 5
    expect: Dict[int, int] = field(default_factory=dict)            # registro -> valor
    expect_symbols: Dict[Tuple[str, str], int] = field(default_factory=dict)
    expect_memory: Dict[Tuple[str, int], int] = field(default_factory=dict)   # (etiqueta del driver, offset)
    expect_string: Dict[str, str] = field(default_factory=dict)      # etiqueta del driver -> cadena
    expect_output: Optional[str] = None                              # expresión regular completa
    preserve: Tuple[int, ...] = ()
    preserve_r6: bool = False
    tolerance: Optional[Dict[int, int]] = None                      # registro -> LSB admitidos
    tolerance_source: str = ""
    scope: str = "total"
    max_steps: int = 200_000


# ----------------------------------------------------------------------
# Fórmulas exactas que definen los contratos
# ----------------------------------------------------------------------
def w(value):
    return value & 0xFFFF


def product32(a, b):
    """Producto exacto con signo de dos palabras, como par (alta, baja)."""
    p = (_s(a) * _s(b)) & 0xFFFFFFFF
    return p >> 16, p & 0xFFFF


def booth_res(a, b):
    """g18: RES = P[23:8] del producto exacto de 32 bits."""
    p = (_s(a) * _s(b)) & 0xFFFFFFFF
    return (p >> 8) & 0xFFFF


def div_trunc(a, b, s):
    """g10: cociente a*2^s/b truncado hacia cero."""
    num, den = _s(a) << s, _s(b)
    q = abs(num) // abs(den)
    return w(q if (num < 0) == (den < 0) else -q)


def sqrt_q69_nearest(x):
    """g23: raíz de x (Q7.8) en Q6.9 redondeada al más cercano = nint(sqrt(1024*x))."""
    n = 1024 * x
    r = isqrt(n)
    return r + 1 if 4 * n >= (2 * r + 1) ** 2 else r


def _s(value):
    value &= 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


def rotl16pair(a, b, n):
    """g27 CIRCLSH: A' = A<<n con los bits salientes de B, y viceversa."""
    for _ in range(n):
        a, b = ((a << 1) | (b >> 15)) & 0xFFFF, ((b << 1) | (a >> 15)) & 0xFFFF
    return a, b


def rotl32(hi, lo, n):
    """g9 SQ9_ROTL32: (hi:lo) rotado 32 bits n posiciones a la izquierda."""
    v = (hi << 16) | lo
    v = ((v << n) | (v >> (32 - n))) & 0xFFFFFFFF if n else v
    return v >> 16, v & 0xFFFF


# ----------------------------------------------------------------------
# Casos
# ----------------------------------------------------------------------
G1, G3, G4, G5, G6 = ("g1_cordic_division", "g3_MultiplicacionSHIFTandADD", "g4_potencia",
                      "g5_Mul_Sucesiva_POW", "g6_EXP")
G7D, G7M, G9H, G9D, G9Q = ("g7_mcd", "g7_mcm", "g9_sq9_math_helpers", "g9_sqrt_nr_dq16",
                           "g9_sqrt_nr_q8")
G10, G11, G14, G15, G18 = ("g10_division_larga", "g11_CORDICLog", "g14_log_borchardt_q8_7",
                           "g15_G15_Q312_Q78", "g18_booth")
G19, G20, G22, G23, G24, G30 = ("g19_cordic_multiplicacion", "g20_Cordic_reduccion_de_argumento",
                                "g22_Tabla_SIN_y_COS", "g23_modulo_sqrt_nr",
                                "g24_conversor_lc3_max", "g30_seno_cheb_pade")


def _cases():
    c = []
    add = c.append

    # g1 CORDIC_DIV -------------------------------------------------------
    k = dict(module=G1, function="CORDIC_DIV", source="lib/g1_cordic_division.asm:5-12",
             contract="R0=y0, R1=x0 (Q15, x0>0, |y0|<x0) -> R0=y0/x0 en Q15; error típico 1 LSB; "
                      "conserva R1-R5 y R6",
             preserve=(1, 2, 3, 4), preserve_r6=True, tolerance={0: 1},
             tolerance_source="lib/g1_cordic_division.asm:11 (\"error tipico: 1 LSB\")")
    add(CaseC5("C5-g1-1", title="0.25 / 0.5 = 0.5 (x4000)", registers={0: 0x2000, 1: 0x4000},
               expect={0: 0x4000}, **k))
    add(CaseC5("C5-g1-2", title="-0.25 / 0.5 = -0.5 (xC000)", registers={0: w(-0x2000), 1: 0x4000},
               expect={0: 0xC000}, **k))

    # g3 MULTIPLICARSHIFTANDADD --------------------------------------------
    k = dict(module=G3, function="MULTIPLICARSHIFTANDADD",
             source="lib/g3_MultiplicacionSHIFTandADD.asm:1-10",
             contract="R0, R1 Q8.8 -> R0:R1 = producto Q16.16 (R0 alta, R1 baja); conserva R2-R5",
             preserve=(2, 3, 4))
    for i, (a, b, title) in enumerate([
            (0x0DD4, 0xF8C3, "13.828125 x -7.23828125 (operandos del menú, op. 14)"),
            (0x3000, 0x0003, "x3000 x x0003: palabra baja positiva + positiva con bit 15"),
            (0x0100, 0x0100, "1.0 x 1.0"),
            (0x0001, 0x0001, "1/256 x 1/256"),
            (0x7FFF, 0x7FFF, "máximo positivo al cuadrado"),
            (0xFF00, 0x0200, "-1.0 x 2.0")], 1):
        hi, lo = product32(a, b)
        add(CaseC5(f"C5-g3-{i}", title=title, registers={0: a, 1: b}, expect={0: hi, 1: lo}, **k))

    # g4 EXP_RAPIDA ---------------------------------------------------------
    k = dict(module=G4, function="EXP_RAPIDA", source="lib/g4_potencia.asm:2-12",
             contract="R0=base, R1=exponente -> R0=base^exponente; R1-R5 callee-saved",
             preserve=(1, 2, 3, 4))
    for i, (b, e) in enumerate([(-2, 5), (7, 0), (3, 4), (-3, 3), (2, 14)], 1):
        add(CaseC5(f"C5-g4-{i}", title=f"({b})^{e} = {b ** e}", registers={0: w(b), 1: e},
                   expect={0: w(b ** e)}, **k))

    # g5 Mul_Sucesiva_POW ---------------------------------------------------
    k = dict(module=G5, function="Mul_Sucesiva_POW", source="lib/g5_Mul_Sucesiva_POW.asm:3-25",
             contract="R0=A (Q7.8), R1=B entero -> R0=A^B (Q7.8); x8000 si error (B<0, 0^0, "
                      "overflow); B=0 y A<>0 -> 1.00; A=0 y B>0 -> 0; conserva R1-R5 y R6",
             preserve=(1, 2, 3, 4), preserve_r6=True)
    for i, (a, b, exp, title) in enumerate([
            (0x0200, 3, 0x0800, "2.0^3 = 8.0"),
            (0x0180, 2, 0x0240, "1.5^2 = 2.25 (exacto en Q7.8)"),
            (w(-512), 5, w(-32 * 256), "(-2.0)^5 = -32.0 (operandos del menú, op. 11)"),
            (0x0300, 0, 0x0100, "3.0^0 = 1.00"),
            (0x0000, 0, 0x8000, "0^0 -> error x8000"),
            (0x0200, w(-1), 0x8000, "exponente negativo -> error x8000"),
            (0x0000, 5, 0x0000, "0^5 = 0"),
            (0x1000, 2, 0x8000, "16.0^2 = 256 no entra en Q7.8 -> x8000")], 1):
        add(CaseC5(f"C5-g5-{i}", title=title, registers={0: a, 1: b}, expect={0: exp}, **k))

    # g6 EXP_Q3_12 ----------------------------------------------------------
    k = dict(module=G6, function="EXP_Q3_12", source="lib/g6_EXP.asm:2-12",
             contract="R0 Q3.12 -> R0 Q7.8; ejemplos R0=x3000 -> x1416 y R0=x1000 -> x02B8; "
                      "EST_EXP=0 y NUM_ITER=6 en el cálculo normal; conserva R1-R5 y R7; "
                      "R6 no se modifica",
             preserve=(1, 2, 3, 4), preserve_r6=True)
    add(CaseC5("C5-g6-1", title="e^1: x1000 -> x02B8 (ejemplo del encabezado)",
               registers={0: 0x1000}, expect={0: 0x02B8},
               expect_symbols={(G6, "EST_EXP"): 0, (G6, "NUM_ITER"): 6}, **k))
    add(CaseC5("C5-g6-2", title="e^3: x3000 -> x1416 (ejemplo del encabezado)",
               registers={0: 0x3000}, expect={0: 0x1416},
               expect_symbols={(G6, "EST_EXP"): 0, (G6, "NUM_ITER"): 6}, **k))

    # g7 MCD / MCM ------------------------------------------------------------
    k = dict(module=G7D, function="MCD", source="lib/g7_mcd.asm:7-13",
             contract="R0=a, R1=b -> R0=MCD(|a|,|b|) exacto; MCD(0,b)=|b|, MCD(a,0)=|a|, "
                      "MCD(0,0)=0; preserva R1-R3",
             preserve=(1, 2, 3))
    for i, (a, b, exp) in enumerate([(48, 18, 6), (-48, 18, 6), (0, -7, 7), (9, 0, 9), (0, 0, 0),
                                     (32767, 1, 1)], 1):
        add(CaseC5(f"C5-g7mcd-{i}", title=f"MCD({a}, {b}) = {exp}", registers={0: w(a), 1: w(b)},
                   expect={0: exp}, max_steps=400_000, **k))
    k = dict(module=G7M, function="MCM", source="lib/g7_mcm.asm:8-17",
             contract="R0=a, R1=b -> R0=MCM(|a|,|b|) exacto; a=0 o b=0 -> 0; MCM>32767 -> x8000; "
                      "preserva R1-R5",
             preserve=(1, 2, 3, 4))
    for i, (a, b, exp) in enumerate([(6, 8, 24), (16, 38, 304), (0, 5, 0), (-4, 6, 12),
                                     (32767, 32766, 0x8000)], 1):
        add(CaseC5(f"C5-g7mcm-{i}", title=f"MCM({a}, {b}) = {'x8000' if exp == 0x8000 else exp}",
                   registers={0: w(a), 1: w(b)}, expect={0: exp}, max_steps=800_000, **k))

    # g9 auxiliares, SQRT_NR_Q8 y SQRT_NR_DQ16 ----------------------------------
    k = dict(module=G9H, function="SQ9_ROTL32", source="lib/g9_sq9_math_helpers.asm:2-4",
             contract="R0=alta, R1=baja, R2=n -> (R0:R1) rotado n bits a la izquierda; "
                      "conserva R2, R3", preserve=(2, 3))
    for i, (hi, lo, n) in enumerate([(0x8001, 0x0001, 1), (0x1234, 0xABCD, 8), (0xF0F0, 0x0F0F, 0),
                                     (0x8000, 0x0000, 31)], 1):
        rh, rl = rotl32(hi, lo, n)
        add(CaseC5(f"C5-g9rot-{i}", title=f"ROTL32(x{hi:04X}:x{lo:04X}, {n})",
                   registers={0: hi, 1: lo, 2: n}, expect={0: rh, 1: rl}, **k))
    add(CaseC5("C5-g9cin-1", module=G9H, function="SQ9_DQ16_TO_Q8",
               title="Q15.16 2.5 -> Q7.8 x0280 (exacto)",
               source="lib/g9_sq9_math_helpers.asm:32",
               contract="Q15.16 (R0:R1) -> Q7.8 (R0), redondeo a 8 bits",
               registers={0: 0x0002, 1: 0x8000}, expect={0: 0x0280}, preserve=(1, 2)))
    add(CaseC5("C5-g9cin-2", module=G9H, function="SQ9_DQ16_TO_Q8",
               title="0.75 LSB se redondea hacia arriba (x0001)",
               source="lib/g9_sq9_math_helpers.asm:32",
               contract="Q15.16 (R0:R1) -> Q7.8 (R0), redondeo a 8 bits (no truncamiento)",
               registers={0: 0x0000, 1: 0x00C0}, expect={0: 0x0001}, preserve=(1, 2)))
    add(CaseC5("C5-g9cin-3", module=G9H, function="SQ9_DQ16_TO_Q8",
               title="0.25 LSB se redondea hacia abajo (x0000)",
               source="lib/g9_sq9_math_helpers.asm:32",
               contract="Q15.16 (R0:R1) -> Q7.8 (R0), redondeo a 8 bits",
               registers={0: 0x0000, 1: 0x0040}, expect={0: 0x0000}, preserve=(1, 2)))
    for i, (q8, hi, lo) in enumerate([(0x0180, 0x0001, 0x8000), (0xFF80, 0xFFFF, 0x8000),
                                      (0x7FFF, 0x007F, 0xFF00)], 1):
        add(CaseC5(f"C5-g9cout-{i}", module=G9H, function="SQ9_Q8_TO_DQ16",
                   title=f"Q7.8 x{q8:04X} -> Q15.16 x{hi:04X}:x{lo:04X}",
                   source="lib/g9_sq9_math_helpers.asm:52",
                   contract="Conversor Q7.8 (R0) -> Q15.16 (R0:R1)",
                   registers={0: q8}, expect={0: hi, 1: lo}, preserve=(2,)))
    k = dict(module=G9Q, function="SQRT_NR_Q8", source="lib/g9_sqrt_nr_q8.asm:4-11",
             contract="R0=x Q7.8 con 4<=x<=16; R0=0 si está fuera de rango; conserva R1-R7",
             preserve=(1, 2, 3, 4), preserve_r6=True, scope="parcial")
    add(CaseC5("C5-g9q8-1", title="3.0 está fuera de rango -> 0", registers={0: 0x0300},
               expect={0: 0}, **k))
    add(CaseC5("C5-g9q8-2", title="16.004 está fuera de rango -> 0", registers={0: 0x1001},
               expect={0: 0}, **k))
    k = dict(module=G9D, function="SQRT_NR_DQ16", source="lib/g9_sqrt_nr_dq16.asm:3-6",
             contract="Q15.16 R0:R1 -> sqrt Q15.16; negativos retornan cero; R2-R7 preservados",
             preserve=(2, 3, 4), preserve_r6=True, scope="parcial")
    add(CaseC5("C5-g9dq-1", title="negativo -> 0", registers={0: 0xFFFF, 1: 0x0000},
               expect={0: 0}, **k))
    add(CaseC5("C5-g9dq-2", title="sqrt(0) = 0", registers={0: 0, 1: 0}, expect={0: 0, 1: 0}, **k))

    # g10 DIVIDIR y DIV_LONG ---------------------------------------------------
    k = dict(module=G10, function="DIVIDIR", source="lib/g10_division_larga.asm:5-18",
             contract="R0=a, R1=b, R2=s -> R0=a*2^s/b truncado hacia cero; b=0 -> R0=0 y "
                      "ESTADO=1; no entra -> x7FFF o x8000 y ESTADO=2; preserva R1-R5",
             preserve=(1, 2, 3, 4))
    for i, (a, b, s, exp, est, title) in enumerate([
            (6, 3, 0, None, 0, "6 / 3 = 2"),
            (w(-7), 2, 0, None, 0, "-7 / 2 = -3 (truncado hacia cero)"),
            (1630, 828, 8, None, 0, "Q7.8 6.367 / 3.234 con s=8"),
            (5, 0, 0, 0x0000, 1, "divisor 0 -> R0=0, ESTADO=1"),
            (0x4000, 1, 8, 0x7FFF, 2, "cociente positivo que no entra -> x7FFF, ESTADO=2"),
            (w(-0x4000), 1, 8, 0x8000, 2, "cociente negativo que no entra -> x8000, ESTADO=2")], 1):
        add(CaseC5(f"C5-g10-{i}", title=title, registers={0: a, 1: b, 2: s},
                   expect={0: div_trunc(a, b, s) if exp is None else exp},
                   expect_symbols={(G10, "ESTADO"): est}, **k))
    k = dict(module=G10, function="DIV_LONG", source="lib/g10_division_larga.asm:29-34",
             contract="R0=a, R1=b (Q7.8) -> R0=a/b en Q7.8 (DIVIDIR con s=8); preserva R1-R7; "
                      "ESTADO igual que DIVIDIR",
             preserve=(1, 2, 3, 4))
    for i, (a, b, est, title) in enumerate([
            (1630, 828, 0, "6.367 / 3.234 (operandos del menú, op. 16)"),
            (w(-1630), 828, 0, "-6.367 / 3.234"),
            (0x0100, 0, 1, "divisor 0 -> 0, ESTADO=1")], 1):
        add(CaseC5(f"C5-g10dl-{i}", title=title, registers={0: a, 1: b},
                   expect={0: 0 if b == 0 else div_trunc(a, b, 8)},
                   expect_symbols={(G10, "ESTADO"): est}, **k))

    # g11 CORDIC_LOG_BASE -------------------------------------------------------
    k = dict(module=G11, function="CORDIC_LOG_BASE", source="lib/g11_CORDICLog.asm:2-7",
             contract="R0=m Q3.12 -> ln(m) Q3.12; m<=0 -> x8000; conserva R1-R7",
             preserve=(1, 2, 3, 4), preserve_r6=True, scope="parcial")
    add(CaseC5("C5-g11-1", title="ln(0) -> x8000", registers={0: 0}, expect={0: 0x8000}, **k))
    add(CaseC5("C5-g11-2", title="ln(-1.0) -> x8000", registers={0: w(-4096)},
               expect={0: 0x8000}, **k))

    # g14 LOG_BORCHARDT_Q8_7 (entrada documentada del módulo) ---------------------
    k = dict(module=G14, function="LOG_BORCHARDT_Q8_7",
             source="lib/g14_log_borchardt_q8_7.asm:14-17",
             contract="x<=0 -> dominio inválido, devuelve -1; b<=0 -> base inválida, devuelve -1",
             scope="parcial")
    add(CaseC5("C5-g14-1", title="x = 0 -> -1", registers={0: 0, 1: 0x0100}, expect={0: 0xFFFF}, **k))
    add(CaseC5("C5-g14-2", title="b = 0 -> -1", registers={0: 0x0100, 1: 0}, expect={0: 0xFFFF}, **k))

    add(CaseC5("C5-g14-3", module=G14, function="LN_GENERAL_Q8_7",
               title="ln(1.5) en Q8.7: solo ejecución (recorre TABLA_SQRT; sin valor documentado)",
               source="lib/g14_log_borchardt_q8_7.asm:53-56, 199-220",
               contract="sin contrato de resultado: el caso solo comprueba que el camino de la "
                        "tabla termina (N4) y que la pila queda igual",
               registers={0: 192}, preserve_r6=True, scope="parcial"))

    # g15 G15_Q312_Q78 -----------------------------------------------------------
    add(CaseC5("C5-g15-1", module=G15, function="G15_Q312_Q78",
               title="516 (Q3.12) -> 32 (Q7.8), ejemplo del encabezado",
               source="lib/g15_G15_Q312_Q78.asm:1-4",
               contract="Con ENTRADA = 516, SALIDA debe quedar en 32",
               registers={0: 516}, expect={0: 32}))

    # g18 MULT_BOOTH ---------------------------------------------------------------
    k = dict(module=G18, function="MULT_BOOTH", source="lib/g18_booth.asm:10-18, 31-36",
             contract="R0=X, R1=Y (Q7.8) -> R0 = P[23:8] del producto de 32 bits; OVFV=0 si PH "
                      "está en [-128,127]; conserva R1-R5; R6 vuelve igual",
             preserve=(1, 2, 3, 4), preserve_r6=True)
    for i, (a, b, title) in enumerate([
            (0x0DD4, 0xF8C3, "13.828125 x -7.23828125 (operandos del menú, op. 15)"),
            (0x0D44, 0xF8C3, "13.265625 x -7.23828125"),
            (0x0200, 0x0300, "2.0 x 3.0 = 6.0"),
            (0xFF00, 0x0100, "-1.0 x 1.0 = -1.0")], 1):
        add(CaseC5(f"C5-g18-{i}", title=title, registers={0: a, 1: b},
                   expect={0: booth_res(a, b)}, expect_symbols={(G18, "OVFV"): 0}, **k))
    add(CaseC5("C5-g18-5", title="64.0 x 64.0: desborda -> OVFV=1", registers={0: 0x4000, 1: 0x4000},
               expect_symbols={(G18, "OVFV"): 1}, scope="parcial",
               **{key: v for key, v in k.items() if key != "scope"}))

    # g19 CORDIC_MUL -----------------------------------------------------------------
    k = dict(module=G19, function="CORDIC_MUL", source="lib/g19_cordic_multiplicacion.asm:10, 32, 43",
             contract="512 x 768 -> 1536 (= 6.0); devuelve R0=resultado Q7.8 y R1=estado "
                      "(0 ok / 1 desbordamiento / 2 b inválido); preserva R2-R6",
             preserve=(2, 3, 4), preserve_r6=True)
    add(CaseC5("C5-g19-1", title="512 x 768 -> 1536 (ejemplo del encabezado)",
               registers={0: 512, 1: 768}, expect={0: 1536, 1: 0}, **k))
    add(CaseC5("C5-g19-2", title="b = -32768 -> estado 2 (b inválido)",
               registers={0: 512, 1: 0x8000}, expect={1: 2}, scope="parcial",
               **{key: v for key, v in k.items() if key != "scope"}))

    # g20 Reduccion_Argumento ----------------------------------------------------------
    add(CaseC5("C5-g20-1", module=G20, function="Reduccion_Argumento",
               title="6.12 rad (25081) -> -653 (ejemplo del fuente)",
               source="lib/g20_Cordic_reduccion_de_argumento.asm:2-3, 31-34, 39",
               contract="TITA .FILL #25081 ;6.12 rad (Resta Pi dos veces -> R0=-653); guarda y "
                        "restaura R1-R3",
               registers={0: 25081}, expect={0: w(-653)}, preserve=(1, 2, 3)))

    # g22 SENO_TABLA / COSENO_TABLA (solo preservación: no hay valores documentados) -----
    for fn, i in (("SENO_TABLA", 1), ("COSENO_TABLA", 2)):
        add(CaseC5(f"C5-g22-{i}", module=G22, function=fn, title=f"{fn}(1.0472): preservación",
                   source="lib/g22_Tabla_SIN_y_COS.asm:3-7",
                   contract="R0 Q3.12 -> R0 Q1.14; preserva R1-R5 y recupera R6",
                   registers={0: 4289}, preserve=(1, 2, 3, 4), preserve_r6=True, scope="parcial"))

    # g23 SQRT_NR -------------------------------------------------------------------------
    k = dict(module=G23, function="SQRT_NR", source="lib/g23_modulo_sqrt_nr.asm:21-26",
             contract="R0=x Q7.8 [0;127.996] -> R0=sqrt(x) Q6.9 redondeada al más cercano; x<0 -> "
                      "x8000; R1-R4 se restauran, R5 no se modifica; R6 vuelve igual",
             preserve=(1, 2, 3, 4), preserve_r6=True)
    for i, x in enumerate([0x0400, 0x0200, 0x0000, 0x7FFF, 1115], 1):
        add(CaseC5(f"C5-g23-{i}", title=f"sqrt(x{x:04X})", registers={0: x},
                   expect={0: sqrt_q69_nearest(x)}, **k))
    add(CaseC5("C5-g23-6", title="x < 0 -> x8000", registers={0: 0xFFFF}, expect={0: 0x8000},
               scope="parcial", **{key: v for key, v in k.items() if key != "scope"}))

    # g24 SUB_BASE_HEX / SUB_BASE_BIN --------------------------------------------------------
    add(CaseC5("C5-g24-1", module=G24, function="SUB_BASE_HEX", title="1342 -> 053E",
               source="lib/g24_conversor_lc3_max.asm:6-11",
               contract="convierte el entero de R0 a hexadecimal (4 dígitos) y lo imprime",
               registers={0: 1342}, expect_output=r"Hexadecimal: 053E\n?"))
    add(CaseC5("C5-g24-2", module=G24, function="SUB_BASE_HEX", title="xFFFF -> FFFF",
               source="lib/g24_conversor_lc3_max.asm:6-11",
               contract="convierte el entero de R0 a hexadecimal (4 dígitos) y lo imprime",
               registers={0: 0xFFFF}, expect_output=r"Hexadecimal: FFFF\n?"))
    add(CaseC5("C5-g24-3", module=G24, function="SUB_BASE_BIN", title="xFBCA -> 16 bits",
               source="lib/g24_conversor_lc3_max.asm:71-76",
               contract="convierte el entero de R0 a binario (16 bits) y lo imprime",
               registers={0: 0xFBCA}, expect_output=r"Binario: 1111101111001010\n?"))
    add(CaseC5("C5-g24-4", module=G24, function="SUB_BASE_BIN", title="0 -> 16 ceros",
               source="lib/g24_conversor_lc3_max.asm:71-76",
               contract="convierte el entero de R0 a binario (16 bits) y lo imprime",
               registers={0: 0}, expect_output=r"Binario: 0{16}\n?"))

    # g30 SEN_CHEB_PADE ----------------------------------------------------------------------
    add(CaseC5("C5-g30-1", module=G30, function="SEN_CHEB_PADE", title="sen(0) = 0 y preservación",
               source="lib/g30_seno_cheb_pade.asm:4, 9-20",
               contract="sen(x) ~= x*(1-A*u)/(1+B*u): con x = 0 el resultado es 0; guarda R1-R7 "
                        "y los restaura",
               registers={0: 0}, expect={0: 0}, preserve=(1, 2, 3, 4), preserve_r6=True,
               scope="parcial"))

    # g27 utilidades ---------------------------------------------------------------------------
    k = dict(module="g27_circlsh", function="CIRCLSH", source="lib/g27_circlsh.asm:4-13",
             contract="R0=A, R1=B, R2=n: corrimiento circular a la izquierda n veces; los bits que "
                      "salen de A entran en B y viceversa")
    for i, (a, b, n) in enumerate([(0x8000, 0x0001, 1), (0x1234, 0xABCD, 4), (0xFFFF, 0x0000, 0),
                                   (0x8001, 0x4002, 16)], 1):
        ra, rb = rotl16pair(a, b, n)
        add(CaseC5(f"C5-circlsh-{i}", title=f"CIRCLSH(x{a:04X}, x{b:04X}, {n})",
                   registers={0: a, 1: b, 2: n}, expect={0: ra, 1: rb}, **k))
    k = dict(module="g27_sumover", function="SUMOVER", source="lib/g27_sumover.asm:4-11",
             contract="R0=A, R1=B, R2=carry de entrada -> R0=A+B(+carry), R2=carry de salida")
    for i, (a, b, cin) in enumerate([(0xFFFF, 1, 0), (1, 2, 1), (0x8000, 0x8000, 1), (0x7FFF, 0, 1)], 1):
        total = a + b + cin
        add(CaseC5(f"C5-sumover-{i}", title=f"x{a:04X} + x{b:04X} + {cin}",
                   registers={0: a, 1: b, 2: cin}, expect={0: total & 0xFFFF, 2: total >> 16}, **k))
    k = dict(module="g27_from_qm_n", function="FROM_QM_N", source="lib/g27_from_qm_n.asm:9-26",
             contract="R0=valor Qm.n, R1=n -> R0:R1 = Q15.16 (con extensión de signo)")
    for i, (v, n, hi, lo) in enumerate([(0x0180, 8, 0x0001, 0x8000), (0xFF80, 8, 0xFFFF, 0x8000),
                                        (0x1000, 12, 0x0001, 0x0000), (0x2000, 15, 0x0000, 0x4000)], 1):
        add(CaseC5(f"C5-fromqmn-{i}", title=f"x{v:04X} con n={n}", registers={0: v, 1: n},
                   expect={0: hi, 1: lo}, **k))
    k = dict(module="g27_to_qm_n", function="TO_QM_N", source="lib/g27_to_qm_n.asm:9-20",
             contract="R0:R1 = Q15.16, R2=n -> R0 = valor Qm.n")
    for i, (hi, lo, n, v) in enumerate([(0x0001, 0x8000, 8, 0x0180), (0xFFFF, 0x8000, 8, 0xFF80),
                                        (0x0001, 0x0000, 12, 0x1000)], 1):
        add(CaseC5(f"C5-toqmn-{i}", title=f"x{hi:04X}:x{lo:04X} a n={n}", registers={0: hi, 1: lo, 2: n},
                   expect={0: v}, **k))
    k = dict(module="g27_fromhex", function="FROMHEX", source="lib/g27_fromhex.asm:4-9",
             contract="R0=puntero a cadena hexadecimal -> R0=valor; R5 banderas [1 OVERFLOW, "
                      "0 INVALID_INPUT]", call_register=4)
    add(CaseC5("C5-fromhex-1", title='"1F" -> x001F, sin error', registers={0: ("@", "TXT")},
               data=(("TXT", "1F"),), expect={0: 0x001F, 5: 0}, **k))
    add(CaseC5("C5-fromhex-2", title='"a" -> x000A, sin error', registers={0: ("@", "TXT")},
               data=(("TXT", "a"),), expect={0: 0x000A, 5: 0}, **k))
    add(CaseC5("C5-fromhex-3", title='"1G" -> INVALID_INPUT', registers={0: ("@", "TXT")},
               data=(("TXT", "1G"),), expect={5: 1}, scope="parcial",
               **{key: v for key, v in k.items() if key != "scope"}))
    add(CaseC5("C5-fromhex-4", title='"12345" -> OVERFLOW', registers={0: ("@", "TXT")},
               data=(("TXT", "12345"),), expect={5: 2}, scope="parcial",
               **{key: v for key, v in k.items() if key != "scope"}))
    k = dict(module="g27_fromdec", function="FROMDEC", source="lib/g27_fromdec.asm:8-17",
             contract="R0=puntero a cadena decimal -> R0=parte entera, R1=parte fraccionaria "
                      "(2^-1, 2^-2, ...), R5 banderas", call_register=4)
    add(CaseC5("C5-fromdec-1", title='"12.5" -> 12 y x8000', registers={0: ("@", "TXT")},
               data=(("TXT", "12.5"),), expect={0: 12, 1: 0x8000, 5: 0}, **k))
    add(CaseC5("C5-fromdec-2", title='"0.25" -> 0 y x4000', registers={0: ("@", "TXT")},
               data=(("TXT", "0.25"),), expect={0: 0, 1: 0x4000, 5: 0}, **k))
    add(CaseC5("C5-fromdec-3", title='"42" -> 42 y 0', registers={0: ("@", "TXT")},
               data=(("TXT", "42"),), expect={0: 42, 1: 0, 5: 0}, **k))
    k = dict(module="g27_todec", function="TODEC", source="lib/g27_todec.asm:5-19",
             contract="R0=entera, R1=fraccionaria, R2=buffer (>=17 palabras), R3=formato -> "
                      "cadena decimal en el buffer; R2 = puntero al buffer")
    for i, (hi, lo, text) in enumerate([(12, 0x8000, "12.5"), (0xFFFF, 0x8000, "-0.5"),
                                        (0, 0, "0"), (100, 0x4000, "100.25")], 1):
        add(CaseC5(f"C5-todec-{i}", title=f"x{hi:04X}:x{lo:04X} -> \"{text}\"",
                   registers={0: hi, 1: lo, 2: ("@", "BUF"), 3: 0}, data=(("BUF", ("blkw", 24)),),
                   expect_string={"BUF": text}, **k))
    add(CaseC5("C5-getcf-1", module="g27_getcfiltered", function="GETCFILTERED",
               title='filtro "09adAD", entrada "xb" -> acepta "b"',
               source="lib/g27_getcfiltered.asm:4-12",
               contract="obtiene un carácter solo si está en alguno de los rangos del filtro",
               registers={0: ("@", "FIL")}, data=(("FIL", "09adAD"),), input_text="xb",
               expect={0: ord("b")}))
    add(CaseC5("C5-getcf-2", module="g27_getcfiltered", function="GETCFILTERED",
               title='filtro "09", entrada "a/7" -> acepta "7"',
               source="lib/g27_getcfiltered.asm:4-12",
               contract="obtiene un carácter solo si está en alguno de los rangos del filtro",
               registers={0: ("@", "FIL")}, data=(("FIL", "09"),), input_text="a/7",
               expect={0: ord("7")}))
    add(CaseC5("C5-getline-1", module="g27_getline", function="GETLINE",
               title='entrada "12.5\\n" -> buffer "12.5"', source="lib/g27_getline.asm:4-13",
               contract="lee hasta ENTER mostrando y guardando la cadena; R0 = puntero al buffer",
               registers={0: ("@", "BUF"), 1: ("@", "FIN")},
               data=(("BUF", ("blkw", 8)), ("FIN", 0)), input_text="12.5\n",
               expect_string={"BUF": "12.5"}, expect_output=r"12\.5\n?"))
    k = dict(module="g27_getval", function="GETVAL", source="lib/g27_getval.asm:21-33",
             contract="R0=n -> lee un valor por teclado en Qm.n (n=0 entero) y lo muestra; R0=valor, "
                      "R1=0 o parte fraccionaria")
    add(CaseC5("C5-getval-1", title='n=0, "42\\n" -> 42', registers={0: 0}, input_text="42\n",
               expect={0: 42, 1: 0}, **k))
    add(CaseC5("C5-getval-2", title='n=8, "1.5\\n" -> x0180', registers={0: 8}, input_text="1.5\n",
               expect={0: 0x0180, 1: 0}, **k))
    k = dict(module="g27_outval", function="OUTVAL", source="lib/g27_outval.asm:11-23",
             contract="R0=valor o parte entera, R1=0 o fraccionaria, R2=n -> muestra el valor")
    add(CaseC5("C5-outval-1", title="Q7.8 x0180 -> 1.5", registers={0: 0x0180, 1: 0, 2: 8},
               expect_output=r"1\.5\n?", **k))
    add(CaseC5("C5-outval-2", title="entero 42", registers={0: 42, 1: 0, 2: 0},
               expect_output=r"42\n?", **k))
    add(CaseC5("C5-outval-3", title="Q15.16 xFF9B:xE87C -> -100.09... (producto exacto de la op. 14)",
               registers={0: 0xFF9B, 1: 0xE87C, 2: 16}, expect_output=r"-100\.09\d*\n?", **k))
    add(CaseC5("C5-pause-1", module="g27_pause", function="PAUSE",
               title="muestra un mensaje y consume una tecla", source="lib/g27_pause.asm:3-6",
               contract="muestra un prompt y espera a que se pulse una tecla",
               input_text="x", expect_output=r".+\n?"))
    return c


CASES = _cases()

# Funciones públicas sin un contrato que permita calcular su resultado.
SIN_CONTRATO = {
    ("g12_subrutina_grupo_12", "DIV_NEWTON"):
        "el archivo no tiene encabezado: solo el menú indica el formato (Q8, Q8 -> Q8) "
        "(lib/g27_main_menu_PROGRESO.asm:919); falta la precisión o el resultado esperado",
    ("g14_log_borchardt_q8_7", "LN_GENERAL_Q8_7"):
        "sin contrato de entrada/salida (solo el título del módulo y el formato Q8.7); falta "
        "el resultado esperado o la precisión",
    ("g21_senotaylor_subrutina", "CALCULAR_SENO"):
        "sin encabezado de contrato; el menú duda de la unidad (\"grados * 0.1 ?\", "
        "lib/g27_main_menu_PROGRESO.asm:925); falta unidad confirmada y precisión",
    ("g22_Tabla_SIN_y_COS", "SENO_TABLA"):
        "solo formato (Q3.12 -> Q1.14) y preservación; falta la precisión de la tabla",
    ("g22_Tabla_SIN_y_COS", "COSENO_TABLA"):
        "solo formato (Q3.12 -> Q1.14) y preservación; falta la precisión de la tabla",
    ("g11_CORDICLog", "CORDIC_LOG_BASE"):
        "la precisión del resultado no está documentada (solo los casos m<=0)",
    ("g9_sqrt_nr_q8", "SQRT_NR_Q8"):
        "\"aproximación de sqrt(x)\" sin precisión; solo el rango está documentado",
    ("g9_sqrt_nr_dq16", "SQRT_NR_DQ16"):
        "sin precisión documentada; solo negativos y cero",
    ("g30_seno_cheb_pade", "SEN_CHEB_PADE"):
        "aproximación minimax sin error máximo documentado",
}
