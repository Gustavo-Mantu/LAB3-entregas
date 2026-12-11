"""Pruebas de integración de los programas de demostración de la IDE (demos_ide/).

demo_lc3.asm y demo_nativo.asm multiplican A = 5 por B = 3 con sumas sucesivas, guardan
el producto en RES, lo vuelven a cargar y lo comparan con 15. Se ensamblan y ejecutan con
las herramientas reales del proyecto (lc3.toolchain, assembler, simulator) y con la capa
que usa la IDE (ide.core.toolchains), sin escribir archivos. La variante con B = 4 se
obtiene cambiando solo esa línea del fuente real.
"""

import io
import re
import unittest
from pathlib import Path

from assembler.assembler import assemble
from assembler.parser import parse_program
from assembler.symbols import build_symbol_table
from ide.core.toolchains import HALTED, LC3Toolchain, NativeToolchain
from lc3.simulator.result import StopReason
from lc3.simulator.runner import create_cpu
from lc3.toolchain import build
from simulator.cpu import CPU
from simulator.loader import LoadedProgram
from simulator.runner import RunStatus, run_program
from simulator.traps import ConsoleIO

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEMOS = PROJECT_ROOT / "demos_ide"
LC3_SOURCE = DEMOS / "demo_lc3.asm"
NATIVE_SOURCE = DEMOS / "demo_nativo.asm"

OK_MESSAGE = "OK: 5 x 3 = 15"
ERROR_MESSAGE = "ERROR"
MAX_STEPS = 10_000

# Instrucciones ejecutadas con B = 3. Con B = 4 el bucle da una vuelta más
# (ADD, ADD, BRp) y los dos finales (OK y ERROR) tienen la misma longitud.
LC3_INSTRUCTIONS = 22
NATIVE_INSTRUCTIONS = 24
EXTRA_LOOP_ITERATION = 3


def read_text(path):
    return path.read_text(encoding="utf-8")


def with_b(text, value):
    """El fuente con la palabra de B cambiada a `value` (solo esa línea)."""
    pattern = re.compile(r"^(B\s*:?\s*(?:\n\s*)?\.FILL\s+)#3\b", re.MULTILINE)
    changed, count = pattern.subn(rf"\g<1>#{value}", text)
    if count != 1:
        raise AssertionError(f"se esperaba una sola definición de B = #3, hay {count}")
    return changed


# ======================================================================
# LC-3
# ======================================================================
def build_lc3(text):
    outcome = build(text, str(LC3_SOURCE), ())
    if not outcome.ok:
        raise AssertionError("; ".join(str(d) for d in outcome.diagnostics))
    return outcome


def run_lc3(text):
    """Ejecuta en una CPU LC-3 nueva. Devuelve (cpu, outcome) para leer memoria."""
    outcome = build_lc3(text)
    cpu = create_cpu(outcome.image)
    cpu.run(MAX_STEPS)
    return cpu, outcome


def lc3_address(outcome, label):
    return outcome.image.address_of("demo_lc3", label)


class DemoLC3Test(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.text = read_text(LC3_SOURCE)

    def test_assembles_without_diagnostics(self):
        outcome = build_lc3(self.text)
        self.assertEqual(list(outcome.diagnostics), [])

    def test_prints_ok_and_halts(self):
        cpu, _outcome = run_lc3(self.text)
        result = cpu.result()
        self.assertIs(result.stop_reason, StopReason.HALTED)
        self.assertEqual(result.output, OK_MESSAGE)
        self.assertEqual(result.state.instruction_count, LC3_INSTRUCTIONS)

    def test_product_is_stored_and_reloaded(self):
        cpu, outcome = run_lc3(self.text)
        self.assertEqual(cpu.memory.read(lc3_address(outcome, "RES")), 15)
        registers = cpu.result().state.registers
        self.assertEqual(registers[2], 15)          # producto calculado
        self.assertEqual(registers[3], 15)          # producto leído de RES

    def test_comparison_uses_the_value_read_back_from_memory(self):
        # Se cambia RES justo después de que el programa lo guarda: si la comparación
        # usa lo que vuelve a leer de memoria, el resultado pasa a ser ERROR.
        outcome = build_lc3(self.text)
        res = lc3_address(outcome, "RES")
        cpu = create_cpu(outcome.image)
        for _ in range(MAX_STEPS):
            if cpu.memory.read(res) != 0:
                break
            cpu.step()
        self.assertEqual(cpu.memory.read(res), 15)
        cpu.memory.write(res, 7)
        cpu.run(MAX_STEPS)
        self.assertEqual(cpu.output, ERROR_MESSAGE)
        self.assertEqual(cpu.result().state.registers[3], 7)

    def test_b_equal_4_prints_error(self):
        cpu, outcome = run_lc3(with_b(self.text, 4))
        result = cpu.result()
        self.assertIs(result.stop_reason, StopReason.HALTED)
        self.assertEqual(result.output, ERROR_MESSAGE)
        self.assertEqual(cpu.memory.read(lc3_address(outcome, "RES")), 20)
        self.assertEqual(result.state.instruction_count,
                         LC3_INSTRUCTIONS + EXTRA_LOOP_ITERATION)

    def test_step_by_step_as_in_the_ide(self):
        toolchain = LC3Toolchain()
        report = toolchain.build(self.text, str(LC3_SOURCE))
        self.assertTrue(report.ok)
        session = toolchain.start(report)
        self.assertTrue(session.capabilities.step)
        pcs = [0x3000]
        while not session.finished:
            session.step()
            pcs.append(session.report().pc)
        self.assertEqual(session.state, HALTED)
        self.assertEqual(session.output, OK_MESSAGE)
        self.assertEqual(session.report().instruction_count, LC3_INSTRUCTIONS)
        self.assertEqual(pcs[:4], [0x3000, 0x3001, 0x3002, 0x3003])   # el PC avanza de a 1

    def test_ide_run(self):
        toolchain = LC3Toolchain()
        report = toolchain.run(toolchain.build(self.text, str(LC3_SOURCE)))
        self.assertEqual(report.stop_reason, HALTED)
        self.assertEqual(report.output, OK_MESSAGE)


# ======================================================================
# ISA nativa
# ======================================================================
def build_native(text):
    encoded = assemble(text)
    symbols = dict(build_symbol_table(parse_program(text)).symbols)
    return encoded, symbols


def run_native_cpu(text):
    """Ejecuta en una CPU nativa nueva. Devuelve (cpu, salida, símbolos)."""
    encoded, symbols = build_native(text)
    output = io.StringIO()
    cpu = CPU(io=ConsoleIO(io.StringIO(""), output))
    cpu.load_program(encoded.data, encoded.origin)
    cpu.run(MAX_STEPS)
    return cpu, output.getvalue(), symbols


def run_native(text):
    encoded, _symbols = build_native(text)
    return run_program(LoadedProgram(encoded.origin, encoded.data), max_steps=MAX_STEPS)


class DemoNativeTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.text = read_text(NATIVE_SOURCE)

    def test_assembles(self):
        encoded, symbols = build_native(self.text)
        self.assertEqual(encoded.origin, 0x3000)
        for label in ("A", "B", "RES", "MSG_OK", "MSG_ERROR"):
            self.assertIn(label, symbols)

    def test_data_offsets_match_the_code(self):
        # El código lee A, B y RES como R5 + 0, + 2 y + 4 bytes, con R5 = dirección de A.
        _encoded, symbols = build_native(self.text)
        self.assertEqual(symbols["B"], symbols["A"] + 2)
        self.assertEqual(symbols["RES"], symbols["A"] + 4)

    def test_prints_ok_and_halts(self):
        result = run_native(self.text)
        self.assertIs(result.status, RunStatus.HALTED)
        self.assertEqual(result.output, OK_MESSAGE)
        self.assertEqual(result.instruction_count, NATIVE_INSTRUCTIONS)

    def test_product_is_stored_and_reloaded(self):
        cpu, output, symbols = run_native_cpu(self.text)
        self.assertEqual(output, OK_MESSAGE)
        self.assertEqual(cpu.memory.read_word(symbols["RES"]), 15)
        self.assertEqual(cpu.registers.read(2), 15)     # producto calculado
        self.assertEqual(cpu.registers.read(3), 15)     # producto leído de RES

    def test_comparison_uses_the_value_read_back_from_memory(self):
        # Igual que en LC-3: se cambia RES después del STW y antes del LDW.
        encoded, symbols = build_native(self.text)
        output = io.StringIO()
        cpu = CPU(io=ConsoleIO(io.StringIO(""), output))
        cpu.load_program(encoded.data, encoded.origin)
        for _ in range(MAX_STEPS):
            if cpu.memory.read_word(symbols["RES"]) != 0:
                break
            cpu.step()
        self.assertEqual(cpu.memory.read_word(symbols["RES"]), 15)
        cpu.memory.write_word(symbols["RES"], 7)
        cpu.run(MAX_STEPS)
        self.assertEqual(output.getvalue(), ERROR_MESSAGE)
        self.assertEqual(cpu.registers.read(3), 7)

    def test_b_equal_4_prints_error(self):
        variant = with_b(self.text, 4)
        result = run_native(variant)
        self.assertIs(result.status, RunStatus.HALTED)
        self.assertEqual(result.output, ERROR_MESSAGE)
        self.assertEqual(result.instruction_count, NATIVE_INSTRUCTIONS + EXTRA_LOOP_ITERATION)
        cpu, _output, symbols = run_native_cpu(variant)
        self.assertEqual(cpu.memory.read_word(symbols["RES"]), 20)

    def test_pc_advances_by_two(self):
        encoded, _symbols = build_native(self.text)
        cpu = CPU(io=ConsoleIO(io.StringIO(""), io.StringIO()))
        cpu.load_program(encoded.data, encoded.origin)
        pcs = [cpu.registers.pc]
        for _ in range(3):
            cpu.step()
            pcs.append(cpu.registers.pc)
        self.assertEqual(pcs, [0x3000, 0x3002, 0x3004, 0x3006])

    def test_ide_run(self):
        toolchain = NativeToolchain()
        report = toolchain.run(toolchain.build(self.text, str(NATIVE_SOURCE)))
        self.assertEqual(report.stop_reason, HALTED)
        self.assertEqual(report.output, OK_MESSAGE)
        self.assertEqual(report.instruction_count, NATIVE_INSTRUCTIONS)


if __name__ == "__main__":
    unittest.main()
