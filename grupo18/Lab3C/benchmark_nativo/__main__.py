"""Punto de entrada CLI para ejecutar el benchmark nativo de Lab3C.

Uso:
    python -m benchmark_nativo
    python -m benchmark_nativo --silencioso
    python -m benchmark_nativo --reconstruir
    python -m benchmark_nativo --mostrar-salida
"""

import argparse
import hashlib
import os
import sys

from benchmark_nativo import driver_auto
from simulator.loader import LoadedProgram, parse_binary, read_binary
from simulator.runner import RunStatus, run_program

_AQUI = os.path.dirname(os.path.abspath(__file__))
_RAIZ_REPO = os.path.dirname(_AQUI)
_BINARIO_POR_DEFECTO = os.path.join(_AQUI, "benchmark_auto.bin")
_CARPETA_BENCHMARK_LOCAL = os.path.join(_RAIZ_REPO, "benchmark_actual")
_OFFSET_VERBOSIDAD = 18  # Primer word de BLOQUE tras el prólogo de fuente_principal_nativo
_OFFSET_OPS = 20
_BYTES_POR_OP = 10
_NUM_OPERACIONES = 23


def _extraer_operaciones_de_binario(programa: LoadedProgram):
    """Extrae las 23 tuplas (indice, a, b) desde BLOQUE de benchmark_auto.bin."""
    fin_esperado = _OFFSET_OPS + _NUM_OPERACIONES * _BYTES_POR_OP
    if len(programa.data) < fin_esperado:
        raise ValueError("El binario del benchmark no contiene el bloque completo de 23 operaciones")
    ops = []
    for k in range(_NUM_OPERACIONES):
        base = _OFFSET_OPS + _BYTES_POR_OP * k
        ops.append(tuple(
            int.from_bytes(programa.data[base + 2 * j:base + 2 * j + 2], "little")
            for j in range(3)
        ))
    return ops


def _cargar_operaciones_reconstruccion(programa_base: LoadedProgram):
    """Obtiene (verbosidad_original, operaciones) usando bloque_real si existe o el binario."""
    carpeta = driver_auto.carpeta_benchmark()
    if carpeta is None and os.path.isfile(os.path.join(_CARPETA_BENCHMARK_LOCAL, "main_grupo27.asm")):
        carpeta = _CARPETA_BENCHMARK_LOCAL
    if carpeta is not None:
        return driver_auto.bloque_real(carpeta)
    verb_base = int.from_bytes(programa_base.data[_OFFSET_VERBOSIDAD:_OFFSET_VERBOSIDAD + 2], "little")
    return verb_base, _extraer_operaciones_de_binario(programa_base)


def _parchear_verbosidad(programa: LoadedProgram, verbosidad: int) -> LoadedProgram:
    """Devuelve una copia en memoria del binario con la bandera de verbosidad ajustada."""
    datos = bytearray(programa.data)
    if datos[_OFFSET_VERBOSIDAD:_OFFSET_VERBOSIDAD + 2] != b"\x01\x00":
        raise ValueError("Encabezado BLOQUE inesperado en benchmark_auto.bin")
    datos[_OFFSET_VERBOSIDAD:_OFFSET_VERBOSIDAD + 2] = int(verbosidad).to_bytes(2, "little")
    return LoadedProgram(programa.origin, bytes(datos))


def _construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m benchmark_nativo",
        description="Ejecuta el benchmark matemático nativo de 23 operaciones en el simulador Lab3C.",
    )
    parser.add_argument(
        "--modo",
        choices=("verboso", "silencioso"),
        default=None,
        help="Modo de ejecución: 'verboso' (16.171 instr., por defecto) o 'silencioso' (6.347 instr.).",
    )
    parser.add_argument(
        "--silencioso",
        action="store_true",
        help="Atajo para --modo silencioso (verbosidad=0, 6.347 instrucciones).",
    )
    parser.add_argument(
        "--reconstruir",
        action="store_true",
        help="Reensambla en memoria desde benchmark_nativo/programas/*.asm y verifica equivalencia con benchmark_auto.bin.",
    )
    parser.add_argument(
        "--mostrar-salida",
        action="store_true",
        help="Imprime también el texto generado por el programa en stdout.",
    )
    return parser


def main(argv=None, stdout=None, stderr=None) -> int:
    parser = _construir_parser()
    args = parser.parse_args(argv)
    out = sys.stdout if stdout is None else stdout
    err = sys.stderr if stderr is None else stderr

    if args.silencioso and args.modo == "verboso":
        parser.error("--silencioso no se puede combinar con --modo verboso")
    modo = "silencioso" if (args.silencioso or args.modo == "silencioso") else "verboso"
    verbosidad = 0 if modo == "silencioso" else 1

    with open(_BINARIO_POR_DEFECTO, "rb") as handle:
        bytes_disco = handle.read()
    programa_disco = read_binary(_BINARIO_POR_DEFECTO)

    equivalencia = None
    if args.reconstruir:
        verb_base, ops = _cargar_operaciones_reconstruccion(programa_disco)
        imagen_verbosa = driver_auto.imagen_driver(verb_base, ops)
        equivalencia = imagen_verbosa.binario() == bytes_disco
        imagen = imagen_verbosa if verbosidad == verb_base else driver_auto.imagen_driver(verbosidad, ops)
        bytes_imagen = imagen.binario()
        programa = parse_binary(bytes_imagen)
        origen_texto = "reconstruido desde benchmark_nativo/programas/*.asm"
    else:
        programa = programa_disco if verbosidad == 1 else _parchear_verbosidad(programa_disco, 0)
        bytes_imagen = bytes_disco
        origen_texto = "benchmark_nativo/benchmark_auto.bin"

    resultado = run_program(programa, max_steps=driver_auto.MAX_INSTRUCCIONES)
    salida_bytes = resultado.output.encode("utf-8")
    sha256_salida = hashlib.sha256(salida_bytes).hexdigest()

    estado = resultado.status.value
    if resultado.halt_reason:
        estado = f"{estado} ({resultado.halt_reason})"

    if args.mostrar_salida:
        out.write(resultado.output)
        if resultado.output and not resultado.output.endswith("\n"):
            out.write("\n")
        out.write("\n")

    lineas = [
        "--- Benchmark Nativo Lab3C (23 operaciones) ---",
        f"Modo:              {modo} (verbosidad={verbosidad})",
        f"Origen:            {origen_texto}",
        f"Estado:            {estado}",
        f"Instrucciones:     {resultado.instruction_count}",
        f"Tamaño binario:    {len(bytes_imagen)} B",
        f"Salida estándar:   {len(salida_bytes)} B",
        f"SHA-256 salida:    {sha256_salida}",
    ]
    if equivalencia is not None:
        lineas.append(f"Equivalencia .bin: {'EXACTA' if equivalencia else 'DIFERENTE'}")
    out.write("\n".join(lineas) + "\n")

    if resultado.status is not RunStatus.HALTED:
        err.write(f"Error de ejecución: {resultado.error_type or estado}: {resultado.error_message or ''}\n")
        return 1
    if equivalencia is False:
        err.write("Error: la imagen reconstruida no coincide byte a byte con benchmark_auto.bin\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
