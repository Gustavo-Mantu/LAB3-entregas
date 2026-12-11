"""
fromhex.py - E7: FROMHEX (cadena hexadecimal -> valor), nivel 1, en LC-3 y nativa.

Ejecutar desde la raíz del proyecto (imprime las tablas; no escribe archivos):

    python3 -B -m benchmark_comparativo.fromhex               # resumen
    python3 -B -m benchmark_comparativo.fromhex --detalle     # + todas las ejecuciones
    python3 -B -m benchmark_comparativo.fromhex --exhaustivo  # + las 65536 cadenas "0000".."FFFF"
                                                              #   (lento; no lo usan las pruebas)

Contrato (programas/<isa>/fromhex.asm; ver sus encabezados)
-----------------------------------------------------------
  Entrada R0 = dirección de la cadena (LC-3: un carácter por palabra; nativa: un carácter por
  byte), terminada en 0. Salida R0 = valor, R5 = banderas (bit 0 INVALID, bit 1 OVERFLOW).
  Válidos 0-9, a-f, A-F. Vacía: R0 = 0, R5 = 1. OVERFLOW: más de 4 dígitos válidos.
  R1-R4 se preservan (zona estática), R6 y R7 no se usan. Sin pila, TRAP ni llamadas.

  CONTRACTUAL: R5 en todos los casos, y R0 en las cadenas válidas de 1 a 4 dígitos.
  DEDUCIDO del código del original (no documentado): R0 cuando hay INVALID u OVERFLOW
  (valor de los dígitos consumidos hasta el corte, mód 2^16). Se comprueba y se informa
  aparte.

Dominio: caracteres ASCII expresables en .STRINGZ de los dos ensambladores (32..126, más
\\t, \\n y \\r). Los bytes x80-xFF quedan fuera: en LC-3 son palabras positivas y LDBL los
carga negativos; el estado final es el mismo, pero recorren otras ramas.

Ejecuciones por caso y por ISA (como en E5 y E6; medicion.py no se modifica)
--------------------------------------------------------------------------
  A   driver que termina en HALT apenas vuelve: R0-R6. VentanaLlamada(FROMHEX): LA medición.
  B   igual hasta el retorno; después copia R7 a R1. Mismos conteos dentro de la ventana.
  10  una por bloque (VentanaRangos). La suma debe ser exactamente A.
  M   memoria antes y después, SIN medir: solo cambia la zona estática; la cadena no.

Referencia del original (nivel 3, aparte): g27_fromhex.asm enlazado tal cual desde
LC3_BENCHMARK_DIR (por defecto /home/gregor/Escritorio/benchmark_actual), llamado con
LD R4 / JSRR R4 como en sus casos C5. No entra en medias ni comparaciones entre ISA.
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
    "LC-3": os.path.join(AQUI, "programas", "lc3", "fromhex.asm"),
    "nativa": os.path.join(AQUI, "programas", "nativo", "fromhex.asm"),
}
ISAS = ("LC-3", "nativa")
ENTRADA = "FROMHEX"
RETORNO = "FH_DRV_RETORNO"
TEXTO = "FH_DRV_TXT"
PASO = {"LC-3": 1, "nativa": 2}
M16 = 0xFFFF
INVALID, OVERFLOW = 1, 2
HEX = "0123456789abcdefABCDEF"

CENTINELAS = {1: 0x1B1B, 2: 0x2C2C, 3: 0x3D3D, 4: 0x4E4E, 5: 0x5F5F}
CENTINELA_R6 = 0x6A6A

BLOQUES = (
    ("FH_P", "FROMHEX", "FH_VACIA", False),
    ("FH_VACIA", "FH_VACIA", "FH_LEER", False),
    ("FH_LEER", "FH_LEER", "FH_DIG", False),
    ("FH_DIG", "FH_DIG", "FH_MIN", False),
    ("FH_MIN", "FH_MIN", "FH_MAY", False),
    ("FH_MAY", "FH_MAY", "FH_VAL", False),
    ("FH_VAL", "FH_VAL", "FH_ACUM", False),
    ("FH_ACUM", "FH_ACUM", "FH_R1", False),
    ("FH_DESB", "FH_DESB", "FH_E", False),
    ("FH_E", "FH_E", "FH_RET", True),
)
NOMBRES_BLOQUES = tuple(b[0] for b in BLOQUES)
ZONA = ("FH_R1", "FH_R2", "FH_R3", "FH_R4", "FH_INI")

DRIVER = {
    ("LC-3", "A"): {"LEA": 1, "LD": 6, "JSR": 1, "TRAP": 1},
    ("LC-3", "B"): {"LEA": 1, "LD": 6, "JSR": 1, "ADD": 1, "TRAP": 1},
    ("nativa", "A"): {"LEA": 2, "LDW": 6, "JSR": 1, "HALT": 1},
    ("nativa", "B"): {"LEA": 2, "LDW": 6, "JSR": 1, "ADD": 1, "HALT": 1},
}

_EXPRESABLES = {9, 10, 13} | set(range(32, 127))


def validar(s):
    if not isinstance(s, str):
        raise ValueError(f"{s!r} no es una cadena")
    for ch in s:
        if ord(ch) not in _EXPRESABLES:
            raise ValueError(f"carácter {ch!r} (código {ord(ch)}) fuera del dominio de E7")


# ======================================================================
# Oráculo (enteros de Python; no sigue las instrucciones del Assembly)
# ======================================================================
def oraculo(s):
    """(R0, R5) del original: corte en el primer inválido, OVERFLOW si hay > 4 dígitos."""
    validar(s)
    if s == "":
        return 0, INVALID
    valor, digitos, banderas = 0, 0, 0
    for ch in s:
        if ch not in HEX:
            banderas |= INVALID
            break
        valor = (valor * 16 + int(ch, 16)) & M16
        digitos += 1
    if digitos > 4:
        banderas |= OVERFLOW
    return valor, banderas


def r0_contractual(s):
    """True si el contrato fija R0: cadena válida de 1 a 4 dígitos (sin banderas)."""
    return oraculo(s)[1] == 0


def procesados(s):
    """Caracteres que la rutina clasifica: los dígitos consumidos y, si existe, el primer
    inválido (no incluye el terminador)."""
    out = []
    for ch in s:
        out.append(ch)
        if ch not in HEX:
            break
    return out


# ======================================================================
# Casos (los mismos para las dos ISA)
# ======================================================================
C5 = ("1F", "a", "1G", "12345")
COLECCION = C5 + tuple("0123456789") + ("FFFF", "ffff", "0000", "7FFF", "8000", "AbCd")
UN_CARACTER = tuple(HEX) + ("/", ":", "@", "G", "`", "g", " ", "x", "+", "-", "\n", "~", "!")


def _hex_al_azar(r, n):
    return "".join(r.choice(HEX) for _ in range(n))


SEMILLA = 2026
SEMILLA_LONGITUDES = 20271
SEMILLA_DESBORDE = 20272


def _longitudes():
    r = random.Random(SEMILLA_LONGITUDES)
    return tuple(_hex_al_azar(r, n) for n in range(1, 5) for _ in range(50))


LONGITUDES = _longitudes()
VACIA = ("",)
INVALIDOS = tuple("1aB2c"[:k] + "G" for k in range(6)) + (
    "0x1F", " 1F", "1F ", "-1", "+1", "1F\n", "1F\r", "\t1", "1.5", "1,5", "G1", "zz")


def _desborde():
    r = random.Random(SEMILLA_DESBORDE)
    fijos = ("00001", "12345G", "FFFFF", "123456789", "abcdef", "000000000")
    return fijos + tuple(_hex_al_azar(r, n) for n in range(5, 9) for _ in range(5))


DESBORDE = _desborde()
_INVALIDOS_AZAR = "".join(chr(c) for c in range(32, 127) if chr(c) not in HEX) + "\n\t"


def _aleatorios():
    r = random.Random(SEMILLA)
    out = []
    for _ in range(500):
        n = r.randint(0, 6)
        out.append("".join(r.choice(HEX) if r.random() < 0.8 else r.choice(_INVALIDOS_AZAR)
                           for _ in range(n)))
    return tuple(out)


ALEATORIOS = _aleatorios()

GRUPOS = (
    ("coleccion", "Colección (C5 y documentados)", COLECCION),
    ("un_caracter", "Un carácter (válidos y límites)", UN_CARACTER),
    ("longitudes", f"Válidas de 1 a 4 dígitos (semilla {SEMILLA_LONGITUDES})", LONGITUDES),
    ("vacia", "Cadena vacía", VACIA),
    ("invalidos", "Inválidos por posición, prefijos y signos", INVALIDOS),
    ("desborde", f"Desborde, 5 a 9 dígitos (semilla {SEMILLA_DESBORDE})", DESBORDE),
    ("aleatorios", f"Aleatorias (semilla {SEMILLA})", ALEATORIOS),
)


# ======================================================================
# Fuentes en memoria
# ======================================================================
def _leer(ruta):
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


def rutina(isa):
    return _leer(RUTINAS[isa])


def literal(s):
    """Cadena para .STRINGZ (los dos ensambladores aceptan los mismos escapes)."""
    validar(s)
    t = s.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + t.replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r") + '"'


def fuente(isa, s, variante="A"):
    if variante not in ("A", "B"):
        raise ValueError(variante)
    valores = [CENTINELAS[r] for r in range(1, 6)] + [CENTINELA_R6]     # R1..R6
    if isa == "LC-3":
        cargas = "\n".join(f"        LD R{r}, FH_DRV_R{r}" for r in range(1, 7))
        fin = "        HALT" if variante == "A" else "        ADD R1, R7, #0\n        HALT"
        datos = "\n".join(f"FH_DRV_R{r} .FILL x{v:04X}" for r, v in zip(range(1, 7), valores))
        return (f"        .ORIG x3000\n        LEA R0, {TEXTO}\n{cargas}\n        JSR FROMHEX\n"
                f"{RETORNO}\n{fin}\n{datos}\n{TEXTO} .STRINGZ {literal(s)}\n{rutina(isa)}\n"
                f"        .END\n")
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * (r - 1)}" for r in range(1, 7))  # R6 último
    fin = "    HALT" if variante == "A" else "    ADD R1, R7, #0\n    HALT"
    datos = "\n".join(f"    .FILL x{v:04X}" for v in valores)
    return (f".ORIG x3000\n    LEA R0, {TEXTO}\n    LEA R6, FH_DRV_DATOS\n{cargas}\n"
            f"    JSR FROMHEX\n{RETORNO}:\n{fin}\nFH_DRV_DATOS:\n{datos}\n"
            f"{TEXTO}:\n    .STRINGZ {literal(s)}\n{rutina(isa)}\n.END\n")


def construir(isa, texto):
    return construir_lc3(texto) if isa == "LC-3" else construir_nativo(texto)


def rangos_bloques(isa, programa):
    d = programa.direccion
    return {n: (d(i), d(f) + (PASO[isa] if incluye else 0)) for n, i, f, incluye in BLOQUES}


# ======================================================================
# Estáticas y comprobación de offsets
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
    programa = construir(isa, fuente(isa, "1"))
    return {n: (f - i) // PASO[isa] for n, (i, f) in rangos_bloques(isa, programa).items()}


def tamano_ensamblado(isa):
    """Palabras (LC-3) o bytes (nativa) de la rutina ensamblada sola."""
    if isa == "LC-3":
        p = construir_lc3(".ORIG x3000\n" + rutina(isa) + "\n.END\n")
        return p.image.end - p.image.origin
    return len(construir_nativo(".ORIG x3000\n" + rutina(isa) + "\n.END\n").data)


def accesos_de_la_rutina(isa, s="1"):
    """[(dirección, mnemónico, offset, destino)] de cada instrucción de memoria o LEA de la
    rutina, decodificando el programa ensamblado (no el fuente)."""
    programa = construir(isa, fuente(isa, s))
    nombres = {programa.direccion(e): e for e in ZONA + ("FH_K0", "FH_K9", "FH_KA", "FH_KF",
                                                         "FH_KUA", "FH_KUF")}
    out = []
    for _, (ini, fin) in rangos_bloques(isa, programa).items():
        for pc in range(ini, fin, PASO[isa]):
            if isa == "LC-3":
                from lc3.simulator.decoder import decode
                d = decode(programa.image.word_at(pc))
                if d.mnemonic in ("LD", "ST", "LEA"):
                    destino = (pc + 1 + d.offset) & M16
                    out.append((pc, d.mnemonic, d.offset, nombres.get(destino, f"x{destino:04X}")))
                elif d.mnemonic in ("LDR", "STR"):
                    out.append((pc, d.mnemonic, d.offset, None))
            else:
                from simulator.decoder import decode
                k = pc - programa.origin
                d = decode(int.from_bytes(programa.data[k:k + 2], "little"))
                if d.mnemonic == "LEA":
                    destino = (pc + 2 + d.offset) & M16
                    out.append((pc, "LEA", d.offset, nombres.get(destino, f"x{destino:04X}")))
                elif d.mnemonic in ("LDW", "STW", "LDBL"):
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


def verificar_memoria(isa, programa, s, max_pasos=100_000):
    """Ejecuta el programa A sin medir: solo puede cambiar la zona estática, con los valores
    guardados; la cadena y el resto de la imagen no cambian; nada fuera de la imagen."""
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
    if nuevas:
        problemas.append(f"escrituras fuera de la imagen: {sorted(nuevas)}")
    zona = {programa.direccion(e) + k for e in ZONA for k in range(PASO[isa])}
    cambiadas = {d for d in imagen if leer(d) != antes[d]}
    if cambiadas - zona:
        problemas.append(f"cambió memoria fuera de la zona estática: "
                         f"{[f'x{d:04X}' for d in sorted(cambiadas - zona)]}")
    palabra = cpu.memory.read if isa == "LC-3" else cpu.memory.read_word
    esperados = dict(zip(ZONA, [CENTINELAS[1], CENTINELAS[2], CENTINELAS[3], CENTINELAS[4],
                                programa.direccion(TEXTO)]))
    for etiqueta, valor in esperados.items():
        if palabra(programa.direccion(etiqueta)) != valor:
            problemas.append(f"{etiqueta} = x{palabra(programa.direccion(etiqueta)):04X}, "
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


def _lecturas_rango(ch, bajo, alto):
    """Lecturas de constantes de una prueba de rango: 1 si c < bajo, 2 si c > alto,
    3 si está en el rango (dos límites y el desplazamiento)."""
    if ch < bajo:
        return 1
    return 2 if ch > alto else 3


def accesos_esperados(bloque, s):
    """(lecturas, escrituras) de datos previstas por bloque (iguales en las dos ISA)."""
    proc = procesados(s)
    if bloque == "FH_P":
        return 0, 5
    if bloque == "FH_VACIA":
        return 1, 0
    if bloque == "FH_LEER":                  # una lectura por vuelta (terminador incluido)
        if s == "":
            return 0, 0
        return len(proc) + (0 if proc and proc[-1] not in HEX else 1), 0
    rangos = {"FH_DIG": ("0", "9"), "FH_MIN": ("a", "f"), "FH_MAY": ("A", "F")}
    if bloque in rangos:
        return sum(_lecturas_rango(ch, *rangos[bloque]) for ch in proc), 0
    if bloque == "FH_DESB":
        return (0, 0) if s == "" else (1, 0)
    if bloque == "FH_E":
        return 4, 0
    return 0, 0


@dataclass
class Resultado:
    isa: str
    s: str
    esperado: tuple                  # (R0, R5) del oráculo
    obtenido: tuple                  # (R0, R5)
    valido: bool                     # contractual + deducido + registros + memoria + bloques
    contractual: bool                # R5 siempre; R0 si la cadena es válida de 1 a 4 dígitos
    deducido: bool                   # R0 en los casos con INVALID u OVERFLOW (True si no aplica)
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


def medir(isa, s, b=True, bloques=True, memoria=True, max_pasos=100_000):
    esperado = oraculo(s)
    valores = [None] + [CENTINELAS[r] for r in range(1, 6)] + [CENTINELA_R6]
    medir_isa = _medir_isa(isa)
    prog_a = construir(isa, fuente(isa, s, "A"))
    ma = medir_isa(prog_a, VentanaLlamada(prog_a.direccion(ENTRADA)), max_pasos=max_pasos)
    motivos = []
    ejecuciones = [("A", ma)]
    mb = None
    if b:
        prog_b = construir(isa, fuente(isa, s, "B"))
        mb = medir_isa(prog_b, VentanaLlamada(prog_b.direccion(ENTRADA)), max_pasos=max_pasos)
        ejecuciones.append(("B", mb))
        if mb.registros[1] != prog_b.direccion(RETORNO):
            motivos.append(f"B: R7 al volver = x{mb.registros[1]:04X}, "
                           f"esperado x{prog_b.direccion(RETORNO):04X}")
        if ma.dentro.como_dict() != mb.dentro.como_dict():
            motivos.append("A y B difieren dentro de la ventana")
    for nombre, m in ejecuciones:
        if m.estado != "HALTED":
            motivos.append(f"{nombre}: terminó en {m.estado} ({m.error})")
        if m.llamadas != 1:
            motivos.append(f"{nombre}: {m.llamadas} llamadas medidas")
        if dict(m.fuera.por_mnemonico) != DRIVER[(isa, nombre)]:
            motivos.append(f"{nombre}: fuera de la ventana {dict(m.fuera.por_mnemonico)}")
    obtenido = (ma.registros[0], ma.registros[5])
    contractual = obtenido[1] == esperado[1] and (not r0_contractual(s)
                                                  or obtenido[0] == esperado[0])
    deducido = r0_contractual(s) or obtenido[0] == esperado[0]
    if not contractual:
        motivos.append(f"contractual: R0/R5 = x{obtenido[0]:04X}/{obtenido[1]}, "
                       f"esperado x{esperado[0]:04X}/{esperado[1]}")
    if not deducido:
        motivos.append(f"deducido: R0 = x{obtenido[0]:04X}, esperado x{esperado[0]:04X}")
    for r in (1, 2, 3, 4, 6):
        if ma.registros[r] != valores[r]:
            motivos.append(f"A: R{r} = x{ma.registros[r]:04X}, esperado x{valores[r]:04X}")
    if mb is not None:
        if (mb.registros[0], mb.registros[5]) != obtenido:
            motivos.append("B: R0/R5 distintos de A")
        for r in (2, 3, 4, 6):
            if mb.registros[r] != valores[r]:
                motivos.append(f"B: R{r} = x{mb.registros[r]:04X}, esperado x{valores[r]:04X}")
    por_bloque = {}
    if bloques:
        for nombre, rango in rangos_bloques(isa, prog_a).items():
            mr = medir_isa(prog_a, VentanaRangos((rango,)), max_pasos=max_pasos)
            if mr.estado != "HALTED":
                motivos.append(f"bloque {nombre}: terminó en {mr.estado}")
            por_bloque[nombre] = mr.dentro
            esp = accesos_esperados(nombre, s)
            if (mr.dentro.lecturas_datos, mr.dentro.escrituras_datos) != esp:
                motivos.append(f"bloque {nombre}: accesos "
                               f"{(mr.dentro.lecturas_datos, mr.dentro.escrituras_datos)}, "
                               f"esperados {esp}")
        if sumar(por_bloque.values()).como_dict() != ma.dentro.como_dict():
            motivos.append("la suma de los bloques no coincide con la medición total")
    problemas = verificar_memoria(isa, prog_a, s) if memoria else []
    motivos += [f"memoria: {p}" for p in problemas]
    return Resultado(isa, s, esperado, obtenido, not motivos, contractual, deducido, motivos,
                     ma, mb, por_bloque, problemas, memoria)


def medir_grupos(bloques=True, memoria=True):
    """{clave: [(s, {isa: Resultado})]}."""
    return {clave: [(s, {isa: medir(isa, s, True, bloques, memoria) for isa in ISAS})
                    for s in casos]
            for clave, _, casos in GRUPOS}


def exhaustivo(limite=0x10000):
    """Las cadenas "0000".."FFFF" (mayúsculas) en las dos ISA, ejecución A, contra el
    oráculo. {isa: (comprobadas, válidas, [cadenas inválidas], total de instrucciones)}.
    `limite` solo sirve para probar la función con menos cadenas."""
    out = {}
    for isa in ISAS:
        malos, total = [], 0
        for v in range(limite):
            s = f"{v:04X}"
            r = medir(isa, s, b=False, bloques=False, memoria=False)
            total += r.dentro.instrucciones
            if not r.valido or r.obtenido != (v, 0):
                malos.append(s)
        out[isa] = (limite, limite - len(malos), malos, total)
    return out


# ======================================================================
# Referencia: el original g27, sin modificar ni copiar
# ======================================================================
MODULO_ORIGINAL = "g27_fromhex"


def carpeta_original():
    base = os.environ.get("LC3_BENCHMARK_DIR", "/home/gregor/Escritorio/benchmark_actual")
    lib = os.path.join(base, "lib")
    return lib if os.path.isfile(os.path.join(lib, MODULO_ORIGINAL + ".asm")) else None


def fuente_original(s):
    """Driver LC-3 que enlaza el original y lo llama con LD R4 / JSRR R4 (como C5)."""
    cargas = "\n".join(f"        LD R{r}, FH_DRV_R{r}" for r in (1, 2, 3, 5, 6))
    valores = {1: CENTINELAS[1], 2: CENTINELAS[2], 3: CENTINELAS[3], 5: CENTINELAS[5],
               6: CENTINELA_R6}
    datos = "\n".join(f"FH_DRV_R{r} .FILL x{v:04X}" for r, v in valores.items())
    return (f".EXTERNAL {MODULO_ORIGINAL}-FROMHEX\n        .ORIG x3000\n"
            f"        LEA R0, {TEXTO}\n{cargas}\n        LD R4, FH_DRV_PTR\n        JSRR R4\n"
            f"{RETORNO}\n        HALT\n{datos}\nFH_DRV_PTR .FILL {MODULO_ORIGINAL}-FROMHEX\n"
            f"{TEXTO} .STRINGZ {literal(s)}\n        .END\n")


def medir_original(s, carpeta=None):
    """Resultado (dict) de la referencia; None si la carpeta del benchmark no está.
    Se comprueban R0, R5, R1-R3, R6 y R4 (= dirección de FROMHEX). NO se comprueban R7
    (HALT lo pisa) ni la memoria."""
    carpeta = carpeta or carpeta_original()
    if carpeta is None:
        return None
    programa = construir_lc3(fuente_original(s), library_dirs=(carpeta,), raiz="driver_e7")
    entrada = programa.image.address_of(MODULO_ORIGINAL, "FROMHEX")
    m = medir_lc3(programa, VentanaLlamada(entrada))
    esperado = oraculo(s)
    motivos = []
    if m.estado != "HALTED" or m.llamadas != 1:
        motivos.append(f"terminó en {m.estado}, {m.llamadas} llamadas")
    if m.registros[5] != esperado[1]:
        motivos.append(f"R5 = {m.registros[5]}, esperado {esperado[1]}")
    if m.registros[0] != esperado[0]:
        motivos.append(f"R0 = x{m.registros[0]:04X}, esperado x{esperado[0]:04X}"
                       + ("" if r0_contractual(s) else " (deducido)"))
    for r in (1, 2, 3):
        if m.registros[r] != CENTINELAS[r]:
            motivos.append(f"R{r} no se conservó")
    if m.registros[6] != CENTINELA_R6:
        motivos.append("R6 no se conservó")
    if m.registros[4] != entrada:
        motivos.append("R4 no se conservó")
    return {"s": s, "valido": not motivos, "motivos": motivos, "medicion": m}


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


def _vista(s):
    return repr(s)[1:-1].replace("|", "\\|") or "(vacía)"


def tabla_grupos(medidos):
    out = ["| Grupo | Casos | Válidas LC-3 / nativa | Contractual LC-3 / nativa | "
           "Deducido LC-3 / nativa | R0 y R5 LC-3 = nativa | LC-3 mín / máx / media | "
           "Nativa mín / máx / media | Nativa − LC-3 (media) |",
           "|---|---:|---|---|---|---|---|---|---:|"]
    for clave, titulo, _ in GRUPOS:
        filas = medidos[clave]
        l = [r["LC-3"] for _, r in filas]
        n = [r["nativa"] for _, r in filas]
        il = [x.dentro.instrucciones for x in l if x.valido]
        inn = [x.dentro.instrucciones for x in n if x.valido]
        ded = [s for s, _ in filas if not r0_contractual(s)]
        dl = sum(r["LC-3"].deducido for s, r in filas if s in ded)
        dn = sum(r["nativa"].deducido for s, r in filas if s in ded)
        iguales = sum(r["LC-3"].obtenido == r["nativa"].obtenido for _, r in filas)
        ml, mn = _media(il), _media(inn)
        out.append(
            f"| {titulo} | {len(filas)} | {len(il)} / {len(inn)} | "
            f"{sum(x.contractual for x in l)} / {sum(x.contractual for x in n)} | "
            f"{dl} / {dn} (de {len(ded)}) | {iguales}/{len(filas)} | "
            f"{min(il)} / {max(il)} / {ml:.1f} | {min(inn)} / {max(inn)} / {mn:.1f} | "
            f"{mn - ml:+.1f} ({_pct(mn, ml)}) |")
    return "\n".join(out)


def tabla_bloques(medidos, claves=("aleatorios",)):
    est = {isa: estaticas_por_bloque(isa) for isa in ISAS}
    filas = [f for c in claves for f in medidos[c]]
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


def tabla_offsets():
    out = ["| ISA | Dirección | Instrucción | Offset | Destino |", "|---|---|---|---:|---|"]
    for isa in ISAS:
        for pc, mnem, off, destino in accesos_de_la_rutina(isa):
            if mnem in ("LEA", "LD", "ST") or (isa == "nativa" and mnem == "LEA"):
                out.append(f"| {isa} | x{pc:04X} | {mnem} | {off} | {destino or ''} |")
    return "\n".join(out)


def tabla_original(medidos):
    carpeta = carpeta_original()
    if carpeta is None:
        return ("No se encontró g27_fromhex.asm (variable LC3_BENCHMARK_DIR): no se midió la "
                "referencia.")
    out = ["| Grupo | Casos | Válidas | Mín / máx / media (original) | "
           "Media LC-3 propia (E7) |", "|---|---:|---:|---|---:|"]
    for clave, titulo, casos in GRUPOS:
        refs = [medir_original(s, carpeta) for s in casos]
        ins = [r["medicion"].dentro.instrucciones for r in refs if r["valido"]]
        propia = _media([r["LC-3"].dentro.instrucciones for _, r in medidos[clave]])
        out.append(f"| {titulo} | {len(casos)} | {len(ins)} | {min(ins)} / {max(ins)} / "
                   f"{_media(ins):.1f} | {propia:.1f} |")
    out.append(f"\nInstrucciones estáticas del original (parser LC-3): "
               f"{estaticas_original(carpeta)}. Se comprobaron R0, R5, R1-R4 y R6; no R7 ni "
               f"la memoria.")
    return "\n".join(out)


def tabla_casos(filas):
    out = ["| Cadena | Esperado R0 / R5 | R0 | LC-3 | Instr. LC-3 | Nativa | Instr. nativa |",
           "|---|---|---|---|---:|---|---:|"]
    for s, r in filas:
        celdas = []
        for isa in ISAS:
            v = r[isa]
            celdas += ([f"x{v.obtenido[0]:04X} / {v.obtenido[1]}", str(v.dentro.instrucciones)]
                       if v.valido else ["ERROR", v.motivo])
        e = r["LC-3"].esperado
        tipo = "contractual" if r0_contractual(s) else "deducido"
        out.append(f"| `{_vista(s)}` | x{e[0]:04X} / {e[1]} | {tipo} | " + " | ".join(celdas) + " |")
    return "\n".join(out)


def informe(detalle=False, completo=False):
    medidos = medir_grupos()
    tamanos = ", ".join(f"{t}: {len(c)}" for _, t, c in GRUPOS)
    partes = [
        "## E7: FROMHEX (cadena hexadecimal -> valor), nivel 1",
        "Ventana: la llamada a FROMHEX, retorno incluido. Cantidades de instrucciones, no "
        f"tiempo ni ciclos. Casos por ISA: {tamanos}.",
        "### Resumen", tabla_resumen(medidos),
        "### Por grupo", tabla_grupos(medidos),
        "### Por bloque (estáticas; dinámicas: media sobre las aleatorias)",
        tabla_bloques(medidos),
        "### LEA, LD y ST de la rutina (decodificados del ensamblado)", tabla_offsets(),
        "### Referencia: el original g27 (nivel 3; no entra en medias ni comparaciones)",
        tabla_original(medidos),
        "### Colección", tabla_casos(medidos["coleccion"]),
    ]
    if detalle:
        for clave, titulo, _ in GRUPOS[1:]:
            partes += [f"### {titulo}", tabla_casos(medidos[clave])]
    if completo:
        ex = exhaustivo()
        partes += ["### Exhaustivo: \"0000\"..\"FFFF\" (aparte de los grupos)",
                   "| ISA | Cadenas comprobadas | Válidas (contra el oráculo) | Inválidas | "
                   "Media de instrucciones |\n|---|---:|---:|---|---:|" + "".join(
                       f"\n| {isa} | {n} | {ok} | {malos[:10] or 'ninguna'} | {tot / n:.2f} |"
                       for isa, (n, ok, malos, tot) in ex.items())]
    return "\n\n".join(partes)


if __name__ == "__main__":
    args = sys.argv[1:]
    print(informe(detalle="--detalle" in args, completo="--exhaustivo" in args))
