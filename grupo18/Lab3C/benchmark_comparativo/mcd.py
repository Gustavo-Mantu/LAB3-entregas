"""
mcd.py - E2: MCD por restas sucesivas en LC-3 y en la ISA nativa (benchmark comparativo).

Ejecutar desde la raíz del proyecto (imprime las tablas; no escribe archivos):

    python3 -B -m benchmark_comparativo.mcd

Qué hace
--------
- Define los casos UNA sola vez (CASOS) y un oráculo Python independiente (oraculo_mcd).
- Genera en memoria un driver por ISA a partir del MISMO caso: carga A en R0, B en R1 y
  centinelas en R2-R6, llama a MCD con JSR y termina con HALT. Le agrega la rutina de
  programas/<isa>/mcd_resta.asm y .END.
- Mide con medicion.VentanaLlamada(MCD): desde la primera instrucción de MCD hasta su
  retorno, incluido. El driver (cargas, JSR y HALT) queda fuera.
- Acepta los contadores de una fila solo si la ejecución terminó en HALT, R0 coincide con
  el oráculo y R2-R6 conservan sus centinelas. Si no, la fila se marca ERROR.

Instrucciones estáticas: se cuentan las sentencias `Instruction` de la rutina con el parser
de cada ISA (lc3.assembler.lexer.lex + lc3.assembler.parser.parse; assembler.parser.
parse_program). No cuentan directivas, etiquetas ni datos.
"""

import math
import os
from dataclasses import dataclass
from typing import Dict, Optional

from benchmark_comparativo.medicion import (
    VentanaLlamada, construir_lc3, construir_nativo, medir_lc3, medir_nativo,
)

AQUI = os.path.dirname(os.path.abspath(__file__))
RUTINA_LC3 = os.path.join(AQUI, "programas", "lc3", "mcd_resta.asm")
RUTINA_NATIVA = os.path.join(AQUI, "programas", "nativo", "mcd_resta.asm")
ENTRADA = "MCD"

# Casos compartidos: (A, B). -32768 queda fuera del dominio (su valor absoluto no existe
# en 16 bits con signo).
CASOS = (
    (48, 18),
    (-48, 18),
    (0, -7),
    (1071, 462),
    (9, 0),
    (-35, -14),
)

# Centinelas para R2-R6: el contrato dice que se preservan.
CENTINELAS = {2: 0x2C2C, 3: 0x3D3D, 4: 0x4E4E, 5: 0x5F5F, 6: 0x6A6A}


# ======================================================================
# Oráculo
# ======================================================================
def oraculo_mcd(a, b):
    """MCD(|a|, |b|) con math.gcd: independiente de los dos programas Assembly."""
    return math.gcd(abs(a), abs(b))


def restas_esperadas(a, b):
    """Cantidad de restas que hace Euclides por restas con |a|, |b| (0 si alguno es 0)."""
    a, b = abs(a), abs(b)
    if a == 0 or b == 0:
        return 0
    restas = 0
    while a != b:
        if a > b:
            a -= b
        else:
            b -= a
        restas += 1
    return restas


def _validar_caso(a, b):
    for valor in (a, b):
        if not -32767 <= valor <= 32767:
            raise ValueError(f"{valor} está fuera del dominio del contrato [-32767, 32767]")


# ======================================================================
# Fuentes en memoria
# ======================================================================
def _leer(ruta):
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


def rutina_lc3():
    return _leer(RUTINA_LC3)


def rutina_nativa():
    return _leer(RUTINA_NATIVA)


def fuente_lc3(a, b):
    """Driver LC-3 + rutina. Driver: 7 LD, JSR, HALT (9 instrucciones)."""
    _validar_caso(a, b)
    cargas = "\n".join(f"        LD R{r}, MCD_DRV_R{r}" for r in range(7))
    datos = "\n".join(f"MCD_DRV_R{r} .FILL #{v}" for r, v in
                      [(0, a), (1, b)] + [(r, CENTINELAS[r]) for r in range(2, 7)])
    return (f"        .ORIG x3000\n{cargas}\n        JSR MCD\n        HALT\n{datos}\n"
            f"{rutina_lc3()}\n        .END\n")


def fuente_nativa(a, b):
    """Driver nativo + rutina. Driver: LEA, 7 LDW, JSR, HALT (10 instrucciones)."""
    _validar_caso(a, b)
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * r}" for r in range(7))   # R6 se carga último
    datos = "\n".join(f"    .FILL #{v}" for v in [a, b] + [CENTINELAS[r] for r in range(2, 7)])
    return (f".ORIG x3000\n    LEA R6, MCD_DRV_DATOS\n{cargas}\n    JSR MCD\n    HALT\n"
            f"MCD_DRV_DATOS:\n{datos}\n{rutina_nativa()}\n.END\n")


# ======================================================================
# Instrucciones estáticas
# ======================================================================
def estaticas_lc3(texto_rutina=None):
    """Instrucciones reales de la rutina LC-3, según lc3.assembler.parser."""
    from lc3.assembler.lexer import lex
    from lc3.assembler.parser import Instruction, parse
    texto = ".ORIG x3000\n" + (texto_rutina or rutina_lc3()) + "\n.END\n"
    lineas, diag_lex = lex(texto)
    programa, diag_parse = parse(lineas)
    errores = [d for d in tuple(diag_lex) + tuple(diag_parse) if d.severity.name == "ERROR"]
    if errores:
        raise ValueError(f"la rutina LC-3 no se pudo analizar: {errores}")
    return sum(isinstance(linea.statement, Instruction) for linea in programa.lines)


def estaticas_nativa(texto_rutina=None):
    """Instrucciones reales de la rutina nativa, según assembler.parser."""
    from assembler.parser import Instruction, parse_program
    texto = ".ORIG x3000\n" + (texto_rutina or rutina_nativa()) + "\n.END\n"
    programa = parse_program(texto)
    return sum(isinstance(linea.statement, Instruction) for linea in programa.lines)


# ======================================================================
# Medición de un caso
# ======================================================================
@dataclass
class ResultadoISA:
    arquitectura: str
    esperado: int
    obtenido: Optional[int]
    estado: str
    valido: bool
    motivo: str                     # por qué no es válido ("" si lo es)
    medicion: object                # benchmark_comparativo.medicion.Medicion


def _evaluar(arquitectura, medicion, esperado):
    motivos = []
    if medicion.estado != "HALTED":
        motivos.append(f"terminó en {medicion.estado} ({medicion.error})")
    obtenido = medicion.registros[0]
    if obtenido != esperado:
        motivos.append(f"R0 = {obtenido}, esperado {esperado}")
    for registro, centinela in CENTINELAS.items():
        if medicion.registros[registro] != centinela:
            motivos.append(f"R{registro} no se preservó")
    if medicion.llamadas != 1:
        motivos.append(f"{medicion.llamadas} llamadas medidas (se esperaba 1)")
    return ResultadoISA(arquitectura, esperado, obtenido, medicion.estado, not motivos,
                        "; ".join(motivos), medicion)


def medir_caso_lc3(a, b, max_pasos=2_000_000):
    programa = construir_lc3(fuente_lc3(a, b))
    m = medir_lc3(programa, VentanaLlamada(programa.direccion(ENTRADA)), max_pasos=max_pasos)
    return _evaluar("LC-3", m, oraculo_mcd(a, b))


def medir_caso_nativo(a, b, max_pasos=2_000_000):
    programa = construir_nativo(fuente_nativa(a, b))
    m = medir_nativo(programa, VentanaLlamada(programa.direccion(ENTRADA)), max_pasos=max_pasos)
    return _evaluar("nativa", m, oraculo_mcd(a, b))


def medir_todo():
    """[(a, b, ResultadoISA LC-3, ResultadoISA nativa)] para todos los CASOS."""
    return [(a, b, medir_caso_lc3(a, b), medir_caso_nativo(a, b)) for a, b in CASOS]


# ======================================================================
# Tablas
# ======================================================================
def _celda(resultado, campo):
    if not resultado.valido:
        return "ERROR"
    d = resultado.medicion.dentro
    return str(getattr(d, campo))


def tabla_principal(filas):
    out = ["| Caso | Esperado | Resultado LC-3 | Instrucciones LC-3 | Resultado nativo | "
           "Instrucciones nativas | Diferencia (LC-3 − nativa) |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for a, b, lc3, nat in filas:
        if lc3.valido and nat.valido:
            il, inat = lc3.medicion.dentro.instrucciones, nat.medicion.dentro.instrucciones
            dif = str(il - inat)
        else:
            dif = "— (fila no válida)"
        out.append(f"| MCD({a}, {b}) | {oraculo_mcd(a, b)} | "
                   f"{lc3.obtenido if lc3.valido else 'ERROR'} | {_celda(lc3, 'instrucciones')} | "
                   f"{nat.obtenido if nat.valido else 'ERROR'} | {_celda(nat, 'instrucciones')} | "
                   f"{dif} |")
    return "\n".join(out)


def tabla_detalle(filas):
    out = ["| Caso | ISA | Restas | BR ejecutados | BR tomados | Lecturas | Escrituras | "
           "Por mnemónico |",
           "|---|---|---:|---:|---:|---:|---:|---|"]
    for a, b, lc3, nat in filas:
        for r in (lc3, nat):
            if not r.valido:
                out.append(f"| MCD({a}, {b}) | {r.arquitectura} | ERROR: {r.motivo} | | | | | |")
                continue
            d = r.medicion.dentro
            mnem = ", ".join(f"{k} {v}" for k, v in sorted(d.por_mnemonico.items()))
            out.append(f"| MCD({a}, {b}) | {r.arquitectura} | {restas_esperadas(a, b)} | "
                       f"{d.saltos_br} | {d.saltos_br_tomados} | {d.lecturas_datos} | "
                       f"{d.escrituras_datos} | {mnem} |")
    return "\n".join(out)


def informe():
    filas = medir_todo()
    return "\n\n".join([
        "## E2: MCD por restas sucesivas (ventana: la llamada a MCD, retorno incluido)",
        tabla_principal(filas),
        "### Detalle dentro de la ventana",
        tabla_detalle(filas),
        f"Instrucciones estáticas de la rutina: LC-3 {estaticas_lc3()}, "
        f"nativa {estaticas_nativa()}.",
    ])


if __name__ == "__main__":
    print(informe())
