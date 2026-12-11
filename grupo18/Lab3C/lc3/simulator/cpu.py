"""
cpu.py - CPU LC-3 (fase 5).

CICLO DE INSTRUCCIÓN (step)
---------------------------
  1. Búsqueda      IR <- M[PC]  (la memoria aplica su política de dispositivos)
  2. Incremento    PC <- PC + 1 (módulo 2^16)
  3. Decodificación  lc3.simulator.decoder.decode (opcode 1101: IllegalOpcodeError)
  4. Ejecución     según la instrucción; los desplazamientos PC-relativos se suman al
                   PC YA incrementado
  5. Cuenta        la instrucción se cuenta solo si terminó bien

Toda dirección efectiva se calcula módulo 2^16 (x0000..xFFFF), como en el hardware.

ATOMICIDAD DE step()
--------------------
Si una instrucción no se completa (error del programa, falta de entrada o una
excepción de la consola), step():
  - deja el PC en la instrucción que falló;
  - no incrementa el contador de instrucciones ni el de TRAP;
  - no deja registros, condición ni memoria modificados: cada instrucción lee todo
    lo que necesita antes de escribir, y un TRAP escribe R0/R7 recién después de que
    la consola aceptó su salida;
  - no registra en `output` una escritura que la consola rechazó.

Lo que la CPU NO puede revertir (efectos externos que no controla):
  - un carácter que la consola ya entregó con read_char() (por ejemplo, IN leyó la
    tecla y después falló la escritura del eco);
  - texto que una consola externa haya emitido antes de lanzar su excepción;
  - cualquier otro efecto propio de una implementación de Console.

CONTRATO DE step() / run() / result()
------------------------------------
result() describe siempre el ÚLTIMO hecho de la CPU:
  - step() exitoso        -> PAUSED (o HALTED si fue HALT); borra el error anterior
  - step() con error del programa -> ERROR, con su ExecutionError; relanza
  - step() sin entrada    -> INPUT_EXHAUSTED; relanza
  - step() con la CPU detenida -> CPUHaltedError; el resultado sigue HALTED
  - step() con una excepción ajena al programa (consola) -> la relanza; el motivo y
    el error anteriores no cambian porque la CPU no avanzó
  - run() devuelve y deja registrado HALTED, STEP_LIMIT, INPUT_EXHAUSTED o ERROR;
    nunca deja un error de una ejecución anterior que avanzó después
  - sin ejecutar nada todavía -> PAUSED

CONDICIONES N/Z/P
-----------------
Las fija el valor escrito en el registro destino, en las instrucciones que
lc3.isa.sets_condition_codes indica (ADD, AND, NOT, LD, LDI, LDR y, con el perfil de
2.ª edición, LEA). El resto las conserva.

TRAP
----
Con LC3_PROFILE.trap_writes_r7 (2.ª edición), TRAP deja en R7 el PC incrementado.
El servicio lo resuelve lc3/simulator/traps.py; después la ejecución sigue en la
instrucción siguiente (salvo HALT, que detiene la CPU).

RTI
---
El programa corre en modo usuario y no hay sistema operativo: RTI lanza
PrivilegeViolationError.

Esta clase no hace E/S propia: usa la consola de TrapServices.
"""

from collections import Counter
from functools import lru_cache

from lc3.errors import IllegalOpcodeError, LC3ExecutionError
from lc3.isa import (
    INSTRUCTIONS_BY_MNEMONIC,
    LC3_PROFILE,
    LINK_REGISTER,
    PC_INCREMENT,
    WORD_MASK,
    sets_condition_codes,
)
from lc3.simulator.console import BufferedConsole
from lc3.simulator.decoder import decode
from lc3.simulator.errors import (
    CPUHaltedError,
    InputExhaustedError,
    PrivilegeViolationError,
)
from lc3.simulator.memory import LC3Memory
from lc3.simulator.registers import LC3Registers
from lc3.simulator.result import (
    CPUState,
    ExecutionError,
    ExecutionResult,
    StopReason,
)
from lc3.simulator.traps import TrapServices

__all__ = ["LC3CPU"]

# decode es una función pura sobre palabras de 16 bits: se memoriza su resultado.
_decode = lru_cache(maxsize=None)(decode)

# Qué instrucciones fijan N/Z/P (consultado una sola vez a la ISA).
_SETS_CC = {mnemonic: sets_condition_codes(mnemonic) for mnemonic in INSTRUCTIONS_BY_MNEMONIC}


class LC3CPU:
    """Procesador LC-3: registros + memoria + decodificador + servicios TRAP.

    memory  LC3Memory (por defecto, una nueva con la política de dispositivos ERROR)
    traps   TrapServices (por defecto, uno sobre una BufferedConsole vacía)
    pc      PC inicial
    """

    def __init__(self, memory=None, traps=None, pc=0):
        self.memory = memory if memory is not None else LC3Memory()
        if not isinstance(self.memory, LC3Memory):
            raise TypeError(f"memory debe ser un LC3Memory, se recibió {type(memory).__name__}")
        self.traps = traps if traps is not None else TrapServices(BufferedConsole())
        self.registers = LC3Registers()
        self.registers.pc = pc
        self._halted = False
        self._count = 0
        self._mnemonics = Counter()
        self._traps_used = Counter()
        self._output = []
        self._stop_reason = None
        self._error = None
        self._handlers = {
            "ADD": self._add, "AND": self._and, "NOT": self._not, "BR": self._br,
            "JMP": self._jmp, "JSR": self._jsr, "JSRR": self._jsrr, "LD": self._ld,
            "LDI": self._ldi, "LDR": self._ldr, "LEA": self._lea, "ST": self._st,
            "STI": self._sti, "STR": self._str, "TRAP": self._trap, "RTI": self._rti,
        }

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------
    @property
    def halted(self):
        return self._halted

    @property
    def instruction_count(self):
        return self._count

    @property
    def output(self):
        """Todo lo que escribieron los TRAP de esta CPU."""
        return "".join(self._output)

    @property
    def state(self):
        """CPUState actual (una copia inmutable)."""
        return CPUState(pc=self.registers.pc, registers=self.registers.values(),
                        condition=self.registers.condition, halted=self._halted,
                        instruction_count=self._count)

    def result(self):
        """ExecutionResult con el estado actual y el motivo del ÚLTIMO hecho de la CPU."""
        reason = self._stop_reason
        if reason is None:                       # todavía no se ejecutó nada
            reason = StopReason.HALTED if self._halted else StopReason.PAUSED
        return ExecutionResult(
            stop_reason=reason, state=self.state, output=self.output,
            instruction_counts=self._mnemonics, trap_counts=self._traps_used,
            os_instructions=0, words_written=self.memory.words_written,
            error=self._error if reason is StopReason.ERROR else None)

    # ------------------------------------------------------------------
    # Ejecución
    # ------------------------------------------------------------------
    def step(self):
        """Ejecuta UNA instrucción y devuelve su DecodedInstruction.

        Lanza CPUHaltedError si la CPU está detenida, InputExhaustedError si un
        GETC/IN no tiene entrada, un LC3ExecutionError si el programa falla, o la
        excepción de la consola si esta falla. Ver ATOMICIDAD y CONTRATO arriba.
        """
        if self._halted:
            raise CPUHaltedError("la CPU está detenida por HALT")
        registers = self.registers
        start = registers.pc
        try:
            word = self.memory.read(start)
            try:
                decoded = _decode(word)
            except IllegalOpcodeError:
                raise IllegalOpcodeError(word, start) from None
            registers.pc = start + PC_INCREMENT
            self._handlers[decoded.mnemonic](decoded, start)
        except InputExhaustedError:
            registers.pc = start
            self._stop_reason, self._error = StopReason.INPUT_EXHAUSTED, None
            raise
        except LC3ExecutionError as error:
            registers.pc = start
            self._error = ExecutionError(type(error).__name__, str(error), start, error.address)
            self._stop_reason = StopReason.ERROR
            raise
        except BaseException:                    # consola u otro fallo ajeno al programa
            registers.pc = start
            raise
        self._count += 1
        self._mnemonics[decoded.mnemonic] += 1
        self._stop_reason = StopReason.HALTED if self._halted else StopReason.PAUSED
        self._error = None
        return decoded

    def run(self, max_steps):
        """Ejecuta hasta HALT, un error, falta de entrada o `max_steps` instrucciones.

        Devuelve el StopReason y lo deja registrado para result(). Los fallos del
        programa y la falta de entrada no se propagan (step() ya los registró); las
        excepciones de la consola sí. Se puede volver a llamar (por ejemplo, tras
        agregar entrada).
        """
        if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps < 1:
            raise ValueError(f"max_steps debe ser un entero >= 1, se recibió {max_steps!r}")
        executed = 0
        while not self._halted:
            if executed >= max_steps:
                self._stop_reason, self._error = StopReason.STEP_LIMIT, None
                return self._stop_reason
            try:
                self.step()
            except (InputExhaustedError, LC3ExecutionError):
                return self._stop_reason
            executed += 1
        self._stop_reason, self._error = StopReason.HALTED, None
        return self._stop_reason

    # ------------------------------------------------------------------
    # Auxiliares
    # ------------------------------------------------------------------
    def _set_register(self, d, index, value):
        """Escribe el destino y, si la instrucción lo indica, actualiza N/Z/P."""
        self.registers.write(index, value)
        if _SETS_CC[d.mnemonic]:
            self.registers.set_condition_from(value)

    def _pc_relative(self, offset):
        return (self.registers.pc + offset) & WORD_MASK

    def _base_offset(self, d):
        return (self.registers.read(d.base) + d.offset) & WORD_MASK

    # ------------------------------------------------------------------
    # Instrucciones (el PC ya está incrementado)
    # ------------------------------------------------------------------
    def _operand2(self, d):
        return d.imm & WORD_MASK if d.imm is not None else self.registers.read(d.sr2)

    def _add(self, d, _address):
        self._set_register(d, d.dr, self.registers.read(d.sr1) + self._operand2(d))

    def _and(self, d, _address):
        self._set_register(d, d.dr, self.registers.read(d.sr1) & self._operand2(d))

    def _not(self, d, _address):
        self._set_register(d, d.dr, ~self.registers.read(d.sr1) & WORD_MASK)

    def _br(self, d, _address):
        if d.nzp & self.registers.nzp:
            self.registers.pc = self._pc_relative(d.offset)

    def _jmp(self, d, _address):
        self.registers.pc = self.registers.read(d.base)

    def _jsr(self, d, _address):
        target = self._pc_relative(d.offset)
        self.registers.write(LINK_REGISTER, self.registers.pc)
        self.registers.pc = target

    def _jsrr(self, d, _address):
        target = self.registers.read(d.base)       # antes de escribir R7: JSRR R7 es válido
        self.registers.write(LINK_REGISTER, self.registers.pc)
        self.registers.pc = target

    def _ld(self, d, _address):
        self._set_register(d, d.reg, self.memory.read(self._pc_relative(d.offset)))

    def _ldi(self, d, _address):
        pointer = self.memory.read(self._pc_relative(d.offset))
        self._set_register(d, d.reg, self.memory.read(pointer))

    def _ldr(self, d, _address):
        self._set_register(d, d.reg, self.memory.read(self._base_offset(d)))

    def _lea(self, d, _address):
        self._set_register(d, d.reg, self._pc_relative(d.offset))

    def _st(self, d, _address):
        self.memory.write(self._pc_relative(d.offset), self.registers.read(d.reg))

    def _sti(self, d, _address):
        pointer = self.memory.read(self._pc_relative(d.offset))
        self.memory.write(pointer, self.registers.read(d.reg))

    def _str(self, d, _address):
        self.memory.write(self._base_offset(d), self.registers.read(d.reg))

    def _trap(self, d, address):
        outcome = self.traps.execute(d.vector, self.registers, self.memory, address)
        if outcome.output:
            # Primero la consola: si falla, todavía no se cambió nada de la CPU.
            self.traps.console.write(outcome.output)
            self._output.append(outcome.output)
        # A partir de acá nada puede fallar: se aplica el resto del efecto.
        if LC3_PROFILE.trap_writes_r7:
            self.registers.write(LINK_REGISTER, self.registers.pc)
        if outcome.r0 is not None:
            self.registers.write(0, outcome.r0)
        if outcome.halt:
            self._halted = True
        self._traps_used[d.vector] += 1

    def _rti(self, d, address):
        raise PrivilegeViolationError(address)
