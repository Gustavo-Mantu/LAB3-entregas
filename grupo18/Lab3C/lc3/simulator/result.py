"""
result.py - Estado y resultado de una ejecución LC-3 (fase 5).

  CPUState         foto inmutable del procesador en un instante (para paso a paso o
                   para una interfaz que la consulte sin tocar la CPU)
  StopReason       por qué terminó (o se interrumpió) una ejecución
  ExecutionError   datos del error que detuvo la ejecución
  ExecutionResult  resultado estructurado de run(): motivo, estado final, salida,
                   contadores y error
"""

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Mapping, Optional, Tuple

from lc3.simulator.registers import Condition

__all__ = ["CPUState", "ExecutionError", "ExecutionResult", "StopReason"]


class StopReason(Enum):
    """Estado de detención que informa ExecutionResult.

    Describe SIEMPRE el último hecho de la CPU, no una ejecución anterior: si la CPU
    avanza con step() después de un STEP_LIMIT, un INPUT_EXHAUSTED o un ERROR, el
    resultado pasa a PAUSED (o a HALTED si esa instrucción fue un HALT).
    """
    HALTED = "HALTED"                     # TRAP x25: fin normal
    STEP_LIMIT = "STEP_LIMIT"             # run() agotó su límite de instrucciones
    INPUT_EXHAUSTED = "INPUT_EXHAUSTED"   # GETC/IN sin entrada; se puede reanudar
    ERROR = "ERROR"                       # el programa provocó un error de ejecución
    PAUSED = "PAUSED"                     # todavía no se ejecutó nada, o la última
                                          # operación fue un step() exitoso: puede seguir


@dataclass(frozen=True)
class CPUState:
    """Estado del procesador.

    pc                 próxima instrucción (tras un error, la que falló)
    registers          (R0, ..., R7) como patrones de 16 bits
    condition          Condition.N, Z o P
    halted             True después de HALT
    instruction_count  instrucciones del programa ejecutadas con éxito (HALT incluida)
    """
    pc: int
    registers: Tuple[int, ...]
    condition: Condition
    halted: bool
    instruction_count: int


@dataclass(frozen=True)
class ExecutionError:
    """Error que detuvo la ejecución.

    type      nombre de la clase de la excepción
    pc        dirección de la instrucción que falló
    address   dirección involucrada (memoria, TRAP...), si aplica
    """
    type: str
    message: str
    pc: int
    address: Optional[int] = None


@dataclass(frozen=True)
class ExecutionResult:
    """Resultado de una ejecución.

    stop_reason         StopReason
    state               CPUState final
    output              todo lo escrito por los TRAP
    instruction_counts  mnemónico -> veces ejecutado
    trap_counts         vector -> veces invocado
    os_instructions     instrucciones de sistema operativo ejecutadas (0: los TRAP
                        son servicios del anfitrión)
    words_written       direcciones distintas escritas, incluida la imagen cargada
    error               ExecutionError si stop_reason es ERROR; si no, None
    """
    stop_reason: StopReason
    state: CPUState
    output: str
    instruction_counts: Mapping[str, int]
    trap_counts: Mapping[int, int]
    os_instructions: int
    words_written: int
    error: Optional[ExecutionError] = None

    def __post_init__(self):
        object.__setattr__(self, "instruction_counts",
                           MappingProxyType(dict(self.instruction_counts)))
        object.__setattr__(self, "trap_counts", MappingProxyType(dict(self.trap_counts)))
        if (self.stop_reason is StopReason.ERROR) != (self.error is not None):
            raise ValueError("error debe existir solo cuando stop_reason es ERROR")

    @property
    def ok(self):
        """True solo si terminó con HALT."""
        return self.stop_reason is StopReason.HALTED

    @property
    def registers(self):
        return self.state.registers

    @property
    def pc(self):
        return self.state.pc

    @property
    def condition(self):
        return self.state.condition

    @property
    def instruction_count(self):
        return self.state.instruction_count
