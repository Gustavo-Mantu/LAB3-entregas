"""
multiplicacion.py - E4a: multiplicación con signo 16 x 16 -> 32, nivel 1, en LC-3 y nativa.

Ejecutar desde la raíz del proyecto (imprime las tablas; no escribe archivos):

    python3 -B -m benchmark_comparativo.multiplicacion            # resumen
    python3 -B -m benchmark_comparativo.multiplicacion --detalle  # además, las 664 ejecuciones

Contrato (programas/<isa>/multiplicacion_n1.asm)
-------------------------------------------------
  Entrada R0 = A, R1 = B (16 bits con signo, -32768 incluido).
  Salida  R0 = HI (bits 31..16), R1 = LO (bits 15..0) de A*B en complemento a 2 de 32 bits.
  R2-R5 se destruyen. R6 se conserva. R7 al salir = dirección de retorno. Sin memoria de datos.

Driver (en memoria, fuera de la ventana)
-----------------------------------------
  Carga R0 = A, R1 = B, R2-R5 con valores cualquiera y R6 con un centinela; JSR MUL;
  RETORNO: ADD R2, R7, #0 (copia R7 al volver; en LC-3, HALT pisa R7); HALT.
  LC-3:   7 LD, JSR, ADD, TRAP        nativa: LEA, 7 LDW, JSR, ADD, HALT

Validez de una ejecución
------------------------
  HALT; R0 = HI y R1 = LO del oráculo; HI:LO con signo = A*B; R6 = centinela;
  R2 = dirección de RETORNO; exactamente 1 llamada; 0 lecturas y 0 escrituras de datos
  dentro de la ventana VentanaLlamada(MUL).

Modelo de costos
----------------
  costo_modelo() calcula las instrucciones dinámicas esperadas recorriendo el ALGORITMO en
  Python (no ejecuta Assembly). Sale de contar las instrucciones de cada camino del fuente:
    total = 9 + 3*(entradas negativas) + suma de vueltas + epílogo   (+1 en la nativa)
    vuelta = 10 + [bit 15 de LO antes de desplazar] + 2*[bit del multiplicador] + [acarreo]
    epílogo = 3 si el producto es >= 0; si no, 7 (+1 si LO quedó en 0 al negar)
"""

import os
import random
import sys
from dataclasses import dataclass
from typing import Optional

from benchmark_comparativo.medicion import (
    VentanaLlamada, construir_lc3, construir_nativo, medir_lc3, medir_nativo,
)

AQUI = os.path.dirname(os.path.abspath(__file__))
RUTINAS = {
    "LC-3": os.path.join(AQUI, "programas", "lc3", "multiplicacion_n1.asm"),
    "nativa": os.path.join(AQUI, "programas", "nativo", "multiplicacion_n1.asm"),
}
ISAS = ("LC-3", "nativa")
ENTRADA = "MUL"
RETORNO = "MUL_DRV_RETORNO"
M16 = 0xFFFF

# ======================================================================
# Casos (definidos una sola vez; se usan para las dos ISA)
# ======================================================================
COLECCION = (
    (0, 0), (0, 123), (1, -1), (7, 9), (300, -200), (-300, -200), (12, 34),
    (12345, -6789), (32767, 32767), (-32768, 32767), (-32768, -32768), (-32768, -1),
    (-32768, 1), (1, -32768), (-32768, 0), (256, 128), (-256, 128), (255, 255),
    (32767, 2), (-1, -1),
)
BORDES = (0, 1, -1, 2, -2, 255, 256, 32767, -32767, -32768, 0x5555, -0x5556)  # -0x5556 = xAAAA
PARES_BORDE = tuple((a, b) for a in BORDES for b in BORDES)
SEMILLA = 2026
ALEATORIOS = tuple((r.randint(-32768, 32767), r.randint(-32768, 32767))
                   for r in [random.Random(SEMILLA)] for _ in range(500))
TODOS = COLECCION + PARES_BORDE + ALEATORIOS

# R2-R5 pueden destruirse (se cargan con valores cualquiera); R6 debe conservarse.
DESTRUIBLES = {2: 0x2C2C, 3: 0x3D3D, 4: 0x4E4E, 5: 0x5F5F}
CENTINELA_R6 = 0x6A6A

DRIVER = {"LC-3": {"LD": 7, "JSR": 1, "ADD": 1, "TRAP": 1},
          "nativa": {"LEA": 1, "LDW": 7, "JSR": 1, "ADD": 1, "HALT": 1}}


def validar(a, b):
    for v in (a, b):
        if not (isinstance(v, int) and -32768 <= v <= 32767):
            raise ValueError(f"{v!r} no es un entero con signo de 16 bits")


# ======================================================================
# Oráculo y modelo de costos (Python, independientes del Assembly)
# ======================================================================
def oraculo(a, b):
    """(HI, LO) de A*B en complemento a 2 de 32 bits."""
    validar(a, b)
    p = (a * b) & 0xFFFFFFFF
    return p >> 16, p & M16


def como_entero(hi, lo):
    """HI:LO interpretado como entero con signo de 32 bits."""
    v = (hi << 16) | lo
    return v - (1 << 32) if v & 0x80000000 else v


def costo_modelo(isa, a, b):
    """Instrucciones dinámicas esperadas de MUL (retorno incluido), recorriendo el algoritmo."""
    validar(a, b)
    am, bm = abs(a) & M16, abs(b) & M16              # |-32768| = x8000 (32768 sin signo)
    costo = 9 + 3 * ((a < 0) + (b < 0)) + (1 if isa == "nativa" else 0)
    hi = lo = 0
    for _ in range(16):
        bit = bm >> 15
        lo15 = lo >> 15
        hi = ((hi << 1) | lo15) & M16
        lo = (lo << 1) & M16
        acarreo = 0
        if bit:
            x15 = lo >> 15
            suma = lo + am
            lo = suma & M16
            acarreo = int(suma > M16)
            assert acarreo == (x15 and not lo >> 15)  # la regla que usa el Assembly
            hi = (hi + acarreo) & M16
        bm = (bm << 1) & M16
        costo += 10 + lo15 + 2 * bit + acarreo
    if (a < 0) != (b < 0):
        lo_neg = (~lo + 1) & M16
        costo += 7 + (1 if lo_neg == 0 else 0)
    else:
        costo += 3
    return costo


# ======================================================================
# Fuentes en memoria
# ======================================================================
def _leer(ruta):
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


def rutina(isa):
    return _leer(RUTINAS[isa])


def _valores(a, b):
    return [a & M16, b & M16] + [DESTRUIBLES[r] for r in range(2, 6)] + [CENTINELA_R6]


def fuente(isa, a, b):
    validar(a, b)
    valores = _valores(a, b)
    if isa == "LC-3":
        cargas = "\n".join(f"        LD R{r}, MUL_DRV_R{r}" for r in range(7))
        datos = "\n".join(f"MUL_DRV_R{r} .FILL x{v:04X}" for r, v in enumerate(valores))
        return (f"        .ORIG x3000\n{cargas}\n        JSR MUL\n"
                f"{RETORNO} ADD R2, R7, #0\n        HALT\n{datos}\n{rutina(isa)}\n        .END\n")
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * r}" for r in range(7))       # R6 se carga último
    datos = "\n".join(f"    .FILL x{v:04X}" for v in valores)
    return (f".ORIG x3000\n    LEA R6, MUL_DRV_DATOS\n{cargas}\n    JSR MUL\n"
            f"{RETORNO}:\n    ADD R2, R7, #0\n    HALT\nMUL_DRV_DATOS:\n{datos}\n"
            f"{rutina(isa)}\n.END\n")


def construir(isa, texto):
    return construir_lc3(texto) if isa == "LC-3" else construir_nativo(texto)


# ======================================================================
# Instrucciones estáticas (parsers de cada ISA; sin directivas, etiquetas ni datos)
# ======================================================================
def estaticas(isa):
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


# ======================================================================
# Medición
# ======================================================================
@dataclass
class Resultado:
    isa: str
    a: int
    b: int
    esperado: tuple
    obtenido: tuple
    valido: bool
    motivo: str
    modelo: int
    medicion: object

    @property
    def dentro(self):
        return self.medicion.dentro


def medir(isa, a, b, max_pasos=100_000):
    programa = construir(isa, fuente(isa, a, b))
    medir_isa = medir_lc3 if isa == "LC-3" else medir_nativo
    m = medir_isa(programa, VentanaLlamada(programa.direccion(ENTRADA)), max_pasos=max_pasos)
    esperado = oraculo(a, b)
    obtenido = (m.registros[0], m.registros[1])
    motivos = []
    if m.estado != "HALTED":
        motivos.append(f"terminó en {m.estado} ({m.error})")
    if obtenido[0] != esperado[0]:
        motivos.append(f"HI = x{obtenido[0]:04X}, esperado x{esperado[0]:04X}")
    if obtenido[1] != esperado[1]:
        motivos.append(f"LO = x{obtenido[1]:04X}, esperado x{esperado[1]:04X}")
    if como_entero(*obtenido) != a * b:
        motivos.append(f"HI:LO con signo = {como_entero(*obtenido)}, esperado {a * b}")
    if m.registros[6] != CENTINELA_R6:
        motivos.append(f"R6 = x{m.registros[6]:04X}, no se conservó")
    if m.registros[2] != programa.direccion(RETORNO):
        motivos.append(f"R7 al volver (copiado en R2) = x{m.registros[2]:04X}, "
                       f"esperado x{programa.direccion(RETORNO):04X}")
    if m.llamadas != 1:
        motivos.append(f"{m.llamadas} llamadas medidas")
    if m.dentro.lecturas_datos or m.dentro.escrituras_datos:
        motivos.append("la rutina accedió a memoria de datos")
    if dict(m.fuera.por_mnemonico) != DRIVER[isa]:
        motivos.append(f"fuera de la ventana: {dict(m.fuera.por_mnemonico)}")
    return Resultado(isa, a, b, esperado, obtenido, not motivos, "; ".join(motivos),
                     costo_modelo(isa, a, b), m)


def medir_todo(casos=TODOS):
    """[(a, b, {isa: Resultado})] en el orden de `casos`."""
    return [(a, b, {isa: medir(isa, a, b) for isa in ISAS}) for a, b in casos]


# ======================================================================
# Tablas
# ======================================================================
def _hl(par):
    return f"x{par[0]:04X}:x{par[1]:04X}"


def tabla_casos(filas):
    out = ["| A | B | Esperado HI:LO | LC-3 HI:LO | Instr. LC-3 | Nativa HI:LO | Instr. nativa | "
           "Diferencia | Modelo LC-3 / nativa |",
           "|---:|---:|---|---|---:|---|---:|---:|---|"]
    for a, b, r in filas:
        l, n = r["LC-3"], r["nativa"]
        celdas = []
        for x in (l, n):
            celdas += ([_hl(x.obtenido), str(x.dentro.instrucciones)] if x.valido
                       else ["ERROR", x.motivo])
        dif = (str(l.dentro.instrucciones - n.dentro.instrucciones)
               if l.valido and n.valido else "— (no válida)")
        out.append(f"| {a} | {b} | {_hl(l.esperado)} | {celdas[0]} | {celdas[1]} | {celdas[2]} | "
                   f"{celdas[3]} | {dif} | {l.modelo} / {n.modelo} |")
    return "\n".join(out)


def resumen(filas):
    out = ["| Métrica | LC-3 | Nativa |", "|---|---:|---:|"]
    datos = {}
    for isa in ISAS:
        rs = [r[isa] for _, _, r in filas]
        validos = [x for x in rs if x.valido]
        instr = [x.dentro.instrucciones for x in validos]
        mnem = {}
        for x in validos:
            for k, v in x.dentro.por_mnemonico.items():
                mnem[k] = mnem.get(k, 0) + v
        datos[isa] = {
            "Ejecuciones válidas": f"{len(validos)}/{len(rs)}",
            "Coinciden con el modelo de costos": f"{sum(x.dentro.instrucciones == x.modelo for x in validos)}/{len(validos)}",
            "Instrucciones estáticas (rutina)": str(estaticas(isa)),
            "Dinámicas: mínimo": str(min(instr)) if instr else "—",
            "Dinámicas: máximo": str(max(instr)) if instr else "—",
            "Dinámicas: total": str(sum(instr)),
            "BR ejecutados (total)": str(sum(x.dentro.saltos_br for x in validos)),
            "BR tomados (total)": str(sum(x.dentro.saltos_br_tomados for x in validos)),
            "Lecturas / escrituras de datos (total)":
                f"{sum(x.dentro.lecturas_datos for x in validos)} / "
                f"{sum(x.dentro.escrituras_datos for x in validos)}",
            "Por mnemónico (total)": ", ".join(f"{k} {v}" for k, v in sorted(mnem.items())),
        }
    for clave in datos["LC-3"]:
        out.append(f"| {clave} | {datos['LC-3'][clave]} | {datos['nativa'][clave]} |")
    difs = sorted({r["LC-3"].dentro.instrucciones - r["nativa"].dentro.instrucciones
                   for _, _, r in filas if r["LC-3"].valido and r["nativa"].valido})
    out.append(f"| Diferencia LC-3 − nativa por llamada (valores distintos) | "
               f"{', '.join(map(str, difs))} | |")
    return "\n".join(out)


def informe(detalle=False):
    filas = medir_todo()
    coleccion = filas[:len(COLECCION)]
    partes = [
        "## E4a: multiplicación 16 x 16 -> 32 con signo, nivel 1 "
        "(ventana: la llamada a MUL, retorno incluido)",
        f"Ejecuciones por ISA: {len(filas)} = {len(COLECCION)} de la colección + "
        f"{len(PARES_BORDE)} pares de borde + {len(ALEATORIOS)} aleatorios (semilla {SEMILLA}).",
        "### Resumen de las ejecuciones",
        resumen(filas),
        "### Colección",
        tabla_casos(coleccion),
    ]
    if detalle:
        partes += ["### Todas las ejecuciones", tabla_casos(filas)]
    return "\n\n".join(partes)


if __name__ == "__main__":
    print(informe(detalle="--detalle" in sys.argv[1:]))
