"""Pruebas de los servicios TRAP y de la consola del simulador LC-3."""

import unittest

from lc3.simulator.console import BufferedConsole
from lc3.simulator.errors import UnknownTrapError, UnterminatedStringError
from lc3.simulator.registers import Condition, LC3Registers
from lc3.simulator.result import StopReason
from lc3.simulator.traps import DEFAULT_IN_PROMPT, TrapServices
from tests._lc3_support import cpu_for, run_asm


def program(body):
    return ".ORIG x3000\n" + body


class TestGetc(unittest.TestCase):

    def test_reads_one_character_without_echo(self):
        result = run_asm(program("GETC\nADD R1, R0, #0\nGETC\nHALT"), input_text="Hi")
        self.assertEqual((result.registers[1], result.registers[0]), (0x48, 0x69))
        self.assertEqual(result.output, "")

    def test_writes_r7_with_the_return_address(self):
        cpu = cpu_for(program("GETC\nHALT"), input_text="a")
        cpu.step()
        self.assertEqual((cpu.registers.read(7), cpu.registers.pc), (0x3001, 0x3001))

    def test_input_exhausted_stops_and_can_resume(self):
        cpu = cpu_for(program("GETC\nADD R1, R0, #0\nGETC\nHALT"), input_text="A")
        self.assertIs(cpu.run(100), StopReason.INPUT_EXHAUSTED)
        self.assertEqual((cpu.registers.pc, cpu.instruction_count), (0x3002, 2))
        self.assertIsNone(cpu.result().error)
        cpu.traps.console.feed("B")
        self.assertIs(cpu.run(100), StopReason.HALTED)
        self.assertEqual((cpu.registers.read(1), cpu.registers.read(0)), (0x41, 0x42))

    def test_eof_value(self):
        result = run_asm(program("GETC\nHALT"), eof_value=0xFFFF)
        self.assertEqual(result.registers[0], 0xFFFF)
        self.assertTrue(result.ok)

    def test_character_wider_than_8_bits_is_an_error(self):
        result = run_asm(program("GETC\nHALT"), input_text="€")
        self.assertEqual((result.stop_reason, result.error.type),
                         (StopReason.ERROR, "InvalidInputError"))

    def test_trap_keeps_the_condition_codes(self):
        result = run_asm(program("ADD R2, R2, #-1\nGETC\nBRn NEG\nADD R5, R5, #1\nNEG HALT"),
                         input_text="x")
        self.assertEqual(result.registers[5], 0)


class TestOutput(unittest.TestCase):

    def test_out_uses_the_low_8_bits(self):
        result = run_asm(program("LD R0, C\nOUT\nHALT\nC .FILL x0141"))
        self.assertEqual(result.output, "A")

    def test_puts_one_character_per_word(self):
        result = run_asm(program('LEA R0, MSG\nPUTS\nHALT\nMSG .STRINGZ "Hola\\n"'))
        self.assertEqual(result.output, "Hola\n")

    def test_puts_empty_string_and_high_bytes_ignored(self):
        result = run_asm(program("LEA R0, MSG\nPUTS\nLEA R0, E\nPUTS\nHALT\n"
                                 "MSG .FILL x4141\n.FILL x0042\n.FILL #0\nE .FILL #0"))
        self.assertEqual(result.output, "AB")

    def test_putsp_packed_strings(self):
        # "Hel" empaquetado: x6548 ('H','e'), x006C ('l'), x0000
        result = run_asm(program("LEA R0, S\nPUTSP\nHALT\nS .FILL x6548\n.FILL x006C\n.FILL #0"))
        self.assertEqual(result.output, "Hel")
        even = run_asm(program("LEA R0, S\nPUTSP\nHALT\nS .FILL x6948\n.FILL #0"))
        self.assertEqual(even.output, "Hi")

    def test_in_prompts_echoes_and_returns_the_character(self):
        result = run_asm(program("IN\nHALT"), input_text="z")
        self.assertEqual((result.output, result.registers[0]), (DEFAULT_IN_PROMPT + "z", 0x7A))
        custom = run_asm(program("IN\nHALT"), input_text="q", in_prompt="> ")
        self.assertEqual(custom.output, "> q")

    def test_in_without_input_writes_nothing(self):
        result = run_asm(program("IN\nHALT"))
        self.assertEqual((result.stop_reason, result.output), (StopReason.INPUT_EXHAUSTED, ""))

    def test_output_goes_to_the_console_and_to_the_result(self):
        console = BufferedConsole()
        cpu = cpu_for(program("LD R0, C\nOUT\nOUT\nHALT\nC .FILL #33"), console=console)
        cpu.run(100)
        self.assertEqual((console.output, cpu.output, cpu.result().output), ("!!", "!!", "!!"))


class TestHalt(unittest.TestCase):

    def test_halt_stops_after_the_trap(self):
        result = run_asm(program("HALT\nADD R1, R1, #1"))
        self.assertEqual((result.stop_reason, result.pc, result.registers[1]),
                         (StopReason.HALTED, 0x3001, 0))
        self.assertEqual((result.output, result.registers[7]), ("", 0x3001))

    def test_optional_halt_message(self):
        result = run_asm(program("HALT"), halt_message="\n--- detenido ---\n")
        self.assertEqual(result.output, "\n--- detenido ---\n")


class FakeMemory:
    """Memoria sin ninguna palabra x0000 (para cadenas sin terminador)."""

    def read(self, address):
        return 0x41


class TestServicesDirectly(unittest.TestCase):

    def test_unknown_vector(self):
        services = TrapServices(BufferedConsole())
        with self.assertRaises(UnknownTrapError) as caught:
            services.execute(0x26, LC3Registers(), FakeMemory(), 0x3000)
        self.assertEqual((caught.exception.vector, caught.exception.address), (0x26, 0x3000))

    def test_unterminated_string(self):
        services = TrapServices(BufferedConsole())
        for vector in (0x22, 0x24):
            with self.subTest(vector=vector):
                with self.assertRaises(UnterminatedStringError):
                    services.execute(vector, LC3Registers(), FakeMemory(), 0x3000)

    def test_services_do_not_write_state(self):
        registers = LC3Registers()
        registers.condition = Condition.N
        outcome = TrapServices(BufferedConsole("k")).execute(0x20, registers, FakeMemory(), 0)
        self.assertEqual((outcome.r0, registers.read(0), registers.condition),
                         (0x6B, 0, Condition.N))

    def test_invalid_eof_value(self):
        for bad in (-1, 0x10000, True, "x"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    TrapServices(BufferedConsole(), eof_value=bad)


class TestBufferedConsole(unittest.TestCase):

    def test_feed_read_and_output(self):
        console = BufferedConsole("ab")
        console.feed("c")
        self.assertEqual([console.read_char() for _ in range(4)], ["a", "b", "c", None])
        console.write("x")
        console.write("y")
        self.assertEqual((console.output, console.pending_input), ("xy", ""))

    def test_types(self):
        with self.assertRaises(TypeError):
            BufferedConsole(b"x")
        with self.assertRaises(TypeError):
            BufferedConsole().write(1)


if __name__ == "__main__":
    unittest.main()
