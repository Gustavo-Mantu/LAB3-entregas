"""Pruebas de integración de los demos comparativos de demos_ide/: Booth y seno.

booth_lc3.asm / booth_nativo.asm   multiplican con Booth los siete pares de su tabla y
                                    comparan cada producto de 32 bits con el esperado.
seno_lc3.asm / seno_nativo.asm     calculan sen(30 grados) ~ x - x^3/6 en Q8.8 (demo
                                    didáctico, independiente del experimento S1) y comparan
                                    con x0080.

Se ensamblan y ejecutan con las herramientas reales del proyecto (lc3.toolchain, assembler,
simulator) y con la capa que usa la IDE (ide.core.toolchains). Las pruebas de Booth cuentan
las llamadas a BOOTH con la medición del benchmark comparativo; las del seno no usan nada del
benchmark comparativo. No escriben archivos. Las variantes (casos alterados, otra tabla, otro
ESPERADO) se obtienen cambiando el texto real de cada fuente en memoria.

Los productos de Booth se comparan con la aritmética de Python (X * Y en 32 bits) y los
valores del seno con el mismo cálculo en Q8.8 hecho en Python, no con una copia del código.
"""

import io
import math
import re
import unittest
from pathlib import Path

from assembler.assembler import assemble
from assembler.parser import parse_program
from assembler.symbols import build_symbol_table
from benchmark_comparativo.medicion import (
    VentanaLlamada, construir_lc3, construir_nativo, medir_lc3, medir_nativo,
)
from ide.core.toolchains import HALTED, LC3Toolchain, NativeToolchain
from lc3.simulator.result import StopReason
from lc3.simulator.runner import create_cpu
from lc3.toolchain import build
from simulator.cpu import CPU
from simulator.traps import ConsoleIO

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEMOS = PROJECT_ROOT / "demos_ide"
MAX_STEPS = 2_000_000

# ======================================================================
# Booth
# ======================================================================
BOOTH_CASES = ((3, 5), (-3, 5), (7, -4), (-8, -8), (0, 9), (127, -128), (-128, -128))
BOOTH_OK = "OK: 7 productos correctos"
ERROR_MESSAGE = "ERROR"

# Instrucciones ejecutadas con la tabla de siete casos: total del programa y, dentro de
# él, las siete llamadas a BOOTH (retorno incluido). El resto es el driver:
#   LC-3:   1 + 7 x 20 + 5 = 146     nativa: 1 + 7 x 18 + 6 = 133
BOOTH_LC3_TOTAL = 25907
BOOTH_LC3_CALLS = 25761
BOOTH_NATIVE_TOTAL = 1459
BOOTH_NATIVE_CALLS = 1326

# Tabla ampliada para la variante: todos los pares de estos valores (81 productos).
EDGE_VALUES = (-128, -127, -2, -1, 0, 1, 2, 126, 127)


def product_halves(x, y):
    """(PH, PL) de X * Y como entero de 32 bits en complemento a dos."""
    p = (x * y) % (1 << 32)
    return p >> 16, p & 0xFFFF


def word(value):
    return value & 0xFFFF


def table_rows(cases, lc3):
    """Texto de la tabla CASOS para `cases`, en la sintaxis de cada arquitectura."""
    lines = []
    for x, y in cases:
        ph, pl = product_halves(x, y)
        for value in (f"#{x}", f"#{y}", f"x{ph:04X}", f"x{pl:04X}", "#0", "#0"):
            lines.append(f"          .FILL {value}" if lc3 else f"    .FILL {value}")
    if lc3:
        lines[0] = "CASOS" + lines[0][5:]
        return "\n".join(lines) + "\n\n"
    return "CASOS:\n" + "\n".join(lines) + "\n\n"


def with_table(text, cases, lc3):
    """El fuente con otra tabla de casos y RESTANTES = len(cases)."""
    text, count = re.subn(r"(?ms)^CASOS\b.*?(?=^; -{20,})", lambda _m: table_rows(cases, lc3),
                          text)
    if count != 1:
        raise AssertionError("no se encontró una única tabla CASOS")
    text, count = re.subn(r"^(RESTANTES\s*:?\s*(?:\n\s*)?\.FILL\s+)#7\b",
                          rf"\g<1>#{len(cases)}", text, flags=re.MULTILINE)
    if count != 1:
        raise AssertionError("no se encontró RESTANTES = #7")
    return text


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise AssertionError(f"{old!r} debe aparecer una sola vez")
    return text.replace(old, new)


def run_lc3(text, root="demo"):
    outcome = build(text, None, (), root_name=root)
    if not outcome.ok:
        raise AssertionError("; ".join(str(d) for d in outcome.diagnostics))
    cpu = create_cpu(outcome.image)
    cpu.run(MAX_STEPS)
    return cpu, outcome.image


def native_program(text):
    encoded = assemble(text)
    symbols = dict(build_symbol_table(parse_program(text)).symbols)
    return encoded, symbols


def native_cpu(text):
    encoded, symbols = native_program(text)
    output = io.StringIO()
    cpu = CPU(io=ConsoleIO(io.StringIO(""), output))
    cpu.load_program(encoded.data, encoded.origin)
    return cpu, output, symbols


def run_native(text, max_steps=MAX_STEPS):
    cpu, output, symbols = native_cpu(text)
    cpu.run(max_steps)
    return cpu, output.getvalue(), symbols


class BoothLC3Test(unittest.TestCase):
    """booth_lc3.asm: tabla de 6 palabras por fila (X, Y, PH y PL esperados, PH y PL obtenidos)."""

    @classmethod
    def setUpClass(cls):
        cls.text = (DEMOS / "booth_lc3.asm").read_text(encoding="utf-8")
        cls.cpu, cls.image = run_lc3(cls.text)

    def row(self, cpu, image, index):
        base = image.address_of("demo", "CASOS") + 6 * index
        return [cpu.memory.read(base + k) for k in range(6)]

    def test_assembles_without_diagnostics(self):
        self.assertEqual(list(build(self.text, None, (), root_name="demo").diagnostics), [])

    def test_prints_ok_and_halts(self):
        result = self.cpu.result()
        self.assertIs(result.stop_reason, StopReason.HALTED)
        self.assertEqual(result.output, BOOTH_OK)
        self.assertEqual(result.state.instruction_count, BOOTH_LC3_TOTAL)

    def test_the_seven_products_and_both_halves(self):
        for index, (x, y) in enumerate(BOOTH_CASES):
            with self.subTest(x=x, y=y):
                row = self.row(self.cpu, self.image, index)
                ph, pl = product_halves(x, y)
                self.assertEqual(row[:4], [word(x), word(y), ph, pl])     # la tabla aprobada
                self.assertEqual(row[4:], [ph, pl])                      # lo que calculó BOOTH
        self.assertEqual(self.cpu.memory.read(self.image.address_of("demo", "ERRORES")), 0)

    def test_cases_include_negative_and_extreme_operands(self):
        operands = {value for case in BOOTH_CASES for value in case}
        self.assertTrue({-128, 127, 0} <= operands)
        self.assertTrue(any(x < 0 < y or y < 0 < x for x, y in BOOTH_CASES))
        self.assertTrue(any(x < 0 and y < 0 for x, y in BOOTH_CASES))

    def test_altered_expected_value_prints_error(self):
        text = replace_once(self.text, ".FILL x0040           ; -8 x -8 = 64",
                            ".FILL x0041           ; -8 x -8 = 64")
        cpu, image = run_lc3(text)
        self.assertEqual(cpu.output, ERROR_MESSAGE)
        self.assertEqual(cpu.memory.read(image.address_of("demo", "ERRORES")), 1)

    def test_altered_operand_prints_error(self):
        text = replace_once(self.text, "CASOS     .FILL #3", "CASOS     .FILL #4")
        cpu, _image = run_lc3(text)
        self.assertEqual(cpu.output, ERROR_MESSAGE)

    def test_wider_table_of_edge_values(self):
        cases = [(x, y) for x in EDGE_VALUES for y in EDGE_VALUES]
        cpu, image = run_lc3(with_table(self.text, cases, lc3=True))
        self.assertEqual(cpu.output, BOOTH_OK)
        for index, (x, y) in enumerate(cases):
            with self.subTest(x=x, y=y):
                self.assertEqual(self.row(cpu, image, index)[4:], list(product_halves(x, y)))

    def test_calls_to_booth(self):
        programa = construir_lc3(self.text)
        medicion = medir_lc3(programa, VentanaLlamada(programa.direccion("BOOTH")))
        self.assertEqual((medicion.estado, medicion.llamadas), ("HALTED", 7))
        self.assertEqual(medicion.dentro.instrucciones, BOOTH_LC3_CALLS)
        self.assertEqual(medicion.total.instrucciones, BOOTH_LC3_TOTAL)

    def test_ide_run(self):
        toolchain = LC3Toolchain()
        report = toolchain.run(toolchain.build(self.text, str(DEMOS / "booth_lc3.asm")))
        self.assertEqual((report.stop_reason, report.output), (HALTED, BOOTH_OK))


class BoothNativeTest(unittest.TestCase):
    """booth_nativo.asm: tabla de 12 bytes por fila, en el mismo orden que LC-3."""

    @classmethod
    def setUpClass(cls):
        cls.text = (DEMOS / "booth_nativo.asm").read_text(encoding="utf-8")
        cls.cpu, cls.output, cls.symbols = run_native(cls.text)

    def row(self, cpu, symbols, index):
        base = symbols["CASOS"] + 12 * index
        return [cpu.memory.read_word(base + 2 * k) for k in range(6)]

    def test_assembles(self):
        encoded, symbols = native_program(self.text)
        self.assertEqual(encoded.origin, 0x3000)
        for label in ("CASOS", "BOOTH", "RESTANTES", "ERRORES", "MSG_OK", "MSG_ERROR"):
            self.assertIn(label, symbols)

    def test_prints_ok_and_halts(self):
        self.assertTrue(self.cpu.halted)
        self.assertEqual(self.output, BOOTH_OK)
        self.assertEqual(self.cpu.instruction_count, BOOTH_NATIVE_TOTAL)

    def test_the_seven_products_and_both_halves(self):
        for index, (x, y) in enumerate(BOOTH_CASES):
            with self.subTest(x=x, y=y):
                row = self.row(self.cpu, self.symbols, index)
                ph, pl = product_halves(x, y)
                self.assertEqual(row[:4], [word(x), word(y), ph, pl])
                self.assertEqual(row[4:], [ph, pl])
        self.assertEqual(self.cpu.memory.read_word(self.symbols["ERRORES"]), 0)

    def test_same_table_as_lc3(self):
        lc3 = (DEMOS / "booth_lc3.asm").read_text(encoding="utf-8")
        fills = re.compile(r"\.FILL\s+(\S+)")
        start = re.compile(r"^CASOS\b", re.MULTILINE)

        def table(text):
            begin = start.search(text).start()
            return fills.findall(text[begin:text.index("; ----", begin)])

        self.assertEqual(table(self.text), table(lc3))
        self.assertEqual(len(table(self.text)), 6 * len(BOOTH_CASES))

    def test_altered_expected_value_prints_error(self):
        text = replace_once(self.text, ".FILL x0040             ; -8 x -8 = 64",
                            ".FILL x0041             ; -8 x -8 = 64")
        cpu, output, symbols = run_native(text)
        self.assertEqual(output, ERROR_MESSAGE)
        self.assertEqual(cpu.memory.read_word(symbols["ERRORES"]), 1)

    def test_altered_operand_prints_error(self):
        text = replace_once(self.text, "CASOS:\n    .FILL #3", "CASOS:\n    .FILL #4")
        _cpu, output, _symbols = run_native(text)
        self.assertEqual(output, ERROR_MESSAGE)

    def test_wider_table_of_edge_values(self):
        cases = [(x, y) for x in EDGE_VALUES for y in EDGE_VALUES]
        cpu, output, symbols = run_native(with_table(self.text, cases, lc3=False))
        self.assertEqual(output, BOOTH_OK)
        for index, (x, y) in enumerate(cases):
            with self.subTest(x=x, y=y):
                self.assertEqual(self.row(cpu, symbols, index)[4:], list(product_halves(x, y)))

    def test_calls_to_booth(self):
        programa = construir_nativo(self.text)
        medicion = medir_nativo(programa, VentanaLlamada(programa.direccion("BOOTH")))
        self.assertEqual((medicion.estado, medicion.llamadas), ("HALTED", 7))
        self.assertEqual(medicion.dentro.instrucciones, BOOTH_NATIVE_CALLS)
        self.assertEqual(medicion.total.instrucciones, BOOTH_NATIVE_TOTAL)

    def test_ide_run(self):
        toolchain = NativeToolchain()
        report = toolchain.run(toolchain.build(self.text, str(DEMOS / "booth_nativo.asm")))
        self.assertEqual((report.stop_reason, report.output), (HALTED, BOOTH_OK))
        self.assertEqual(report.instruction_count, BOOTH_NATIVE_TOTAL)


# ======================================================================
# Seno didáctico: sen(x) ~ x - x^3/6 en Q8.8
# ======================================================================
Q = 256                          # Q8.8: 256 representa 1,0
SENO_OK = "OK: sen(30 grados) = x0080 = 0.5 en Q8.8"
EXPECTED = 0x0080                # 0,5 en Q8.8

# Instrucciones ejecutadas por cada programa completo. La diferencia está en las dos
# divisiones por 256: LC-3 las hace con restas sucesivas (70 y 36 vueltas) y la ISA propia
# con SHR 8.
SENO_LC3_TOTAL = 1311
SENO_NATIVE_TOTAL = 866
IDE_NATIVE_LIMIT = NativeToolchain.default_max_steps
MAX_SHARE_OF_LIMIT = 0.6         # el demo nativo debe usar como mucho el 60 % del límite


def q88_values():
    """El cálculo del demo hecho en Python, con los mismos truncamientos."""
    x = round(math.pi / 6 * Q)               # 30 grados en radianes: 134
    x2 = x * x // Q                          # 70
    x3 = x2 * x // Q                         # 36
    term = x3 // 6                           # 6
    return {"X": x, "CUADRADO": x2, "CUBO": x3, "TERMINO": term, "SENO": x - term}


SENO_LABELS = ("X", "CUADRADO", "CUBO", "TERMINO", "SENO", "ESPERADO")


def lc3_values(cpu, image):
    return {label: cpu.memory.read(image.address_of("demo", label)) for label in SENO_LABELS}


def native_values(cpu, symbols):
    return {label: cpu.memory.read_word(symbols[label]) for label in SENO_LABELS}


class SenoArithmeticTest(unittest.TestCase):

    def test_values_in_python(self):
        self.assertEqual(q88_values(),
                         {"X": 134, "CUADRADO": 70, "CUBO": 36, "TERMINO": 6, "SENO": 128})
        self.assertEqual(q88_values()["SENO"], EXPECTED)

    def test_products_fit_in_16_bits_with_sign(self):
        values = q88_values()
        self.assertLess(values["X"] * values["X"], 0x8000)
        self.assertLess(values["CUADRADO"] * values["X"], 0x8000)


class SenoLC3Test(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.text = (DEMOS / "seno_lc3.asm").read_text(encoding="utf-8")
        cls.cpu, cls.image = run_lc3(cls.text)

    def test_assembles_without_diagnostics(self):
        self.assertEqual(list(build(self.text, None, (), root_name="demo").diagnostics), [])

    def test_prints_ok_and_halts(self):
        result = self.cpu.result()
        self.assertIs(result.stop_reason, StopReason.HALTED)
        self.assertEqual(result.output, SENO_OK)
        self.assertEqual(result.state.instruction_count, SENO_LC3_TOTAL)

    def test_intermediate_values_and_result(self):
        values = lc3_values(self.cpu, self.image)
        self.assertEqual(values, dict(q88_values(), ESPERADO=EXPECTED))
        self.assertEqual(self.cpu.result().state.registers[2], EXPECTED)  # SENO leído de memoria

    def test_comparison_uses_the_value_read_back_from_memory(self):
        # Se cambia SENO justo después de que el programa lo guarda: la comparación, que lo
        # vuelve a leer, da ERROR.
        outcome = build(self.text, None, (), root_name="demo")
        seno = outcome.image.address_of("demo", "SENO")
        cpu = create_cpu(outcome.image)
        for _ in range(MAX_STEPS):
            if cpu.memory.read(seno) != 0:
                break
            cpu.step()
        self.assertEqual(cpu.memory.read(seno), EXPECTED)
        cpu.memory.write(seno, EXPECTED + 1)
        cpu.run(MAX_STEPS)
        self.assertEqual(cpu.output, ERROR_MESSAGE)

    def test_divides_by_256(self):
        # La versión nativa divide por 256 con SHR 8; LC-3, restando la constante C256.
        self.assertEqual(self.cpu.memory.read(self.image.address_of("demo", "C256")), Q)

    def test_altered_expected_prints_error(self):
        text = replace_once(self.text, "ESPERADO  .FILL x0080", "ESPERADO  .FILL x0081")
        cpu, _image = run_lc3(text)
        self.assertEqual(cpu.output, ERROR_MESSAGE)

    def test_ide_run(self):
        toolchain = LC3Toolchain()
        report = toolchain.run(toolchain.build(self.text, str(DEMOS / "seno_lc3.asm")))
        self.assertEqual((report.stop_reason, report.output), (HALTED, SENO_OK))
        self.assertEqual(report.instruction_count, SENO_LC3_TOTAL)


class SenoNativeTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.text = (DEMOS / "seno_nativo.asm").read_text(encoding="utf-8")
        cls.cpu, cls.output, cls.symbols = run_native(cls.text, max_steps=IDE_NATIVE_LIMIT)

    def test_assembles(self):
        encoded, symbols = native_program(self.text)
        self.assertEqual(encoded.origin, 0x3000)
        # El driver lee los datos como R5 + 0, 2, ..., 10 bytes, con R5 = dirección de X.
        for offset, label in enumerate(SENO_LABELS):
            self.assertEqual(symbols[label], symbols["X"] + 2 * offset, label)

    def test_prints_ok_and_halts(self):
        self.assertTrue(self.cpu.halted)
        self.assertEqual(self.output, SENO_OK)
        self.assertEqual(self.cpu.instruction_count, SENO_NATIVE_TOTAL)

    def test_intermediate_values_and_result(self):
        values = native_values(self.cpu, self.symbols)
        self.assertEqual(values, dict(q88_values(), ESPERADO=EXPECTED))
        self.assertEqual(self.cpu.registers.read(2), EXPECTED)          # SENO leído de memoria

    def test_comparison_uses_the_value_read_back_from_memory(self):
        cpu, output, symbols = native_cpu(self.text)
        seno = symbols["SENO"]
        for _ in range(MAX_STEPS):
            if cpu.memory.read_word(seno) != 0:
                break
            cpu.step()
        self.assertEqual(cpu.memory.read_word(seno), EXPECTED)
        cpu.memory.write_word(seno, EXPECTED + 1)
        cpu.run(MAX_STEPS)
        self.assertEqual(output.getvalue(), ERROR_MESSAGE)

    def test_altered_expected_prints_error(self):
        text = replace_once(self.text, "    .FILL x0080             ; 0,5",
                            "    .FILL x0081             ; 0,5")
        _cpu, output, _symbols = run_native(text)
        self.assertEqual(output, ERROR_MESSAGE)

    def test_well_below_the_ide_limit(self):
        self.assertEqual(IDE_NATIVE_LIMIT, 100_000)
        self.assertLessEqual(self.cpu.instruction_count, MAX_SHARE_OF_LIMIT * IDE_NATIVE_LIMIT)

    def test_ide_run(self):
        toolchain = NativeToolchain()
        report = toolchain.run(toolchain.build(self.text, str(DEMOS / "seno_nativo.asm")))
        self.assertEqual((report.stop_reason, report.output), (HALTED, SENO_OK))
        self.assertEqual(report.instruction_count, SENO_NATIVE_TOTAL)


class SenoEquivalenceTest(unittest.TestCase):
    """Las dos versiones hacen las mismas operaciones con los mismos truncamientos."""

    def test_same_values_and_output(self):
        lc3_cpu, image = run_lc3((DEMOS / "seno_lc3.asm").read_text(encoding="utf-8"))
        native, output, symbols = run_native((DEMOS / "seno_nativo.asm").read_text(encoding="utf-8"))
        self.assertEqual(lc3_values(lc3_cpu, image), native_values(native, symbols))
        self.assertEqual(lc3_cpu.output, output)

    def test_same_data_in_both_sources(self):
        fills = {}
        for name in ("seno_lc3.asm", "seno_nativo.asm"):
            text = (DEMOS / name).read_text(encoding="utf-8")
            fills[name] = [re.search(rf"^{label}\b:?\s*(?:\n\s*)?\.FILL\s+(\S+)", text,
                                     re.MULTILINE).group(1) for label in SENO_LABELS]
        self.assertEqual(fills["seno_lc3.asm"], fills["seno_nativo.asm"])


if __name__ == "__main__":
    unittest.main()
