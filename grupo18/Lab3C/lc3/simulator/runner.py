"""
runner.py - Carga y ejecución de una imagen enlazada (fase 5).

    from lc3.simulator.runner import run_image
    result = run_image(image, input_text="12\n", max_steps=1_000_000)

ESTADO INICIAL (create_cpu / run_image)
---------------------------------------
  memoria   LC3Memory nueva (política de dispositivos ERROR por defecto) con las
            palabras de la imagen cargadas desde image.origin
  PC        image.entry (el comienzo del módulo raíz), NO un x3000 fijo
  R6        stack_pointer: xFE00 por defecto (tope de la pila de usuario según el
            mapa de memoria de LC-3: la pila crece hacia abajo desde xFDFF).
            Configurable; None deja R6 en 0.
  R0-R5, R7 0
  N/Z/P     Z

Cada llamada usa una CPU, una memoria y una consola NUEVAS: una ejecución no puede
afectar a otra.
"""

from lc3.isa import DEVICE_REGION_START
from lc3.linker.image import LinkedImage
from lc3.simulator.console import BufferedConsole
from lc3.simulator.cpu import LC3CPU
from lc3.simulator.memory import DevicePolicy, LC3Memory
from lc3.simulator.traps import DEFAULT_IN_PROMPT, TrapServices

__all__ = ["DEFAULT_MAX_STEPS", "DEFAULT_STACK_POINTER", "create_cpu", "load_image",
           "run_image"]

DEFAULT_STACK_POINTER = DEVICE_REGION_START          # xFE00
DEFAULT_MAX_STEPS = 2_000_000


def load_image(memory, image):
    """Copia las palabras de `image` en `memory` desde image.origin.

    TypeError si los argumentos no son LC3Memory / LinkedImage. ValueError (de
    LC3Memory.load) si la imagen invade la región de dispositivos con la política
    ERROR; en ese caso no se escribe nada.
    """
    if not isinstance(memory, LC3Memory):
        raise TypeError(f"se esperaba un LC3Memory, se recibió {type(memory).__name__}")
    if not isinstance(image, LinkedImage):
        raise TypeError(f"se esperaba un LinkedImage, se recibió {type(image).__name__}")
    memory.load(image.origin, image.words)


def create_cpu(image, *, input_text="", console=None, stack_pointer=DEFAULT_STACK_POINTER,
               device_policy=DevicePolicy.ERROR, in_prompt=DEFAULT_IN_PROMPT,
               halt_message="", eof_value=None):
    """CPU lista para ejecutar `image` (ver el estado inicial en el docstring).

    console  consola a usar; por defecto una BufferedConsole con `input_text`
    """
    if console is None:
        console = BufferedConsole(input_text)
    elif input_text:
        raise ValueError("input_text solo se usa sin console: inyecte la entrada en la consola")
    memory = LC3Memory(device_policy)
    load_image(memory, image)
    traps = TrapServices(console, in_prompt=in_prompt, halt_message=halt_message,
                         eof_value=eof_value)
    cpu = LC3CPU(memory, traps, pc=image.entry)
    if stack_pointer is not None:
        cpu.registers.write(6, stack_pointer)
    return cpu


def run_image(image, *, max_steps=DEFAULT_MAX_STEPS, **options):
    """Ejecuta `image` en una CPU nueva y devuelve su ExecutionResult.

    `options` son los de create_cpu. Los fallos del programa quedan en el resultado
    (StopReason.ERROR); los errores de uso se propagan.
    """
    cpu = create_cpu(image, **options)
    cpu.run(max_steps)
    return cpu.result()
