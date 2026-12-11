"""
multiplicacion_n2.py - E4b: multiplicación 16 x 16 -> 32 con signo, N2-b (solo ISA nativa).

Ejecutar desde la raíz del proyecto (imprime las tablas; no escribe archivos):

    python3 -B -m benchmark_comparativo.multiplicacion_n2            # resumen por grupos
    python3 -B -m benchmark_comparativo.multiplicacion_n2 --detalle  # además, cada ejecución

N2-b es el algoritmo de registro de producto desplazado a la derecha
(programas/nativo/multiplicacion_n2b.asm). Mismo contrato que E4a. No tiene versión LC-3.

Este módulo NO modifica E4a: toma de benchmark_comparativo.multiplicacion los casos, el
oráculo y la medición de N1, que se usan como referencia.

Comparaciones (nivel 2: implementaciones prácticas, NO el mismo algoritmo)
--------------------------------------------------------------------------
  1. E4a LC-3 N1      suma y desplazamiento a la izquierda, MSB primero
  2. E4a nativa N1    el mismo algoritmo que 1, con instrucciones nativas
  3. E4b nativa N2-b  producto desplazado a la derecha; usa SHR

Modelo de costos de N2-b (contado por caminos en el fuente, sin ejecutar Assembly)
-----------------------------------------------------------------------------------
  total = 140 + 3*(entradas negativas) + (bits en 1 de |B|) + negación
  140 = prólogo 9 + 16 vueltas * 8 + epílogo 3;
  negación = 0 si los signos coinciden; si no, 4 (+1 si LO queda en 0 al negar).
"""

import os
import sys
from dataclasses import dataclass

from benchmark_comparativo import multiplicacion as e4a
from benchmark_comparativo.medicion import VentanaLlamada, construir_nativo, medir_nativo

AQUI = os.path.dirname(os.path.abspath(__file__))
RUTINA = os.path.join(AQUI, "programas", "nativo", "multiplicacion_n2b.asm")
ENTRADA = "MUL"
SUMA = "MUL_SUMA"                    # la instrucción HI <- HI + |A|
RETORNO = e4a.RETORNO
M16 = 0xFFFF

# Grupos de entradas. Los tres primeros son exactamente los de E4a.
CHICOS_VALORES = (-32, -17, -8, -3, -1, 0, 1, 2, 5, 9, 16, 31)
CHICOS = tuple((a, b) for a in CHICOS_VALORES for b in CHICOS_VALORES)
GRUPOS = (
    ("Colección", e4a.COLECCION),
    ("Pares de borde", e4a.PARES_BORDE),
    (f"Aleatorios de rango completo (semilla {e4a.SEMILLA})", e4a.ALEATORIOS),
    ("Operandos chicos (|x| <= 32)", CHICOS),
)
E4A_664 = e4a.TODOS
REFERENCIAS = ("E4a LC-3 N1", "E4a nativa N1", "E4b nativa N2-b")


# ======================================================================
# Modelo de costos
# ======================================================================
def costo_modelo(a, b):
    e4a.validar(a, b)
    costo = 140 + 3 * ((a < 0) + (b < 0)) + bin(abs(b) & M16).count("1")
    if (a < 0) != (b < 0):
        lo = (a * b) & M16                   # LO después de negar = LO del producto
        costo += 4 + (1 if lo == 0 else 0)
    return costo


# ======================================================================
# Fuente en memoria (el mismo driver que E4a, con la rutina N2-b)
# ======================================================================
def rutina():
    with open(RUTINA, encoding="utf-8") as handle:
        return handle.read()


def fuente(a, b):
    e4a.validar(a, b)
    valores = [a & M16, b & M16] + [e4a.DESTRUIBLES[r] for r in range(2, 6)] + [e4a.CENTINELA_R6]
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * r}" for r in range(7))     # R6 se carga último
    datos = "\n".join(f"    .FILL x{v:04X}" for v in valores)
    return (f".ORIG x3000\n    LEA R6, MUL_DRV_DATOS\n{cargas}\n    JSR MUL\n"
            f"{RETORNO}:\n    ADD R2, R7, #0\n    HALT\nMUL_DRV_DATOS:\n{datos}\n"
            f"{rutina()}\n.END\n")


def estaticas():
    from assembler.parser import Instruction, parse_program
    programa = parse_program(".ORIG x3000\n" + rutina() + "\n.END\n")
    return sum(isinstance(l.statement, Instruction) for l in programa.lines)


# ======================================================================
# Medición
# ======================================================================
@dataclass
class Resultado:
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


def medir(a, b, max_pasos=100_000):
    """Ejecuta N2-b con el ensamblador y el simulador nativos y valida el contrato."""
    programa = construir_nativo(fuente(a, b))
    m = medir_nativo(programa, VentanaLlamada(programa.direccion(ENTRADA)), max_pasos=max_pasos)
    esperado = e4a.oraculo(a, b)
    obtenido = (m.registros[0], m.registros[1])
    motivos = []
    if m.estado != "HALTED":
        motivos.append(f"terminó en {m.estado} ({m.error})")
    if obtenido[0] != esperado[0]:
        motivos.append(f"HI = x{obtenido[0]:04X}, esperado x{esperado[0]:04X}")
    if obtenido[1] != esperado[1]:
        motivos.append(f"LO = x{obtenido[1]:04X}, esperado x{esperado[1]:04X}")
    if e4a.como_entero(*obtenido) != a * b:
        motivos.append(f"HI:LO con signo = {e4a.como_entero(*obtenido)}, esperado {a * b}")
    if m.registros[6] != e4a.CENTINELA_R6:
        motivos.append(f"R6 = x{m.registros[6]:04X}, no se conservó")
    if m.registros[2] != programa.direccion(RETORNO):
        motivos.append(f"R7 al volver (copiado en R2) = x{m.registros[2]:04X}, "
                       f"esperado x{programa.direccion(RETORNO):04X}")
    if m.llamadas != 1:
        motivos.append(f"{m.llamadas} llamadas medidas")
    if m.dentro.lecturas_datos or m.dentro.escrituras_datos:
        motivos.append("la rutina accedió a memoria de datos")
    if dict(m.fuera.por_mnemonico) != e4a.DRIVER["nativa"]:
        motivos.append(f"fuera de la ventana: {dict(m.fuera.por_mnemonico)}")
    return Resultado(a, b, esperado, obtenido, not motivos, "; ".join(motivos),
                     costo_modelo(a, b), m)


def medir_referencias(casos):
    """{caso: {referencia: Resultado}} para las tres referencias (N1 se mide con E4a)."""
    salida = {}
    for a, b in casos:
        n1_lc3, n1_nat, n2b = e4a.medir("LC-3", a, b), e4a.medir("nativa", a, b), medir(a, b)
        salida[(a, b)] = {
            REFERENCIAS[0]: n1_lc3, REFERENCIAS[1]: n1_nat, REFERENCIAS[2]: n2b,
        }
    return salida


# ======================================================================
# Tablas
# ======================================================================
def _estadisticas(resultados):
    validos = [r for r in resultados if r.valido]
    instr = [r.dentro.instrucciones for r in validos]
    if not instr:
        return f"0/{len(resultados)} válidas", "—", "—", "—", "—"
    return (f"{len(validos)}/{len(resultados)}", str(min(instr)), str(max(instr)),
            str(sum(instr)), f"{sum(instr) / len(instr):.1f}")


def tabla_grupos(medidos):
    out = ["| Grupo | Referencia | Válidas | Mín | Máx | Total | Media |",
           "|---|---|---:|---:|---:|---:|---:|"]
    for nombre, casos in GRUPOS:
        for ref in REFERENCIAS:
            v, mn, mx, tot, med = _estadisticas([medidos[c][ref] for c in casos])
            out.append(f"| {nombre} | {ref} | {v} | {mn} | {mx} | {tot} | {med} |")
    return "\n".join(out)


def tabla_diferencias(medidos):
    out = ["| Grupo | N2-b − N1 nativa (total) | % | N2-b − N1 LC-3 (total) | % |",
           "|---|---:|---:|---:|---:|"]
    for nombre, casos in GRUPOS:
        filas = [medidos[c] for c in casos]
        if not all(f[r].valido for f in filas for r in REFERENCIAS):
            out.append(f"| {nombre} | — (hay filas no válidas) | | | |")
            continue
        tot = {r: sum(f[r].dentro.instrucciones for f in filas) for r in REFERENCIAS}
        d_nat = tot[REFERENCIAS[2]] - tot[REFERENCIAS[1]]
        d_lc3 = tot[REFERENCIAS[2]] - tot[REFERENCIAS[0]]
        out.append(f"| {nombre} | {d_nat} | {100 * d_nat / tot[REFERENCIAS[1]]:.1f} % | "
                   f"{d_lc3} | {100 * d_lc3 / tot[REFERENCIAS[0]]:.1f} % |")
    return "\n".join(out)


def tabla_resumen_n2b(medidos):
    rs = [medidos[c][REFERENCIAS[2]] for c in E4A_664]
    validos = [r for r in rs if r.valido]
    mnem = {}
    for r in validos:
        for k, v in r.dentro.por_mnemonico.items():
            mnem[k] = mnem.get(k, 0) + v
    instr = [r.dentro.instrucciones for r in validos]
    filas = [
        ("Ejecuciones válidas (664 de E4a)", f"{len(validos)}/{len(rs)}"),
        ("Coinciden con el modelo de costos", f"{sum(r.dentro.instrucciones == r.modelo for r in validos)}/{len(validos)}"),
        ("Instrucciones estáticas (parser)", str(estaticas())),
        ("Dinámicas: mín / máx / total", f"{min(instr)} / {max(instr)} / {sum(instr)}"),
        ("BR ejecutados / tomados (total)",
         f"{sum(r.dentro.saltos_br for r in validos)} / {sum(r.dentro.saltos_br_tomados for r in validos)}"),
        ("Lecturas / escrituras de datos (total)",
         f"{sum(r.dentro.lecturas_datos for r in validos)} / {sum(r.dentro.escrituras_datos for r in validos)}"),
        ("Por mnemónico (total)", ", ".join(f"{k} {v}" for k, v in sorted(mnem.items()))),
    ]
    return "\n".join(["| Métrica (E4b nativa N2-b) | Valor |", "|---|---|"] +
                     [f"| {k} | {v} |" for k, v in filas])


def tabla_casos(medidos, casos):
    out = ["| A | B | Esperado HI:LO | N2-b HI:LO | N2-b | Modelo | N1 nativa | N1 LC-3 |",
           "|---:|---:|---|---|---:|---:|---:|---:|"]
    for a, b in casos:
        f = medidos[(a, b)]
        n2 = f[REFERENCIAS[2]]
        hl = (f"x{n2.obtenido[0]:04X}:x{n2.obtenido[1]:04X}" if n2.valido else f"ERROR: {n2.motivo}")
        celdas = [str(f[r].dentro.instrucciones) if f[r].valido else "ERROR" for r in REFERENCIAS]
        out.append(f"| {a} | {b} | x{n2.esperado[0]:04X}:x{n2.esperado[1]:04X} | {hl} | "
                   f"{celdas[2]} | {n2.modelo} | {celdas[1]} | {celdas[0]} |")
    return "\n".join(out)


def informe(detalle=False):
    casos = list(dict.fromkeys(E4A_664 + CHICOS))
    medidos = medir_referencias(casos)
    partes = [
        "## E4b: multiplicación 16 x 16 -> 32, N2-b (producto desplazado a la derecha), nativa",
        "Ventana: la llamada a MUL, retorno incluido. Cantidades de instrucciones, no tiempo "
        "ni ciclos. N1 y N2-b son algoritmos distintos: es una comparación de implementaciones "
        "(nivel 2), no del mismo algoritmo.",
        "### N2-b sobre las 664 entradas de E4a",
        tabla_resumen_n2b(medidos),
        "### Instrucciones dinámicas por grupo",
        tabla_grupos(medidos),
        "### Diferencias por grupo (negativo = N2-b ejecuta menos)",
        tabla_diferencias(medidos),
        "### Colección",
        tabla_casos(medidos, e4a.COLECCION),
    ]
    if detalle:
        partes += ["### Todas las ejecuciones", tabla_casos(medidos, casos)]
    return "\n\n".join(partes)


if __name__ == "__main__":
    print(informe(detalle="--detalle" in sys.argv[1:]))
