"""
booth.py - E9: MULT_BOOTH (multiplicador de Booth 16x16, resultado Q7.8), nivel 1.

Ejecutar desde la raíz del proyecto (imprime las tablas; no escribe archivos):

    python3 -B -m benchmark_comparativo.booth            # resumen
    python3 -B -m benchmark_comparativo.booth --detalle  # + todas las ejecuciones

Contrato (programas/<isa>/booth.asm; ver sus encabezados)
---------------------------------------------------------
  Entrada R0 = X, R1 = Y (Q7.8 con signo). Salida R0 = floor(s(X) s(Y) / 256) mód 2^16, la
  ÚNICA salida del contrato. Preserva R1-R5; R6 vuelve igual; R7 al salir = la dirección
  de retorno; NZP fuera del contrato. PH, PL, RES y OVFV son datos de diagnóstico: no
  forman parte del contrato, pero se verifican. LC-3: marco de 7 palabras y zona estática.
  Nativa: marco de dos niveles, 18 bytes.

Ejecuciones por caso y por ISA (como en E5-E8; medicion.py no se modifica)
--------------------------------------------------------------------------
  A   driver que termina en HALT apenas vuelve: R0-R6. VentanaLlamada(MULT_BOOTH).
  B   igual hasta el retorno; después copia R7 a R1. Mismos conteos dentro de la ventana.
  bl  una por bloque (VentanaRangos). La suma debe ser exactamente A, y cada bloque debe
      coincidir con la fórmula de costo (instrucciones, lecturas y escrituras).
  M   sin medir: centinela x5A5A en PH/PL/RES/OVFV antes de ejecutar; se registran TODAS
      las escrituras a memoria y se comparan con el conjunto esperado, el marco y los
      diagnósticos.

Referencia del original (nivel 3, aparte): g18_booth.asm enlazado tal cual desde
LC3_BENCHMARK_DIR (por defecto /home/gregor/Escritorio/benchmark_actual), llamado con
LD R5 / JSRR R5. Se comprueban R0, R1-R6 y los diagnósticos (leídos con address_of); no R7
(HALT lo pisa). No entra en medias ni comparaciones entre ISA.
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
    "LC-3": os.path.join(AQUI, "programas", "lc3", "booth.asm"),
    "nativa": os.path.join(AQUI, "programas", "nativo", "booth.asm"),
}
ISAS = ("LC-3", "nativa")
ENTRADA = "MULT_BOOTH"
RETORNO = "BT_DRV_RETORNO"
PASO = {"LC-3": 1, "nativa": 2}
M16 = 0xFFFF

CENTINELAS = {2: 0x2B2B, 3: 0x3C3C, 4: 0x4D4D, 5: 0x5E5E}
PILA = 0x6000                                  # S: R6 al llamar (las dos ISA)
CENTINELA_DIAG = 0x5A5A
MARCO = {"LC-3": 7, "nativa": 18}              # palabras (LC-3) / bytes (nativa)
DIAGNOSTICOS = ("PH", "PL", "RES", "OVFV")
ETIQUETA_DIAG = {d: "BT_" + d for d in DIAGNOSTICOS}
INTERNOS_LC3 = ("BT_MCAND", "BT_MNEG", "BT_QM1", "BT_Q0SAVE")

BLOQUES = {
    "LC-3": (
        ("BT_P", "MULT_BOOTH", "BT_INI", False),
        ("BT_INI", "BT_INI", "BT_LAZO", False),
        ("BT_LAZO", "BT_LAZO", "BT_CONV", False),
        ("BT_CONV", "BT_CONV", "BT_OVF", False),
        ("BT_OVF", "BT_OVF", "BT_E", False),
        ("BT_E", "BT_E", "BT_RET", True),
        ("BT_SHR", "BT_ASR1", "BT_SRET", True),
    ),
    "nativa": (
        ("BT_P", "MULT_BOOTH", "BT_INI", False),
        ("BT_INI", "BT_INI", "BT_LAZO", False),
        ("BT_LAZO", "BT_LAZO", "BT_CONV", False),
        ("BT_CONV", "BT_CONV", "BT_OVF", False),
        ("BT_OVF", "BT_OVF", "BT_E", False),
        ("BT_E", "BT_E", "BT_RET", True),
    ),
}
NOMBRES_BLOQUES = ("BT_P", "BT_INI", "BT_LAZO", "BT_CONV", "BT_OVF", "BT_E", "BT_SHR")

DRIVER = {
    ("LC-3", "A"): {"LD": 7, "JSR": 1, "TRAP": 1},
    ("LC-3", "B"): {"LD": 7, "JSR": 1, "ADD": 1, "TRAP": 1},
    ("nativa", "A"): {"LEA": 1, "LDW": 7, "JSR": 1, "HALT": 1},
    ("nativa", "B"): {"LEA": 1, "LDW": 7, "JSR": 1, "ADD": 1, "HALT": 1},
}


def validar(x, y):
    for v in (x, y):
        if not (isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= M16):
            raise ValueError(f"{v!r} no es una palabra de 16 bits")


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


# ======================================================================
# Oráculo (aritmética entera de Python: // y % están definidos por el lenguaje; no se
# desplazan enteros negativos)
# ======================================================================
def oraculo_completo(x, y):
    validar(x, y)
    p = s16(x) * s16(y)
    r0 = (p // 256) % 65536
    p32 = p % 2 ** 32
    return {"R0": r0, "PH": p32 // 65536, "PL": p32 % 65536, "RES": r0,
            "OVFV": 0 if -32768 <= p // 256 <= 32767 else 1}


def oraculo(x, y):
    """R0, la única salida del contrato."""
    return oraculo_completo(x, y)["R0"]


# ======================================================================
# Modelo del algoritmo (sigue los pasos del código: para las fórmulas de costo y las
# mutaciones; NO es el oráculo)
# ======================================================================
def traza(x, y, mut_e=False, mut_mneg=False):
    """Vueltas de Booth: [(d, a0, A', clase de A', Q antes del desplazamiento)] y el par
    final (A, Q). clase: 'pos' (A' >= 0), 'x8000' o 'neg'."""
    validar(x, y)
    mneg = (~x) & M16 if mut_mneg else (-x) & M16
    a, q, qm1 = 0, y, 0
    vueltas = []
    for _ in range(16):
        q0 = q & 1
        d = qm1 - q0
        if d == 1:
            a = (a + x) & M16
        elif d == -1:
            a = (a + mneg) & M16
        clase = "pos" if a < 0x8000 else ("x8000" if a == 0x8000 else "neg")
        e = 1 if clase == "neg" or (mut_e and clase == "x8000") else 0
        vueltas.append((d, a & 1, a, clase, q, e))
        q = ((a & 1) << 15) | (q >> 1)
        a = (e << 15) | (a >> 1)
        qm1 = q0
    return vueltas, a, q


def modelo(x, y, mut_e=False, mut_mneg=False, corrimiento=8):
    """R0 que produce el algoritmo (con una mutación opcional)."""
    _, a, q = traza(x, y, mut_e, mut_mneg)
    p32 = (a << 16) | q
    return (p32 >> corrimiento) & M16          # p32 es no negativo


def _shr1(arg, relleno_cero, asr=False):
    """Costo (instrucciones, lecturas) de una llamada a SHR1/ASR1 sin contar la JSR."""
    return 97 + bin(arg >> 1).count("1") + 2 * relleno_cero + int(asr), int(relleno_cero)


DELTA_D = {0: 0, 1: 4, -1: 3}
E_LC3 = {"pos": 5, "neg": 6, "x8000": 7}
E_NAT = {"pos": 1, "neg": 2, "x8000": 3}


def costo(isa, x, y):
    """{bloque: (instrucciones, lecturas, escrituras)} derivado del código (ver README)."""
    vueltas, a, q = traza(x, y)
    ovf = oraculo_completo(x, y)["OVFV"]
    c = {}
    if isa == "LC-3":
        c["BT_P"] = (7, 0, 6)
        c["BT_INI"] = (10, 0, 4)
        lazo = [0, 0, 0]
        shr = [0, 0]
        for d, a0, ap, clase, qv, e in vueltas:
            lazo[0] += 20 + DELTA_D[d] + E_LC3[clase]
            lazo[1] += 3 + (d != 0)
            lazo[2] += 3
            for arg, cero in ((qv, a0 == 0), (ap, e == 0)):
                i, r = _shr1(arg, cero)
                shr[0] += i
                shr[1] += r
        c["BT_LAZO"] = tuple(lazo)
        hi, lo = a, q
        for _ in range(8):
            i, r = _shr1(lo, (hi & 1) == 0)
            shr[0] += i
            shr[1] += r
            i, r = _shr1(hi, hi < 0x8000, asr=True)
            shr[0] += i
            shr[1] += r
            lo = ((hi & 1) << 15) | (lo >> 1)
            hi = (hi >> 1) | (hi & 0x8000)
        c["BT_CONV"] = (110, 8, 12)
        c["BT_OVF"] = (7 + 2 * ovf, 3, 1)
        c["BT_E"] = (9, 7, 0)
        c["BT_SHR"] = (shr[0], shr[1], 0)
        return c
    c["BT_P"] = (8, 0, 5)
    c["BT_INI"] = (11, 0, 3)
    c["BT_LAZO"] = (sum(19 + DELTA_D[d] + E_NAT[cl] for d, _, _, cl, _, _ in vueltas),
                    sum(2 + (d != 0) for d, *_ in vueltas), 2 * 16)
    c["BT_CONV"] = (7, 0, 3)
    c["BT_OVF"] = (7 + 2 * ovf, 0, 1)
    c["BT_E"] = (10, 5, 0)
    return c


def costo_total(isa, x, y):
    return sum(v[0] for v in costo(isa, x, y).values())


# ======================================================================
# Casos: 150 únicos (los mismos para las dos ISA)
# ======================================================================
VALORES_BORDE = (0x0000, 0x0001, 0xFFFF, 0x0100, 0xFF00, 0x7FFF, 0x8000, 0x8001, 0x4000,
                 0xC000)
BORDES = tuple((x, y) for x in VALORES_BORDE for y in VALORES_BORDE)
C5 = ((0x0DD4, 0xF8C3), (0x0D44, 0xF8C3), (0x0200, 0x0300), (0xFF00, 0x0100),
      (0x4000, 0x4000))
# X = x8000 con A' = x8000 en alguna vuelta: la mutación de la excepción E cambia R0.
ESPECIALES = ((0x8000, 0x73C2), (0x8000, 0xD804), (0x8000, 0xFC0B))
SEMILLA = 2026


def _generar():
    r = random.Random(SEMILLA)
    usados = set(BORDES)
    generales = [c for c in C5[:2] + ESPECIALES]
    usados.update(generales)
    while len(generales) < 40:
        c = (r.randint(0, M16), r.randint(0, M16))
        if c not in usados:
            usados.add(c)
            generales.append(c)
    sin_desborde = [C5[2]]
    usados.add(C5[2])
    while len(sin_desborde) < 10:
        c = (r.randint(0, M16), r.randint(0, M16))
        if c not in usados and oraculo_completo(*c)["OVFV"] == 0:
            usados.add(c)
            sin_desborde.append(c)
    return tuple(generales), tuple(sin_desborde)


GENERALES, SIN_DESBORDE = _generar()
GRUPOS = (
    ("bordes", "Bordes (10 × 10)", BORDES),
    ("generales", f"Generales (C5, especiales x8000, semilla {SEMILLA})", GENERALES),
    ("sin_desborde", f"Sin desbordamiento (C5, semilla {SEMILLA})", SIN_DESBORDE),
)
TODOS = tuple(c for _, _, casos in GRUPOS for c in casos)


# ======================================================================
# Fuentes en memoria
# ======================================================================
def _leer(ruta):
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


def rutina(isa):
    return _leer(RUTINAS[isa])


def entradas(x, y):
    """Valores de R0-R6 que carga el driver."""
    return [x, y, CENTINELAS[2], CENTINELAS[3], CENTINELAS[4], CENTINELAS[5], PILA]


def fuente(isa, x, y, variante="A"):
    validar(x, y)
    if variante not in ("A", "B"):
        raise ValueError(variante)
    valores = entradas(x, y)
    if isa == "LC-3":
        cargas = "\n".join(f"        LD R{r}, BT_DRV_R{r}" for r in range(7))
        fin = "        HALT" if variante == "A" else "        ADD R1, R7, #0\n        HALT"
        datos = "\n".join(f"BT_DRV_R{r} .FILL x{v:04X}" for r, v in enumerate(valores))
        return (f"        .ORIG x3000\n{cargas}\n        JSR {ENTRADA}\n{RETORNO}\n{fin}\n"
                f"{datos}\n{rutina(isa)}\n        .END\n")
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * r}" for r in range(7))       # R6 se carga último
    fin = "    HALT" if variante == "A" else "    ADD R1, R7, #0\n    HALT"
    datos = "\n".join(f"    .FILL x{v:04X}" for v in valores)
    return (f".ORIG x3000\n    LEA R6, BT_DRV_DATOS\n{cargas}\n    JSR {ENTRADA}\n"
            f"{RETORNO}:\n{fin}\nBT_DRV_DATOS:\n{datos}\n{rutina(isa)}\n.END\n")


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


def accesos_de_la_rutina(isa):
    """[(dirección, mnemónico, base o None, offset)] de cada LEA/LD/ST/LDR/STR/LDW/STW."""
    programa = construir(isa, fuente(isa, 0, 0))
    out = []
    for _, (ini, fin) in rangos_bloques(isa, programa).items():
        for pc in range(ini, fin, PASO[isa]):
            if isa == "LC-3":
                from lc3.simulator.decoder import decode
                d = decode(programa.image.word_at(pc))
                if d.mnemonic in ("LD", "ST", "LEA"):
                    out.append((pc, d.mnemonic, None, d.offset))
                elif d.mnemonic in ("LDR", "STR"):
                    out.append((pc, d.mnemonic, d.base, d.offset))
            else:
                from simulator.decoder import decode
                k = pc - programa.origin
                d = decode(int.from_bytes(programa.data[k:k + 2], "little"))
                if d.mnemonic == "LEA":
                    out.append((pc, "LEA", None, d.offset))
                elif d.mnemonic in ("LDW", "STW"):
                    out.append((pc, d.mnemonic, d.base, d.offset))
    return out


# ======================================================================
# Memoria y diagnósticos (fuera de la medición)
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


def ejecutar_registrando(isa, cpu, direcciones_diag, max_pasos=20_000):
    """Pone el centinela en los diagnósticos, registra cada escritura y ejecuta hasta HALT.
    Devuelve (escrituras de palabra, escrituras de byte, error o None)."""
    mem = cpu.memory
    palabras, bytes_ = [], []
    if isa == "LC-3":
        for d in direcciones_diag:
            mem.write(d, CENTINELA_DIAG)
        original = mem.write

        def write(address, value):
            palabras.append(address)
            return original(address, value)
        mem.write = write
    else:
        for d in direcciones_diag:
            mem.write_word(d, CENTINELA_DIAG)
        ow, ob = mem.write_word, mem.write_byte

        def write_word(address, value):
            palabras.append(address)
            return ow(address, value)

        def write_byte(address, value):
            bytes_.append(address)
            return ob(address, value)
        mem.write_word, mem.write_byte = write_word, write_byte
    pasos = 0
    try:
        while not cpu.halted and pasos < max_pasos:
            cpu.step()
            pasos += 1
    except Exception as exc:
        return palabras, bytes_, f"error de ejecución: {type(exc).__name__}: {exc}"
    if not cpu.halted:
        return palabras, bytes_, f"sin HALT tras {pasos} pasos"
    return palabras, bytes_, None


def memoria_esperada(isa, programa, x, y):
    """{dirección: valor final} de TODAS las direcciones que la rutina debe escribir."""
    o = oraculo_completo(x, y)
    y15 = y >> 15
    d = programa.direccion
    esp = {d(ETIQUETA_DIAG[k]): o[k] for k in DIAGNOSTICOS}
    if isa == "LC-3":
        s = PILA
        esp.update({s - 7: y, s - 6: CENTINELAS[2], s - 5: CENTINELAS[3],
                    s - 4: CENTINELAS[4], s - 3: CENTINELAS[5], s - 2: d(RETORNO), s - 1: 0})
        esp.update({d("BT_MCAND"): x, d("BT_MNEG"): (-x) & M16, d("BT_QM1"): y15,
                    d("BT_Q0SAVE"): y15})
    else:
        s = PILA
        esp.update({s - 10: y, s - 8: CENTINELAS[2], s - 6: CENTINELAS[3],
                    s - 4: CENTINELAS[4], s - 2: CENTINELAS[5],
                    s - 18: x, s - 16: (-x) & M16, s - 14: y15, s - 12: y15})
    return esp


def verificar_memoria(isa, programa, x, y):
    """(problemas, diagnósticos leídos). El conjunto de escrituras debe ser EXACTAMENTE el
    esperado (marco + datos), con los valores finales esperados."""
    cpu = cpu_cargada(isa, programa)
    diag_dir = {k: programa.direccion(ETIQUETA_DIAG[k]) for k in DIAGNOSTICOS}
    palabras, bytes_, error = ejecutar_registrando(isa, cpu, diag_dir.values())
    if error:
        return [error], {}
    leer = cpu.memory.read if isa == "LC-3" else cpu.memory.read_word
    diag = {k: leer(a) for k, a in diag_dir.items()}
    esperado = memoria_esperada(isa, programa, x, y)
    problemas = []
    if bytes_:
        problemas.append(f"escrituras de byte: {sorted(set(bytes_))}")
    if set(palabras) != set(esperado):
        sobran = sorted(set(palabras) - set(esperado))
        faltan = sorted(set(esperado) - set(palabras))
        problemas.append(f"escrituras: sobran {[f'x{a:04X}' for a in sobran]}, "
                         f"faltan {[f'x{a:04X}' for a in faltan]}")
    for a, v in sorted(esperado.items()):
        if leer(a) != v:
            problemas.append(f"x{a:04X} = x{leer(a):04X}, esperado x{v:04X}")
    return problemas, diag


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
    diagnosticos: Dict[str, int] = field(default_factory=dict)

    @property
    def dentro(self):
        return self.medicion.dentro

    @property
    def motivo(self):
        return "; ".join(self.motivos)


def medir(isa, x, y, con_b=True, bloques=True, memoria=True, max_pasos=100_000):
    esperado = oraculo(x, y)
    valores = entradas(x, y)
    medir_isa = _medir_isa(isa)
    prog_a = construir(isa, fuente(isa, x, y, "A"))
    ma = medir_isa(prog_a, VentanaLlamada(prog_a.direccion(ENTRADA)), max_pasos=max_pasos)
    motivos = []
    ejecuciones = [("A", ma)]
    mb = None
    if con_b:
        prog_b = construir(isa, fuente(isa, x, y, "B"))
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
        formula = costo(isa, x, y)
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
    problemas, diag = verificar_memoria(isa, prog_a, x, y) if memoria else ([], {})
    motivos += [f"memoria: {p}" for p in problemas]
    if memoria:
        o = oraculo_completo(x, y)
        for k in DIAGNOSTICOS:
            if diag.get(k) != o[k]:
                motivos.append(f"diagnóstico {k} = {diag.get(k)}, esperado {o[k]}")
    return Resultado(isa, (x, y), esperado, obtenido, not motivos, motivos, ma, mb,
                     por_bloque, problemas, memoria, diag)


_CACHE = {}


def medir_todos():
    """{caso: {isa: Resultado}} de los 150 casos con TODAS las verificaciones. Se calcula una
    sola vez por proceso (lo comparten las pruebas y el informe)."""
    if "todos" not in _CACHE:
        _CACHE["todos"] = {c: {isa: medir(isa, *c) for isa in ISAS} for c in TODOS}
    return _CACHE["todos"]


# ======================================================================
# Referencia: el original g18, sin modificar ni copiar
# ======================================================================
MODULO_ORIGINAL = "g18_booth"


def carpeta_original():
    base = os.environ.get("LC3_BENCHMARK_DIR", "/home/gregor/Escritorio/benchmark_actual")
    lib = os.path.join(base, "lib")
    return lib if os.path.isfile(os.path.join(lib, MODULO_ORIGINAL + ".asm")) else None


def fuente_original(x, y):
    """Driver LC-3 que enlaza el original y lo llama con LD R5 / JSRR R5."""
    valores = entradas(x, y)
    regs = (0, 1, 2, 3, 4, 6)
    cargas = "\n".join(f"        LD R{r}, BT_DRV_R{r}" for r in regs)
    datos = "\n".join(f"BT_DRV_R{r} .FILL x{valores[r]:04X}" for r in regs)
    return (f".EXTERNAL {MODULO_ORIGINAL}-MULT_BOOTH\n        .ORIG x3000\n{cargas}\n"
            f"        LD R5, BT_DRV_PTR\n        JSRR R5\n{RETORNO}\n        HALT\n{datos}\n"
            f"BT_DRV_PTR .FILL {MODULO_ORIGINAL}-MULT_BOOTH\n        .END\n")


def medir_original(x, y, carpeta=None):
    """Resultado (dict) de la referencia; None si no está la carpeta. Se comprueban R0,
    R1-R4, R5 (= dirección de MULT_BOOTH), R6 y PH/PL/RES/OVFV. NO se comprueba R7."""
    carpeta = carpeta or carpeta_original()
    if carpeta is None:
        return None
    programa = construir_lc3(fuente_original(x, y), library_dirs=(carpeta,), raiz="driver_e9")
    entrada = programa.image.address_of(MODULO_ORIGINAL, "MULT_BOOTH")
    m = medir_lc3(programa, VentanaLlamada(entrada))
    valores = entradas(x, y)
    motivos = []
    if m.estado != "HALTED" or m.llamadas != 1:
        motivos.append(f"terminó en {m.estado}, {m.llamadas} llamadas")
    if m.registros[0] != oraculo(x, y):
        motivos.append("R0 distinto del oráculo")
    for r in (1, 2, 3, 4, 6):
        if m.registros[r] != valores[r]:
            motivos.append(f"R{r} no se conservó")
    if m.registros[5] != entrada:
        motivos.append("R5 no se conservó")
    cpu = cpu_cargada("LC-3", programa)
    direcciones = {k: programa.image.address_of(MODULO_ORIGINAL, k) for k in DIAGNOSTICOS}
    _, _, error = ejecutar_registrando("LC-3", cpu, direcciones.values())
    o = oraculo_completo(x, y)
    diag = {k: cpu.memory.read(a) for k, a in direcciones.items()}
    if error:
        motivos.append(error)
    for k in DIAGNOSTICOS:
        if diag[k] != o[k]:
            motivos.append(f"{k} = x{diag[k]:04X}, esperado x{o[k]:04X}")
    return {"caso": (x, y), "valido": not motivos, "motivos": motivos, "medicion": m,
            "diagnosticos": diag}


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


def _pct(x, y):
    return f"{100.0 * (x - y) / y:+.1f} %" if y else "—"


def tabla_resumen(medidos):
    out = ["| Métrica (150 casos) | LC-3 | Nativa |", "|---|---:|---:|"]
    datos = {}
    for isa in ISAS:
        v = [r[isa] for r in medidos.values() if r[isa].valido]
        instr = [x.dentro.instrucciones for x in v]
        mnem = Counter()
        for x in v:
            mnem.update(x.dentro.por_mnemonico)
        datos[isa] = {
            "Ejecuciones válidas (R0, R1-R7, bloques, fórmulas, memoria, diagnósticos)":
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
    out = ["| Grupo | Casos | Válidas LC-3 / nativa | R0 = oráculo (LC-3 / nativa) | "
           "LC-3 mín / máx / media | Nativa mín / máx / media | Nativa / LC-3 (media) |",
           "|---|---:|---|---|---|---|---:|"]
    for _, titulo, casos in GRUPOS:
        rs = [medidos[c] for c in casos]
        il = [r["LC-3"].dentro.instrucciones for r in rs]
        inn = [r["nativa"].dentro.instrucciones for r in rs]
        ok = {isa: sum(r[isa].obtenido == r[isa].esperado for r in rs) for isa in ISAS}
        val = {isa: sum(r[isa].valido for r in rs) for isa in ISAS}
        ml, mn = _media(il), _media(inn)
        out.append(f"| {titulo} | {len(casos)} | {val['LC-3']} / {val['nativa']} | "
                   f"{ok['LC-3']} / {ok['nativa']} | {min(il)} / {max(il)} / {ml:.2f} | "
                   f"{min(inn)} / {max(inn)} / {mn:.2f} | {mn / ml:.3f} ({_pct(mn, ml)}) |")
    return "\n".join(out)


def tabla_bloques(medidos):
    est = {isa: estaticas_por_bloque(isa) for isa in ISAS}
    out = ["| Bloque | Estáticas LC-3 | Estáticas nativa | Dinámicas media LC-3 | "
           "% LC-3 | Dinámicas media nativa | % nativa |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    tot = {isa: _media([r[isa].dentro.instrucciones for r in medidos.values()]) for isa in ISAS}
    for nombre in NOMBRES_BLOQUES:
        celdas = []
        for isa in ISAS:
            if nombre in est[isa]:
                m = _media([r[isa].bloques[nombre].instrucciones for r in medidos.values()])
                celdas.append((str(est[isa][nombre]), f"{m:.2f}", f"{100 * m / tot[isa]:.1f} %"))
            else:
                celdas.append(("—", "—", "—"))
        (el, dl, pl), (en, dn, pn) = celdas
        out.append(f"| {nombre} | {el} | {en} | {dl} | {pl} | {dn} | {pn} |")
    out.append(f"| **Total** | {sum(est['LC-3'].values())} | {sum(est['nativa'].values())} | "
               f"{tot['LC-3']:.2f} | 100 % | {tot['nativa']:.2f} | 100 % |")
    return "\n".join(out)


def tabla_formulas(medidos):
    out = ["| Comprobación | LC-3 | Nativa |", "|---|---:|---:|"]
    for etiqueta, f in (
            ("Total medido = fórmula", lambda isa, c, r: r.dentro.instrucciones
             == costo_total(isa, *c)),
            ("Cada bloque (instr., lecturas, escrituras) = fórmula", lambda isa, c, r: all(
                (r.bloques[n].instrucciones, r.bloques[n].lecturas_datos,
                 r.bloques[n].escrituras_datos) == v for n, v in costo(isa, *c).items())),
            ("Suma de bloques = total", lambda isa, c, r: sumar(r.bloques.values()).como_dict()
             == r.dentro.como_dict())):
        celdas = [f"{sum(f(isa, c, r[isa]) for c, r in medidos.items())}/{len(medidos)}"
                  for isa in ISAS]
        out.append(f"| {etiqueta} | {celdas[0]} | {celdas[1]} |")
    return "\n".join(out)


def tabla_original(medidos):
    refs = medir_originales()
    if refs is None:
        return ("No se encontró g18_booth.asm (variable LC3_BENCHMARK_DIR): no se midió la "
                "referencia.")
    out = ["| Grupo | Casos | Válidas | Mín / máx / media (original) | Media LC-3 propia | "
           "Conteos idénticos a la LC-3 propia |", "|---|---:|---:|---|---:|---:|"]
    for _, titulo, casos in GRUPOS:
        rs = [refs[c] for c in casos]
        ins = [r["medicion"].dentro.instrucciones for r in rs if r["valido"]]
        propia = _media([medidos[c]["LC-3"].dentro.instrucciones for c in casos])
        iguales = sum(refs[c]["medicion"].dentro.como_dict()
                      == medidos[c]["LC-3"].dentro.como_dict() for c in casos)
        out.append(f"| {titulo} | {len(casos)} | {len(ins)} | {min(ins)} / {max(ins)} / "
                   f"{_media(ins):.2f} | {propia:.2f} | {iguales}/{len(casos)} |")
    out.append(f"\nInstrucciones estáticas del original (parser LC-3): "
               f"{estaticas_original()}. Se comprobaron R0, R1-R6 y PH/PL/RES/OVFV; no R7.")
    return "\n".join(out)


def tabla_casos(casos, medidos):
    out = ["| X | Y | Esperado R0 | OVFV | LC-3 | Instr. LC-3 | Nativa | Instr. nativa |",
           "|---|---|---|---:|---|---:|---|---:|"]
    for c in casos:
        r = medidos[c]
        celdas = []
        for isa in ISAS:
            v = r[isa]
            celdas += ([f"x{v.obtenido:04X}", str(v.dentro.instrucciones)] if v.valido
                       else ["ERROR", v.motivo])
        o = oraculo_completo(*c)
        out.append(f"| x{c[0]:04X} | x{c[1]:04X} | x{o['R0']:04X} | {o['OVFV']} | "
                   + " | ".join(celdas) + " |")
    return "\n".join(out)


def informe(detalle=False):
    medidos = medir_todos()
    tamanos = ", ".join(f"{t}: {len(c)}" for _, t, c in GRUPOS)
    partes = [
        "## E9: MULT_BOOTH (Booth 16x16, resultado Q7.8), nivel 1",
        "Ventana: la llamada a MULT_BOOTH, retorno incluido (y las JSR internas de LC-3). "
        f"Cantidades de instrucciones, no tiempo ni ciclos. Casos por ISA: {tamanos}.",
        "### Resumen", tabla_resumen(medidos),
        "### Por grupo", tabla_grupos(medidos),
        "### Por bloque (estáticas; dinámicas: media sobre los 150 casos)",
        tabla_bloques(medidos),
        "### Fórmulas de costo contra la medición", tabla_formulas(medidos),
        "### Referencia: el original g18 (nivel 3; no entra en medias ni comparaciones)",
        tabla_original(medidos),
        "### C5 y especiales", tabla_casos(C5 + ESPECIALES, medidos),
    ]
    if detalle:
        for _, titulo, casos in GRUPOS:
            partes += [f"### {titulo}", tabla_casos(casos, medidos)]
    return "\n\n".join(partes)


if __name__ == "__main__":
    print(informe(detalle="--detalle" in sys.argv[1:]))
