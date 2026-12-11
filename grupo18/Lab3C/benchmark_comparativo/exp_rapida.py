"""
exp_rapida.py - E10: EXP_RAPIDA (potencia entera por exponenciación binaria), nivel 1.

Ejecutar desde la raíz del proyecto (imprime las tablas; no escribe archivos):

    python3 -B -m benchmark_comparativo.exp_rapida            # resumen
    python3 -B -m benchmark_comparativo.exp_rapida --detalle  # + todas las ejecuciones

Contrato (programas/<isa>/exp_rapida.asm; ver sus encabezados)
--------------------------------------------------------------
  Entrada R0 = B, R1 = E (enteros de 16 bits con signo). Dominio: E >= 0; B != x8000 si
  E >= 1; B^E en [-32768, 32767]; 0^0 = 1. Salida R0 = B^E exacto en complemento a dos.
  Preserva R1-R5; R6 vuelve igual; R7 al salir = la dirección de retorno; NZP fuera del
  contrato. LC-3: zona estática (no reentrante). Nativa: marco de 12 bytes en la pila
  (precondición: R6 válido). Fuera del dominio no hay contrato y no se prueba.

Única sustitución algorítmica deliberada: la mitad del exponente (LC-3: restas sucesivas de
2; nativa: SHR R3, R3, #1). Las multiplicaciones son por sumas sucesivas en las dos ISA.

Ejecuciones por caso y por ISA (como en E5-E9; medicion.py no se modifica)
--------------------------------------------------------------------------
  A   driver que termina en HALT apenas vuelve: R0-R6. VentanaLlamada(EXP_RAPIDA).
  B   igual hasta el retorno; después copia R7 a R1. Mismos conteos dentro de la ventana.
  bl  una por bloque (VentanaRangos). La suma debe ser exactamente A, y cada bloque debe
      coincidir con la fórmula de costo (instrucciones, lecturas y escrituras).
  M   sin medir: se registran TODAS las escrituras a memoria y se comparan con el conjunto
      esperado (LC-3: la zona estática; nativa: el marco) y sus valores finales.

Referencia del original (nivel 3, aparte): g4_potencia.asm enlazado tal cual desde
LC3_BENCHMARK_DIR (por defecto /home/gregor/Escritorio/benchmark_actual), llamado con
LD R5 / JSRR R5. Se comprueban R0, R1-R4, R5 (= dirección de EXP_RAPIDA) y R6; no R7 (HALT
lo pisa) ni la memoria. No entra en medias ni comparaciones entre ISA.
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
    "LC-3": os.path.join(AQUI, "programas", "lc3", "exp_rapida.asm"),
    "nativa": os.path.join(AQUI, "programas", "nativo", "exp_rapida.asm"),
}
ISAS = ("LC-3", "nativa")
ENTRADA = "EXP_RAPIDA"
RETORNO = "EX_DRV_RETORNO"
PASO = {"LC-3": 1, "nativa": 2}
M16 = 0xFFFF
MAX_PASOS = 400_000

CENTINELAS = {2: 0x2B2B, 3: 0x3C3C, 4: 0x4D4D, 5: 0x5E5E}
PILA = 0x6000                                  # S: R6 al llamar (las dos ISA)
MARCO_NATIVO = 12                              # bytes
ZONA_LC3 = ("EX_GR1", "EX_GR2", "EX_GR3", "EX_GR4", "EX_GR5", "EX_PARIDAD")

BLOQUES = {
    isa: (
        ("EX_P", "EXP_RAPIDA", "EX_INI", False),
        ("EX_INI", "EX_INI", "EX_LAZO", False),
        ("EX_LAZO", "EX_LAZO", "EX_MUL", False),
        ("EX_MUL", "EX_MUL", "EX_MITAD", False),
        ("EX_MITAD", "EX_MITAD", "EX_CUAD", False),
        ("EX_CUAD", "EX_CUAD", "EX_POST", False),
        ("EX_POST", "EX_POST", "EX_E", False),
        ("EX_E", "EX_E", "EX_RET", True),
    ) for isa in ISAS
}
NOMBRES_BLOQUES = tuple(b[0] for b in BLOQUES["LC-3"])
# Categorías del análisis (sección E10 del README).
CATEGORIAS = (
    ("Mitad del exponente", ("EX_MITAD",)),
    ("Multiplicaciones y cuadrados", ("EX_MUL", "EX_CUAD")),
    ("Control del bucle y paridad", ("EX_LAZO",)),
    ("Inicialización y signo", ("EX_INI", "EX_POST")),
    ("Prólogo, epílogo y pila", ("EX_P", "EX_E")),
)

DRIVER = {
    ("LC-3", "A"): {"LD": 7, "JSR": 1, "TRAP": 1},
    ("LC-3", "B"): {"LD": 7, "JSR": 1, "ADD": 1, "TRAP": 1},
    ("nativa", "A"): {"LEA": 1, "LDW": 7, "JSR": 1, "HALT": 1},
    ("nativa", "B"): {"LEA": 1, "LDW": 7, "JSR": 1, "ADD": 1, "HALT": 1},
}


def _es_entero(v):
    return isinstance(v, int) and not isinstance(v, bool)


def validar(b, e):
    for v in (b, e):
        if not (_es_entero(v) and -32768 <= v <= 32767):
            raise ValueError(f"{v!r} no es un entero de 16 bits con signo")


def en_dominio(b, e):
    """Dominio del contrato: E >= 0; B != -32768 si E >= 1; B^E en [-32768, 32767]."""
    validar(b, e)
    if e < 0 or (e >= 1 and b == -32768):
        return False
    return -32768 <= b ** e <= 32767


def palabra(v):
    return v & M16


def s16(w):
    return w - 0x10000 if w & 0x8000 else w


# ======================================================================
# Oráculo: potencia exacta de Python; el rango se comprueba ANTES de codificar
# ======================================================================
def potencia(b, e):
    """B^E exacto (entero de Python); ValueError fuera del dominio del contrato."""
    validar(b, e)
    if e < 0:
        raise ValueError(f"E = {e} < 0: fuera del dominio")
    if e >= 1 and b == -32768:
        raise ValueError("B = x8000 con E >= 1: fuera del dominio")
    v = b ** e                                     # 0 ** 0 == 1 en Python
    if not -32768 <= v <= 32767:
        raise ValueError(f"{b}^{e} = {v} no entra en 16 bits con signo: fuera del dominio")
    return v


def oraculo(b, e):
    """R0 esperado: B^E exacto, codificado en complemento a dos (solo dentro del dominio)."""
    return palabra(potencia(b, e))


# ======================================================================
# Modelo del algoritmo (sigue los pasos del código: para las mutaciones; NO es el oráculo)
# ======================================================================
MUTACIONES = ("paridad", "mitad", "brn", "signo")


def _producto(acum, contador, brn=False):
    """Bucle de sumas: suma `acum` mientras el contador (con signo) sea > 0 (o >= 0 con
    la mutación BRn)."""
    c = s16(contador)
    veces = (c + 1 if c >= 0 else 0) if brn else max(c, 0)
    return (acum * veces) & M16


def modelo(b, e, mut=None):
    """R0 que produce el algoritmo del código para cualquier entrada de 16 bits, con una
    mutación opcional."""
    validar(b, e)
    if mut not in (None,) + MUTACIONES:
        raise ValueError(mut)
    r2, r3, r4 = palabra(b), palabra(e), 1
    paridad = 0 if mut == "paridad" else r3 & 1     # la memoria del guardado empieza en 0
    neg = s16(r2) < 0
    if neg:
        r2 = (-r2) & M16
    while s16(r3) > 0:
        if r3 & 1:
            r4 = _producto(r4, r2, brn=(mut == "brn"))
        r3 = ((r3 - 1) // 2) if mut == "mitad" else (r3 // 2)
        if mut == "paridad":
            paridad = r3 & 1
        if r3 == 0:
            break
        r2 = _producto(r2, r2)
    r0 = r4
    if neg and (paridad or mut == "signo"):
        r0 = (-r0) & M16
    return r0


# ======================================================================
# Fórmulas de costo (derivadas del código; ver README)
# ======================================================================
def bits(e):
    return e.bit_length(), bin(e).count("1")


def potencias_de_la_base(b, e):
    """R2_r = |B|^(2^r), r = 0 .. L-1 (dentro del dominio nunca llegan a x8000 cuando se usan)."""
    L, _ = bits(e)
    r2, out = abs(b), []
    for _ in range(L):
        out.append(r2)
        r2 = r2 * r2
    return out


def costo(isa, b, e):
    """{bloque: (instrucciones, lecturas, escrituras)}; solo dentro del dominio."""
    if not en_dominio(b, e):
        raise ValueError(f"({b}, {e}) fuera del dominio: la fórmula no aplica")
    n = int(b < 0)
    impar = e & 1
    L, s2 = bits(e)
    r2 = potencias_de_la_base(b, e)
    c = {
        "EX_P": (5, 0, 5) if isa == "LC-3" else (7, 0, 5),
        "EX_INI": (9 + 3 * n, 0, 1),
        "EX_LAZO": (4 * L if e else 2, 0, 0),
        "EX_MUL": (sum(5 + 5 * r2[r] for r in range(L) if (e >> r) & 1), 0, 0),
        "EX_MITAD": ((7 * L + 4 * (e - s2)) if isa == "LC-3" else 3 * L, 0, 0),
        "EX_CUAD": (sum(6 + 5 * r2[r] for r in range(L - 1)), 0, 0),
        "EX_POST": (3 + n * (3 + 2 * impar), n, 0),
        "EX_E": (6, 5, 0) if isa == "LC-3" else (8, 5, 0),
    }
    return c


def costo_total(isa, b, e):
    return sum(v[0] for v in costo(isa, b, e).values())


def estimacion_nativa(b, e):
    """Estimación de la inspección (antes de implementar): LC-3 + 4 - 4L - 4(E - s2(E))
    para E >= 1, y LC-3 + 4 para E = 0."""
    L, s2 = bits(e)
    return costo_total("LC-3", b, e) + 4 - (4 * L + 4 * (e - s2) if e else 0)


# ======================================================================
# Casos
# ======================================================================
UMBRAL = 25_000                                  # costo LC-3 de un caso "moderado"
C5 = ((-2, 5), (7, 0), (3, 4), (-3, 3), (2, 14))
PESADOS = ((1, 32767), (-181, 2), (13, 4), (32767, 1))
MENOS_32768 = ((-2, 15), (-8, 5), (-32, 3))
VALORES_BORDE = (0, 1, -1, 2, -2, 3, -3, 70, -70, 32767, -32767, -32768)
EXPONENTES_GRANDES = (16, 255, 1000, 4999)
SEMILLA = 2026


def moderado(b, e):
    return en_dominio(b, e) and costo_total("LC-3", b, e) <= UMBRAL


def _exhaustivo_moderado():
    """Todos los pares del dominio con 3 <= E <= 15 y costo LC-3 <= UMBRAL. Para E >= 3,
    |B|^3 <= 32768 obliga |B| <= 32: el rango -32..32 es completo (lo comprueba la prueba)."""
    return tuple((b, e) for e in range(3, 16) for b in range(-32, 33) if moderado(b, e))


def _generar():
    usados = set(C5) | set(PESADOS)
    exhaustivo = tuple(c for c in _exhaustivo_moderado() if c not in usados)
    usados |= set(exhaustivo)
    bordes = [(b, e) for b in VALORES_BORDE for e in (0, 1, 2) if moderado(b, e)]
    bordes += [(b, e) for b in (-1, 0, 1) for e in EXPONENTES_GRANDES]
    bordes = tuple(c for c in dict.fromkeys(bordes) if c not in usados)
    usados |= set(bordes)
    r = random.Random(SEMILLA)
    aleatorios = []
    while len(aleatorios) < 20:                   # E = 2, |B| <= 70
        c = (r.randint(-70, 70), 2)
        if c not in usados and moderado(*c):
            usados.add(c)
            aleatorios.append(c)
    while len(aleatorios) < 40:                   # E = 1, |B| <= 4990
        c = (r.randint(-4990, 4990), 1)
        if c not in usados and moderado(*c):
            usados.add(c)
            aleatorios.append(c)
    return exhaustivo, bordes, tuple(aleatorios)


EXHAUSTIVO, BORDES, ALEATORIOS = _generar()
GRUPOS = (
    ("c5", "C5", C5),
    ("exhaustivo", f"Exhaustivo moderado E = 3-15 (costo LC-3 <= {UMBRAL})", EXHAUSTIVO),
    ("bordes", "Bordes", BORDES),
    ("aleatorios", f"Aleatorios (semilla {SEMILLA})", ALEATORIOS),
    ("pesados", "Pesados", PESADOS),
)
TODOS = tuple(c for _, _, casos in GRUPOS for c in casos)
MODERADOS = tuple(c for c in TODOS if c not in PESADOS)


# ======================================================================
# Fuentes en memoria
# ======================================================================
def _leer(ruta):
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


def rutina(isa):
    return _leer(RUTINAS[isa])


def entradas(b, e):
    """Valores de R0-R6 (palabras) que carga el driver."""
    return [palabra(b), palabra(e), CENTINELAS[2], CENTINELAS[3], CENTINELAS[4],
            CENTINELAS[5], PILA]


def fuente(isa, b, e, variante="A"):
    validar(b, e)
    if variante not in ("A", "B"):
        raise ValueError(variante)
    valores = entradas(b, e)
    if isa == "LC-3":
        cargas = "\n".join(f"        LD R{r}, EX_DRV_R{r}" for r in range(7))
        fin = "        HALT" if variante == "A" else "        ADD R1, R7, #0\n        HALT"
        datos = "\n".join(f"EX_DRV_R{r} .FILL x{v:04X}" for r, v in enumerate(valores))
        return (f"        .ORIG x3000\n{cargas}\n        JSR {ENTRADA}\n{RETORNO}\n{fin}\n"
                f"{datos}\n{rutina(isa)}\n        .END\n")
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * r}" for r in range(7))       # R6 se carga último
    fin = "    HALT" if variante == "A" else "    ADD R1, R7, #0\n    HALT"
    datos = "\n".join(f"    .FILL x{v:04X}" for v in valores)
    return (f".ORIG x3000\n    LEA R6, EX_DRV_DATOS\n{cargas}\n    JSR {ENTRADA}\n"
            f"{RETORNO}:\n{fin}\nEX_DRV_DATOS:\n{datos}\n{rutina(isa)}\n.END\n")


def construir(isa, texto):
    return construir_lc3(texto) if isa == "LC-3" else construir_nativo(texto)


def rangos_bloques(isa, programa):
    d = programa.direccion
    return {n: (d(i), d(f) + (PASO[isa] if incluye else 0)) for n, i, f, incluye in BLOQUES[isa]}


# ======================================================================
# Estáticas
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
    return _contar_instrucciones(isa, ".ORIG x3000\n" + rutina(isa) + "\n.END\n")


def estaticas_por_bloque(isa):
    programa = construir(isa, fuente(isa, 0, 0))
    return {n: (f - i) // PASO[isa] for n, (i, f) in rangos_bloques(isa, programa).items()}


def tamano_ensamblado(isa):
    """Palabras (LC-3) o bytes (nativa) de la rutina ensamblada sola."""
    if isa == "LC-3":
        p = construir_lc3(".ORIG x3000\n" + rutina(isa) + "\n.END\n")
        return p.image.end - p.image.origin
    return len(construir_nativo(".ORIG x3000\n" + rutina(isa) + "\n.END\n").data)


def mnemonicos_estaticos(isa):
    """Counter de mnemónicos de la rutina (decodificando el programa ensamblado)."""
    programa = construir(isa, fuente(isa, 0, 0))
    out = Counter()
    for _, (ini, fin) in rangos_bloques(isa, programa).items():
        for pc in range(ini, fin, PASO[isa]):
            if isa == "LC-3":
                from lc3.simulator.decoder import decode
                out[decode(programa.image.word_at(pc)).mnemonic] += 1
            else:
                from simulator.decoder import decode
                k = pc - programa.origin
                out[decode(int.from_bytes(programa.data[k:k + 2], "little")).mnemonic] += 1
    return out


# ======================================================================
# Memoria (fuera de la medición)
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


def memoria_esperada(isa, programa, b, e):
    """{dirección: valor final} de TODAS las direcciones que la rutina debe escribir."""
    guardados = [palabra(e), CENTINELAS[2], CENTINELAS[3], CENTINELAS[4], CENTINELAS[5],
                 e & 1]
    if isa == "LC-3":
        return {programa.direccion(et): v for et, v in zip(ZONA_LC3, guardados)}
    base = PILA - MARCO_NATIVO
    return {base + 2 * k: v for k, v in enumerate(guardados)}


def verificar_memoria(isa, programa, b, e, max_pasos=MAX_PASOS):
    """Registra cada escritura y compara el conjunto y los valores finales con lo esperado."""
    cpu = cpu_cargada(isa, programa)
    mem = cpu.memory
    palabras, bytes_ = [], []
    if isa == "LC-3":
        original = mem.write

        def write(address, value):
            palabras.append(address)
            return original(address, value)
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
    esperado = memoria_esperada(isa, programa, b, e)
    problemas = []
    if bytes_:
        problemas.append(f"escrituras de byte: {sorted(set(bytes_))}")
    if set(palabras) != set(esperado):
        problemas.append(f"escrituras: sobran {sorted(set(palabras) - set(esperado))}, "
                         f"faltan {sorted(set(esperado) - set(palabras))}")
    for a, v in sorted(esperado.items()):
        if leer(a) != v:
            problemas.append(f"x{a:04X} = x{leer(a):04X}, esperado x{v:04X}")
    return problemas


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


@dataclass
class Resultado:
    isa: str
    caso: tuple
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


def medir(isa, b, e, con_b=True, bloques=True, memoria=True, max_pasos=MAX_PASOS):
    esperado = oraculo(b, e)
    valores = entradas(b, e)
    medir_isa = _medir_isa(isa)
    prog_a = construir(isa, fuente(isa, b, e, "A"))
    ma = medir_isa(prog_a, VentanaLlamada(prog_a.direccion(ENTRADA)), max_pasos=max_pasos)
    motivos = []
    ejecuciones = [("A", ma)]
    mb = None
    if con_b:
        prog_b = construir(isa, fuente(isa, b, e, "B"))
        mb = medir_isa(prog_b, VentanaLlamada(prog_b.direccion(ENTRADA)), max_pasos=max_pasos)
        ejecuciones.append(("B", mb))
        if mb.registros[1] != prog_b.direccion(RETORNO):
            motivos.append(f"B: R7 al volver = x{mb.registros[1]:04X}, "
                           f"esperado x{prog_b.direccion(RETORNO):04X}")
        if mb.registros[0] != esperado:
            motivos.append("B: R0 distinto del oráculo")
        for r in (2, 3, 4, 5, 6):
            if mb.registros[r] != valores[r]:
                motivos.append(f"B: R{r} = x{mb.registros[r]:04X}, esperado x{valores[r]:04X}")
        if ma.dentro.como_dict() != mb.dentro.como_dict():
            motivos.append("A y B difieren dentro de la ventana")
    for nombre, m in ejecuciones:
        if m.estado != "HALTED":
            motivos.append(f"{nombre}: terminó en {m.estado} ({m.error})")
        if m.llamadas != 1:
            motivos.append(f"{nombre}: {m.llamadas} llamadas medidas")
        if dict(m.fuera.por_mnemonico) != DRIVER[(isa, nombre)]:
            motivos.append(f"{nombre}: fuera de la ventana {dict(m.fuera.por_mnemonico)}")
    obtenido = ma.registros[0]
    if obtenido != esperado:
        motivos.append(f"A: R0 = x{obtenido:04X}, esperado x{esperado:04X}")
    for r in range(1, 7):
        if ma.registros[r] != valores[r]:
            motivos.append(f"A: R{r} = x{ma.registros[r]:04X}, esperado x{valores[r]:04X}")
    por_bloque = {}
    if bloques:
        formula = costo(isa, b, e)
        for nombre, rango in rangos_bloques(isa, prog_a).items():
            mr = medir_isa(prog_a, VentanaRangos((rango,)), max_pasos=max_pasos)
            if mr.estado != "HALTED":
                motivos.append(f"bloque {nombre}: terminó en {mr.estado}")
            por_bloque[nombre] = mr.dentro
            obt = (mr.dentro.instrucciones, mr.dentro.lecturas_datos, mr.dentro.escrituras_datos)
            if obt != formula[nombre]:
                motivos.append(f"bloque {nombre}: {obt}, fórmula {formula[nombre]}")
        if sumar(por_bloque.values()).como_dict() != ma.dentro.como_dict():
            motivos.append("la suma de los bloques no coincide con la medición total")
    problemas = verificar_memoria(isa, prog_a, b, e, max_pasos) if memoria else []
    motivos += [f"memoria: {p}" for p in problemas]
    return Resultado(isa, (b, e), esperado, obtenido, not motivos, motivos, ma, mb,
                     por_bloque, problemas, memoria)


_CACHE = {}


def medir_todos():
    """{caso: {isa: Resultado}} de todos los casos con TODAS las verificaciones. Se calcula
    una sola vez por proceso (lo comparten las pruebas y el informe)."""
    if "todos" not in _CACHE:
        _CACHE["todos"] = {c: {isa: medir(isa, *c) for isa in ISAS} for c in TODOS}
    return _CACHE["todos"]


# ======================================================================
# Referencia: el original g4, sin modificar ni copiar
# ======================================================================
MODULO_ORIGINAL = "g4_potencia"


def carpeta_original():
    base = os.environ.get("LC3_BENCHMARK_DIR", "/home/gregor/Escritorio/benchmark_actual")
    lib = os.path.join(base, "lib")
    return lib if os.path.isfile(os.path.join(lib, MODULO_ORIGINAL + ".asm")) else None


def fuente_original(b, e):
    """Driver LC-3 que enlaza el original y lo llama con LD R5 / JSRR R5."""
    valores = entradas(b, e)
    regs = (0, 1, 2, 3, 4, 6)
    cargas = "\n".join(f"        LD R{r}, EX_DRV_R{r}" for r in regs)
    datos = "\n".join(f"EX_DRV_R{r} .FILL x{valores[r]:04X}" for r in regs)
    return (f".EXTERNAL {MODULO_ORIGINAL}-EXP_RAPIDA\n        .ORIG x3000\n{cargas}\n"
            f"        LD R5, EX_DRV_PTR\n        JSRR R5\n{RETORNO}\n        HALT\n{datos}\n"
            f"EX_DRV_PTR .FILL {MODULO_ORIGINAL}-EXP_RAPIDA\n        .END\n")


def medir_original(b, e, carpeta=None):
    carpeta = carpeta or carpeta_original()
    if carpeta is None:
        return None
    programa = construir_lc3(fuente_original(b, e), library_dirs=(carpeta,), raiz="driver_e10")
    entrada = programa.image.address_of(MODULO_ORIGINAL, "EXP_RAPIDA")
    m = medir_lc3(programa, VentanaLlamada(entrada), max_pasos=MAX_PASOS)
    valores = entradas(b, e)
    motivos = []
    if m.estado != "HALTED" or m.llamadas != 1:
        motivos.append(f"terminó en {m.estado}, {m.llamadas} llamadas")
    if m.registros[0] != oraculo(b, e):
        motivos.append("R0 distinto del oráculo")
    for r in (1, 2, 3, 4, 6):
        if m.registros[r] != valores[r]:
            motivos.append(f"R{r} no se conservó")
    if m.registros[5] != entrada:
        motivos.append("R5 no se conservó")
    return {"caso": (b, e), "valido": not motivos, "motivos": motivos, "medicion": m}


def medir_originales():
    carpeta = carpeta_original()
    if carpeta is None:
        return None
    if "original" not in _CACHE:
        _CACHE["original"] = {c: medir_original(*c, carpeta=carpeta) for c in TODOS}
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
def _media(valores):
    return sum(valores) / len(valores) if valores else 0.0


def tabla_resumen(medidos):
    out = [f"| Métrica ({len(medidos)} casos) | LC-3 | Nativa |", "|---|---:|---:|"]
    datos = {}
    for isa in ISAS:
        v = [r[isa] for r in medidos.values() if r[isa].valido]
        instr = [x.dentro.instrucciones for x in v]
        mnem = Counter()
        for x in v:
            mnem.update(x.dentro.por_mnemonico)
        datos[isa] = {
            "Ejecuciones válidas (R0, R1-R7, bloques, fórmulas, memoria)":
                f"{len(v)}/{len(medidos)}",
            "Instrucciones estáticas (parser)": str(estaticas(isa)),
            "Tamaño ensamblado": (f"{tamano_ensamblado(isa)} palabras" if isa == "LC-3"
                                  else f"{tamano_ensamblado(isa)} bytes"),
            "Dinámicas: mín / máx": f"{min(instr)} / {max(instr)}",
            "Dinámicas: total / media": f"{sum(instr)} / {_media(instr):.2f}",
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


def tabla_grupos(medidos):
    out = ["| Grupo | Casos | Válidas LC-3 / nativa | LC-3 total / mín / máx / media | "
           "Nativa total / mín / máx / media | Nativa / LC-3 (totales) |",
           "|---|---:|---|---|---|---:|"]
    for _, titulo, casos in GRUPOS:
        rs = [medidos[c] for c in casos]
        celdas = []
        for isa in ISAS:
            ins = [r[isa].dentro.instrucciones for r in rs]
            celdas.append((sum(ins), f"{sum(ins)} / {min(ins)} / {max(ins)} / {_media(ins):.2f}"))
        val = {isa: sum(r[isa].valido for r in rs) for isa in ISAS}
        out.append(f"| {titulo} | {len(casos)} | {val['LC-3']} / {val['nativa']} | "
                   f"{celdas[0][1]} | {celdas[1][1]} | {celdas[1][0] / celdas[0][0]:.3f} |")
    return "\n".join(out)


def tabla_bloques(medidos):
    est = {isa: estaticas_por_bloque(isa) for isa in ISAS}
    out = ["| Bloque | Estáticas LC-3 / nativa | Dinámicas total LC-3 | Dinámicas total nativa | "
           "Diferencia (LC-3 - nativa) |", "|---|---|---:|---:|---:|"]
    for nombre in NOMBRES_BLOQUES:
        t = {isa: sum(r[isa].bloques[nombre].instrucciones for r in medidos.values())
             for isa in ISAS}
        out.append(f"| {nombre} | {est['LC-3'][nombre]} / {est['nativa'][nombre]} | "
                   f"{t['LC-3']} | {t['nativa']} | {t['LC-3'] - t['nativa']} |")
    tot = {isa: sum(r[isa].dentro.instrucciones for r in medidos.values()) for isa in ISAS}
    out.append(f"| **Total** | {sum(est['LC-3'].values())} / {sum(est['nativa'].values())} | "
               f"{tot['LC-3']} | {tot['nativa']} | {tot['LC-3'] - tot['nativa']} |")
    return "\n".join(out)


def tabla_categorias(medidos, casos=None, titulo="todos los casos"):
    casos = casos or tuple(medidos)
    out = [f"| Categoría ({titulo}) | LC-3 | % | Nativa | % | ¿Depende de la ISA? |",
           "|---|---:|---:|---:|---:|---|"]
    nota = {"Mitad del exponente": "sí (sustitución deliberada: restas / SHR)",
            "Multiplicaciones y cuadrados": "no (mismas instrucciones)",
            "Control del bucle y paridad": "no (mismas instrucciones)",
            "Inicialización y signo": "no (ST/LD frente a STW/LDW: mismo conteo)",
            "Prólogo, epílogo y pila": "implementación (zona estática / marco)"}
    tot = {isa: sum(medidos[c][isa].dentro.instrucciones for c in casos) for isa in ISAS}
    for nombre, bloques in CATEGORIAS:
        v = {isa: sum(medidos[c][isa].bloques[b].instrucciones for c in casos for b in bloques)
             for isa in ISAS}
        out.append(f"| {nombre} | {v['LC-3']} | {100 * v['LC-3'] / tot['LC-3']:.1f} % | "
                   f"{v['nativa']} | {100 * v['nativa'] / tot['nativa']:.1f} % | {nota[nombre]} |")
    out.append(f"| **Total** | {tot['LC-3']} | 100 % | {tot['nativa']} | 100 % | |")
    return "\n".join(out)


def tabla_formulas(medidos):
    out = ["| Comprobación | LC-3 | Nativa |", "|---|---:|---:|"]
    n = len(medidos)
    for etiqueta, f in (
            ("Total medido = fórmula", lambda isa, c, r: r.dentro.instrucciones
             == costo_total(isa, *c)),
            ("Cada bloque (instr., lecturas, escrituras) = fórmula", lambda isa, c, r: all(
                (r.bloques[k].instrucciones, r.bloques[k].lecturas_datos,
                 r.bloques[k].escrituras_datos) == v for k, v in costo(isa, *c).items())),
            ("Suma de bloques = total", lambda isa, c, r: sumar(r.bloques.values()).como_dict()
             == r.dentro.como_dict())):
        celdas = [f"{sum(f(isa, c, r[isa]) for c, r in medidos.items())}/{n}" for isa in ISAS]
        out.append(f"| {etiqueta} | {celdas[0]} | {celdas[1]} |")
    est = sum(r["nativa"].dentro.instrucciones == estimacion_nativa(*c)
              for c, r in medidos.items())
    out.append(f"| Estimación nativa de la inspección = medido | — | {est}/{n} |")
    return "\n".join(out)


def tabla_original(medidos):
    refs = medir_originales()
    if refs is None:
        return ("No se encontró g4_potencia.asm (variable LC3_BENCHMARK_DIR): no se midió la "
                "referencia.")
    out = ["| Grupo | Casos | Válidas | Total (original) | Conteos idénticos a la LC-3 propia |",
           "|---|---:|---:|---:|---:|"]
    for _, titulo, casos in GRUPOS:
        rs = [refs[c] for c in casos]
        iguales = sum(refs[c]["medicion"].dentro.como_dict()
                      == medidos[c]["LC-3"].dentro.como_dict() for c in casos)
        out.append(f"| {titulo} | {len(casos)} | {sum(r['valido'] for r in rs)} | "
                   f"{sum(r['medicion'].dentro.instrucciones for r in rs)} | "
                   f"{iguales}/{len(casos)} |")
    out.append(f"\nInstrucciones estáticas del original (parser LC-3): {estaticas_original()}. "
               f"Se comprobaron R0, R1-R4, R5 (dirección de EXP_RAPIDA) y R6; no R7 ni la memoria.")
    return "\n".join(out)


def tabla_casos(casos, medidos):
    out = ["| B | E | Esperado | LC-3 | Instr. LC-3 | Nativa | Instr. nativa |",
           "|---:|---:|---:|---|---:|---|---:|"]
    for c in casos:
        r = medidos[c]
        celdas = []
        for isa in ISAS:
            v = r[isa]
            celdas += ([str(s16(v.obtenido)), str(v.dentro.instrucciones)] if v.valido
                       else ["ERROR", v.motivo])
        out.append(f"| {c[0]} | {c[1]} | {potencia(*c)} | " + " | ".join(celdas) + " |")
    return "\n".join(out)


def informe(detalle=False):
    medidos = medir_todos()
    tamanos = ", ".join(f"{t}: {len(c)}" for _, t, c in GRUPOS)
    partes = [
        "## E10: EXP_RAPIDA (potencia entera por exponenciación binaria), nivel 1",
        "Ventana: la llamada a EXP_RAPIDA, retorno incluido. Cantidades de instrucciones, no "
        f"tiempo ni ciclos. Casos por ISA ({len(TODOS)} únicos): {tamanos}.",
        "### Resumen", tabla_resumen(medidos),
        "### Por grupo", tabla_grupos(medidos),
        "### Por bloque (estáticas; dinámicas: totales sobre todos los casos)",
        tabla_bloques(medidos),
        "### Por categoría", tabla_categorias(medidos),
        tabla_categorias(medidos, MODERADOS, "moderados, sin los 4 pesados"),
        "### Fórmulas de costo contra la medición", tabla_formulas(medidos),
        "### Referencia: el original g4 (nivel 3; no entra en medias ni comparaciones)",
        tabla_original(medidos),
        "### C5, -32768 y pesados", tabla_casos(C5 + MENOS_32768 + PESADOS, medidos),
    ]
    if detalle:
        for _, titulo, casos in GRUPOS:
            partes += [f"### {titulo}", tabla_casos(casos, medidos)]
    return "\n\n".join(partes)


if __name__ == "__main__":
    print(informe(detalle="--detalle" in sys.argv[1:]))
