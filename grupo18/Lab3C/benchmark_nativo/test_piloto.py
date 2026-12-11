"""
test_piloto.py - Pruebas del piloto de integración N3 (g4 EXP_RAPIDA y g21 Seno Taylor).

Necesitan la copia local del benchmark (LC3_BENCHMARK_DIR, por defecto
/home/gregor/Escritorio/benchmark_actual): sin ella se omiten. No modifican ni regeneran nada.
Las pruebas de g21 ejecutan unas 300 000 instrucciones por caso en cada ISA (unos segundos).

Ejecutar desde la raíz del proyecto:
    python3 -B -m unittest benchmark_nativo.test_piloto -v
"""

import unittest
from types import SimpleNamespace
from unittest import mock

from benchmark_comparativo import seno_taylor
from benchmark_nativo import piloto
from benchmark_nativo.arnes import Estado, ejecutar_y_comparar
from benchmark_nativo.construir import llamar
from benchmark_nativo.piloto import (
    CASOS_G4, OPERACIONES, carpeta_benchmark, ejecutar_caso, imagen_nativa,
    operandos_del_menu, programa_lc3, salida_esperada, seleccionar_variante_g21,
)

CARPETA = carpeta_benchmark()
SIN_BENCHMARK = "no se encontró la copia local del benchmark (LC3_BENCHMARK_DIR)"

# Casos de g21: el del menú, un resultado negativo (cuadrante 3) y dos entradas inválidas de S1.
CASOS_G21_PRUEBA = ((600, 0), (2250, 0), (3601, 0), (0xFFFF, 0))


class SalidaEsperadaTest(unittest.TestCase):

    def test_formato(self):
        self.assertEqual(salida_esperada(0xFFE0, 5), b"R0=xFFE0 R1=x0005\n")
        self.assertEqual(salida_esperada(-1, 0x1A), b"R0=xFFFF R1=x001A\n")

    def test_casos_g4_son_los_c5_existentes(self):
        self.assertEqual(CASOS_G4, ((0xFFFE, 5), (7, 0), (3, 4), (0xFFFD, 3), (2, 14)))


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class MenuTest(unittest.TestCase):

    def test_operandos_del_bloque_automatico(self):
        self.assertEqual(operandos_del_menu(12, CARPETA), (0xFFFE, 0x0005))
        self.assertEqual(operandos_del_menu(2, CARPETA), (600, 0))

    def test_operacion_inexistente(self):
        with self.assertRaises(ValueError):
            operandos_del_menu(99, CARPETA)


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class G4Test(unittest.TestCase):

    def test_caso_del_menu(self):
        r = ejecutar_caso("g4", "E10", 0xFFFE, 5, CARPETA)
        c = r.comparacion
        self.assertTrue(c.coinciden, c.informe())
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.lc3.salida, b"R0=xFFE0 R1=x0005\n")   # -32, como en C6 op. 12
        self.assertTrue(r.coincide_con_oraculo)
        self.assertTrue(r.mediciones_consistentes)
        self.assertEqual((r.rutina_lc3, r.rutina_nativa), (218, 198))
        self.assertEqual((c.lc3.instrucciones, c.nativa.instrucciones), (537, 331))

    def test_casos_c5(self):
        resultados = [ejecutar_caso("g4", "E10", r0, r1, CARPETA) for r0, r1 in CASOS_G4]
        for r in resultados:
            with self.subTest(r0=r.r0, r1=r.r1):
                self.assertTrue(r.equivalente, r.describir())
        # Mismas sumas que el README de benchmark_comparativo (E10, grupo C5: 2575 / 2475).
        self.assertEqual(sum(r.rutina_lc3 for r in resultados), 2575)
        self.assertEqual(sum(r.rutina_nativa for r in resultados), 2475)

    def test_abi_de_la_rutina_nativa(self):
        imagen = imagen_nativa(OPERACIONES["g4"], "E10", 0xFFFE, 5)
        r = llamar(imagen, piloto.GLOBAL_RUTINA, {0: 0xFFFE, 1: 5, 2: 0x2B2B, 3: 0x3C3C,
                                                  4: 0x4D4D, 5: 0x5E5E})
        self.assertTrue(r.ok, r.problemas)
        self.assertEqual(r.salida[0], 0xFFE0)

    def test_diferencia_detectada(self):
        # Exponente distinto en la versión nativa: la diferencia se localiza en la salida.
        c = ejecutar_y_comparar(programa_lc3(OPERACIONES["g4"], 0xFFFE, 5, CARPETA),
                                imagen_nativa(OPERACIONES["g4"], "E10", 0xFFFE, 4))
        self.assertFalse(c.coinciden)
        self.assertEqual(c.primera_diferencia, 4)            # "R0=xFFE0" contra "R0=x0010"
        self.assertEqual((c.byte_lc3, c.byte_nativo), (ord("F"), ord("0")))


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class G21Test(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.elegida, cls.resultados = seleccionar_variante_g21(CASOS_G21_PRUEBA, CARPETA)

    def test_las_dos_variantes_son_equivalentes(self):
        for variante, rs in self.resultados.items():
            for r in rs:
                with self.subTest(variante=variante, r0=r.r0):
                    self.assertTrue(r.coinciden, r.comparacion.informe())
                    self.assertIs(r.comparacion.nativa.estado, Estado.HALTED)
                    self.assertTrue(r.coincide_con_oraculo)
                    self.assertTrue(r.mediciones_consistentes)

    def test_caso_del_menu(self):
        nf, nd = self.resultados["N-F"][0], self.resultados["N-D"][0]
        self.assertEqual(nf.comparacion.lc3.salida, b"R0=x0DDB R1=x0000\n")  # C6 op. 2
        self.assertEqual(nf.rutina_lc3, 221_428)
        self.assertEqual(nf.rutina_nativa, 224_866)
        self.assertEqual(nd.rutina_nativa, 142_098)

    def test_contadores_segun_los_modelos_de_s1(self):
        modelos = {"N-F": seno_taylor.modelo_costo_nativo, "N-D": seno_taylor.modelo_costo_nd}
        for variante, rs in self.resultados.items():
            for r in rs:
                with self.subTest(variante=variante, r0=r.r0):
                    self.assertEqual(r.rutina_lc3, sum(seno_taylor.modelo_costo(r.r0).values()))
                    self.assertEqual(r.rutina_nativa, sum(modelos[variante](r.r0).values()))

    def test_entradas_invalidas(self):
        for variante, rs in self.resultados.items():
            for r in rs[2:]:
                with self.subTest(variante=variante, r0=r.r0):
                    self.assertEqual(r.comparacion.nativa.salida, b"R0=xFFFF R1=x0000\n")

    def test_seleccion(self):
        self.assertEqual(self.elegida, "N-D")

    def test_abi_con_entrada_invalida(self):
        for variante in ("N-F", "N-D"):
            imagen = imagen_nativa(OPERACIONES["g21"], variante, 3601, 0)
            r = llamar(imagen, piloto.GLOBAL_RUTINA, {0: 3601, 1: 0x1B1B, 2: 0x2C2C,
                                                      3: 0x3D3D, 4: 0x4E4E, 5: 0x5F5F})
            with self.subTest(variante=variante):
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual(r.salida[0], 0xFFFF)


class ConsistenciaTest(unittest.TestCase):
    """mediciones_consistentes, sin simuladores."""

    def _resultado(self, **cambios):
        ejecucion = SimpleNamespace(instrucciones=10, salida=b"")
        campos = dict(operacion="g4", variante="E10", r0=0, r1=0,
                      comparacion=SimpleNamespace(lc3=ejecucion, nativa=ejecucion),
                      rutina_lc3=5, rutina_nativa=5, llamadas_lc3=1, llamadas_nativa=1,
                      total_medicion_lc3=10, total_medicion_nativa=10, oraculo=0)
        campos.update(cambios)
        return piloto.ResultadoCaso(**campos)

    def test_consistente(self):
        self.assertTrue(self._resultado().mediciones_consistentes)

    def test_inconsistencias(self):
        for cambio in ({"llamadas_lc3": 0}, {"llamadas_nativa": 2},
                       {"total_medicion_lc3": 11}, {"total_medicion_nativa": 9}):
            with self.subTest(cambio=cambio):
                self.assertFalse(self._resultado(**cambio).mediciones_consistentes)


class SeleccionTest(unittest.TestCase):
    """Regla de selección, sin simuladores."""

    def _elegir(self, equivalencias):
        def falso(clave, variante, r0, r1, carpeta):
            return SimpleNamespace(equivalente=equivalencias[variante])
        with mock.patch.object(piloto, "ejecutar_caso", side_effect=falso):
            return seleccionar_variante_g21([(600, 0)], "carpeta")[0]

    def test_reglas(self):
        self.assertEqual(self._elegir({"N-F": True, "N-D": True}), "N-D")
        self.assertEqual(self._elegir({"N-F": True, "N-D": False}), "N-F")
        self.assertEqual(self._elegir({"N-F": False, "N-D": True}), "N-D")
        self.assertIsNone(self._elegir({"N-F": False, "N-D": False}))


if __name__ == "__main__":
    unittest.main()
