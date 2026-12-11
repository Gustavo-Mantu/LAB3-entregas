"""Apoyo para las pruebas del simulador LC-3: ensambla, enlaza y ejecuta Assembly real."""

import os

from lc3.assembler.assembler import assemble_source
from lc3.linker import Linker
from lc3.simulator.runner import create_cpu, run_image

BENCHMARK_DIR = os.environ.get("LC3_BENCHMARK_DIR", "/home/gregor/Escritorio/benchmark_actual")


def build_image(source, *libraries, origin=0x3000):
    """Imagen enlazada de `source` (módulo raíz "main") y de las bibliotecas dadas.

    libraries: pares (nombre, fuente). A cada fuente se le agrega ".END".
    """
    modules = [assemble_source(source + "\n.END", "main", "main.asm")]
    modules += [assemble_source(text + "\n.END", name, f"{name}.asm") for name, text in libraries]
    return Linker(default_origin=origin).link(modules, root="main")


def run_asm(source, *libraries, **options):
    """Ensambla, enlaza y ejecuta `source`. Devuelve el ExecutionResult."""
    options.setdefault("max_steps", 10_000)
    return run_image(build_image(source, *libraries), **options)


def cpu_for(source, *libraries, **options):
    """CPU lista para ejecutar `source` (para pruebas paso a paso o de memoria)."""
    return create_cpu(build_image(source, *libraries), **options)
