"""
CPU LC-3 con el benchmark real (38 archivos originales, sin modificarlos).

Se leen desde LC3_BENCHMARK_DIR o /home/gregor/Escritorio/benchmark_actual; si la
carpeta no existe, se omiten.

Qué se verifica y qué NO:
  - la imagen enlazada se carga, el PC inicial es image.entry y R6 vale xFE00;
  - un tramo controlado de instrucciones se ejecuta sin errores;
  - la ejecución completa de main_grupo27 (modo automático del menú, sin entrada)
    termina en HALT, con la pila equilibrada, y la salida contiene resultados que
    son MATEMÁTICAMENTE conocidos (MCD, MCM, potencia entera).
  - NO se compara contra la salida del simulador de la cátedra: no hay una salida
    de referencia en el proyecto. Que el resto de los valores sea correcto queda
    pendiente de esa comparación.
"""

import glob
import os
import unittest

from lc3.assembler.assembler import assemble_file
from lc3.linker import Linker
from lc3.simulator.result import StopReason
from lc3.simulator.runner import create_cpu, run_image
from tests._lc3_support import BENCHMARK_DIR


@unittest.skipUnless(os.path.isdir(BENCHMARK_DIR), f"no se encontró el benchmark en {BENCHMARK_DIR}")
class TestBenchmarkExecution(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        paths = ([os.path.join(BENCHMARK_DIR, "main_grupo27.asm")]
                 + sorted(glob.glob(os.path.join(BENCHMARK_DIR, "lib", "*.asm"))))
        cls.image = Linker().link([assemble_file(p) for p in paths], root="main_grupo27")
        cls.full = run_image(cls.image, max_steps=2_000_000)

    def test_image_is_loaded_and_pc_starts_at_the_entry(self):
        cpu = create_cpu(self.image)
        self.assertEqual(cpu.registers.pc, self.image.entry)
        self.assertEqual(cpu.registers.pc, 0x3000)
        self.assertEqual(cpu.registers.read(6), 0xFE00)
        for address in (0x3000, 0x3FFF, 0x4ED7):
            self.assertEqual(cpu.memory.read(address), self.image.word_at(address))
        self.assertEqual(cpu.memory.words_written, 7896)

    def test_controlled_number_of_instructions(self):
        cpu = create_cpu(self.image)
        self.assertIs(cpu.run(1000), StopReason.STEP_LIMIT)
        self.assertEqual(cpu.instruction_count, 1000)
        self.assertIsNone(cpu.result().error)

    def test_full_run_reaches_halt(self):
        result = self.full
        self.assertIs(result.stop_reason, StopReason.HALTED, result.error)
        self.assertIsNone(result.error)
        self.assertEqual(result.registers[6], 0xFE00)       # pila equilibrada al terminar
        self.assertEqual(result.trap_counts[0x25], 1)
        self.assertEqual(result.os_instructions, 0)

    def test_mathematically_known_results_in_the_output(self):
        output = self.full.output
        self.assertIn("==MAXIMO COMUN DIVISOR==\n(int) 48\n(int) 18\n(int) 6\n", output)
        self.assertIn("==MINIMO COMUN MULTIPLO==\n(int) 16\n(int) 38\n(int) 304\n", output)
        self.assertIn("(EXPONENCIACION BINARIA)==\n(int) -2\n(int) 5\n(int) -32\n", output)


if __name__ == "__main__":
    unittest.main()
