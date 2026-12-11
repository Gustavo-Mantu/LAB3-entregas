"""
Regresión de la auditoría de la fase 5:

  A. coherencia entre step(), run() y result()
  B. atomicidad real de step() y TRAP ante una consola que falla al escribir
  C. validación del contrato de Console.read_char()
  D. BufferedConsole con cola deque (misma API)
"""

import unittest

from lc3.errors import LC3Error, LC3ExecutionError
from lc3.simulator.console import BufferedConsole, ConsoleContractError
from lc3.simulator.errors import CPUHaltedError, InputExhaustedError, InvalidInputError
from lc3.simulator.result import StopReason
from tests._lc3_support import cpu_for

ADDS = ".ORIG x3000\nADD R1, R1, #1\nADD R1, R1, #1\nADD R1, R1, #1\nHALT"


# ======================================================================
# A. step() / run() / result()
# ======================================================================
class TestStepRunResultContract(unittest.TestCase):

    def test_result_before_executing_is_paused(self):
        result = cpu_for(ADDS).result()
        self.assertIs(result.stop_reason, StopReason.PAUSED)
        self.assertIsNone(result.error)

    def test_step_limit_then_successful_step(self):
        cpu = cpu_for(ADDS)
        self.assertIs(cpu.run(1), StopReason.STEP_LIMIT)
        self.assertIs(cpu.result().stop_reason, StopReason.STEP_LIMIT)
        cpu.step()
        result = cpu.result()
        self.assertIs(result.stop_reason, StopReason.PAUSED)     # no el STEP_LIMIT viejo
        self.assertEqual((result.instruction_count, result.pc), (2, 0x3002))

    def test_input_exhausted_then_feed_and_step(self):
        cpu = cpu_for(".ORIG x3000\nGETC\nADD R1, R0, #0\nHALT")
        self.assertIs(cpu.run(10), StopReason.INPUT_EXHAUSTED)
        with self.assertRaises(InputExhaustedError):
            cpu.step()                                           # sigue sin entrada
        self.assertIs(cpu.result().stop_reason, StopReason.INPUT_EXHAUSTED)
        cpu.traps.console.feed("A")
        cpu.step()
        self.assertIs(cpu.result().stop_reason, StopReason.PAUSED)
        self.assertEqual(cpu.registers.read(0), 0x41)
        self.assertIs(cpu.run(10), StopReason.HALTED)
        self.assertEqual(cpu.registers.read(1), 0x41)

    def test_error_then_valid_operation_clears_the_error(self):
        # LDI apunta a la región de dispositivos; se corrige el puntero y se sigue
        cpu = cpu_for(".ORIG x3000\nLDI R0, P\nHALT\nP .FILL xFE00\nV .FILL #7")
        self.assertIs(cpu.run(10), StopReason.ERROR)
        self.assertEqual(cpu.result().error.type, "DeviceAccessError")
        cpu.memory.write(0x3002, 0x3003)
        cpu.step()
        result = cpu.result()
        self.assertIs(result.stop_reason, StopReason.PAUSED)
        self.assertIsNone(result.error)
        self.assertEqual(cpu.registers.read(0), 7)

    def test_error_then_run_that_halts(self):
        cpu = cpu_for(".ORIG x3000\nLDI R0, P\nHALT\nP .FILL xFE00\nV .FILL #7")
        cpu.run(10)
        cpu.memory.write(0x3002, 0x3003)
        self.assertIs(cpu.run(10), StopReason.HALTED)
        self.assertIsNone(cpu.result().error)

    def test_step_that_fails_records_error_and_raises(self):
        cpu = cpu_for(".ORIG x3000\nADD R1, R1, #1\n.FILL xD000")
        cpu.step()
        with self.assertRaises(LC3ExecutionError):
            cpu.step()
        result = cpu.result()
        self.assertIs(result.stop_reason, StopReason.ERROR)
        self.assertEqual((result.error.type, result.error.pc), ("IllegalOpcodeError", 0x3001))

    def test_step_into_halt_and_result_after_halt(self):
        cpu = cpu_for(ADDS)
        cpu.run(3)
        cpu.step()                                               # HALT
        self.assertIs(cpu.result().stop_reason, StopReason.HALTED)
        with self.assertRaises(CPUHaltedError):
            cpu.step()
        result = cpu.result()
        self.assertIs(result.stop_reason, StopReason.HALTED)     # no cambia
        self.assertEqual((result.instruction_count, result.pc), (4, 0x3004))
        self.assertIs(cpu.run(5), StopReason.HALTED)
        self.assertEqual(cpu.instruction_count, 4)

    def test_repeated_runs(self):
        cpu = cpu_for(ADDS)
        self.assertIs(cpu.run(2), StopReason.STEP_LIMIT)
        self.assertIs(cpu.run(1), StopReason.STEP_LIMIT)
        self.assertEqual(cpu.instruction_count, 3)
        self.assertIs(cpu.run(10), StopReason.HALTED)
        self.assertIs(cpu.result().stop_reason, StopReason.HALTED)


# ======================================================================
# B. Atomicidad ante una consola que falla al escribir
# ======================================================================
class BrokenWriteConsole(BufferedConsole):
    """Consola cuya escritura falla (dispositivo externo caído)."""

    def __init__(self, input_text=""):
        super().__init__(input_text)
        self.attempts = 0

    def write(self, text):
        self.attempts += 1
        raise OSError("dispositivo de salida no disponible")


class TestTrapAtomicity(unittest.TestCase):

    def test_failed_write_leaves_the_cpu_unchanged(self):
        console = BrokenWriteConsole()
        cpu = cpu_for(".ORIG x3000\nADD R1, R1, #-1\nLD R0, C\nOUT\nHALT\nC .FILL #65",
                      console=console)
        cpu.step()
        cpu.step()                                              # hasta antes de OUT
        before = cpu.state
        with self.assertRaises(OSError):
            cpu.step()
        self.assertEqual(console.attempts, 1)
        after = cpu.state
        self.assertEqual(after, before)                         # PC, registros, N/Z/P, cuenta
        self.assertEqual(after.pc, 0x3002)
        self.assertEqual(after.registers[7], 0)                 # R7 sin escribir
        self.assertEqual(cpu.output, "")                        # no se registró la salida
        result = cpu.result()
        self.assertEqual(dict(result.trap_counts), {})
        self.assertNotIn("TRAP", result.instruction_counts)

    def test_failed_write_is_not_converted_to_a_program_error(self):
        cpu = cpu_for(".ORIG x3000\nLD R0, C\nOUT\nHALT\nC .FILL #65",
                      console=BrokenWriteConsole())
        with self.assertRaises(OSError):
            cpu.run(10)
        self.assertIsNone(cpu.result().error)
        self.assertEqual((cpu.registers.pc, cpu.instruction_count), (0x3001, 1))

    def test_in_consumes_input_even_if_the_echo_fails(self):
        # Límite documentado: la entrada ya entregada por la consola no se devuelve.
        console = BrokenWriteConsole("z")
        cpu = cpu_for(".ORIG x3000\nIN\nHALT", console=console)
        with self.assertRaises(OSError):
            cpu.step()
        self.assertEqual((cpu.registers.pc, cpu.registers.read(0)), (0x3000, 0))
        self.assertEqual(console.pending_input, "")

    def test_successful_write_is_recorded_once(self):
        console = BufferedConsole()
        cpu = cpu_for(".ORIG x3000\nLD R0, C\nOUT\nHALT\nC .FILL #65", console=console)
        cpu.run(10)
        self.assertEqual((console.output, cpu.output), ("A", "A"))


# ======================================================================
# C. Contrato de read_char()
# ======================================================================
class FixedConsole(BufferedConsole):
    """Consola cuya read_char() devuelve siempre el mismo valor."""

    def __init__(self, value):
        super().__init__()
        self.value = value

    def read_char(self):
        return self.value


class TestReadCharContract(unittest.TestCase):

    def getc(self, value, **options):
        cpu = cpu_for(".ORIG x3000\nGETC\nHALT", console=FixedConsole(value), **options)
        return cpu

    def test_none_is_end_of_input(self):
        cpu = self.getc(None)
        self.assertIs(cpu.run(5), StopReason.INPUT_EXHAUSTED)
        self.assertEqual(self.getc(None, eof_value=0xFFFF).run(5), StopReason.HALTED)

    def test_one_character_is_processed(self):
        cpu = self.getc("q")
        self.assertIs(cpu.run(5), StopReason.HALTED)
        self.assertEqual(cpu.registers.read(0), 0x71)

    def test_contract_violations(self):
        for value in (65, b"A", ["A"], "", "AB"):
            with self.subTest(value=value):
                cpu = self.getc(value)
                with self.assertRaises(ConsoleContractError):
                    cpu.run(5)
                self.assertEqual((cpu.registers.pc, cpu.instruction_count), (0x3000, 0))
                self.assertIsNone(cpu.result().error)

    def test_contract_error_is_not_a_program_error(self):
        self.assertTrue(issubclass(ConsoleContractError, LC3Error))
        self.assertFalse(issubclass(ConsoleContractError, LC3ExecutionError))
        self.assertFalse(issubclass(ConsoleContractError, InvalidInputError))

    def test_character_wider_than_8_bits_is_still_invalid_input(self):
        cpu = self.getc("€")
        self.assertIs(cpu.run(5), StopReason.ERROR)
        self.assertEqual(cpu.result().error.type, "InvalidInputError")
        self.assertIs(self.getc("\xff").run(5), StopReason.HALTED)   # 255: el máximo válido


# ======================================================================
# D. BufferedConsole (deque) conserva su API
# ======================================================================
class TestBufferedConsoleCompatibility(unittest.TestCase):

    def test_fifo_order_feed_and_pending(self):
        console = BufferedConsole("ab")
        self.assertEqual(console.pending_input, "ab")
        console.feed("cd")
        self.assertEqual(console.read_char(), "a")
        self.assertEqual(console.pending_input, "bcd")
        self.assertEqual([console.read_char() for _ in range(4)], ["b", "c", "d", None])
        self.assertEqual(console.pending_input, "")
        console.feed("")
        self.assertIsNone(console.read_char())
        console.feed("e")
        self.assertEqual(console.read_char(), "e")

    def test_output_accumulates(self):
        console = BufferedConsole()
        console.write("ho")
        console.write("la")
        self.assertEqual(console.output, "hola")

    def test_large_input_is_consumed_in_order(self):
        text = "".join(chr(32 + i % 90) for i in range(50_000))
        console = BufferedConsole(text)
        self.assertEqual("".join(iter(console.read_char, None)), text)

    def test_type_checks_are_unchanged(self):
        with self.assertRaises(TypeError):
            BufferedConsole().feed(None)
        with self.assertRaises(TypeError):
            BufferedConsole().write(b"x")


if __name__ == "__main__":
    unittest.main()
