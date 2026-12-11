"""
casos_c6.py - Las 23 operaciones del bloque automático del menú (C6).

QUÉ SE EXTRAE DE LOS ORIGINALES (no se duplica a mano)
------------------------------------------------------
- operandos: el bloque `programa_del_menu_completo` de main_grupo27.asm (5 palabras por
  operación: índice, a, b, R0, R1; termina en índice 0);
- qué hace cada índice: `main_menu_op_table` del menú -> nodo -> palabra 4 (puntero a la
  celda con la dirección de la subrutina) -> etiqueta pública; palabra 0 del nodo ->
  controlador (formatos); palabra 1 -> título.

Ver operations_from_image(). Lo único escrito acá es lo que el código no dice: cómo
se decide el valor esperado de cada operación (CONTRATOS), siempre a partir del
contrato del módulo llamado.

TIPOS DE EXPECTATIVA
--------------------
    exacto      el contrato fija el resultado bit a bit (fórmula o ejemplo documentado)
    texto       el contrato fija lo que se imprime
    tolerancia  el contrato declara un error admitido (solo g1: "error típico 1 LSB")
    pendiente   no hay referencia ni precisión documentada -> N5 BLOQUEADO; se informa la
                distancia al valor matemático ideal SOLO como dato, nunca como aprobación
"""

import math
from dataclasses import dataclass
from typing import Callable, Optional

from benchmark_lc3.casos_c5 import booth_res, div_trunc, product32, sqrt_q69_nearest


@dataclass(frozen=True)
class Expectation:
    kind: str                                   # exacto / texto / tolerancia / pendiente
    function: str                               # etiqueta pública que debe llamar el menú
    source: str
    contract: str
    exact: Optional[Callable] = None            # (a, b) -> (r0, r1 o None)
    text: Optional[str] = None                  # expresión regular que debe aparecer
    ideal: Optional[Callable] = None            # (a, b) -> valor real del resultado
    scale: int = 1                              # escala del resultado (2^n) para `ideal`
    lsb: int = 0                                # tolerancia (solo kind == tolerancia)
    missing: str = ""                           # qué falta para decidir (pendiente)


def _s(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def _reduce(x):
    while x > math.pi / 2:
        x -= math.pi
    while x < -math.pi / 2:
        x += math.pi
    return x


def _pow_q8(a, b):
    """A^B en Q7.8 cuando el resultado exacto es representable; si no, None."""
    value = (_s(a) / 256.0) ** b if b >= 0 else None
    if value is None:
        return None
    raw = value * 256
    if raw != int(raw) or not -32768 <= raw <= 32767:
        return None
    return int(raw) & 0xFFFF


CONTRATOS = {
    1: Expectation("pendiente", "Reduccion_Argumento", "lib/g20_Cordic_reduccion_de_argumento.asm",
                   "sin encabezado; solo el ejemplo 25081 -> -653 (verificado en C5-g20-1)",
                   ideal=lambda a, b: _reduce(_s(a) / 4096), scale=4096,
                   missing="resultado de referencia para a=9651 (o precisión documentada)"),
    2: Expectation("pendiente", "CALCULAR_SENO", "lib/g21_senotaylor_subrutina.asm",
                   "sin contrato de precisión; entrada en décimas de grado (programa de g21)",
                   ideal=lambda a, b: math.sin(math.radians(_s(a) / 10)), scale=4096,
                   missing="resultado de referencia o precisión de la serie de Taylor"),
    3: Expectation("pendiente", "SENO_TABLA", "lib/g22_Tabla_SIN_y_COS.asm:3-7",
                   "Q3.12 -> Q1.14, sin precisión documentada",
                   ideal=lambda a, b: math.sin(_s(a) / 4096), scale=16384,
                   missing="resultado de referencia o precisión de la tabla"),
    4: Expectation("pendiente", "SEN_CHEB_PADE", "lib/g30_seno_cheb_pade.asm:1-14",
                   "aproximación minimax Q3.12 -> Q1.14, sin error máximo documentado",
                   ideal=lambda a, b: math.sin(_s(a) / 4096), scale=16384,
                   missing="resultado de referencia o error máximo"),
    5: Expectation("pendiente", "COSENO_TABLA", "lib/g22_Tabla_SIN_y_COS.asm:3-7",
                   "Q3.12 -> Q1.14, sin precisión documentada",
                   ideal=lambda a, b: math.cos(_s(a) / 4096), scale=16384,
                   missing="resultado de referencia o precisión de la tabla"),
    6: Expectation("texto", "SUB_BASE_HEX", "lib/g24_conversor_lc3_max.asm:6-11",
                   "imprime el entero de R0 en hexadecimal (4 dígitos)", text="hex"),
    7: Expectation("texto", "SUB_BASE_BIN", "lib/g24_conversor_lc3_max.asm:71-76",
                   "imprime el entero de R0 en binario (16 bits)", text="bin"),
    8: Expectation("exacto", "SQRT_NR", "lib/g23_modulo_sqrt_nr.asm:21-24",
                   "sqrt(x) en Q6.9 redondeada al más cercano",
                   exact=lambda a, b: (sqrt_q69_nearest(a), None)),
    9: Expectation("pendiente", "SQRT_NR_DQ16", "lib/g9_sqrt_nr_dq16.asm:3-6",
                   "Q15.16 -> Q15.16, sin precisión documentada",
                   ideal=lambda a, b: math.sqrt(_s(a) + (b & 0xFFFF) / 65536), scale=65536,
                   missing="resultado de referencia o precisión de Newton-Raphson"),
    10: Expectation("exacto", "EXP_Q3_12", "lib/g6_EXP.asm:12",
                    "ejemplo documentado: R0=x1000 (1.0) -> R0=x02B8",
                    exact=lambda a, b: (0x02B8, None) if a == 0x1000 else None),
    11: Expectation("exacto", "Mul_Sucesiva_POW", "lib/g5_Mul_Sucesiva_POW.asm:10-25",
                    "A^B en Q7.8; con A entero y A^B representable no hay otro valor posible",
                    exact=lambda a, b: (_pow_q8(a, _s(b)), None) if _pow_q8(a, _s(b)) is not None
                    else None),
    12: Expectation("exacto", "EXP_RAPIDA", "lib/g4_potencia.asm:2-9",
                    "R0 = base ^ exponente (entero)",
                    exact=lambda a, b: ((_s(a) ** _s(b)) & 0xFFFF, None) if _s(b) >= 0 else None),
    13: Expectation("pendiente", "CORDIC_MUL", "lib/g19_cordic_multiplicacion.asm:10",
                    "aproximación CORDIC; solo el ejemplo 512 x 768 -> 1536 (C5-g19-1)",
                    ideal=lambda a, b: _s(a) * _s(b) / 65536, scale=256,
                    missing="resultado de referencia para estos operandos o precisión de CORDIC"),
    14: Expectation("exacto", "MULTIPLICARSHIFTANDADD", "lib/g3_MultiplicacionSHIFTandADD.asm:1-8",
                    "R0:R1 = producto exacto Q16.16 de los dos operandos Q8.8",
                    exact=lambda a, b: product32(a, b)),
    15: Expectation("exacto", "MULT_BOOTH", "lib/g18_booth.asm:13, 35-36",
                    "R0 = P[23:8] del producto exacto (sin desbordamiento)",
                    exact=lambda a, b: (booth_res(a, b), None)),
    16: Expectation("exacto", "DIV_LONG", "lib/g10_division_larga.asm:11-12, 29-31",
                    "a/b en Q7.8 truncado hacia cero",
                    exact=lambda a, b: (div_trunc(a, b, 8), None)),
    17: Expectation("pendiente", "DIV_NEWTON", "lib/g12_subrutina_grupo_12.asm",
                    "sin encabezado de contrato",
                    ideal=lambda a, b: _s(a) / _s(b), scale=256,
                    missing="contrato (precisión) o resultado de referencia"),
    18: Expectation("tolerancia", "CORDIC_DIV", "lib/g1_cordic_division.asm:5-11",
                    "y0/x0 en Q15 con error típico de 1 LSB",
                    ideal=lambda a, b: _s(a) / _s(b), scale=32768, lsb=1),
    19: Expectation("pendiente", "LN_GENERAL_Q8_7", "lib/g14_log_borchardt_q8_7.asm",
                    "sin contrato de precisión; el menú pasa el operando como Q8.7",
                    ideal=lambda a, b: math.log(_s(a) / 128), scale=128,
                    missing="contrato (precisión) o resultado de referencia"),
    20: Expectation("pendiente", "CORDIC_LOG_BASE", "lib/g11_CORDICLog.asm:2-7",
                    "ln(m) en Q3.12, sin precisión documentada",
                    ideal=lambda a, b: math.log(_s(a) / 4096), scale=4096,
                    missing="resultado de referencia o precisión"),
    21: Expectation("exacto", "MCD", "lib/g7_mcd.asm:8-11", "MCD(|a|, |b|) exacto",
                    exact=lambda a, b: (math.gcd(_s(a), _s(b)), None)),
    22: Expectation("exacto", "MCM", "lib/g7_mcm.asm:9-13",
                    "MCM(|a|, |b|) exacto (x8000 si supera 32767)",
                    exact=lambda a, b: ((lambda m: m if m <= 32767 else 0x8000)(
                        abs(_s(a) * _s(b)) // math.gcd(_s(a), _s(b))), None)),
    23: Expectation("exacto", "G15_Q312_Q78", "lib/g15_G15_Q312_Q78.asm:3",
                    "regla del ejemplo documentado (516 -> 32): se descartan los 4 bits "
                    "fraccionarios sobrantes (solo para entradas positivas)",
                    exact=lambda a, b: ((a & 0xFFFF) >> 4, None) if _s(a) >= 0 else None),
}


def expected_text(kind, a):
    """Texto que fija el contrato de g24 para el entero `a`."""
    if kind == "hex":
        return f"Hexadecimal: {a & 0xFFFF:04X}"
    return f"Binario: {a & 0xFFFF:016b}"


# ======================================================================
# Extracción automática de las operaciones desde la imagen enlazada
# ======================================================================
MENU = "g27_main_menu_PROGRESO"
MAIN = "main_grupo27"


@dataclass(frozen=True)
class Operation:
    position: int            # 1..23 en el orden del bloque
    index: int               # índice de operación (fila de main_menu_op_table)
    a: int
    b: int
    block_offset: int        # desplazamiento de la palabra "índice" dentro del bloque
    controller: str
    title: str
    module: str
    function: str


def reverse_symbols(image):
    table = {}
    for (module, label), address in image.symbols.items():
        table.setdefault(address, []).append((module, label))
    return table


def read_string(image, address, limit=200):
    chars = []
    for i in range(limit):
        word = image.word_at(address + i)
        if word == 0:
            break
        chars.append(chr(word & 0xFF))
    return "".join(chars)


def block_operations(image, module, label):
    """[(offset, índice, a, b)] del bloque de operaciones `label` hasta el índice 0."""
    base = image.address_of(module, label)
    result, offset = [], 1                    # la palabra 0 es la verbosidad
    while True:
        index = image.word_at(base + offset)
        if index == 0:
            return result
        result.append((offset, index, image.word_at(base + offset + 1),
                       image.word_at(base + offset + 2)))
        offset += 5


def operations_from_image(image, block_label="programa_del_menu_completo"):
    reverse = reverse_symbols(image)
    public = {(m, l) for m, l, _ in image.resolved_references.values()}
    table = image.address_of(MENU, "main_menu_op_table")
    operations = []
    for position, (offset, index, a, b) in enumerate(
            block_operations(image, MAIN, block_label), 1):
        node = image.word_at(table + index)
        controller = [l for m, l in reverse.get(image.word_at(node), []) if m == MENU]
        sub_address = image.word_at(image.word_at(node + 4))
        targets = [s for s in reverse.get(sub_address, []) if s in public]
        module, function = targets[0] if targets else ("?", "?")
        title = read_string(image, image.word_at(node + 1)).strip()
        operations.append(Operation(position, index, a, b, offset,
                                    controller[0] if controller else "?", title, module, function))
    return operations


# ======================================================================
# Sesiones interactivas del menú (entrada fija por teclado)
# ======================================================================
@dataclass(frozen=True)
class InteractiveCase:
    id: str
    title: str
    input_text: str
    expect_output: str            # expresión regular (search, multilínea)
    source: str
    contract: str


INTERACTIVE_CASES = [
    InteractiveCase("I-menu-1", "abrir el menú y salir con [d]", "d",
                    r"==CALCULADORA ARQUITECTURA 2026==", "lib/g27_main_menu_PROGRESO.asm:33-36",
                    "con R0 = nullptr el menú se maneja por teclado; [d] sale"),
    InteractiveCase("I-menu-2", "[a] MCD con 48 y 18, una tecla y [d]", "a48\n18\nxd",
                    r"==MAXIMO COMUN DIVISOR==.*\(int\) 6\n", "lib/g7_mcd.asm:8-11",
                    "MCD(48, 18) = 6 (exacto), leído con GETVAL y mostrado con OUTVAL"),
    InteractiveCase("I-menu-3", "[c] Q3.12 -> Q7.8 con 1.5, una tecla y [d]", "c1.5\nxd",
                    r"==Q3\.12 -> Q7\.8==.*\(Q7\.8\) 1\.5\n", "lib/g15_G15_Q312_Q78.asm:3",
                    "1.5 es exacto en Q3.12 y en Q7.8: la conversión no puede dar otro valor"),
]
