"""
__main__.py - Línea de comandos del subsistema LC-3 (fase 7, etapa 1).

    python3 -m lc3 PROGRAMA.asm [--lib DIR]... [--input TEXTO | --input-file ARCHIVO]
                   [--max-steps N]

Ensambla PROGRAMA.asm (leído del disco), carga bajo demanda los módulos que necesita
de las carpetas de biblioteca, enlaza y ejecuta con la CPU LC-3. La construcción la
hace lc3.toolchain.build_file -> lc3.toolchain.build: la MISMA función que usará el IDE.

  --lib DIR         carpeta de biblioteca (se puede repetir; se busca en ese orden).
                    Sin --lib se usa la carpeta lib/ junto al programa, si existe.
  --no-lib          no usar ninguna carpeta de biblioteca (ni la de por defecto)
  --input TEXTO     entrada para GETC/IN, tal cual (en bash: --input $'512\\n768\\n')
  --input-file F    entrada leída de un archivo (UTF-8); "-" lee la entrada estándar
  --max-steps N     límite de instrucciones (por defecto 2 000 000)

SALIDA
------
  stdout  solo lo que escribe el programa (OUT, PUTS, PUTSP, IN)
  stderr  advertencias, errores (archivo:línea: etapa: severidad: mensaje) y un
          resumen final de la construcción y la ejecución

CÓDIGOS DE SALIDA
-----------------
  0  el programa terminó con HALT
  2  uso inválido: argumentos, carpeta de biblioteca inexistente
  3  no se pudo leer el programa o el archivo de entrada
  4  la construcción falló (ensamblado, biblioteca o enlace)
  5  error de ejecución (opcode reservado, acceso a dispositivos, ...)
  6  se alcanzó el límite de instrucciones
  7  el programa pidió entrada (GETC/IN) y no había más

main() devuelve el código en lugar de terminar el proceso y acepta los flujos por
parámetro, igual que las CLI del sistema nativo.
"""

import argparse
import contextlib
import sys
from typing import Optional, Sequence, TextIO

from lc3.simulator.result import StopReason
from lc3.toolchain import (
    DEFAULT_MAX_STEPS,
    STAGE_READ,
    build_file,
    run,
)

__all__ = ["EXIT_BUILD", "EXIT_EXECUTION", "EXIT_INPUT_EXHAUSTED", "EXIT_OK", "EXIT_READ",
           "EXIT_STEP_LIMIT", "EXIT_USAGE", "main"]

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_READ = 3
EXIT_BUILD = 4
EXIT_EXECUTION = 5
EXIT_STEP_LIMIT = 6
EXIT_INPUT_EXHAUSTED = 7

_EXIT_BY_STOP = {
    StopReason.HALTED: EXIT_OK,
    StopReason.ERROR: EXIT_EXECUTION,
    StopReason.STEP_LIMIT: EXIT_STEP_LIMIT,
    StopReason.INPUT_EXHAUSTED: EXIT_INPUT_EXHAUSTED,
}


def _positive_int(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("debe ser un entero mayor que cero")
    return value


def _build_parser():
    parser = argparse.ArgumentParser(
        prog="python3 -m lc3",
        description="Ensambla, enlaza y ejecuta un programa LC-3.",
        allow_abbrev=False)
    parser.add_argument("programa", help="archivo Assembly raíz (.asm)")
    parser.add_argument("--lib", action="append", default=None, metavar="DIR",
                        help="carpeta de biblioteca (repetible; por defecto lib/ junto al "
                             "programa)")
    parser.add_argument("--no-lib", action="store_true",
                        help="no usar carpetas de biblioteca")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--input", metavar="TEXTO", help="entrada para GETC/IN")
    source.add_argument("--input-file", metavar="ARCHIVO",
                        help="archivo con la entrada para GETC/IN ('-' = entrada estándar)")
    parser.add_argument("--max-steps", type=_positive_int, default=DEFAULT_MAX_STEPS,
                        metavar="N", help=f"límite de instrucciones (por defecto "
                                          f"{DEFAULT_MAX_STEPS})")
    return parser


def _read_input(args, stdin):
    if args.input is not None:
        return args.input
    if args.input_file is None:
        return ""
    if args.input_file == "-":
        return stdin.read()
    with open(args.input_file, "rb") as handle:
        return handle.read().decode("utf-8-sig")


def _build_summary(outcome):
    image = outcome.image
    return "\n".join([
        "--- Resumen LC-3 ---",
        f"Raíz:              {outcome.root}",
        f"Bibliotecas:       {', '.join(outcome.library_dirs) or '(ninguna)'}",
        f"Módulos:           {len(image.modules)} ({', '.join(p.name for p in image.modules)})",
        f"Imagen:            x{image.origin:04X}-x{image.end - 1:04X} ({image.size} palabras)",
    ])


def _run_summary(result):
    state = result.state
    lines = [
        f"Estado:            {result.stop_reason.value}",
        f"Instrucciones:     {state.instruction_count}",
        f"PC final:          x{state.pc:04X}",
    ]
    if result.error is not None:
        lines.append(f"error de ejecución: {result.error.type}: {result.error.message} "
                     f"(instrucción en x{result.error.pc:04X})")
    elif result.stop_reason is StopReason.STEP_LIMIT:
        lines.append("aviso: se alcanzó el límite de instrucciones (use --max-steps)")
    elif result.stop_reason is StopReason.INPUT_EXHAUSTED:
        lines.append("aviso: el programa pidió entrada y no había más (use --input)")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None, *, stdout: Optional[TextIO] = None,
         stderr: Optional[TextIO] = None, stdin: Optional[TextIO] = None) -> int:
    """Ejecuta la línea de comandos y devuelve el código de salida."""
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    stdin = sys.stdin if stdin is None else stdin

    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            args = _build_parser().parse_args(argv)
    except SystemExit as request:             # --help (0) o error de uso (2)
        return request.code if isinstance(request.code, int) else EXIT_OK

    try:
        input_text = _read_input(args, stdin)
    except OSError as error:
        stderr.write(f"error: no se pudo leer la entrada {args.input_file!r}: "
                     f"{error.strerror or error}\n")
        return EXIT_READ
    except UnicodeDecodeError as error:
        stderr.write(f"error: la entrada {args.input_file!r} no es UTF-8 válido "
                     f"(byte {error.start})\n")
        return EXIT_READ

    library_dirs = [] if args.no_lib else args.lib
    try:
        outcome = build_file(args.programa, library_dirs)
    except NotADirectoryError as error:
        stderr.write(f"error: {error}\n")
        return EXIT_USAGE

    for diagnostic in outcome.diagnostics:
        stderr.write(f"{diagnostic}\n")
        if diagnostic.source is not None and diagnostic.line is not None:
            stderr.write(f"  {diagnostic.line:>5} | {diagnostic.source.rstrip()}\n")
    if not outcome.ok:
        if outcome.failed_stage == STAGE_READ and len(outcome.errors) == 1 \
                and outcome.errors[0].filename == args.programa:
            return EXIT_READ
        stderr.write(f"construcción fallida en la etapa de {outcome.failed_stage}: "
                     f"{len(outcome.errors)} error(es); no se ejecutó nada\n")
        return EXIT_BUILD

    result = run(outcome, input_text=input_text, max_steps=args.max_steps)
    stdout.write(result.output)
    stdout.flush()
    separator = "\n" if result.output and not result.output.endswith("\n") else ""
    stderr.write(separator + _build_summary(outcome) + "\n" + _run_summary(result) + "\n")
    stderr.flush()
    return _EXIT_BY_STOP[result.stop_reason]


if __name__ == "__main__":
    raise SystemExit(main())
