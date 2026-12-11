"""
raiz_nonrestoring.py - E6: raíz cuadrada non-restoring (SQRT_NR de g23), nivel 1, LC-3 y nativa.

Ejecutar desde la raíz del proyecto (imprime las tablas; no escribe archivos):

    python3 -B -m benchmark_comparativo.raiz_nonrestoring               # resumen
    python3 -B -m benchmark_comparativo.raiz_nonrestoring --detalle     # + todas las ejecuciones
    python3 -B -m benchmark_comparativo.raiz_nonrestoring --exhaustivo  # + las 32768 entradas
                                                                        #   no negativas (lento)

Contrato (programas/<isa>/raiz_nonrestoring.asm; ver sus encabezados)
--------------------------------------------------------------------
  Entrada R0 = x en Q7.8. x en 0..x7FFF -> R0 = nint(sqrt(1024 x)) en Q6.9 (error < 0,5 LSB,
  sin empates); x < 0 -> R0 = x8000 sin tocar la pila. Preserva R1-R4 (pila), R5 y R7 no se
  modifican, R6 vuelve igual. Pila: 4 palabras (LC-3) u 8 bytes (nativa), solo si x >= 0.

Ejecuciones por caso y por ISA (como en E5; medicion.py no se modifica)
-----------------------------------------------------------------------
  A   driver que termina en HALT apenas vuelve: R0-R6. VentanaLlamada(SQRT_NR): LA medición.
  B   igual hasta el retorno; después copia R7 a R1 (en LC-3, HALT pisa R7). Mismos conteos.
  8   una por bloque (VentanaRangos). La suma debe ser exactamente A.
  M   memoria antes y después, SIN medir, con las APIs públicas de cada CPU.

Referencia del original (nivel 3, aparte)
-----------------------------------------
  g23_modulo_sqrt_nr.asm se enlaza tal cual desde la carpeta del benchmark (variable
  LC3_BENCHMARK_DIR, por defecto /home/gregor/Escritorio/benchmark_actual), con un driver
  que llama con LD R5 / JSRR R5 como indica su encabezado. Solo se mide la llamada a
  SQRT_NR (VentanaLlamada). No entra en medias ni comparaciones entre ISA.
"""

import io
import math
import os
import random
import sys
from collections import Counter
from dataclasses import dataclass, field
from math import isqrt
from typing import Dict, List

from benchmark_comparativo.medicion import (
    Contadores, VentanaLlamada, VentanaRangos, construir_lc3, construir_nativo,
    medir_lc3, medir_nativo,
)

AQUI = os.path.dirname(os.path.abspath(__file__))
RUTINAS = {
    "LC-3": os.path.join(AQUI, "programas", "lc3", "raiz_nonrestoring.asm"),
    "nativa": os.path.join(AQUI, "programas", "nativo", "raiz_nonrestoring.asm"),
}
ISAS = ("LC-3", "nativa")
ENTRADA = "SQRT_NR"
RETORNO = "SQ_DRV_RETORNO"
PASO = {"LC-3": 1, "nativa": 2}
PILA = {"LC-3": 4, "nativa": 8}            # unidades de dirección que usa el marco
M16 = 0xFFFF
ITERACIONES = 13

CENTINELAS = {1: 0x1B1B, 2: 0x2C2C, 3: 0x3D3D, 4: 0x4E4E, 5: 0x5F5F}
CENTINELA_R6 = 0x6A6A

# Bloques: (nombre, etiqueta inicial, etiqueta final). Los que terminan en un retorno
# (SQ_E, SQ_NEG) incluyen la instrucción de la etiqueta final.
BLOQUES = (
    ("SQ_ENT", "SQRT_NR", "SQ_P", False),
    ("SQ_P", "SQ_P", "SQ_INI", False),
    ("SQ_INI", "SQ_INI", "SQ_LAZO", False),
    ("SQ_LAZO", "SQ_LAZO", "SQ_CORR", False),
    ("SQ_CORR", "SQ_CORR", "SQ_RED", False),
    ("SQ_RED", "SQ_RED", "SQ_E", False),
    ("SQ_E", "SQ_E", "SQ_RET", True),
    ("SQ_NEG", "SQ_NEG", "SQ_NEG_RET", True),
)
NOMBRES_BLOQUES = tuple(b[0] for b in BLOQUES)

DRIVER = {
    ("LC-3", "A"): {"LD": 7, "JSR": 1, "TRAP": 1},
    ("LC-3", "B"): {"LD": 7, "JSR": 1, "ADD": 1, "TRAP": 1},
    ("nativa", "A"): {"LEA": 1, "LDW": 7, "JSR": 1, "HALT": 1},
    ("nativa", "B"): {"LEA": 1, "LDW": 7, "JSR": 1, "ADD": 1, "HALT": 1},
}


def validar(x):
    if not (isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= M16):
        raise ValueError(f"{x!r} no es una palabra de 16 bits")


# ======================================================================
# Oráculo (enteros de Python; no sigue el algoritmo non-restoring)
# ======================================================================
def oraculo(x):
    """R0 que exige el contrato."""
    validar(x)
    if x & 0x8000:
        return 0x8000
    q = isqrt(1024 * x)
    return q + 1 if 4 * 1024 * x > (2 * q + 1) ** 2 else q


def cumple_cota(x, q):
    """Cota del redondeo, independiente de isqrt: |q - sqrt(1024 x)| < 1/2."""
    if q == 0:
        return x == 0
    return (2 * q - 1) ** 2 < 4096 * x < (2 * q + 1) ** 2


def traza_algoritmo(x):
    """Recorrido del MÉTODO en Python (para las pruebas que siguen la CPU paso a paso):
    [(R después de bajar el par, Q' = 2Q, par)], R final antes de corregir, corrige,
    redondea."""
    d, r, q, pasos = x << 10, 0, 0, []
    for i in range(ITERACIONES):
        par = (d >> (24 - 2 * i)) & 3
        r = 4 * r + par
        pasos.append((r, 2 * q, par))
        r = r - (4 * q + 1) if r >= 0 else r + (4 * q + 3)
        q = 2 * q + (1 if r >= 0 else 0)
    corrige = r < 0
    if corrige:
        r += 2 * q + 1
    return pasos, corrige, r > q


# ======================================================================
# Casos (los mismos para las dos ISA; palabras de 16 bits)
# ======================================================================
COLECCION = (0x0400, 0x0200, 0x0000, 0x7FFF, 0x045B, 1, 2, 3, 4, 0x7FFE, 0xFFFF, 0x8000)


def _bordes():
    v = set(range(5, 17)) | set(range(32750, 32766)) | {255, 256, 257}
    for n in range(1, 15):
        v |= {(1 << n) - 1, 1 << n, (1 << n) + 1}
    return tuple(sorted(v - set(COLECCION)))


BORDES = _bordes()
EXACTAS = tuple(m * m for m in range(182))                  # sqrt(x/256) = m/16 exacta


def _frontera():
    """Los 100 x con parte fraccionaria de sqrt(1024 x) más cercana a 1/2 por debajo y los
    100 más cercanos por arriba (distinguen redondear de truncar)."""
    abajo, arriba = [], []
    for x in range(1, 32768):
        f = math.sqrt(1024 * x) % 1.0
        (abajo if f < 0.5 else arriba).append((abs(f - 0.5), x))
    return tuple(sorted(x for _, x in sorted(abajo)[:100]) +
                 sorted(x for _, x in sorted(arriba)[:100]))


FRONTERA = _frontera()
SEMILLA = 2026
ALEATORIOS = tuple(r.randint(0, 0x7FFF) for r in [random.Random(SEMILLA)] for _ in range(500))
SEMILLA_NEGATIVOS = 20266


def _negativos():
    fijos = [0x8000, 0x8001, 0xC000, 0xFFFF]
    r = random.Random(SEMILLA_NEGATIVOS)
    while len(fijos) < 100:
        v = r.randint(0x8000, 0xFFFF)
        if v not in fijos:
            fijos.append(v)
    return tuple(fijos)


NEGATIVOS = _negativos()

GRUPOS = (
    ("coleccion", "Colección documentada", COLECCION),
    ("bordes", "Bordes", BORDES),
    ("exactas", "Raíces exactas", EXACTAS),
    ("frontera", "Frontera de redondeo", FRONTERA),
    ("aleatorios", f"Aleatorios no negativos (semilla {SEMILLA})", ALEATORIOS),
    ("negativos", f"Negativos (semilla {SEMILLA_NEGATIVOS})", NEGATIVOS),
)


# ======================================================================
# Fuentes en memoria
# ======================================================================
def _leer(ruta):
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


def rutina(isa):
    return _leer(RUTINAS[isa])


def entradas(x):
    """Valores de R0-R6 que carga el driver."""
    return [x] + [CENTINELAS[r] for r in range(1, 6)] + [CENTINELA_R6]


def fuente(isa, x, variante="A"):
    validar(x)
    if variante not in ("A", "B"):
        raise ValueError(variante)
    valores = entradas(x)
    if isa == "LC-3":
        cargas = "\n".join(f"        LD R{r}, SQ_DRV_R{r}" for r in range(7))
        fin = "        HALT" if variante == "A" else "        ADD R1, R7, #0\n        HALT"
        datos = "\n".join(f"SQ_DRV_R{r} .FILL x{v:04X}" for r, v in enumerate(valores))
        return (f"        .ORIG x3000\n{cargas}\n        JSR SQRT_NR\n{RETORNO}\n{fin}\n"
                f"{datos}\n{rutina(isa)}\n        .END\n")
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * r}" for r in range(7))       # R6 se carga último
    fin = "    HALT" if variante == "A" else "    ADD R1, R7, #0\n    HALT"
    datos = "\n".join(f"    .FILL x{v:04X}" for v in valores)
    return (f".ORIG x3000\n    LEA R6, SQ_DRV_DATOS\n{cargas}\n    JSR SQRT_NR\n"
            f"{RETORNO}:\n{fin}\nSQ_DRV_DATOS:\n{datos}\n{rutina(isa)}\n.END\n")


def construir(isa, texto):
    return construir_lc3(texto) if isa == "LC-3" else construir_nativo(texto)


def rangos_bloques(isa, programa):
    d = programa.direccion
    return {n: (d(i), d(f) + (PASO[isa] if incluye else 0)) for n, i, f, incluye in BLOQUES}


# ======================================================================
# Instrucciones estáticas
# ======================================================================
def _contar_instrucciones(isa, texto):
    if isa == "LC-3":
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


def estaticas(isa):
    """Instrucciones de la rutina según el parser de cada ISA."""
    return _contar_instrucciones(isa, ".ORIG x3000\n" + rutina(isa) + "\n.END\n")


def estaticas_por_bloque(isa):
    programa = construir(isa, fuente(isa, 1))
    return {n: (f - i) // PASO[isa] for n, (i, f) in rangos_bloques(isa, programa).items()}


def palabras_ensambladas(isa):
    """Palabras de la rutina ensamblada (instrucciones + datos)."""
    if isa == "LC-3":
        programa = construir_lc3(".ORIG x3000\n" + rutina(isa) + "\n.END\n")
        return programa.image.end - programa.image.origin
    programa = construir_nativo(".ORIG x3000\n" + rutina(isa) + "\n.END\n")
    return len(programa.data) // 2


# ======================================================================
# Ejecución sin medir (memoria y seguimiento paso a paso)
# ======================================================================
def cpu_cargada(isa, programa):
    if isa == "LC-3":
        from lc3.simulator.runner import create_cpu
        return create_cpu(programa.image, input_text="")
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    cpu = CPU(io=ConsoleIO(io.StringIO(""), io.StringIO()))
    cpu.load_program(programa.data, programa.origin)
    return cpu


def verificar_memoria(isa, programa, x, max_pasos=100_000):
    """Ejecuta el programa A sin medir; devuelve la lista de problemas de memoria."""
    cpu = cpu_cargada(isa, programa)
    leer = cpu.memory.read if isa == "LC-3" else cpu.memory.read_byte
    imagen = set(cpu.memory.written_addresses)
    antes = {d: leer(d) for d in imagen}
    pasos = 0
    try:
        while not cpu.halted and pasos < max_pasos:
            cpu.step()
            pasos += 1
    except Exception as exc:
        return [f"error de ejecución: {type(exc).__name__}: {exc}"]
    if not cpu.halted:
        return [f"sin HALT tras {pasos} pasos"]
    problemas = []
    nuevas = set(cpu.memory.written_addresses) - imagen
    cambiadas = {d for d in imagen if leer(d) != antes[d]}
    if cambiadas:
        problemas.append(f"cambió la imagen en {sorted(cambiadas)}")
    marco = set(range(CENTINELA_R6 - PILA[isa], CENTINELA_R6))
    esperadas = set() if x & 0x8000 else marco
    if nuevas != esperadas:
        problemas.append(f"escrituras fuera de la imagen: {sorted(nuevas)}; "
                         f"esperadas {sorted(esperadas)}")
    if not x & 0x8000:
        palabra = cpu.memory.read if isa == "LC-3" else cpu.memory.read_word
        for k in range(4):
            d = CENTINELA_R6 - PILA[isa] + k * PASO[isa]
            if palabra(d) != CENTINELAS[k + 1]:
                problemas.append(f"pila x{d:04X} = x{palabra(d):04X}, "
                                 f"esperado R{k + 1} = x{CENTINELAS[k + 1]:04X}")
    if cpu.registers.values()[0] != oraculo(x):
        problemas.append("R0 distinto en la ejecución sin medir")
    return problemas


def seguir_pasos(isa, x, max_pasos=100_000):
    """Ejecuta sin medir y registra (R2, R3) cada vez que el PC llega a SQ_PASO, y cuántas
    veces se pasa por SQ_CORR+ (corrección) y por el redondeo hacia arriba."""
    programa = construir(isa, fuente(isa, x))
    cpu = cpu_cargada(isa, programa)
    d = programa.direccion
    paso, suma_corr = d("SQ_PASO"), d("SQ_CORR") + 2 * PASO[isa]
    redondeo = d("SQ_R0") - PASO[isa]                      # ADD R3, R3, #1 del redondeo
    vistos, corrigio, redondeo_arriba, pasos = [], False, False, 0
    while not cpu.halted and pasos < max_pasos:
        pc = cpu.registers.pc
        r = cpu.registers.values()
        if pc == paso:
            vistos.append((_con_signo(r[2]), _con_signo(r[3]), _con_signo(r[0])))
        if pc == suma_corr:
            corrigio = True
        if pc == redondeo:
            redondeo_arriba = True
        cpu.step()
        pasos += 1
    return vistos, corrigio, redondeo_arriba


def _con_signo(v):
    return v - 0x10000 if v & 0x8000 else v


# ======================================================================
# Medición
# ======================================================================
def _medir_isa(isa):
    return medir_lc3 if isa == "LC-3" else medir_nativo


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


def accesos_esperados(isa, bloque, x):
    """(lecturas, escrituras) de datos previstas por bloque."""
    negativo = bool(x & 0x8000)
    if bloque == "SQ_P":
        return (0, 0) if negativo else (0, 4)
    if bloque == "SQ_E":
        return (0, 0) if negativo else (4, 0)
    if bloque == "SQ_NEG":
        return (1, 0) if negativo and isa == "LC-3" else (0, 0)   # LD SQ_ERR solo en LC-3
    return 0, 0


@dataclass
class Resultado:
    isa: str
    x: int
    esperado: int
    obtenido: int
    valido: bool
    motivos: List[str]
    medicion: object
    medicion_b: object = None
    bloques: Dict[str, Contadores] = field(default_factory=dict)
    memoria: List[str] = field(default_factory=list)
    memoria_verificada: bool = False

    @property
    def dentro(self):
        return self.medicion.dentro

    @property
    def motivo(self):
        return "; ".join(self.motivos)


def medir(isa, x, b=True, bloques=True, memoria=True, max_pasos=100_000):
    esperado = oraculo(x)
    valores = entradas(x)
    medir_isa = _medir_isa(isa)
    prog_a = construir(isa, fuente(isa, x, "A"))
    ma = medir_isa(prog_a, VentanaLlamada(prog_a.direccion(ENTRADA)), max_pasos=max_pasos)
    motivos = []
    ejecuciones = [("A", ma)]
    mb = None
    if b:
        prog_b = construir(isa, fuente(isa, x, "B"))
        mb = medir_isa(prog_b, VentanaLlamada(prog_b.direccion(ENTRADA)), max_pasos=max_pasos)
        ejecuciones.append(("B", mb))
        if mb.registros[1] != prog_b.direccion(RETORNO):
            motivos.append(f"B: R7 al volver = x{mb.registros[1]:04X}, "
                           f"esperado x{prog_b.direccion(RETORNO):04X}")
        for r in range(2, 7):
            if mb.registros[r] != valores[r]:
                motivos.append(f"B: R{r} = x{mb.registros[r]:04X}, esperado x{valores[r]:04X}")
        if ma.dentro.como_dict() != mb.dentro.como_dict():
            motivos.append("A y B difieren dentro de la ventana")
    for nombre, m in ejecuciones:
        if m.estado != "HALTED":
            motivos.append(f"{nombre}: terminó en {m.estado} ({m.error})")
        if m.llamadas != 1:
            motivos.append(f"{nombre}: {m.llamadas} llamadas medidas")
        if m.registros[0] != esperado:
            motivos.append(f"{nombre}: R0 = x{m.registros[0]:04X}, esperado x{esperado:04X}")
        if dict(m.fuera.por_mnemonico) != DRIVER[(isa, nombre)]:
            motivos.append(f"{nombre}: fuera de la ventana {dict(m.fuera.por_mnemonico)}")
    for r in range(1, 7):
        if ma.registros[r] != valores[r]:
            motivos.append(f"A: R{r} = x{ma.registros[r]:04X}, esperado x{valores[r]:04X}")
    if not x & 0x8000 and not cumple_cota(x, ma.registros[0]):
        motivos.append("A: el resultado no cumple |q - sqrt(1024 x)| < 1/2")
    por_bloque = {}
    if bloques:
        for nombre, rango in rangos_bloques(isa, prog_a).items():
            mr = medir_isa(prog_a, VentanaRangos((rango,)), max_pasos=max_pasos)
            if mr.estado != "HALTED":
                motivos.append(f"bloque {nombre}: terminó en {mr.estado}")
            por_bloque[nombre] = mr.dentro
            esp = accesos_esperados(isa, nombre, x)
            if (mr.dentro.lecturas_datos, mr.dentro.escrituras_datos) != esp:
                motivos.append(f"bloque {nombre}: accesos "
                               f"{(mr.dentro.lecturas_datos, mr.dentro.escrituras_datos)}, "
                               f"esperados {esp}")
        if sumar(por_bloque.values()).como_dict() != ma.dentro.como_dict():
            motivos.append("la suma de los bloques no coincide con la medición total")
    problemas = verificar_memoria(isa, prog_a, x) if memoria else []
    motivos += [f"memoria: {p}" for p in problemas]
    return Resultado(isa, x, esperado, ma.registros[0], not motivos, motivos, ma, mb,
                     por_bloque, problemas, memoria)


def medir_subrango(isa, x, inicio, fin):
    """Instrucciones ejecutadas en [inicio, fin) (etiquetas) con el driver A."""
    programa = construir(isa, fuente(isa, x, "A"))
    rango = (programa.direccion(inicio), programa.direccion(fin))
    return _medir_isa(isa)(programa, VentanaRangos((rango,))).dentro.instrucciones


def medir_grupos(bloques=True, memoria=True):
    """{clave: [(x, {isa: Resultado})]}."""
    return {clave: [(x, {isa: medir(isa, x, True, bloques, memoria) for isa in ISAS})
                    for x in casos]
            for clave, _, casos in GRUPOS}


def exhaustivo(limite=0x8000):
    """Las 32768 entradas no negativas en las dos ISA (ejecución A: resultado contra el
    oráculo y la cota, y R1-R6). {isa: (comprobadas, válidas, [x inválidos], total instr.)}
    `limite` solo sirve para probar la función con menos entradas."""
    out = {}
    for isa in ISAS:
        malos, total = [], 0
        for x in range(limite):
            r = medir(isa, x, b=False, bloques=False, memoria=False)
            total += r.dentro.instrucciones
            if not r.valido:
                malos.append(x)
        out[isa] = (limite, limite - len(malos), malos, total)
    return out


# ======================================================================
# Referencia: el original g23, sin modificar ni copiar
# ======================================================================
MODULO_ORIGINAL = "g23_modulo_sqrt_nr"


def carpeta_original():
    base = os.environ.get("LC3_BENCHMARK_DIR", "/home/gregor/Escritorio/benchmark_actual")
    lib = os.path.join(base, "lib")
    return lib if os.path.isfile(os.path.join(lib, MODULO_ORIGINAL + ".asm")) else None


def fuente_original(x):
    """Driver LC-3 que enlaza el original y lo llama como indica su encabezado
    (LD R5, puntero / JSRR R5). R5 entra (y debe volver) con la dirección de SQRT_NR."""
    valores = entradas(x)
    cargas = "\n".join(f"        LD R{r}, SQ_DRV_R{r}" for r in (0, 1, 2, 3, 4, 6))
    datos = "\n".join(f"SQ_DRV_R{r} .FILL x{valores[r]:04X}" for r in (0, 1, 2, 3, 4, 6))
    return (f".EXTERNAL {MODULO_ORIGINAL}-SQRT_NR\n        .ORIG x3000\n{cargas}\n"
            f"        LD R5, SQ_DRV_PTR\n        JSRR R5\n{RETORNO}\n        HALT\n{datos}\n"
            f"SQ_DRV_PTR .FILL {MODULO_ORIGINAL}-SQRT_NR\n        .END\n")


def medir_original(x, carpeta=None):
    """Resultado (dict) de la referencia; None si la carpeta del benchmark no está."""
    carpeta = carpeta or carpeta_original()
    if carpeta is None:
        return None
    programa = construir_lc3(fuente_original(x), library_dirs=(carpeta,), raiz="driver_e6")
    entrada = programa.image.address_of(MODULO_ORIGINAL, "SQRT_NR")
    m = medir_lc3(programa, VentanaLlamada(entrada))
    valores = entradas(x)
    motivos = []
    if m.estado != "HALTED" or m.llamadas != 1:
        motivos.append(f"terminó en {m.estado}, {m.llamadas} llamadas")
    if m.registros[0] != oraculo(x):
        motivos.append(f"R0 = x{m.registros[0]:04X}, esperado x{oraculo(x):04X}")
    for r in (1, 2, 3, 4, 6):
        if m.registros[r] != valores[r]:
            motivos.append(f"R{r} no se conservó")
    if m.registros[5] != entrada:
        motivos.append("R5 no se conservó")
    return {"x": x, "valido": not motivos, "motivos": motivos, "medicion": m}


def estaticas_original(carpeta=None):
    carpeta = carpeta or carpeta_original()
    if carpeta is None:
        return None
    texto = _leer(os.path.join(carpeta, MODULO_ORIGINAL + ".asm"))
    return _contar_instrucciones("LC-3", ".ORIG x3000\n" + texto.replace(".END", "") + "\n.END\n")


# ======================================================================
# Tablas
# ======================================================================
def _media(valores):
    return sum(valores) / len(valores) if valores else 0.0


def _pct(x, y):
    return f"{100.0 * (x - y) / y:+.1f} %" if y else "—"


def tabla_grupos(medidos):
    out = ["| Grupo | Casos | Válidas LC-3 / nativa | R0 LC-3 = nativa | "
           "LC-3 mín / máx / media | Nativa mín / máx / media | Nativa − LC-3 (media) |",
           "|---|---:|---|---|---|---|---:|"]
    for clave, titulo, _ in GRUPOS:
        filas = medidos[clave]
        il = [r["LC-3"].dentro.instrucciones for _, r in filas if r["LC-3"].valido]
        inn = [r["nativa"].dentro.instrucciones for _, r in filas if r["nativa"].valido]
        iguales = sum(r["LC-3"].obtenido == r["nativa"].obtenido for _, r in filas)
        ml, mn = _media(il), _media(inn)
        out.append(f"| {titulo} | {len(filas)} | {len(il)} / {len(inn)} | "
                   f"{iguales}/{len(filas)} | {min(il)} / {max(il)} / {ml:.1f} | "
                   f"{min(inn)} / {max(inn)} / {mn:.1f} | {mn - ml:+.1f} ({_pct(mn, ml)}) |")
    return "\n".join(out)


def tabla_bloques(medidos, clave="aleatorios"):
    est = {isa: estaticas_por_bloque(isa) for isa in ISAS}
    filas = medidos[clave]
    out = ["| Bloque | Estáticas LC-3 | Estáticas nativa | Dinámicas media LC-3 | "
           "Dinámicas media nativa | Lect./escr. LC-3 (total) | Lect./escr. nativa (total) |",
           "|---|---:|---:|---:|---:|---|---|"]
    tot = {isa: [0, 0.0] for isa in ISAS}
    for nombre in NOMBRES_BLOQUES:
        celdas = []
        for isa in ISAS:
            cs = [r[isa].bloques[nombre] for _, r in filas]
            m = _media([c.instrucciones for c in cs])
            tot[isa][0] += est[isa][nombre]
            tot[isa][1] += m
            celdas.append((est[isa][nombre], m, sum(c.lecturas_datos for c in cs),
                           sum(c.escrituras_datos for c in cs)))
        (el, dl, rl, wl), (en, dn, rn, wn) = celdas
        out.append(f"| {nombre} | {el} | {en} | {dl:.2f} | {dn:.2f} | {rl} / {wl} | {rn} / {wn} |")
    out.append(f"| **Total** | {tot['LC-3'][0]} | {tot['nativa'][0]} | {tot['LC-3'][1]:.2f} | "
               f"{tot['nativa'][1]:.2f} | | |")
    return "\n".join(out)


def tabla_resumen(medidos, claves=("coleccion", "bordes", "exactas", "frontera", "aleatorios")):
    filas = [f for c in claves for f in medidos[c]]
    out = ["| Métrica (entradas no negativas de los grupos normales) | LC-3 | Nativa |",
           "|---|---:|---:|"]
    filas = [(x, r) for x, r in filas if not x & 0x8000]
    datos = {}
    for isa in ISAS:
        v = [r[isa] for _, r in filas if r[isa].valido]
        instr = [x.dentro.instrucciones for x in v]
        mnem = Counter()
        for x in v:
            mnem.update(x.dentro.por_mnemonico)
        datos[isa] = {
            "Ejecuciones válidas": f"{len(v)}/{len(filas)}",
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


def tabla_original(medidos):
    carpeta = carpeta_original()
    if carpeta is None:
        return ("No se encontró g23_modulo_sqrt_nr.asm (variable LC3_BENCHMARK_DIR): no se "
                "midió la referencia.")
    out = ["| Grupo | Casos | Válidas | Mín / máx / media (original) | "
           "Media LC-3 propia (E6) |", "|---|---:|---:|---|---:|"]
    for clave, titulo, casos in GRUPOS:
        refs = [medir_original(x, carpeta) for x in casos]
        ins = [r["medicion"].dentro.instrucciones for r in refs if r["valido"]]
        propia = _media([r["LC-3"].dentro.instrucciones for _, r in medidos[clave]])
        out.append(f"| {titulo} | {len(casos)} | {len(ins)} | {min(ins)} / {max(ins)} / "
                   f"{_media(ins):.1f} | {propia:.1f} |")
    out.append(f"\nInstrucciones estáticas del original (parser LC-3): "
               f"{estaticas_original(carpeta)}.")
    return "\n".join(out)


def tabla_casos(filas):
    out = ["| x | Esperado | LC-3 | Instr. LC-3 | Nativa | Instr. nativa |",
           "|---|---|---|---:|---|---:|"]
    for x, r in filas:
        celdas = []
        for isa in ISAS:
            v = r[isa]
            celdas += ([f"x{v.obtenido:04X}", str(v.dentro.instrucciones)] if v.valido
                       else ["ERROR", v.motivo])
        out.append(f"| x{x:04X} | x{r['LC-3'].esperado:04X} | " + " | ".join(celdas) + " |")
    return "\n".join(out)


def informe(detalle=False, completo=False):
    medidos = medir_grupos()
    tamanos = ", ".join(f"{t}: {len(c)}" for _, t, c in GRUPOS)
    partes = [
        "## E6: raíz cuadrada non-restoring (SQRT_NR de g23), nivel 1",
        "Ventana: la llamada a SQRT_NR, retorno incluido. Cantidades de instrucciones, no "
        "tiempo ni ciclos. Mismo contrato y mismo algoritmo; implementación idiomática en "
        f"cada ISA. Casos por ISA: {tamanos}.",
        "### Resumen", tabla_resumen(medidos),
        "### Instrucciones dinámicas por grupo", tabla_grupos(medidos),
        "### Por bloque (estáticas; dinámicas: media sobre los aleatorios no negativos)",
        tabla_bloques(medidos),
        "### Por bloque, entradas negativas", tabla_bloques(medidos, "negativos"),
        "### Referencia: el original g23 (nivel 3; no entra en medias ni comparaciones)",
        tabla_original(medidos),
        "### Colección", tabla_casos(medidos["coleccion"]),
    ]
    if detalle:
        for clave, titulo, _ in GRUPOS[1:]:
            partes += [f"### {titulo}", tabla_casos(medidos[clave])]
    if completo:
        ex = exhaustivo()
        partes += ["### Exhaustivo (aparte de los grupos normales)",
                   "| ISA | Entradas comprobadas | Válidas (contra el oráculo exacto) | "
                   "Inválidas | Media de instrucciones |", "|---|---:|---:|---|---:|"]
        partes[-1] += "".join(
            f"\n| {isa} | {n} | {ok} | {malos[:10] or 'ninguna'} | {tot / n:.2f} |"
            for isa, (n, ok, malos, tot) in ex.items())
    return "\n\n".join(partes)


if __name__ == "__main__":
    args = sys.argv[1:]
    print(informe(detalle="--detalle" in args, completo="--exhaustivo" in args))
