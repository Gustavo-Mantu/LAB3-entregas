"""
division.py - E5: división restoring con signo (DIVIDIR de g10), nivel 1, en LC-3 y nativa.

Ejecutar desde la raíz del proyecto (imprime las tablas; no escribe archivos):

    python3 -B -m benchmark_comparativo.division            # resumen
    python3 -B -m benchmark_comparativo.division --detalle  # además, todas las ejecuciones

Contrato (programas/<isa>/division_restoring.asm; ver sus encabezados)
-----------------------------------------------------------------------
  Entrada R0 = a, R1 = b (16 bits con signo, x8000 incluido), R2 = s (0..16).
  Salida  R0 = truncar_hacia_cero(a * 2^s / b); DIV_ESTADO = 0 ok, 1 b = 0, 2 desborde.
          b = 0 -> R0 = 0; cociente > 32767 -> x7FFF; cociente < -32768 -> x8000.
  Preserva R1-R5; R6 vuelve igual; R7 al salir = dirección de retorno.
  Memoria: LC-3 escribe DIV_ESTADO y DIV_G1..DIV_G5; la nativa, DIV_ESTADO y el marco
  [R6-10, R6-1] de la pila. Nada más.

Ejecuciones por caso y por ISA (todas con el mismo programa salvo el final del driver)
--------------------------------------------------------------------------------------
  A   driver que termina en HALT apenas vuelve: se observan R0-R6. Ventana
      VentanaLlamada(DIVIDIR): es LA medición.
  B   igual hasta el retorno; después copia R7 a R1 y carga DIV_ESTADO en R2 (en LC-3,
      HALT pisa R7). Misma ventana: sus conteos dentro deben ser idénticos a los de A.
  7   una por bloque, con VentanaRangos sobre el driver A. La suma de los siete
      bloques debe ser exactamente la medición A (instrucciones, mnemónicos, BR y
      accesos).
  M   verificación de memoria, SIN medir: el mismo programa A ejecutado con las APIs
      públicas de cada CPU (create_cpu / CPU.load_program, step, memory). Compara la
      memoria antes y después: solo pueden cambiar las palabras del contrato.

Nada de esto modifica la infraestructura de E1 (medicion.py): solo la usa.

Oráculo
-------
  Enteros de Python, independiente del algoritmo restoring: n = a * 2^s;
  q = signo * (|n| // |b|); saturación a [-32768, 32767] con ESTADO 2; b = 0 -> (0, 1).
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
RUTINAS = {
    "LC-3": os.path.join(AQUI, "programas", "lc3", "division_restoring.asm"),
    "nativa": os.path.join(AQUI, "programas", "nativo", "division_restoring.asm"),
}
ISAS = ("LC-3", "nativa")
ENTRADA = "DIVIDIR"
RETORNO = "DIV_DRV_RETORNO"
ESTADO = "DIV_ESTADO"
CENTINELA_ESTADO = 0x5A5A
PASO = {"LC-3": 1, "nativa": 2}          # unidades de dirección por instrucción
M16 = 0xFFFF

# R3-R5 entran con centinelas; R6 con un valor que en la nativa también es la pila.
CENTINELAS = {3: 0x3D3D, 4: 0x4E4E, 5: 0x5F5F}
CENTINELA_R6 = 0x6A6A
MARCO = 10                                # bytes de pila de la nativa

# Bloques: (nombre, etiqueta inicial, etiqueta final exclusiva). DIV_E termina en DIV_RET
# inclusive. El orden es el del recorrido normal; DIV_ERR está antes de la entrada.
BLOQUES = (
    ("DIV_P", "DIVIDIR", "DIV_INI"),
    ("DIV_INI", "DIV_INI", "DIV_PRE"),
    ("DIV_PRE", "DIV_PRE", "DIV_LAZO"),
    ("DIV_LAZO", "DIV_LAZO", "DIV_POST"),
    ("DIV_POST", "DIV_POST", "DIV_E"),
    ("DIV_ERR", "DIV_DESB", "DIV_ESTADO"),
    ("DIV_E", "DIV_E", "DIV_RET"),
)
NOMBRES_BLOQUES = tuple(b[0] for b in BLOQUES)

# Fuera de la ventana: el driver (A o B).
DRIVER = {
    ("LC-3", "A"): {"LD": 7, "JSR": 1, "TRAP": 1},
    ("LC-3", "B"): {"LD": 8, "JSR": 1, "ADD": 1, "TRAP": 1},
    ("nativa", "A"): {"LEA": 1, "LDW": 7, "JSR": 1, "HALT": 1},
    ("nativa", "B"): {"LEA": 2, "LDW": 8, "JSR": 1, "ADD": 1, "HALT": 1},
}


def validar(a, b, s):
    for v in (a, b):
        if not (isinstance(v, int) and not isinstance(v, bool) and -32768 <= v <= 32767):
            raise ValueError(f"{v!r} no es un entero con signo de 16 bits")
    if not (isinstance(s, int) and not isinstance(s, bool) and 0 <= s <= 16):
        raise ValueError(f"s = {s!r} fuera del contrato (0..16)")


# ======================================================================
# Oráculo (enteros de Python; no sigue el algoritmo restoring)
# ======================================================================
def cociente_exacto(a, b, s):
    """truncar_hacia_cero(a * 2^s / b) sin saturar; None si b = 0."""
    validar(a, b, s)
    if b == 0:
        return None
    n = a << s
    q = abs(n) // abs(b)
    return -q if (n < 0) != (b < 0) else q


def oraculo(a, b, s):
    """(R0, ESTADO) que exige el contrato."""
    q = cociente_exacto(a, b, s)
    if q is None:
        return 0, 1
    if q > 32767:
        return 0x7FFF, 2
    if q < -32768:
        return 0x8000, 2
    return q & M16, 0


def desborde(a, b, s):
    """'previo' si |cociente| >= 2^16 (lo detecta la prueba antes del lazo), 'posterior'
    si desborda pero entra en 16 bits sin signo, None si no desborda."""
    q = cociente_exacto(a, b, s)
    if q is None or -32768 <= q <= 32767:
        return None
    return "previo" if abs(q) >= 1 << 16 else "posterior"


def con_signo(v):
    return v - 0x10000 if v & 0x8000 else v


# ======================================================================
# Casos (los mismos para las dos ISA)
# ======================================================================
X8000, X7FFF = -32768, 32767

COLECCION = (
    # C5 del benchmark original (DIVIDIR) y DIV_LONG como entrada directa con s = 8
    (6, 3, 0), (-7, 2, 0), (1630, 828, 8), (5, 0, 0), (16384, 1, 8), (-16384, 1, 8),
    (-1630, 828, 8), (256, 0, 8),
    # cero, división por cero
    (0, 5, 0), (0, -5, 3), (0, 0, 0), (-32768, 0, 16),
    # exactos y con resto, los cuatro signos ((6, 3, 0) y (-7, 2, 0) ya están arriba)
    (-6, 3, 0), (6, -3, 0), (-6, -3, 0),
    (7, 2, 0), (7, -2, 0), (-7, -2, 0),
    # x8000 y x7FFF
    (X8000, 1, 0), (X8000, -1, 0), (X7FFF, -1, 0), (X7FFF, X7FFF, 0), (X8000, X8000, 0),
    (X8000, X7FFF, 0), (X7FFF, X8000, 0), (1, X8000, 0), (-1, X8000, 15),
    # s = 16 y los dos puntos de desborde
    (1, 2, 16), (-1, 2, 16), (1, -2, 16), (1, 1, 16), (1, 3, 16), (X8000, X8000, 16),
    (X7FFF, X7FFF, 16), (X8000, 1, 16), (-16384, 1, 1), (16384, 1, 1),
)

BORDES_AB = (0, 1, -1, 2, -2, 3, 7, 255, 256, 16384, -16384, 32766, X7FFF, -32767, X8000)
BORDES_S = (0, 1, 8, 15, 16)
BORDES = tuple((a, b, s) for a in BORDES_AB for b in BORDES_AB for s in BORDES_S)


def _frontera():
    """Para (b, s) variados, los a con cociente exacto en los bordes de saturación y del
    desborde previo/posterior. Determinista."""
    objetivos = (32766, 32767, 32768, -32767, -32768, -32769, 65535, 65536, -65535, -65536)
    casos = []
    for b in (1, 3, 7, 255, 828, 32767, -1, -3, -828, -32768):
        for s in (0, 8, 15, 16):
            for t in objetivos:
                base = (t * abs(b)) >> s
                for a in range(base - 2, base + 3):
                    for aa in (a, -a):
                        if (-32768 <= aa <= 32767 and cociente_exacto(aa, b, s) == t
                                and (aa, b, s) not in casos):
                            casos.append((aa, b, s))
    return tuple(casos)


FRONTERA = _frontera()
BARRIDO = tuple((a, b, s) for a, b in ((1630, 828), (-1, 3), (X8000, X7FFF))
                for s in range(17))
SEMILLA = 2026
ALEATORIOS = tuple((r.randint(-32768, 32767), r.randint(-32768, 32767), r.randint(0, 16))
                   for r in [random.Random(SEMILLA)] for _ in range(500))

# Estratificado: reproducible, por estado y, en el desborde, por signo y punto de detección.
SEMILLA_ESTRATIFICADA = 20265
ESTRATOS = (
    ("ESTADO 0", 100), ("ESTADO 1", 50),
    ("ESTADO 2, positivo, previo", 25), ("ESTADO 2, positivo, posterior", 25),
    ("ESTADO 2, negativo, previo", 25), ("ESTADO 2, negativo, posterior", 25),
)


def _estrato(a, b, s):
    r0, est = oraculo(a, b, s)
    if est != 2:
        return f"ESTADO {est}"
    return f"ESTADO 2, {'negativo' if r0 == 0x8000 else 'positivo'}, {desborde(a, b, s)}"


def _estratificado():
    r = random.Random(SEMILLA_ESTRATIFICADA)
    faltan = dict(ESTRATOS)
    casos = []
    while any(faltan.values()):
        s = r.randint(0, 16)
        b = 0 if faltan["ESTADO 1"] and r.random() < 0.1 else r.randint(-32768, 32767)
        a = r.randint(-32768, 32767)
        if r.random() < 0.5 and s:               # magnitudes chicas: más cocientes en rango
            a >>= r.randint(1, 15)
        clave = _estrato(a, b, s)
        if faltan.get(clave):
            faltan[clave] -= 1
            casos.append((a, b, s))
    return tuple(casos)


ESTRATIFICADO = _estratificado()

GRUPOS = (
    ("coleccion", "Colección", COLECCION),
    ("bordes", "Bordes", BORDES),
    ("frontera", "Frontera de saturación", FRONTERA),
    ("barrido", "Barrido de s", BARRIDO),
    ("aleatorios", f"Aleatorios uniformes (semilla {SEMILLA})", ALEATORIOS),
    ("estratificado", f"Aleatorio estratificado (semilla {SEMILLA_ESTRATIFICADA})",
     ESTRATIFICADO),
)
GRUPOS_GENERALES = ("coleccion", "bordes", "frontera", "barrido", "aleatorios")


# ======================================================================
# Fuentes en memoria
# ======================================================================
def _leer(ruta):
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


def rutina(isa):
    return _leer(RUTINAS[isa])


def entradas(a, b, s):
    """Valores de R0-R6 que carga el driver."""
    return [a & M16, b & M16, s] + [CENTINELAS[r] for r in (3, 4, 5)] + [CENTINELA_R6]


def fuente(isa, a, b, s, variante="A"):
    validar(a, b, s)
    if variante not in ("A", "B"):
        raise ValueError(variante)
    valores = entradas(a, b, s)
    if isa == "LC-3":
        cargas = "\n".join(f"        LD R{r}, DIV_DRV_R{r}" for r in range(7))
        fin = ("        HALT" if variante == "A" else
               "        ADD R1, R7, #0\n        LD R2, DIV_ESTADO\n        HALT")
        datos = "\n".join(f"DIV_DRV_R{r} .FILL x{v:04X}" for r, v in enumerate(valores))
        return (f"        .ORIG x3000\n{cargas}\n        JSR DIVIDIR\n{RETORNO}\n{fin}\n"
                f"{datos}\n{rutina(isa)}\n        .END\n")
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * r}" for r in range(7))       # R6 se carga último
    fin = ("    HALT" if variante == "A" else
           "    ADD R1, R7, #0\n    LEA R2, DIV_ESTADO\n    LDW R2, R2, #0\n    HALT")
    datos = "\n".join(f"    .FILL x{v:04X}" for v in valores)
    return (f".ORIG x3000\n    LEA R6, DIV_DRV_DATOS\n{cargas}\n    JSR DIVIDIR\n"
            f"{RETORNO}:\n{fin}\nDIV_DRV_DATOS:\n{datos}\n{rutina(isa)}\n.END\n")


def construir(isa, texto):
    return construir_lc3(texto) if isa == "LC-3" else construir_nativo(texto)


def rangos_bloques(isa, programa):
    """{bloque: (inicio, fin)} en unidades de dirección de la ISA."""
    d = programa.direccion
    out = {}
    for nombre, ini, fin in BLOQUES:
        final = d(fin) + PASO[isa] if nombre == "DIV_E" else d(fin)
        out[nombre] = (d(ini), final)
    return out


# ======================================================================
# Instrucciones estáticas
# ======================================================================
def estaticas(isa):
    """Instrucciones de la rutina según el parser de cada ISA (sin directivas ni datos)."""
    texto = ".ORIG x3000\n" + rutina(isa) + "\n.END\n"
    if isa == "LC-3":
        from lc3.assembler.lexer import lex
        from lc3.assembler.parser import Instruction, parse
        lineas, diag_lex = lex(texto)
        programa, diag_parse = parse(lineas)
        errores = [d for d in tuple(diag_lex) + tuple(diag_parse) if d.severity.name == "ERROR"]
        if errores:
            raise ValueError(f"rutina LC-3 no analizable: {errores}")
    else:
        from assembler.parser import Instruction, parse_program
        programa = parse_program(texto)
    return sum(isinstance(l.statement, Instruction) for l in programa.lines)


def estaticas_por_bloque(isa):
    """{bloque: instrucciones} a partir de las direcciones de las etiquetas (los bloques
    solo contienen instrucciones)."""
    programa = construir(isa, fuente(isa, 1, 1, 0))
    return {n: (f - i) // PASO[isa] for n, (i, f) in rangos_bloques(isa, programa).items()}


# ======================================================================
# Verificación de memoria (fuera de la medición)
# ======================================================================
def verificar_memoria(isa, programa, a, b, s, max_pasos=100_000):
    """Ejecuta el programa A sin medir y devuelve la lista de problemas de memoria."""
    r0_esp, est_esp = oraculo(a, b, s)
    valores = entradas(a, b, s)
    problemas = []
    if isa == "LC-3":
        from lc3.simulator.runner import create_cpu
        cpu = create_cpu(programa.image, input_text="")
        leer = cpu.memory.read
    else:
        from simulator.cpu import CPU
        from simulator.traps import ConsoleIO
        cpu = CPU(io=ConsoleIO(io.StringIO(""), io.StringIO()))
        cpu.load_program(programa.data, programa.origin)
        leer = cpu.memory.read_byte
    imagen = set(cpu.memory.written_addresses)
    antes = {d: leer(d) for d in imagen}
    pasos = 0
    try:
        while not cpu.halted and pasos < max_pasos:
            cpu.step()
            pasos += 1
    except Exception as exc:                  # se informa como problema
        return [f"error de ejecución: {type(exc).__name__}: {exc}"]
    if not cpu.halted:
        return [f"sin HALT tras {pasos} pasos"]
    nuevas = set(cpu.memory.written_addresses) - imagen
    cambiadas = {d for d in imagen if leer(d) != antes[d]}
    est = programa.direccion(ESTADO)
    if isa == "LC-3":
        guardado = [programa.direccion(f"DIV_G{k}") for k in range(1, 6)]
        permitidas = {est, *guardado}
        if nuevas:
            problemas.append(f"escribió fuera de la imagen: {sorted(nuevas)}")
        if est not in cambiadas:
            problemas.append("DIV_ESTADO no cambió (sigue el centinela)")
        valor_estado = leer(est)
        for k, d in enumerate(guardado, start=1):
            if leer(d) != valores[k]:
                problemas.append(f"DIV_G{k} = x{leer(d):04X}, esperado x{valores[k]:04X}")
    else:
        permitidas = {est, est + 1}
        marco = set(range(CENTINELA_R6 - MARCO, CENTINELA_R6))
        if nuevas != marco:
            problemas.append(f"bytes escritos fuera de la imagen: {sorted(nuevas)}; "
                             f"esperados x{min(marco):04X}..x{max(marco):04X}")
        if not ({est, est + 1} & cambiadas):
            problemas.append("DIV_ESTADO no cambió (sigue el centinela)")
        palabra = cpu.memory.read_word
        valor_estado = palabra(est)
        for k in range(5):
            d = CENTINELA_R6 - MARCO + 2 * k
            if palabra(d) != valores[k + 1]:
                problemas.append(f"pila x{d:04X} = x{palabra(d):04X}, "
                                 f"esperado R{k + 1} = x{valores[k + 1]:04X}")
    if cambiadas - permitidas:
        problemas.append(f"cambiaron direcciones no permitidas: "
                         f"{[f'x{d:04X}' for d in sorted(cambiadas - permitidas)]}")
    if valor_estado != est_esp:
        problemas.append(f"DIV_ESTADO en memoria = {valor_estado}, esperado {est_esp}")
    if cpu.registers.values()[0] != r0_esp:
        problemas.append("R0 distinto en la ejecución sin medir")
    return problemas


# ======================================================================
# Medición
# ======================================================================
def _medir_isa(isa):
    return medir_lc3 if isa == "LC-3" else medir_nativo


def _sumar(contadores):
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


def accesos_esperados(isa, bloque, estado):
    """(lecturas, escrituras) de datos que el diseño prevé para cada bloque."""
    if bloque == "DIV_P":
        return 0, 5
    if bloque == "DIV_E":
        return 5, 0
    if bloque == "DIV_INI":
        return 0, 1
    if bloque == "DIV_ERR":
        if estado == 0:
            return 0, 0
        return (1 if isa == "LC-3" and estado == 2 else 0), 1
    return 0, 0


@dataclass
class Resultado:
    isa: str
    a: int
    b: int
    s: int
    esperado: tuple                  # (R0, ESTADO)
    obtenido: tuple                  # (R0, ESTADO)
    valido: bool
    motivos: List[str]
    medicion: object                 # Medicion A (la medición que se informa)
    medicion_b: object = None        # Medicion B (R7 en R1, ESTADO en R2)
    bloques: Dict[str, Contadores] = field(default_factory=dict)
    memoria: List[str] = field(default_factory=list)    # problemas de memoria (vacía = ok)
    memoria_verificada: bool = False

    @property
    def dentro(self):
        return self.medicion.dentro

    @property
    def motivo(self):
        return "; ".join(self.motivos)


def medir(isa, a, b, s, bloques=True, memoria=True, max_pasos=100_000):
    """Ejecuciones A y B (y, si se pide, las siete por bloque y la de memoria)."""
    esperado = oraculo(a, b, s)
    valores = entradas(a, b, s)
    medir_isa = _medir_isa(isa)
    prog_a = construir(isa, fuente(isa, a, b, s, "A"))
    prog_b = construir(isa, fuente(isa, a, b, s, "B"))
    ma = medir_isa(prog_a, VentanaLlamada(prog_a.direccion(ENTRADA)), max_pasos=max_pasos)
    mb = medir_isa(prog_b, VentanaLlamada(prog_b.direccion(ENTRADA)), max_pasos=max_pasos)
    motivos = []
    for nombre, m in (("A", ma), ("B", mb)):
        if m.estado != "HALTED":
            motivos.append(f"{nombre}: terminó en {m.estado} ({m.error})")
        if m.llamadas != 1:
            motivos.append(f"{nombre}: {m.llamadas} llamadas medidas")
        if m.registros[0] != esperado[0]:
            motivos.append(f"{nombre}: R0 = x{m.registros[0]:04X}, esperado x{esperado[0]:04X}")
        if dict(m.fuera.por_mnemonico) != DRIVER[(isa, nombre)]:
            motivos.append(f"{nombre}: fuera de la ventana {dict(m.fuera.por_mnemonico)}")
    # A: R1-R6 preservados
    for r in range(1, 7):
        if ma.registros[r] != valores[r]:
            motivos.append(f"A: R{r} = x{ma.registros[r]:04X}, esperado x{valores[r]:04X}")
    # B: R7 (copiado en R1), ESTADO (en R2), R3-R6
    retorno = prog_b.direccion(RETORNO)
    if mb.registros[1] != retorno:
        motivos.append(f"B: R7 al volver = x{mb.registros[1]:04X}, esperado x{retorno:04X}")
    if mb.registros[2] != esperado[1]:
        motivos.append(f"B: ESTADO = {mb.registros[2]}, esperado {esperado[1]}")
    for r in range(3, 7):
        if mb.registros[r] != valores[r]:
            motivos.append(f"B: R{r} = x{mb.registros[r]:04X}, esperado x{valores[r]:04X}")
    if ma.dentro.como_dict() != mb.dentro.como_dict():
        motivos.append("A y B difieren dentro de la ventana")
    obtenido = (ma.registros[0], mb.registros[2])
    # Bloques
    por_bloque = {}
    if bloques:
        for nombre, rango in rangos_bloques(isa, prog_a).items():
            mr = medir_isa(prog_a, VentanaRangos((rango,)), max_pasos=max_pasos)
            if mr.estado != "HALTED":
                motivos.append(f"bloque {nombre}: terminó en {mr.estado}")
            por_bloque[nombre] = mr.dentro
            esp = accesos_esperados(isa, nombre, esperado[1])
            if (mr.dentro.lecturas_datos, mr.dentro.escrituras_datos) != esp:
                motivos.append(f"bloque {nombre}: accesos "
                               f"{(mr.dentro.lecturas_datos, mr.dentro.escrituras_datos)}, "
                               f"esperados {esp}")
        if _sumar(por_bloque.values()).como_dict() != ma.dentro.como_dict():
            motivos.append("la suma de los bloques no coincide con la medición total")
    problemas = verificar_memoria(isa, prog_a, a, b, s) if memoria else []
    motivos += [f"memoria: {p}" for p in problemas]
    return Resultado(isa, a, b, s, esperado, obtenido, not motivos, motivos, ma, mb,
                     por_bloque, problemas, memoria)


def medir_subrango(isa, a, b, s, inicio, fin):
    """Instrucciones ejecutadas en [inicio, fin) (etiquetas) con el driver A."""
    programa = construir(isa, fuente(isa, a, b, s, "A"))
    rango = (programa.direccion(inicio), programa.direccion(fin))
    return _medir_isa(isa)(programa, VentanaRangos((rango,))).dentro.instrucciones


def medir_grupos(bloques=True, memoria=True):
    """{clave: [(a, b, s, {isa: Resultado})]}."""
    return {clave: [(a, b, s, {isa: medir(isa, a, b, s, bloques, memoria) for isa in ISAS})
                    for a, b, s in casos]
            for clave, _, casos in GRUPOS}


# ======================================================================
# Tablas
# ======================================================================
def _media(valores):
    return sum(valores) / len(valores) if valores else 0.0


def _pct(x, y):
    return f"{100.0 * (x - y) / y:+.1f} %" if y else "—"


def tabla_grupos(medidos):
    out = ["| Grupo | Casos | Válidas LC-3 / nativa | LC-3 R0 y ESTADO = nativa | "
           "LC-3 mín / máx / media | Nativa mín / máx / media | Nativa − LC-3 (media) |",
           "|---|---:|---|---|---|---|---:|"]
    for clave, titulo, _ in GRUPOS:
        filas = medidos[clave]
        l = [r["LC-3"] for *_, r in filas]
        n = [r["nativa"] for *_, r in filas]
        il = [x.dentro.instrucciones for x in l if x.valido]
        inn = [x.dentro.instrucciones for x in n if x.valido]
        iguales = sum(r["LC-3"].obtenido == r["nativa"].obtenido for *_, r in filas)
        ml, mn = _media(il), _media(inn)
        out.append(
            f"| {titulo} | {len(filas)} | {len(il)} / {len(inn)} | {iguales}/{len(filas)} | "
            f"{min(il)} / {max(il)} / {ml:.1f} | {min(inn)} / {max(inn)} / {mn:.1f} | "
            f"{mn - ml:+.1f} ({_pct(mn, ml)}) |")
    return "\n".join(out)


def tabla_estratos(medidos):
    out = ["| Estrato | Casos | LC-3 media | Nativa media | Nativa − LC-3 |",
           "|---|---:|---:|---:|---:|"]
    filas = medidos["estratificado"]
    for nombre, _ in ESTRATOS:
        sel = [r for a, b, s, r in filas if _estrato(a, b, s) == nombre]
        ml = _media([r["LC-3"].dentro.instrucciones for r in sel])
        mn = _media([r["nativa"].dentro.instrucciones for r in sel])
        out.append(f"| {nombre} | {len(sel)} | {ml:.1f} | {mn:.1f} | {mn - ml:+.1f} |")
    return "\n".join(out)


def tabla_por_estado(medidos, claves=GRUPOS_GENERALES):
    """Medias por ESTADO sobre los grupos generales (sin el estratificado)."""
    out = ["| ESTADO | Casos | LC-3 media | Nativa media | Nativa − LC-3 |",
           "|---|---:|---:|---:|---:|"]
    filas = [f for c in claves for f in medidos[c]]
    for est in (0, 1, 2):
        sel = [r for *_, r in filas if r["LC-3"].esperado[1] == est]
        ml = _media([r["LC-3"].dentro.instrucciones for r in sel])
        mn = _media([r["nativa"].dentro.instrucciones for r in sel])
        out.append(f"| {est} | {len(sel)} | {ml:.1f} | {mn:.1f} | {mn - ml:+.1f} |")
    return "\n".join(out)


def tabla_bloques(medidos, clave="aleatorios"):
    """Estáticas por bloque y dinámicas medias por bloque en un grupo."""
    est = {isa: estaticas_por_bloque(isa) for isa in ISAS}
    filas = medidos[clave]
    out = ["| Bloque | Estáticas LC-3 | Estáticas nativa | Dinámicas media LC-3 | "
           "Dinámicas media nativa | Lect./escr. LC-3 (total) | Lect./escr. nativa (total) |",
           "|---|---:|---:|---:|---:|---|---|"]
    tot = {isa: [0, 0.0] for isa in ISAS}
    for nombre in NOMBRES_BLOQUES:
        celdas = []
        for isa in ISAS:
            cs = [r[isa].bloques[nombre] for *_, r in filas]
            tot[isa][0] += est[isa][nombre]
            tot[isa][1] += _media([c.instrucciones for c in cs])
            celdas.append((est[isa][nombre], _media([c.instrucciones for c in cs]),
                           sum(c.lecturas_datos for c in cs), sum(c.escrituras_datos for c in cs)))
        (el, dl, rl, wl), (en, dn, rn, wn) = celdas
        out.append(f"| {nombre} | {el} | {en} | {dl:.2f} | {dn:.2f} | {rl} / {wl} | {rn} / {wn} |")
    out.append(f"| **Total** | {tot['LC-3'][0]} | {tot['nativa'][0]} | {tot['LC-3'][1]:.2f} | "
               f"{tot['nativa'][1]:.2f} | | |")
    return "\n".join(out)


def tabla_resumen(medidos, claves=GRUPOS_GENERALES):
    filas = [f for c in claves for f in medidos[c]]
    out = ["| Métrica (grupos generales, sin el estratificado) | LC-3 | Nativa |",
           "|---|---:|---:|"]
    datos = {}
    for isa in ISAS:
        rs = [r[isa] for *_, r in filas]
        v = [x for x in rs if x.valido]
        instr = [x.dentro.instrucciones for x in v]
        mnem = Counter()
        for x in v:
            mnem.update(x.dentro.por_mnemonico)
        datos[isa] = {
            "Ejecuciones válidas": f"{len(v)}/{len(rs)}",
            "Instrucciones estáticas (parser)": str(estaticas(isa)),
            "Dinámicas: mín / máx": f"{min(instr)} / {max(instr)}",
            "Dinámicas: total / media": f"{sum(instr)} / {_media(instr):.1f}",
            "BR ejecutados / tomados (total)":
                f"{sum(x.dentro.saltos_br for x in v)} / "
                f"{sum(x.dentro.saltos_br_tomados for x in v)}",
            "Lecturas / escrituras de datos (total)":
                f"{sum(x.dentro.lecturas_datos for x in v)} / "
                f"{sum(x.dentro.escrituras_datos for x in v)}",
            "Por mnemónico (total)": ", ".join(f"{k} {n}" for k, n in sorted(mnem.items())),
        }
    for k in datos["LC-3"]:
        out.append(f"| {k} | {datos['LC-3'][k]} | {datos['nativa'][k]} |")
    return "\n".join(out)


def tabla_casos(filas):
    out = ["| a | b | s | Esperado R0 / ESTADO | LC-3 R0 / ESTADO | Instr. LC-3 | "
           "Nativa R0 / ESTADO | Instr. nativa |",
           "|---:|---:|---:|---|---|---:|---|---:|"]
    for a, b, s, r in filas:
        celdas = []
        for isa in ISAS:
            x = r[isa]
            celdas += ([f"x{x.obtenido[0]:04X} / {x.obtenido[1]}", str(x.dentro.instrucciones)]
                       if x.valido else ["ERROR", x.motivo])
        e = r["LC-3"].esperado
        out.append(f"| {a} | {b} | {s} | x{e[0]:04X} / {e[1]} | " + " | ".join(celdas) + " |")
    return "\n".join(out)


def informe(detalle=False):
    medidos = medir_grupos()
    tamanos = ", ".join(f"{t}: {len(c)}" for _, t, c in GRUPOS)
    partes = [
        "## E5: división restoring con signo (DIVIDIR), nivel 1",
        "Ventana: la llamada a DIVIDIR, retorno incluido. Cantidades de instrucciones, no "
        "tiempo ni ciclos. Mismo contrato y mismo algoritmo; implementación idiomática en "
        f"cada ISA. Casos por ISA: {tamanos}.",
        "### Resumen", tabla_resumen(medidos),
        "### Instrucciones dinámicas por grupo", tabla_grupos(medidos),
        "### Por ESTADO (grupos generales)", tabla_por_estado(medidos),
        "### Estratificado, por estrato (aparte de los promedios generales)",
        tabla_estratos(medidos),
        "### Por bloque (estáticas; dinámicas: media sobre los aleatorios uniformes)",
        tabla_bloques(medidos),
        "### Colección", tabla_casos(medidos["coleccion"]),
    ]
    if detalle:
        for clave, titulo, _ in GRUPOS[1:]:
            partes += [f"### {titulo}", tabla_casos(medidos[clave])]
    return "\n\n".join(partes)


if __name__ == "__main__":
    print(informe(detalle="--detalle" in sys.argv[1:]))
