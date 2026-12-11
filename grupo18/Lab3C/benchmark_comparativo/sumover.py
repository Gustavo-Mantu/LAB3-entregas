"""
sumover.py - E8: SUMOVER (suma de 16 bits con acarreo de entrada y de salida), nivel 1.

Ejecutar desde la raíz del proyecto (imprime las tablas; no escribe archivos):

    python3 -B -m benchmark_comparativo.sumover            # resumen
    python3 -B -m benchmark_comparativo.sumover --detalle  # + todas las ejecuciones

Contrato (programas/<isa>/sumover.asm; ver sus encabezados)
-----------------------------------------------------------
  Entrada R0 = A, R1 = B (16 bits), R2 = cin en {0, 1}. Salida R0 = (A + B + cin) mód 2^16,
  R2 = acarreo SIN SIGNO. No hay salida de desbordamiento con signo: el oráculo lo calcula
  solo para clasificar casos. Preserva R1, R3, R4 y R5; R6 vuelve igual; R7 al salir = la
  dirección de retorno. LC-3: zona estática (no reentrante). Nativa: marco de 6 bytes en la
  pila (precondición: R6 válido).

Ejecuciones por caso y por ISA (como en E5-E7; medicion.py no se modifica)
--------------------------------------------------------------------------
  A   driver que termina en HALT apenas vuelve: R0-R6. VentanaLlamada(SUMOVER): LA medición.
  B   igual hasta el retorno; después copia R7 a R1. Mismos conteos dentro de la ventana.
  6   una por bloque (VentanaRangos). La suma debe ser exactamente A.
  M   memoria antes y después, SIN medir: LC-3 solo su zona estática; nativa solo el marco.

Referencia del original (nivel 3, aparte): g27_sumover.asm enlazado tal cual desde
LC3_BENCHMARK_DIR (por defecto /home/gregor/Escritorio/benchmark_actual), llamado con
LD R5 / JSRR R5 como en sus casos C5. No entra en medias ni comparaciones entre ISA.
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
    "LC-3": os.path.join(AQUI, "programas", "lc3", "sumover.asm"),
    "nativa": os.path.join(AQUI, "programas", "nativo", "sumover.asm"),
}
ISAS = ("LC-3", "nativa")
ENTRADA = "SUMOVER"
RETORNO = "SO_DRV_RETORNO"
PASO = {"LC-3": 1, "nativa": 2}
M16 = 0xFFFF

CENTINELAS = {3: 0x3D3D, 4: 0x4E4E, 5: 0x5F5F}
CENTINELA_R6 = 0x6A6A
MARCO = 6                                     # bytes de pila de la nativa

BLOQUES = (
    ("SO_P", "SUMOVER", "SO_MSB", False),
    ("SO_MSB", "SO_MSB", "SO_SUMA", False),
    ("SO_SUMA", "SO_SUMA", "SO_RES", False),
    ("SO_RES", "SO_RES", "SO_C", False),
    ("SO_C", "SO_C", "SO_E", False),
    ("SO_E", "SO_E", "SO_RET", True),
)
NOMBRES_BLOQUES = tuple(b[0] for b in BLOQUES)
ZONA_LC3 = ("SO_R1", "SO_R3", "SO_R4")
CONSTANTES = ("SO_MASK", "SO_MSBK")

DRIVER = {
    ("LC-3", "A"): {"LD": 7, "JSR": 1, "TRAP": 1},
    ("LC-3", "B"): {"LD": 7, "JSR": 1, "ADD": 1, "TRAP": 1},
    ("nativa", "A"): {"LEA": 1, "LDW": 7, "JSR": 1, "HALT": 1},
    ("nativa", "B"): {"LEA": 1, "LDW": 7, "JSR": 1, "ADD": 1, "HALT": 1},
}


def validar(a, b, cin):
    for v in (a, b):
        if not (isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= M16):
            raise ValueError(f"{v!r} no es una palabra de 16 bits")
    if not (isinstance(cin, int) and not isinstance(cin, bool) and cin in (0, 1)):
        raise ValueError(f"acarreo de entrada {cin!r} fuera del dominio (0 o 1)")


# ======================================================================
# Oráculo (enteros de Python; no sigue el conteo de bits 15)
# ======================================================================
def oraculo(a, b, cin):
    """(R0, R2): suma mód 2^16 y acarreo sin signo."""
    validar(a, b, cin)
    s = a + b + cin
    return s & M16, s >> 16


def desborde_con_signo(a, b, cin):
    """V de la suma con signo. SOLO para clasificar casos: SUMOVER no lo devuelve."""
    s = oraculo(a, b, cin)[0]
    return ((a ^ s) & (b ^ s) & 0x8000) != 0


def clase(a, b, cin):
    return ("C" if oraculo(a, b, cin)[1] else "-") + ("V" if desborde_con_signo(a, b, cin) else "-")


def k_del_algoritmo(a, b, cin):
    """k = a15 + b15 + c15 (para los accesos esperados por bloque: lee x8000 si k es impar)."""
    c15 = ((a & 0x7FFF) + (b & 0x7FFF) + cin) >> 15
    return (a >> 15) + (b >> 15) + c15


# ======================================================================
# Casos (los mismos para las dos ISA)
# ======================================================================
C5 = ((0xFFFF, 0x0001, 0), (0x0001, 0x0002, 1), (0x8000, 0x8000, 1), (0x7FFF, 0x0000, 1))
# Como los llamadores reales (todec, fromdec): cin = 0 y palabras bajas de números de 32 bits
# (1_000_000_000 = x3B9ACA00; -1_000_000_000 = xC4653600).
LLAMADORES = ((0xCA00, 0xCA00, 0), (0x1234, 0x3600, 0), (0xCA00, 0x3600, 0),
              (0xFFFF, 0x3600, 0), (0x0000, 0xCA00, 0), (0x9400, 0xCA00, 0))
EXIGIDOS = ((0x7FFF, 0x0001, 0), (0xFFFF, 0x0001, 0), (0x8000, 0x8000, 0),
            (0xFFFF, 0xFFFF, 1))
COLECCION = tuple(dict.fromkeys(C5 + LLAMADORES + EXIGIDOS))

VALORES_BORDE = (0x0000, 0x0001, 0x4000, 0x7FFE, 0x7FFF, 0x8000, 0x8001, 0xC000, 0xFFFE, 0xFFFF)
BORDES = tuple((a, b, c) for a in VALORES_BORDE for b in VALORES_BORDE for c in (0, 1))

SEMILLA = 2026
SEMILLA_CLASES = 20281
SEMILLA_OPUESTOS = 20282
CLASES = ("--", "C-", "-V", "CV")


def _clases():
    r = random.Random(SEMILLA_CLASES)
    faltan = {c: 50 for c in CLASES}
    out = []
    while any(faltan.values()):
        caso = (r.randint(0, M16), r.randint(0, M16), r.randint(0, 1))
        c = clase(*caso)
        if faltan[c]:
            faltan[c] -= 1
            out.append(caso)
    return tuple(out)


def _opuestos():
    r = random.Random(SEMILLA_OPUESTOS)
    valores = list(VALORES_BORDE) + [r.randint(0, M16) for _ in range(15)]
    return tuple((a, b, c) for a in valores for b in (a, (-a) & M16) for c in (0, 1))


POR_CLASE = _clases()
OPUESTOS = _opuestos()
ALEATORIOS = tuple((r.randint(0, M16), r.randint(0, M16), r.randint(0, 1))
                   for r in [random.Random(SEMILLA)] for _ in range(500))

GRUPOS = (
    ("coleccion", "Colección (C5, llamadores, exigidos)", COLECCION),
    ("bordes", "Bordes (10 × 10 × cin)", BORDES),
    ("clases", f"Clases acarreo / desborde con signo (semilla {SEMILLA_CLASES})", POR_CLASE),
    ("opuestos", f"Iguales y opuestos (semilla {SEMILLA_OPUESTOS})", OPUESTOS),
    ("aleatorios", f"Aleatorios (semilla {SEMILLA})", ALEATORIOS),
)


# ======================================================================
# Fuentes en memoria
# ======================================================================
def _leer(ruta):
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


def rutina(isa):
    return _leer(RUTINAS[isa])


def entradas(a, b, cin):
    """Valores de R0-R6 que carga el driver."""
    return [a, b, cin, CENTINELAS[3], CENTINELAS[4], CENTINELAS[5], CENTINELA_R6]


def fuente(isa, a, b, cin, variante="A"):
    validar(a, b, cin)
    if variante not in ("A", "B"):
        raise ValueError(variante)
    valores = entradas(a, b, cin)
    if isa == "LC-3":
        cargas = "\n".join(f"        LD R{r}, SO_DRV_R{r}" for r in range(7))
        fin = "        HALT" if variante == "A" else "        ADD R1, R7, #0\n        HALT"
        datos = "\n".join(f"SO_DRV_R{r} .FILL x{v:04X}" for r, v in enumerate(valores))
        return (f"        .ORIG x3000\n{cargas}\n        JSR SUMOVER\n{RETORNO}\n{fin}\n"
                f"{datos}\n{rutina(isa)}\n        .END\n")
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * r}" for r in range(7))       # R6 se carga último
    fin = "    HALT" if variante == "A" else "    ADD R1, R7, #0\n    HALT"
    datos = "\n".join(f"    .FILL x{v:04X}" for v in valores)
    return (f".ORIG x3000\n    LEA R6, SO_DRV_DATOS\n{cargas}\n    JSR SUMOVER\n"
            f"{RETORNO}:\n{fin}\nSO_DRV_DATOS:\n{datos}\n{rutina(isa)}\n.END\n")


def construir(isa, texto):
    return construir_lc3(texto) if isa == "LC-3" else construir_nativo(texto)


def rangos_bloques(isa, programa):
    d = programa.direccion
    return {n: (d(i), d(f) + (PASO[isa] if incluye else 0)) for n, i, f, incluye in BLOQUES}


# ======================================================================
# Estáticas y offsets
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
    programa = construir(isa, fuente(isa, 0, 0, 0))
    return {n: (f - i) // PASO[isa] for n, (i, f) in rangos_bloques(isa, programa).items()}


def tamano_ensamblado(isa):
    """Palabras (LC-3) o bytes (nativa) de la rutina ensamblada sola."""
    if isa == "LC-3":
        p = construir_lc3(".ORIG x3000\n" + rutina(isa) + "\n.END\n")
        return p.image.end - p.image.origin
    return len(construir_nativo(".ORIG x3000\n" + rutina(isa) + "\n.END\n").data)


def accesos_de_la_rutina(isa):
    """[(dirección, mnemónico, offset, destino)] de cada LEA/LD/ST/LDW/STW de la rutina,
    decodificando el programa ensamblado."""
    programa = construir(isa, fuente(isa, 0, 0, 0))
    nombres = {programa.direccion(e): e for e in
               (ZONA_LC3 if isa == "LC-3" else ()) + CONSTANTES}
    out = []
    for _, (ini, fin) in rangos_bloques(isa, programa).items():
        for pc in range(ini, fin, PASO[isa]):
            if isa == "LC-3":
                from lc3.simulator.decoder import decode
                d = decode(programa.image.word_at(pc))
                if d.mnemonic in ("LD", "ST", "LEA"):
                    destino = (pc + 1 + d.offset) & M16
                    out.append((pc, d.mnemonic, d.offset, nombres.get(destino, f"x{destino:04X}")))
            else:
                from simulator.decoder import decode
                k = pc - programa.origin
                d = decode(int.from_bytes(programa.data[k:k + 2], "little"))
                if d.mnemonic == "LEA":
                    destino = (pc + 2 + d.offset) & M16
                    out.append((pc, "LEA", d.offset, nombres.get(destino, f"x{destino:04X}")))
                elif d.mnemonic in ("LDW", "STW"):
                    out.append((pc, d.mnemonic, d.offset, None))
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


def verificar_memoria(isa, programa, a, b, cin, max_pasos=10_000):
    """Ejecuta el programa A sin medir. LC-3: solo puede cambiar SO_R1/SO_R3/SO_R4 (con B,
    R3 y R4) y nada fuera de la imagen. Nativa: la imagen no cambia y solo se escriben los
    6 bytes del marco, con B, R3 y R4."""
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
    guardados = [b, CENTINELAS[3], CENTINELAS[4]]
    if isa == "LC-3":
        zona = {programa.direccion(e) for e in ZONA_LC3}
        if nuevas:
            problemas.append(f"escrituras fuera de la imagen: {sorted(nuevas)}")
        if cambiadas - zona:
            problemas.append(f"cambió memoria fuera de la zona: "
                             f"{[f'x{d:04X}' for d in sorted(cambiadas - zona)]}")
        for etiqueta, valor in zip(ZONA_LC3, guardados):
            if leer(programa.direccion(etiqueta)) != valor:
                problemas.append(f"{etiqueta} = x{leer(programa.direccion(etiqueta)):04X}, "
                                 f"esperado x{valor:04X}")
    else:
        marco = set(range(CENTINELA_R6 - MARCO, CENTINELA_R6))
        if cambiadas:
            problemas.append(f"cambió la imagen: {[f'x{d:04X}' for d in sorted(cambiadas)]}")
        if nuevas != marco:
            problemas.append(f"bytes escritos fuera de la imagen: {sorted(nuevas)}; "
                             f"esperados x{min(marco):04X}..x{max(marco):04X}")
        for k, valor in enumerate(guardados):
            d = CENTINELA_R6 - MARCO + 2 * k
            if cpu.memory.read_word(d) != valor:
                problemas.append(f"pila x{d:04X} = x{cpu.memory.read_word(d):04X}, "
                                 f"esperado x{valor:04X}")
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


def accesos_esperados(bloque, a, b, cin):
    """(lecturas, escrituras) previstas por bloque (iguales en las dos ISA)."""
    if bloque == "SO_P":
        return 0, 3
    if bloque == "SO_SUMA":
        return 1, 0                                           # x7FFF
    if bloque == "SO_RES":
        return (1 if k_del_algoritmo(a, b, cin) % 2 else 0), 0  # x8000 si k es impar
    if bloque == "SO_E":
        return 3, 0
    return 0, 0


@dataclass
class Resultado:
    isa: str
    caso: tuple
    esperado: tuple                  # (R0, R2)
    obtenido: tuple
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


def medir(isa, a, b, cin, con_b=True, bloques=True, memoria=True, max_pasos=10_000):
    esperado = oraculo(a, b, cin)
    valores = entradas(a, b, cin)
    medir_isa = _medir_isa(isa)
    prog_a = construir(isa, fuente(isa, a, b, cin, "A"))
    ma = medir_isa(prog_a, VentanaLlamada(prog_a.direccion(ENTRADA)), max_pasos=max_pasos)
    motivos = []
    ejecuciones = [("A", ma)]
    mb = None
    if con_b:
        prog_b = construir(isa, fuente(isa, a, b, cin, "B"))
        mb = medir_isa(prog_b, VentanaLlamada(prog_b.direccion(ENTRADA)), max_pasos=max_pasos)
        ejecuciones.append(("B", mb))
        if mb.registros[1] != prog_b.direccion(RETORNO):
            motivos.append(f"B: R7 al volver = x{mb.registros[1]:04X}, "
                           f"esperado x{prog_b.direccion(RETORNO):04X}")
        if (mb.registros[0], mb.registros[2]) != esperado:
            motivos.append("B: R0/R2 distintos del oráculo")
        for r in (3, 4, 5, 6):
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
    obtenido = (ma.registros[0], ma.registros[2])
    if obtenido != esperado:
        motivos.append(f"A: R0/R2 = x{obtenido[0]:04X}/{obtenido[1]}, "
                       f"esperado x{esperado[0]:04X}/{esperado[1]}")
    for r in (1, 3, 4, 5, 6):
        if ma.registros[r] != valores[r]:
            motivos.append(f"A: R{r} = x{ma.registros[r]:04X}, esperado x{valores[r]:04X}")
    por_bloque = {}
    if bloques:
        for nombre, rango in rangos_bloques(isa, prog_a).items():
            mr = medir_isa(prog_a, VentanaRangos((rango,)), max_pasos=max_pasos)
            if mr.estado != "HALTED":
                motivos.append(f"bloque {nombre}: terminó en {mr.estado}")
            por_bloque[nombre] = mr.dentro
            esp = accesos_esperados(nombre, a, b, cin)
            if (mr.dentro.lecturas_datos, mr.dentro.escrituras_datos) != esp:
                motivos.append(f"bloque {nombre}: accesos "
                               f"{(mr.dentro.lecturas_datos, mr.dentro.escrituras_datos)}, "
                               f"esperados {esp}")
        if sumar(por_bloque.values()).como_dict() != ma.dentro.como_dict():
            motivos.append("la suma de los bloques no coincide con la medición total")
    problemas = verificar_memoria(isa, prog_a, a, b, cin) if memoria else []
    motivos += [f"memoria: {p}" for p in problemas]
    return Resultado(isa, (a, b, cin), esperado, obtenido, not motivos, motivos, ma, mb,
                     por_bloque, problemas, memoria)


def medir_grupos(bloques=True, memoria=True):
    """{clave: [(caso, {isa: Resultado})]}."""
    return {clave: [(c, {isa: medir(isa, *c, True, bloques, memoria) for isa in ISAS})
                    for c in casos]
            for clave, _, casos in GRUPOS}


# ======================================================================
# Referencia: el original g27, sin modificar ni copiar
# ======================================================================
MODULO_ORIGINAL = "g27_sumover"


def carpeta_original():
    base = os.environ.get("LC3_BENCHMARK_DIR", "/home/gregor/Escritorio/benchmark_actual")
    lib = os.path.join(base, "lib")
    return lib if os.path.isfile(os.path.join(lib, MODULO_ORIGINAL + ".asm")) else None


def fuente_original(a, b, cin):
    """Driver LC-3 que enlaza el original y lo llama con LD R5 / JSRR R5 (como C5)."""
    valores = entradas(a, b, cin)
    regs = (0, 1, 2, 3, 4, 6)
    cargas = "\n".join(f"        LD R{r}, SO_DRV_R{r}" for r in regs)
    datos = "\n".join(f"SO_DRV_R{r} .FILL x{valores[r]:04X}" for r in regs)
    return (f".EXTERNAL {MODULO_ORIGINAL}-SUMOVER\n        .ORIG x3000\n{cargas}\n"
            f"        LD R5, SO_DRV_PTR\n        JSRR R5\n{RETORNO}\n        HALT\n{datos}\n"
            f"SO_DRV_PTR .FILL {MODULO_ORIGINAL}-SUMOVER\n        .END\n")


def medir_original(a, b, cin, carpeta=None):
    """Resultado (dict) de la referencia; None si no está la carpeta. Se comprueban R0, R2,
    R1, R3, R4, R6 y R5 (= dirección de SUMOVER). NO se comprueban R7 (HALT lo pisa) ni la
    memoria."""
    carpeta = carpeta or carpeta_original()
    if carpeta is None:
        return None
    programa = construir_lc3(fuente_original(a, b, cin), library_dirs=(carpeta,),
                             raiz="driver_e8")
    entrada = programa.image.address_of(MODULO_ORIGINAL, "SUMOVER")
    m = medir_lc3(programa, VentanaLlamada(entrada))
    valores = entradas(a, b, cin)
    motivos = []
    if m.estado != "HALTED" or m.llamadas != 1:
        motivos.append(f"terminó en {m.estado}, {m.llamadas} llamadas")
    if (m.registros[0], m.registros[2]) != oraculo(a, b, cin):
        motivos.append("R0/R2 distintos del oráculo")
    for r in (1, 3, 4, 6):
        if m.registros[r] != valores[r]:
            motivos.append(f"R{r} no se conservó")
    if m.registros[5] != entrada:
        motivos.append("R5 no se conservó")
    return {"caso": (a, b, cin), "valido": not motivos, "motivos": motivos, "medicion": m}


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
    out = ["| Grupo | Casos | Válidas LC-3 / nativa | R0 y R2 LC-3 = nativa | "
           "LC-3 mín / máx / media | Nativa mín / máx / media | Nativa − LC-3 (media) |",
           "|---|---:|---|---|---|---|---:|"]
    for clave, titulo, _ in GRUPOS:
        filas = medidos[clave]
        il = [r["LC-3"].dentro.instrucciones for _, r in filas if r["LC-3"].valido]
        inn = [r["nativa"].dentro.instrucciones for _, r in filas if r["nativa"].valido]
        iguales = sum(r["LC-3"].obtenido == r["nativa"].obtenido for _, r in filas)
        ml, mn = _media(il), _media(inn)
        out.append(f"| {titulo} | {len(filas)} | {len(il)} / {len(inn)} | {iguales}/{len(filas)} | "
                   f"{min(il)} / {max(il)} / {ml:.2f} | {min(inn)} / {max(inn)} / {mn:.2f} | "
                   f"{mn - ml:+.2f} ({_pct(mn, ml)}) |")
    return "\n".join(out)


def tabla_clases(medidos):
    filas = [f for c, _, _ in GRUPOS for f in medidos[c]]
    out = ["| Clase (acarreo C, desborde con signo V) | Casos | LC-3 media | Nativa media |",
           "|---|---:|---:|---:|"]
    nombres = {"--": "sin C ni V", "C-": "solo C", "-V": "solo V", "CV": "C y V"}
    for c in CLASES:
        sel = [r for caso, r in filas if clase(*caso) == c]
        out.append(f"| {nombres[c]} | {len(sel)} | "
                   f"{_media([r['LC-3'].dentro.instrucciones for r in sel]):.2f} | "
                   f"{_media([r['nativa'].dentro.instrucciones for r in sel]):.2f} |")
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


def tabla_resumen(medidos):
    filas = [f for c, _, _ in GRUPOS for f in medidos[c]]
    out = ["| Métrica (todos los grupos) | LC-3 | Nativa |", "|---|---:|---:|"]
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


def tabla_original(medidos):
    carpeta = carpeta_original()
    if carpeta is None:
        return ("No se encontró g27_sumover.asm (variable LC3_BENCHMARK_DIR): no se midió la "
                "referencia.")
    out = ["| Grupo | Casos | Válidas | Mín / máx / media (original) | "
           "Media LC-3 propia (E8) |", "|---|---:|---:|---|---:|"]
    for clave, titulo, casos in GRUPOS:
        refs = [medir_original(*c, carpeta=carpeta) for c in casos]
        ins = [r["medicion"].dentro.instrucciones for r in refs if r["valido"]]
        propia = _media([r["LC-3"].dentro.instrucciones for _, r in medidos[clave]])
        out.append(f"| {titulo} | {len(casos)} | {len(ins)} | {min(ins)} / {max(ins)} / "
                   f"{_media(ins):.2f} | {propia:.2f} |")
    out.append(f"\nInstrucciones estáticas del original (parser LC-3): "
               f"{estaticas_original(carpeta)}. Se comprobaron R0, R2, R1, R3-R6; no R7 ni la "
               f"memoria.")
    return "\n".join(out)


def tabla_casos(filas):
    out = ["| A | B | cin | Esperado R0 / R2 | Clase | LC-3 | Instr. LC-3 | Nativa | "
           "Instr. nativa |", "|---|---|---:|---|---|---|---:|---|---:|"]
    for (a, b, cin), r in filas:
        celdas = []
        for isa in ISAS:
            v = r[isa]
            celdas += ([f"x{v.obtenido[0]:04X} / {v.obtenido[1]}", str(v.dentro.instrucciones)]
                       if v.valido else ["ERROR", v.motivo])
        e = r["LC-3"].esperado
        out.append(f"| x{a:04X} | x{b:04X} | {cin} | x{e[0]:04X} / {e[1]} | {clase(a, b, cin)} | "
                   + " | ".join(celdas) + " |")
    return "\n".join(out)


def informe(detalle=False):
    medidos = medir_grupos()
    tamanos = ", ".join(f"{t}: {len(c)}" for _, t, c in GRUPOS)
    partes = [
        "## E8: SUMOVER (suma de 16 bits con acarreo), nivel 1",
        "Ventana: la llamada a SUMOVER, retorno incluido. Cantidades de instrucciones, no "
        f"tiempo ni ciclos. Casos por ISA: {tamanos}.",
        "### Resumen", tabla_resumen(medidos),
        "### Por grupo", tabla_grupos(medidos),
        "### Por clase de acarreo y desborde con signo (todos los grupos)",
        tabla_clases(medidos),
        "### Por bloque (estáticas; dinámicas: media sobre los aleatorios)",
        tabla_bloques(medidos),
        "### Referencia: el original g27 (nivel 3; no entra en medias ni comparaciones)",
        tabla_original(medidos),
        "### Colección", tabla_casos(medidos["coleccion"]),
    ]
    if detalle:
        for clave, titulo, _ in GRUPOS[1:]:
            partes += [f"### {titulo}", tabla_casos(medidos[clave])]
    return "\n\n".join(partes)


if __name__ == "__main__":
    print(informe(detalle="--detalle" in sys.argv[1:]))
