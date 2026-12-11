"""
desplazamientos.py - E3: SHL, SHR y SAR de 16 bits en LC-3 y en la ISA nativa.

Ejecutar desde la raíz del proyecto (imprime las tablas; no escribe archivos):

    python3 -B -m benchmark_comparativo.desplazamientos            # resumen
    python3 -B -m benchmark_comparativo.desplazamientos --detalle  # además, cada caso

Contrato común
--------------
  SHL(A,n) = (A << n) & xFFFF           entran ceros por la derecha
  SHR(A,n) = A >> n                     entran ceros por la izquierda
  SAR(A,n) = signo(A) >> n & xFFFF      se replica el bit 15
  A es una palabra de 16 bits (0..xFFFF) y n está en 0..15. Fuera de rango: ValueError en
  validar(), antes de generar o ensamblar ningún programa.
  Entrada R0 = A (y R1 = n en la modalidad variable); salida R0. Se pueden destruir R1-R3;
  R4-R7 se preservan (el driver pone centinelas en R4-R6 y se comprueban).

Modalidades
-----------
  fija      n se conoce al ensamblar. La operación es una SECUENCIA EN LÍNEA entre las
            etiquetas DSP_INI y DSP_FIN del driver; se mide con VentanaRangos([DSP_INI,
            DSP_FIN)). Las secuencias las genera este módulo (secuencia_fija_lc3 y
            secuencia_fija_nativa), porque dependen de n:
              nativa  una instrucción (SHL/SHR/SAR R0,R0,#n); nada si n = 0.
              LC-3    SHL: n veces ADD R0,R0,R0.
                      SHR: ADD R0,R0,#0 y 16-n rotaciones a la izquierda (3 instrucciones
                           cada una: BRn y ADD R0,R0,R0, más BRnzp o ADD #1), luego AND
                           con la máscara de los 16-n bits bajos (LD + AND, o AND con
                           inmediato si la máscara es <= 15).
                      SAR: SHR sobre NOT A si A < 0, y NOT del resultado.
                      Nada si n = 0.
  variable  n llega en R1. Rutinas SHLV, SHRV, SARV de programas/<isa>/
            desplazamientos_variable.asm, medidas con VentanaLlamada.

Validez: una fila solo se compara si terminó en HALT, R0 coincide con el oráculo y R4-R6
conservan sus centinelas (y, en la modalidad variable, hubo exactamente una llamada).
"""

import os
import sys
from dataclasses import dataclass
from typing import Optional

from benchmark_comparativo.medicion import (
    Contadores, VentanaLlamada, VentanaRangos, construir_lc3, construir_nativo,
    medir_lc3, medir_nativo,
)

AQUI = os.path.dirname(os.path.abspath(__file__))
RUTINAS = {
    "LC-3": os.path.join(AQUI, "programas", "lc3", "desplazamientos_variable.asm"),
    "nativa": os.path.join(AQUI, "programas", "nativo", "desplazamientos_variable.asm"),
}
ISAS = ("LC-3", "nativa")
MODOS = ("fija", "variable")
OPERACIONES = ("SHL", "SHR", "SAR")
CANTIDADES = (0, 1, 4, 8, 15)
VALORES = (0x0000, 0x0001, 0x0003, 0x7FFF, 0x8000, 0x8001, 0xFFFF, 0x1234, 0xABCD)
ENTRADAS = {"SHL": "SHLV", "SHR": "SHRV", "SAR": "SARV"}

# Colección única de casos: (operación, A, n). Se usa para las dos ISA y las dos modalidades.
CASOS = tuple((op, a, n) for op in OPERACIONES for n in CANTIDADES for a in VALORES)

# R1-R3 pueden destruirse (se cargan con un valor cualquiera); R4-R6 deben preservarse.
DESTRUIBLES = {1: 0x1B1B, 2: 0x2C2C, 3: 0x3D3D}
CENTINELAS = {4: 0x4E4E, 5: 0x5F5F, 6: 0x6A6A}


# ======================================================================
# Oráculo y validación
# ======================================================================
def oraculo(op, a, n):
    """Resultado esperado, calculado en Python sin usar los programas."""
    validar(op, a, n)
    if op == "SHL":
        return (a << n) & 0xFFFF
    if op == "SHR":
        return (a & 0xFFFF) >> n
    con_signo = a - 0x10000 if a & 0x8000 else a
    return (con_signo >> n) & 0xFFFF            # >> de Python es aritmético


def validar(op, a, n):
    """Rechaza (ValueError) operaciones desconocidas, A fuera de 16 bits o n fuera de 0..15."""
    if op not in OPERACIONES:
        raise ValueError(f"operación desconocida: {op!r}")
    if not (isinstance(a, int) and 0 <= a <= 0xFFFF):
        raise ValueError(f"A = {a!r} no es una palabra de 16 bits (0..xFFFF)")
    if not (isinstance(n, int) and 0 <= n <= 15):
        raise ValueError(f"cantidad de desplazamiento fuera de rango: {n!r} (debe ser 0..15)")


# ======================================================================
# Secuencias de cantidad fija
# ======================================================================
def _mascara_lc3(n, registro):
    """AND con la máscara de los 16-n bits bajos: inmediato si cabe en imm5, si no LD + AND."""
    mascara = (1 << (16 - n)) - 1
    if mascara <= 15:
        return [f"        AND R0, R0, #{mascara}"], []
    return ([f"        LD {registro}, DSP_MASCARA", f"        AND R0, R0, {registro}"],
            [f"DSP_MASCARA .FILL x{mascara:04X}"])


def _rotaciones_lc3(r):
    """r rotaciones a la izquierda de R0 (las banderas deben reflejar R0 al entrar)."""
    lineas = []
    for k in range(1, r + 1):
        lineas += [f"        BRn DSP_U{k}",
                   "        ADD R0, R0, R0",
                   f"        BRnzp DSP_S{k}",
                   f"DSP_U{k} ADD R0, R0, R0",
                   "        ADD R0, R0, #1",
                   f"DSP_S{k}"]
    return lineas


def secuencia_fija_lc3(op, n):
    """(código, datos) LC-3 que deja op(R0, n) en R0. Código vacío si n = 0."""
    validar(op, 0, n)
    if n == 0:
        return "", ""
    if op == "SHL":
        return "\n".join(["        ADD R0, R0, R0"] * n), ""
    r = 16 - n
    if op == "SHR":
        mascara, datos = _mascara_lc3(n, "R1")
        codigo = ["        ADD R0, R0, #0"] + _rotaciones_lc3(r) + mascara
    else:                                                    # SAR
        mascara, datos = _mascara_lc3(n, "R2")
        codigo = (["        ADD R1, R0, #0", "        BRzp DSP_POS", "        NOT R0, R0",
                   "DSP_POS"] + _rotaciones_lc3(r) + mascara +
                  ["        ADD R1, R1, #0", "        BRzp DSP_FIN", "        NOT R0, R0"])
    return "\n".join(codigo), "\n".join(datos)


def secuencia_fija_nativa(op, n):
    """(código, datos) nativo: una instrucción, o nada si n = 0."""
    validar(op, 0, n)
    return ("" if n == 0 else f"    {op} R0, R0, #{n}"), ""


# ======================================================================
# Programas completos (driver + operación), en memoria
# ======================================================================
def _registros_iniciales(a, n=None):
    valores = {0: a, **DESTRUIBLES, **CENTINELAS}
    if n is not None:
        valores[1] = n
    return [valores[r] for r in range(7)]


def _driver_lc3(valores, cuerpo, datos):
    cargas = "\n".join(f"        LD R{r}, DSP_DRV_R{r}" for r in range(7))
    palabras = "\n".join(f"DSP_DRV_R{r} .FILL x{v:04X}" for r, v in enumerate(valores))
    return f"        .ORIG x3000\n{cargas}\n{cuerpo}\n{palabras}\n{datos}\n        .END\n"


def _driver_nativo(valores, cuerpo, datos):
    cargas = "\n".join(f"    LDW R{r}, R6, #{2 * r}" for r in range(7))   # R6 se carga último
    palabras = "\n".join(f"    .FILL x{v:04X}" for v in valores)
    return (f".ORIG x3000\n    LEA R6, DSP_DRV_DATOS\n{cargas}\n{cuerpo}\n"
            f"DSP_DRV_DATOS:\n{palabras}\n{datos}\n.END\n")


def fuente_fija(isa, op, a, n):
    validar(op, a, n)
    valores = _registros_iniciales(a)
    if isa == "LC-3":
        codigo, datos = secuencia_fija_lc3(op, n)
        return _driver_lc3(valores, f"DSP_INI\n{codigo}\nDSP_FIN HALT", datos)
    codigo, datos = secuencia_fija_nativa(op, n)
    return _driver_nativo(valores, f"DSP_INI:\n{codigo}\nDSP_FIN:\n    HALT", datos)


def _leer(ruta):
    with open(ruta, encoding="utf-8") as handle:
        return handle.read()


def rutinas(isa):
    return _leer(RUTINAS[isa])


def fuente_variable(isa, op, a, n):
    validar(op, a, n)
    valores = _registros_iniciales(a, n)
    if isa == "LC-3":
        return _driver_lc3(valores, f"        JSR {ENTRADAS[op]}\n        HALT", rutinas(isa))
    return _driver_nativo(valores, f"    JSR {ENTRADAS[op]}\n    HALT", rutinas(isa))


def fuente(modo, isa, op, a, n):
    return (fuente_fija if modo == "fija" else fuente_variable)(isa, op, a, n)


def construir(isa, texto):
    return construir_lc3(texto) if isa == "LC-3" else construir_nativo(texto)


# ======================================================================
# Instrucciones estáticas (parsers de cada ISA; sin directivas, etiquetas ni datos)
# ======================================================================
def _sentencias(isa, texto):
    """Líneas (etiqueta, sentencia) de un texto envuelto en .ORIG/.END."""
    texto = ".ORIG x3000\n" + texto + "\n.END\n"
    if isa == "LC-3":
        from lc3.assembler.lexer import lex
        from lc3.assembler.parser import Instruction, parse
        lineas, diag_lex = lex(texto)
        programa, diag_parse = parse(lineas)
        errores = [d for d in tuple(diag_lex) + tuple(diag_parse) if d.severity.name == "ERROR"]
        if errores:
            raise ValueError(f"texto LC-3 no analizable: {errores}")
    else:
        from assembler.parser import Instruction, parse_program
        programa = parse_program(texto)
    return [(l.label, isinstance(l.statement, Instruction)) for l in programa.lines]


def estaticas_fija(isa, op, n):
    """Instrucciones de la secuencia fija (el driver y su HALT no cuentan)."""
    codigo, _ = (secuencia_fija_lc3 if isa == "LC-3" else secuencia_fija_nativa)(op, n)
    return sum(es for _, es in _sentencias(isa, codigo)) if codigo else 0


def estaticas_variable(isa, op):
    """Instrucciones de la rutina ENTRADAS[op] (hasta la etiqueta de la rutina siguiente)."""
    actual, cuenta = None, {e: 0 for e in ENTRADAS.values()}
    for etiqueta, es_instruccion in _sentencias(isa, rutinas(isa)):
        if etiqueta in cuenta:
            actual = etiqueta
        if es_instruccion and actual is not None:
            cuenta[actual] += 1
    return cuenta[ENTRADAS[op]]


def estaticas(modo, isa, op, n):
    return estaticas_fija(isa, op, n) if modo == "fija" else estaticas_variable(isa, op)


# ======================================================================
# Medición
# ======================================================================
@dataclass
class Resultado:
    modo: str
    isa: str
    op: str
    a: int
    n: int
    esperado: int
    obtenido: Optional[int]
    estado: str
    valido: bool
    motivo: str
    dentro: Contadores           # instrucciones de la operación medida
    fuera: Contadores            # driver
    medicion: object


def medir(modo, isa, op, a, n, max_pasos=100_000):
    """Mide un caso. Fija: VentanaRangos([DSP_INI, DSP_FIN)); variable: VentanaLlamada."""
    texto = fuente(modo, isa, op, a, n)
    programa = construir(isa, texto)
    medir_isa = medir_lc3 if isa == "LC-3" else medir_nativo
    llamadas_esperadas = None
    if modo == "fija":
        inicio, fin = programa.direccion("DSP_INI"), programa.direccion("DSP_FIN")
        if inicio == fin:                       # n = 0: no hay instrucciones que medir
            m = medir_isa(programa, None, max_pasos=max_pasos)
            dentro, fuera = Contadores(), m.total
        else:
            m = medir_isa(programa, VentanaRangos(((inicio, fin),)), max_pasos=max_pasos)
            dentro, fuera = m.dentro, m.fuera
    else:
        m = medir_isa(programa, VentanaLlamada(programa.direccion(ENTRADAS[op])),
                      max_pasos=max_pasos)
        dentro, fuera, llamadas_esperadas = m.dentro, m.fuera, 1
    esperado = oraculo(op, a, n)
    motivos = []
    if m.estado != "HALTED":
        motivos.append(f"terminó en {m.estado} ({m.error})")
    if m.registros[0] != esperado:
        motivos.append(f"R0 = x{m.registros[0]:04X}, esperado x{esperado:04X}")
    for registro, centinela in CENTINELAS.items():
        if m.registros[registro] != centinela:
            motivos.append(f"R{registro} no se preservó")
    if llamadas_esperadas is not None and m.llamadas != llamadas_esperadas:
        motivos.append(f"{m.llamadas} llamadas medidas")
    return Resultado(modo, isa, op, a, n, esperado, m.registros[0], m.estado, not motivos,
                     "; ".join(motivos), dentro, fuera, m)


def medir_todo():
    """{(modo, op, a, n): {isa: Resultado}} para todos los casos, modalidades e ISA."""
    return {(modo, op, a, n): {isa: medir(modo, isa, op, a, n) for isa in ISAS}
            for modo in MODOS for op, a, n in CASOS}


# ======================================================================
# Tablas
# ======================================================================
def _rango(valores):
    lo, hi = min(valores), max(valores)
    return str(lo) if lo == hi else f"{lo}–{hi}"


def tabla_resumen(resultados, modo):
    """Una fila por (operación, n): instrucciones mín–máx sobre los 9 valores de A."""
    out = [f"| Op | n | Casos válidos LC-3 / nativa | Instrucciones LC-3 | Instrucciones nativas "
           f"| Estáticas LC-3 | Estáticas nativas | BR LC-3 (ejec. / tomados) | "
           f"BR nativa (ejec. / tomados) | Lecturas / escrituras LC-3 |",
           "|---|---:|---|---:|---:|---:|---:|---|---|---|"]
    for op in OPERACIONES:
        for n in CANTIDADES:
            filas = [resultados[(modo, op, a, n)] for a in VALORES]
            ok = {isa: sum(f[isa].valido for f in filas) for isa in ISAS}
            todos = all(f[isa].valido for f in filas for isa in ISAS)
            def col(isa, campo):
                if not todos:
                    return "ERROR"
                return _rango([getattr(f[isa].dentro, campo) for f in filas])
            br = {isa: (f"{col(isa, 'saltos_br')} / {col(isa, 'saltos_br_tomados')}"
                        if todos else "ERROR") for isa in ISAS}
            mem = (f"{col('LC-3', 'lecturas_datos')} / {col('LC-3', 'escrituras_datos')}"
                   if todos else "ERROR")
            out.append(f"| {op} | {n} | {ok['LC-3']}/{len(filas)} / {ok['nativa']}/{len(filas)} | "
                       f"{col('LC-3', 'instrucciones')} | {col('nativa', 'instrucciones')} | "
                       f"{estaticas(modo, 'LC-3', op, n)} | {estaticas(modo, 'nativa', op, n)} | "
                       f"{br['LC-3']} | {br['nativa']} | {mem} |")
    return "\n".join(out)


def tabla_detalle(resultados, modo):
    out = ["| Op | A | n | Esperado | LC-3 | Instr. LC-3 | Nativa | Instr. nativas | "
           "Por mnemónico LC-3 | Por mnemónico nativa |",
           "|---|---|---:|---|---|---:|---|---:|---|---|"]
    for op, a, n in CASOS:
        f = resultados[(modo, op, a, n)]
        celdas = []
        for isa in ISAS:
            r = f[isa]
            if r.valido:
                celdas += [f"x{r.obtenido:04X}", str(r.dentro.instrucciones)]
            else:
                celdas += ["ERROR", r.motivo]
        mnem = [", ".join(f"{k} {v}" for k, v in sorted(f[isa].dentro.por_mnemonico.items()))
                or "—" for isa in ISAS]
        out.append(f"| {op} | x{a:04X} | {n} | x{oraculo(op, a, n):04X} | {celdas[0]} | "
                   f"{celdas[1]} | {celdas[2]} | {celdas[3]} | {mnem[0]} | {mnem[1]} |")
    return "\n".join(out)


def informe(detalle=False):
    resultados = medir_todo()
    validos = {isa: sum(f[isa].valido for f in resultados.values()) for isa in ISAS}
    partes = [
        "## E3: desplazamientos de 16 bits (SHL, SHR, SAR)",
        f"Casos: {len(CASOS)} por modalidad ({len(OPERACIONES)} operaciones × "
        f"{len(CANTIDADES)} cantidades × {len(VALORES)} valores). Válidos: LC-3 "
        f"{validos['LC-3']}/{len(resultados)}, nativa {validos['nativa']}/{len(resultados)}.",
        "Instrucciones = instrucciones dentro de la ventana (mín–máx sobre los 9 valores de A).",
        "### Cantidad fija (secuencia en línea, VentanaRangos [DSP_INI, DSP_FIN))",
        tabla_resumen(resultados, "fija"),
        "La nativa no hace lecturas ni escrituras de datos en ninguna fila.",
        "### Cantidad variable (rutina SHLV/SHRV/SARV, VentanaLlamada)",
        tabla_resumen(resultados, "variable"),
        "La nativa no hace lecturas ni escrituras de datos en ninguna fila.",
    ]
    if detalle:
        partes += ["### Detalle: cantidad fija", tabla_detalle(resultados, "fija"),
                   "### Detalle: cantidad variable", tabla_detalle(resultados, "variable")]
    return "\n\n".join(partes)


if __name__ == "__main__":
    print(informe(detalle="--detalle" in sys.argv[1:]))
