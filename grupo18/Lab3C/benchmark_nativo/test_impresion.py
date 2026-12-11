"""
test_impresion.py - Pruebas de la cadena de impresión nativa (etapa N4).

Comparan las rutinas nativas con las rutinas LC-3 ORIGINALES (enlazadas desde la copia local del
benchmark, LC3_BENCHMARK_DIR) mediante el arnés de N2: estado HALT y salida byte por byte, sin
normalizar. Sin la copia del benchmark, las pruebas diferenciales se omiten.

Ejecutar desde la raíz del proyecto:
    python3 -B -m unittest benchmark_nativo.test_impresion -v
"""

import os
import unittest

from benchmark_nativo import impresion as I
from benchmark_nativo.arnes import Estado
from benchmark_nativo.construir import llamar

CARPETA = I.carpeta_benchmark()
SIN_BENCHMARK = "no se encontró la copia local del benchmark (LC3_BENCHMARK_DIR)"
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SALIDA_MAIN = os.path.join(RAIZ, "benchmark_lc3", "resultados", "salida_main.txt")

# Casos adicionales por formato: (R0, R1, n, texto esperado). Los textos son los que imprime
# el OUTVAL original (truncamiento incluido); la prueba exige que LC-3 y nativa los impriman.
ENTEROS = (
    (0x0000, 0, 0, "0"), (0x0001, 0, 0, "1"), (0xFFFF, 0, 0, "-1"), (0x002A, 0, 0, "42"),
    (0xFFD6, 0, 0, "-42"), (0x7FFF, 0, 0, "32767"), (0x8000, 0, 0, "-32768"),
    (0x2710, 0, 0, "10000"), (0x270F, 0, 0, "9999"), (0xD8F0, 0, 0, "-10000"),
    (0x0064, 0, 0, "100"),
)
Q3_12 = (
    (0x0000, 0, 12, "0"), (0x0001, 0, 12, "0.00024414"), (0x1000, 0, 12, "1"),
    (0xF000, 0, 12, "-1"), (0x7FFF, 0, 12, "7.999755858"), (0x8000, 0, 12, "-8"),
    (0x0800, 0, 12, "0.5"), (0xFFFF, 0, 12, "-0.00024414"),
)
Q7_8 = (
    (0x0000, 0, 8, "0"), (0x0001, 0, 8, "0.00390625"), (0x0100, 0, 8, "1"),
    (0xFF00, 0, 8, "-1"), (0x7FFF, 0, 8, "127.99609375"), (0x8000, 0, 8, "-128"),
    (0x0180, 0, 8, "1.5"), (0xFFFF, 0, 8, "-0.00390625"),
)
OTROS_Q = (
    (0x0000, 0x0000, 16, "0"), (0x0000, 0x0001, 16, "0.000015258"),
    (0xFFFF, 0xFFFF, 16, "-0.000015258"), (0x7FFF, 0xFFFF, 16, "32767.999984738"),
    (0x8000, 0x0000, 16, "-32768"), (0x0000, 0x8000, 16, "0.5"),
    (0x4000, 0, 15, "0.5"), (0xFFFF, 0, 15, "-0.000030517"), (0x4000, 0, 14, "1"),
    (0x0080, 0, 7, "1"), (0x0200, 0, 9, "1"),
)
# Hexadecimal y binario: valores límite y patrones; el texto se calcula con Python.
VALORES_BASE = (0x0000, 0xFFFF, 0x8000, 0x7FFF, 0x00FF, 0xA5A5, 0x1234, 0x000A, 0xFEDC)


def esperado_base(valor, selector):
    if selector == I.HEX:
        return f"Hexadecimal: {valor:04X}\n"
    return f"Binario: {valor:016b}\n"


class TablasTest(unittest.TestCase):
    """Datos del recorrido, sin simuladores."""

    def test_formatos_del_recorrido(self):
        usados = {n for *_, n, _ in I.CASOS_OUTVAL_RECORRIDO}
        self.assertEqual(usados, set(I.FORMATOS_MENU))
        self.assertEqual(len(I.CASOS_OUTVAL_RECORRIDO), 54)

    @unittest.skipUnless(os.path.isfile(SALIDA_MAIN), "falta resultados/salida_main.txt")
    def test_textos_iguales_a_la_salida_registrada(self):
        # Las líneas "(formato) valor" de la salida registrada del recorrido, en orden.
        nombres = {0: "int", 7: "Q8.7", 8: "Q7.8", 9: "Q6.9", 12: "Q3.12", 14: "Q1.14",
                   15: "Q0.15", 16: "Q15.16"}
        with open(SALIDA_MAIN, encoding="utf-8") as handle:
            registradas = [l for l in handle.read().split("\n") if l.startswith("(")]
        esperadas = [f"({nombres[n]}) {t}" for *_, n, t in I.CASOS_OUTVAL_RECORRIDO]
        self.assertEqual(registradas, esperadas)
        with open(SALIDA_MAIN, encoding="utf-8") as handle:
            texto = handle.read()
        for _, _, _, linea in I.CASOS_BASE_RECORRIDO:
            self.assertIn(linea, texto)


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class RecorridoTest(unittest.TestCase):
    """Las 54 llamadas a OUTVAL del recorrido automático, en una sola ejecución por ISA."""

    @classmethod
    def setUpClass(cls):
        cls.casos = [(r0, r1, n) for _, _, r0, r1, n, _ in I.CASOS_OUTVAL_RECORRIDO]
        cls.r = I.comparar_outval(cls.casos, CARPETA)

    def test_salida_identica_y_halt(self):
        c = self.r.comparacion
        self.assertTrue(c.coinciden, c.informe())
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.lc3.salida, I.texto_esperado_recorrido())
        self.assertEqual(c.nativa.salida, I.texto_esperado_recorrido())

    def test_contadores(self):
        # LC-3: la suma de sumover, todec, circlsh, outval y from_qm_n del informe del
        # recorrido completo (benchmark_lc3/resultados/informe.md): 103 286.
        self.assertEqual(self.r.rutina_lc3, 103_286)
        self.assertEqual(self.r.rutina_nativa, 115_482)
        self.assertEqual((self.r.llamadas_lc3, self.r.llamadas_nativa), (54, 54))
        self.assertTrue(self.r.mediciones_consistentes)

    def test_desglose_por_modulo(self):
        d = I.desglose_por_modulo(self.casos, CARPETA)
        # Columna LC-3 = "MAIN (n)" por módulo en el informe del recorrido completo.
        self.assertEqual({m: v[0] for m, v in d.items()},
                         {"g27_outval": 1_518, "g27_todec": 44_757, "g27_sumover": 49_625,
                          "g27_from_qm_n": 996, "g27_circlsh": 6_390})
        self.assertEqual(sum(v[0] for v in d.values()), self.r.rutina_lc3)
        self.assertEqual(sum(v[1] for v in d.values()), self.r.rutina_nativa)

    def test_hexadecimal_y_binario_del_recorrido(self):
        r = I.comparar_base([(v, s) for _, v, s, _ in I.CASOS_BASE_RECORRIDO], CARPETA)
        self.assertTrue(r.coinciden, r.comparacion.informe())
        self.assertEqual(r.comparacion.nativa.salida,
                         b"Hexadecimal: 053E\nBinario: 1111101111001010\n")
        self.assertEqual((r.rutina_lc3, r.rutina_nativa), (307, 367))
        self.assertEqual(r.llamadas_lc3, 2)
        self.assertTrue(r.mediciones_consistentes)


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class FormatosTest(unittest.TestCase):
    """Casos pequeños por formato: LC-3 original contra nativa, byte por byte."""

    def _comparar(self, casos):
        r = I.comparar_outval([(a, b, n) for a, b, n, _ in casos], CARPETA)
        c = r.comparacion
        self.assertTrue(c.coinciden, c.informe())
        esperado = "".join(t + "\n" for *_, t in casos).encode("ascii")
        self.assertEqual(c.lc3.salida, esperado)
        self.assertEqual(c.nativa.salida, esperado)
        self.assertEqual(r.llamadas_lc3, len(casos))
        self.assertTrue(r.mediciones_consistentes)
        return r

    def test_enteros(self):
        self._comparar(ENTEROS)

    def test_q3_12(self):
        self._comparar(Q3_12)

    def test_q7_8(self):
        self._comparar(Q7_8)

    def test_q15_16_y_otros_q(self):
        self._comparar(OTROS_Q)

    def test_una_llamada_por_caso(self):
        # Contadores de una sola llamada: el entero 0 y el Q7.8 1.5.
        cero = self._comparar(((0, 0, 0, "0"),))
        self.assertEqual(cero.llamadas_lc3, 1)
        self.assertGreater(cero.rutina_lc3, 0)
        self.assertGreater(cero.rutina_nativa, 0)
        # Fuera de OUTVAL solo queda el driver. LC-3: LEA + 8 por fila + 3 al final (LDR, BRn,
        # HALT). Nativa: LEA, LDW, LEA + 9 por fila + 3 al final (LDW, BRn, HALT).
        self.assertEqual(cero.comparacion.lc3.instrucciones - cero.rutina_lc3, 1 + 8 + 3)
        self.assertEqual(cero.comparacion.nativa.instrucciones - cero.rutina_nativa, 3 + 9 + 3)

    def test_hexadecimal_y_binario(self):
        casos = [(v, s) for v in VALORES_BASE for s in (I.HEX, I.BIN)]
        r = I.comparar_base(casos, CARPETA)
        self.assertTrue(r.coinciden, r.comparacion.informe())
        esperado = "".join(esperado_base(v, s) for v, s in casos).encode("ascii")
        self.assertEqual(r.comparacion.nativa.salida, esperado)
        self.assertEqual(r.llamadas_lc3, len(casos))

    def test_espacios_y_saltos_exactos(self):
        r = I.comparar_base([(0x053E, I.HEX)], CARPETA)
        salida = r.comparacion.nativa.salida
        self.assertTrue(salida.startswith(b"Hexadecimal: 0"))      # un solo espacio
        self.assertTrue(salida.endswith(b"\n") and salida.count(b"\n") == 1)
        self.assertNotIn(b"\r", salida)
        r = I.comparar_outval([(0xFFFF, 0, 0)], CARPETA)
        self.assertEqual(r.comparacion.nativa.salida, b"-1\n")


class AbiTest(unittest.TestCase):
    """Cada rutina nativa respeta su contrato de N1 (llamar comprueba R6, R7 y preservados)."""

    @classmethod
    def setUpClass(cls):
        cls.imagen = I.imagen_outval([])

    def _llamar(self, rutina, registros):
        r = llamar(self.imagen, rutina, registros)
        self.assertTrue(r.ok, r.problemas)
        return r

    def test_outval(self):
        r = self._llamar("OUTVAL", {0: 0x0DD4, 1: 0xF8C3, 2: 8, 3: 0x3333, 4: 0x4444,
                                    5: 0x5555})
        self.assertEqual(r.salida_texto, "13.828125\n")

    def test_todec(self):
        buffer = self.imagen.exportados["BUFFER"]
        r = self._llamar("TODEC", {0: 0xFF9A, 1: 0xE87C, 2: buffer, 3: 0, 4: 0x4444,
                                   5: 0x5555})
        self.assertEqual(r.salida[2], buffer)
        cpu = r.cpu
        texto = bytes(cpu.memory.read_byte(buffer + i) for i in range(14))
        self.assertEqual(texto, b"-101.09185791\x00")

    def test_from_qm_n_y_circlsh(self):
        r = self._llamar("FROM_QM_N", {0: 0xFF00, 1: 8, 2: 0x2222, 3: 0x3333})
        self.assertEqual(r.salida[:2], (0xFFFF, 0x0000))           # -1.0 en Q15.16
        r = self._llamar("CIRCLSH", {0: 0x8001, 1: 0x4000, 2: 1})
        self.assertEqual(r.salida[:2], (0x0002, 0x8001))

    def test_sumover_e8(self):
        r = self._llamar("SUMOVER", {0: 0xFFFF, 1: 0x0001, 2: 0})
        self.assertEqual((r.salida[0], r.salida[2]), (0x0000, 1))

    def test_hex_y_bin(self):
        r = self._llamar("SUB_BASE_HEX", {0: 0xBEEF, 1: 0x1111})
        self.assertEqual(r.salida_texto, "Hexadecimal: BEEF\n")
        r = self._llamar("SUB_BASE_BIN", {0: 0x0005, 1: 0x1111, 4: 0x4444, 5: 0x5555})
        self.assertEqual(r.salida_texto, "Binario: 0000000000000101\n")


if __name__ == "__main__":
    unittest.main()
