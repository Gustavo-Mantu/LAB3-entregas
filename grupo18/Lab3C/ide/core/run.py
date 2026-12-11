"""
run.py - Ejecución para el IDE, equivalente a `python3 -m simulator`.

Toda la ejecución la hace `simulator.runner.run_program`, igual que en la terminal; este
módulo solo carga el programa, arma el resultado y reproduce el texto de la CLI.

  Función               Programa que ejecuta
  run_binary_file       un archivo .bin, leído con simulator.loader.read_binary
  run_build             el resultado de ide.core.build, sin pasar por un archivo
  run_loaded            un LoadedProgram ya construido

ENTRADA (GETC)
--------------
Igual que en la terminal: el texto completo se entrega ANTES de ejecutar
(`input_text`); al agotarse, GETC recibe fin de entrada (xFFFF). No es interactivo.
Para tomarlo de un archivo, ver ide.core.files.read_input_text.

EQUIVALENCIA CON LA TERMINAL
----------------------------
  Execution.output       lo que la terminal escribe en stdout
  Execution.report()     lo que la terminal escribe en stderr
  Execution.exit_code    el código de salida (0, 3, 4 o 5)

Este módulo no importa Qt.
"""

import inspect
from dataclasses import dataclass
from typing import Optional

from simulator.loader import LoadedProgram, LoadError, read_binary
from simulator.runner import RunResult, RunStatus, run_program

__all__ = [
    "DEFAULT_MAX_STEPS",
    "Execution",
    "program_from_build",
    "run_binary_file",
    "run_build",
    "run_loaded",
]

# El valor por defecto se lee de la firma de run_program, como hace la CLI del simulador.
DEFAULT_MAX_STEPS = inspect.signature(run_program).parameters["max_steps"].default

# Códigos de salida de `python3 -m simulator` (ver simulator/__main__.py).
EXIT_OK = 0
EXIT_LOAD = 3
EXIT_EXECUTION_ERROR = 4
EXIT_INSTRUCTION_LIMIT = 5

_EXIT_BY_STATUS = {
    RunStatus.HALTED: EXIT_OK,
    RunStatus.ERROR: EXIT_EXECUTION_ERROR,
    RunStatus.INSTRUCTION_LIMIT: EXIT_INSTRUCTION_LIMIT,
}


@dataclass(frozen=True)
class Execution:
    """Resultado de pedir una ejecución.

    result        RunResult del simulador, o None si el programa no se pudo cargar
    load_error    mensaje de carga (el de la terminal, sin "error: "), o None
    binary_path   archivo ejecutado, o None si el programa vino de memoria
    """
    result: Optional[RunResult] = None
    load_error: Optional[str] = None
    binary_path: Optional[str] = None

    @property
    def loaded(self):
        return self.result is not None

    @property
    def ok(self):
        """True si el programa se cargó y terminó con HALT."""
        return self.result is not None and self.result.ok

    @property
    def output(self):
        """Lo que escribió el programa con OUT y PUTS (el stdout de la terminal)."""
        return self.result.output if self.result is not None else ""

    @property
    def exit_code(self):
        """Código que habría devuelto `python3 -m simulator`."""
        if self.result is None:
            return EXIT_LOAD
        return _EXIT_BY_STATUS[self.result.status]

    def summary(self):
        """Resumen de la simulación, con el mismo texto que la terminal ("" si no cargó)."""
        return _summary(self.result) if self.result is not None else ""

    def report(self):
        """Texto que la terminal habría escrito en stderr.

        Incluye, como la terminal, un salto de línea previo si la salida del programa no
        terminaba en uno, para que el resumen no quede pegado.
        """
        if self.result is None:
            return f"error: {self.load_error}\n"
        output = self.result.output
        separator = "\n" if output and not output.endswith("\n") else ""
        return separator + _summary(self.result)


def _summary(result):
    """Mismo formato que el resumen de simulator/__main__.py."""
    state = result.status.name
    if result.ok:
        state = f"{state} ({result.halt_reason})"
    lines = [
        "--- Resumen de la simulación ---",
        f"Estado:            {state}",
        f"Instrucciones:     {result.instruction_count}",
        f"Memoria escrita:   {result.memory_bytes_written} de {result.memory_size} bytes",
        f"PC final:          0x{result.pc:04X}",
    ]
    if result.status is RunStatus.ERROR:
        lines.append(f"error de ejecución: {result.error_type}: {result.error_message}")
    elif result.status is RunStatus.INSTRUCTION_LIMIT:
        lines.append("aviso: se alcanzó el límite de instrucciones antes de que el programa "
                     "terminara")
        lines.append("       (¿bucle infinito, programa largo o falta HALT?). "
                     "Use --max-steps para ampliarlo.")
    return "\n".join(lines) + "\n"


def program_from_build(encoded):
    """LoadedProgram equivalente al binario que se escribiría con ese EncodedProgram."""
    return LoadedProgram(encoded.origin, encoded.data)


def run_loaded(program, input_text="", max_steps=DEFAULT_MAX_STEPS, binary_path=None):
    """Ejecuta un LoadedProgram con run_program y devuelve su Execution.

    Los errores de uso (tipos inválidos, max_steps < 1) se propagan, como en run_program.
    """
    result = run_program(program, stdin=input_text, max_steps=max_steps)
    return Execution(result=result, binary_path=binary_path)


def run_binary_file(path, input_text="", max_steps=DEFAULT_MAX_STEPS):
    """Carga `path` con el loader del simulador y lo ejecuta, como la terminal."""
    try:
        program = read_binary(path)
    except LoadError as error:
        return Execution(load_error=f"no se pudo cargar {path!r}: {error}", binary_path=path)
    except OSError as error:
        return Execution(
            load_error=f"no se pudo abrir {path!r}: {error.strerror or str(error)}",
            binary_path=path)
    return run_loaded(program, input_text, max_steps, binary_path=path)


def run_build(build, input_text="", max_steps=DEFAULT_MAX_STEPS):
    """Ejecuta el programa de un BuildResult correcto, sin leer el binario del disco.

    Lanza ValueError si el ensamblado falló: no hay programa que ejecutar.
    """
    if not build.ok or build.program is None:
        raise ValueError("el ensamblado falló: no hay programa para ejecutar")
    return run_loaded(program_from_build(build.program), input_text, max_steps,
                      binary_path=build.binary_path if build.binary_written else None)
