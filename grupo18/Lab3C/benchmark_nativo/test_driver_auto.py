"""
test_driver_auto.py - Pruebas del driver automático nativo (etapa N5).

Comparan el menú nativo (MENU_AUTO) con el MAIN_MENU LC-3 ORIGINAL ejecutando el mismo bloque
(filtrado a las operaciones integradas), con el arnés de N2: HALT y salida byte por byte, sin
normalizar; además, los resultados que el menú guarda en el bloque. Necesitan la copia local del
benchmark (LC3_BENCHMARK_DIR); sin ella se omiten. La operación 2 ejecuta unas 225 000
instrucciones LC-3 por corrida: la clase completa tarda alrededor de un minuto.

Ejecutar desde la raíz del proyecto:
    python3 -B -m unittest benchmark_nativo.test_driver_auto -v
"""

import os
import re
import unittest

from benchmark_nativo import driver_auto as D
from benchmark_nativo.arnes import Estado
from benchmark_nativo.construir import llamar

CARPETA = D.carpeta_benchmark()
SIN_BENCHMARK = "no se encontró la copia local del benchmark (LC3_BENCHMARK_DIR)"

# Resultados que el menú guardó en el recorrido completo (informes C6: "Resultado guardado").
RESULTADOS_C6 = {
    1: (0xF370, 0), 2: (0x0DDB, 0), 3: (0x376C, 0), 4: (0x376B, 0), 5: (0x2001, 0),
    6: (0x053E, 0), 7: (0xFBCA, 0), 8: (0x042D, 0), 9: (0x0002, 0x1700), 10: (0x02B8, 0),
    11: (0xE000, 0), 12: (0xFFE0, 0), 13: (0x9BE8, 0), 14: (0xFF9B, 0xE87C), 15: (0x9BE8, 0),
    16: (0x01F7, 0), 17: (0x01F8, 0), 18: (0x2DB7, 0), 19: (0x0059, 0), 20: (0x0B18, 0),
    21: (0x0006, 0), 22: (0x0130, 0), 23: (0x055D, 0),
}
# Instrucciones LC-3 de cada operación aislada (informes C6: "HALTED tras N instrucciones"):
# el driver C6 tiene la misma forma que fuente_driver_lc3.
TOTALES_C6 = {
    1: 5_587, 2: 225_906, 3: 6_926, 4: 6_886, 5: 4_821, 6: 510, 7: 509, 8: 6_979,
    9: 10_698, 10: 7_680, 11: 1_646, 12: 875, 13: 12_516, 14: 8_511, 15: 13_123,
    16: 9_055, 17: 10_288, 18: 6_326, 19: 5_557, 20: 6_404, 21: 757, 22: 845, 23: 6_044,
}

SALIDA_OP12 = (b"\n\n==POTENCIACION (EXPONENCIACION BINARIA)==\n"
               b"(int) -2\n(int) 5\n(int) -32\n")
SALIDA_OP2 = (b"\n\n==SENO TRIGONOMETRICO (TAYLOR)==\n"
              b"(int) 600\n(Q3.12) 0.865966796\n")


class TablaTest(unittest.TestCase):
    """Tabla de operaciones, sin simuladores."""

    def test_integradas_y_pendientes(self):
        # 23/23 operaciones integradas.
        self.assertEqual(D.INTEGRADAS, tuple(range(1, 24)))
        self.assertEqual(sorted(D.OPERACIONES), list(range(1, 24)))
        for indice, op in D.OPERACIONES.items():
            with self.subTest(indice=indice):
                self.assertEqual(op.integrada, op.motivo is None)

    def test_tabla_nativa_coincide_con_la_declarada(self):
        with open(D.MENU_AUTO, encoding="utf-8") as handle:
            texto = handle.read()
        tabla = re.findall(r"\.FILL (mm_\w+)\s+; (\d+) ", texto)
        self.assertEqual([int(i) for _, i in tabla], list(range(24)))
        for nodo, indice in tabla[1:]:
            with self.subTest(indice=indice):
                pendiente = nodo == "mm_nodo_pendiente"
                self.assertEqual(pendiente, not D.OPERACIONES[int(indice)].integrada)


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class OriginalTest(unittest.TestCase):
    """Datos tomados del benchmark original (solo lectura)."""

    def test_bloque_real(self):
        verbosidad, ops = D.bloque_real(CARPETA)
        self.assertEqual(verbosidad, 1)
        self.assertEqual([i for i, _, _ in ops], list(range(1, 24)))
        self.assertEqual(ops[1], (2, 600, 0))
        self.assertEqual(ops[11], (12, 0xFFFE, 5))
        self.assertEqual(ops[7], (8, 0x045B, 0))
        self.assertEqual(ops[10], (11, 0xFE00, 5))
        self.assertEqual(ops[14], (15, 0x0DD4, 0xF8C3))

    def test_textos_iguales_a_los_del_menu_original(self):
        with open(os.path.join(CARPETA, "lib", "g27_main_menu_PROGRESO.asm"),
                  encoding="utf-8") as handle:
            original = dict(re.findall(r'^main_menu_(\w+_text)\s+\.STRINGZ (".*")', handle.read(),
                                       re.MULTILINE))
        with open(D.MENU_AUTO, encoding="utf-8") as handle:
            nativo = dict(re.findall(r'^mm_(\w+_text):\n\s+\.STRINGZ (".*")', handle.read(),
                                     re.MULTILINE))
        self.assertEqual(len(nativo), 17 + 23)                  # prefijos + títulos (23/23)
        for nombre, texto in nativo.items():
            with self.subTest(nombre=nombre):
                self.assertEqual(texto, original[nombre])


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class DriverTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.verbosidad, cls.ops = D.bloque_real(CARPETA)

    def _bloque(self, indices):
        return D.seleccionar(self.ops, indices)

    def _verificar(self, r):
        c = r.comparacion
        self.assertTrue(c.coinciden, c.informe())
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(r.resultados_lc3, r.resultados_nativos)
        self.assertTrue(r.coinciden)
        # R6 vuelve al valor inicial del driver (xFE00) después de MENU_AUTO.
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_solo_operacion_12(self):
        r = D.comparar_driver(self._bloque([12]), CARPETA)
        self._verificar(r)
        self.assertEqual(r.comparacion.nativa.salida, SALIDA_OP12)
        self.assertEqual(r.resultados_nativos, {12: RESULTADOS_C6[12]})
        self.assertEqual(r.pendientes, ())
        self.assertEqual(r.comparacion.lc3.instrucciones, TOTALES_C6[12])
        self.assertEqual((r.rutinas_lc3, r.rutinas_nativas), (218, 198))   # como en N3
        self.assertEqual((r.impresion_lc3, r.driver_lc3), (518, 139))
        self.assertEqual((r.comparacion.nativa.instrucciones, r.impresion_nativa,
                          r.driver_nativo), (933, 566, 169))

    def test_solo_operacion_2(self):
        r = D.comparar_driver(self._bloque([2]), CARPETA)
        self._verificar(r)
        self.assertEqual(r.comparacion.nativa.salida, SALIDA_OP2)
        self.assertEqual(r.resultados_nativos, {2: RESULTADOS_C6[2]})
        self.assertEqual(r.comparacion.lc3.instrucciones, TOTALES_C6[2])
        self.assertEqual((r.rutinas_lc3, r.rutinas_nativas), (221_428, 142_098))  # L-F / N-D

    def test_operaciones_2_y_12(self):
        r = D.comparar_driver(self._bloque([2, 12]), CARPETA, medir_costos=False)
        self._verificar(r)
        self.assertEqual(r.comparacion.nativa.salida, SALIDA_OP2 + SALIDA_OP12)
        self.assertEqual(r.resultados_nativos, {2: RESULTADOS_C6[2], 12: RESULTADOS_C6[12]})

    def test_orden_del_bloque(self):
        invertido = list(reversed(self._bloque([2, 12])))
        r = D.comparar_driver(invertido, CARPETA, medir_costos=False)
        self._verificar(r)
        self.assertEqual(r.comparacion.nativa.salida, SALIDA_OP12 + SALIDA_OP2)

    def test_otras_integradas_contra_c6(self):
        # Operaciones 8, 11 y 15: cada una sola, total LC-3 igual al de C6 y mismo resultado.
        for indice in (8, 11, 15):
            with self.subTest(indice=indice):
                r = D.comparar_driver(self._bloque([indice]), CARPETA, medir_costos=False)
                self._verificar(r)
                self.assertEqual(r.comparacion.lc3.instrucciones, TOTALES_C6[indice])
                self.assertEqual(r.resultados_nativos, {indice: RESULTADOS_C6[indice]})

    def test_modo_silencioso(self):
        r = D.comparar_driver(self._bloque([8, 11, 12, 15]), CARPETA, verbosidad=0,
                              medir_costos=False)
        self._verificar(r)
        self.assertEqual(r.comparacion.nativa.salida, b"")
        self.assertEqual(r.resultados_nativos,
                         {i: RESULTADOS_C6[i] for i in (8, 11, 12, 15)})

    @unittest.skipIf(all(op.integrada for op in D.OPERACIONES.values()),
                     "todas las operaciones están integradas (23/23)")
    def test_solo_pendientes(self):
        # N9.3: la 21 dejó de ser pendiente; N9.4: la 22 también. Se usa la 19 (pendiente).
        # N12: la 1 también pasó a integrada. En su lugar va la 13 (pendiente).
        r = D.comparar_driver(self._bloque([13, 19]), CARPETA, medir_costos=False)
        self._verificar(r)
        self.assertEqual(r.comparacion.nativa.salida, b"")
        self.assertEqual(r.pendientes, (13, 19))
        self.assertEqual(r.ejecutadas, ())

    def test_bloque_real_completo(self):
        # 23/23 operaciones integradas (0 pendientes). Op 14 corrige el falso acarreo de g3 LC-3
        # (-100.09185791 / 0xFF9B:0xE87C frente a -101.09185791 / 0xFF9A:0xE87C en LC-3).
        r = D.comparar_driver(self.ops, CARPETA)
        c = r.comparacion
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)
        self.assertEqual([i for i, _, _ in r.ejecutadas], list(range(1, 24)))
        self.assertEqual(r.pendientes, ())
        self.assertEqual(r.resultados_nativos, RESULTADOS_C6)
        self.assertEqual({k: v for k, v in r.resultados_lc3.items() if k != 14},
                         {k: v for k, v in RESULTADOS_C6.items() if k != 14})
        self.assertEqual(r.resultados_lc3[14], (0xFF9A, 0xE87C))
        self.assertEqual(len(c.nativa.salida), 1617)
        self.assertEqual(len(c.lc3.salida), 1617)
        self.assertEqual(c.lc3.salida.replace(b"-101.09185791", b"-100.09185791", 1),
                         c.nativa.salida)
        self.assertEqual(c.lc3.instrucciones, 357_503)
        self.assertEqual(c.nativa.instrucciones, 286_572)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3),
                         (248_361, 103_286, 5_856))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (168_654, 115_477, 2_441))
        self.assertEqual((r.pendientes_total, r.pendientes_sin_registrar), (0, 0))

    @unittest.skipIf(all(op.integrada for op in D.OPERACIONES.values()),
                     "requiere operaciones pendientes; 23/23 integradas")
    def test_bloque_de_n13(self):
        # El bloque real de N13 (14 integradas y 9 pendientes): la operación 4, que en N13 era
        # pendiente, se reemplaza en su lugar por la 9 (pendiente; el nodo pendiente no lee a
        # ni b). Mismos conteos que en N13 (283 024 / 204 971).
        bloque = [(9, a, b) if i == 4 else (i, a, b) for i, a, b in self.ops]
        r = D.comparar_driver(bloque, CARPETA)
        self._verificar(r)
        self.assertEqual([i for i, _, _ in r.ejecutadas],
                         [1, 2, 3, 5, 6, 7, 8, 11, 12, 15, 16, 21, 22, 23])
        self.assertEqual(r.pendientes, (9, 9, 10, 13, 14, 17, 18, 19, 20))
        self.assertEqual(len(r.comparacion.nativa.salida), 973)
        self.assertEqual(r.comparacion.lc3.instrucciones, 283_024)
        self.assertEqual(r.comparacion.nativa.instrucciones, 204_971)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3),
                         (229_795, 51_942, 1_287))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (145_111, 58_030, 1_830))
        self.assertEqual((r.pendientes_total, r.pendientes_sin_registrar), (9, 0))

    def test_catorce_operaciones_de_n13(self):
        # Las 14 operaciones de N13 (bloque filtrado, sin pendientes): LC-3, rutinas e
        # impresión iguales a N13; el driver nativo es 333 menor (9 nodos pendientes x 37).
        r = D.comparar_driver(self._bloque([1, 2, 3, 5, 6, 7, 8, 11, 12, 15, 16, 21, 22, 23]),
                              CARPETA)
        self._verificar(r)
        self.assertEqual(r.pendientes, ())
        self.assertEqual(len(r.comparacion.nativa.salida), 973)
        self.assertEqual(r.comparacion.lc3.instrucciones, 283_024)
        self.assertEqual(r.comparacion.nativa.instrucciones, 204_638)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3),
                         (229_795, 51_942, 1_287))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (145_111, 58_030, 1_497))

    @unittest.skipIf(all(op.integrada for op in D.OPERACIONES.values()),
                     "requiere operaciones pendientes; 23/23 integradas")
    def test_bloque_de_n12(self):
        # El bloque real de N12 (12 integradas y 11 pendientes): las operaciones 3 y 5, que en
        # N12 eran pendientes, se reemplazan en su lugar por la 14 y la 17 (pendientes; el
        # nodo pendiente no lee a ni b). Mismos conteos que en N12 (271 363 / 192 030).
        # N14: la 4 también pasó a integrada; en su lugar va la 9 (pendiente).
        bloque = [(14, a, b) if i == 3 else (17, a, b) if i == 5 else (9, a, b) if i == 4
                  else (i, a, b) for i, a, b in self.ops]
        r = D.comparar_driver(bloque, CARPETA)
        self._verificar(r)
        self.assertEqual([i for i, _, _ in r.ejecutadas],
                         [1, 2, 6, 7, 8, 11, 12, 15, 16, 21, 22, 23])
        self.assertEqual(r.pendientes, (14, 9, 17, 9, 10, 13, 14, 17, 18, 19, 20))
        self.assertEqual(len(r.comparacion.nativa.salida), 825)
        self.assertEqual(r.comparacion.lc3.instrucciones, 271_363)
        self.assertEqual(r.comparacion.nativa.instrucciones, 192_030)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3),
                         (229_127, 41_121, 1_115))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (144_435, 45_891, 1_704))
        self.assertEqual((r.pendientes_total, r.pendientes_sin_registrar), (11, 0))

    def test_doce_operaciones_de_n12(self):
        # Las 12 operaciones de N12 (bloque filtrado, sin pendientes): LC-3, rutinas e
        # impresión iguales a N12; el driver nativo es 407 menor (11 nodos pendientes x 37).
        r = D.comparar_driver(self._bloque([1, 2, 6, 7, 8, 11, 12, 15, 16, 21, 22, 23]),
                              CARPETA)
        self._verificar(r)
        self.assertEqual(r.pendientes, ())
        self.assertEqual(len(r.comparacion.nativa.salida), 825)
        self.assertEqual(r.comparacion.lc3.instrucciones, 271_363)
        self.assertEqual(r.comparacion.nativa.instrucciones, 191_623)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3),
                         (229_127, 41_121, 1_115))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (144_435, 45_891, 1_297))

    @unittest.skipIf(all(op.integrada for op in D.OPERACIONES.values()),
                     "requiere operaciones pendientes; 23/23 integradas")
    def test_bloque_de_n11(self):
        # El bloque real de N11 (11 integradas y 12 pendientes): las operaciones 1, 3 y 5, que
        # en N11 eran pendientes, se reemplazan en su lugar por la 13, la 14 y la 17
        # (pendientes; el nodo pendiente no lee a ni b). Mismos conteos que en N11
        # (265 819 LC-3 / 185 844 nativas). N13: + 3 -> 14 y 5 -> 17. N14: + 4 -> 9.
        bloque = [(13, a, b) if i == 1 else (14, a, b) if i == 3 else (17, a, b) if i == 5
                  else (9, a, b) if i == 4 else (i, a, b) for i, a, b in self.ops]
        r = D.comparar_driver(bloque, CARPETA)
        self._verificar(r)
        self.assertEqual([i for i, _, _ in r.ejecutadas],
                         [2, 6, 7, 8, 11, 12, 15, 16, 21, 22, 23])
        self.assertEqual(r.pendientes, (13, 14, 9, 17, 9, 10, 13, 14, 17, 18, 19, 20))
        self.assertEqual(len(r.comparacion.nativa.salida), 747)
        self.assertEqual(r.comparacion.lc3.instrucciones, 265_819)
        self.assertEqual(r.comparacion.nativa.instrucciones, 185_844)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3),
                         (229_105, 35_685, 1_029))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (144_407, 39_795, 1_642))
        self.assertEqual((r.pendientes_total, r.pendientes_sin_registrar), (12, 0))

    def test_once_operaciones_de_n11(self):
        # Las 11 operaciones de N11 (bloque filtrado, sin pendientes): LC-3 igual a N11;
        # rutinas e impresión nativas iguales a N11; el driver nativo es 444 menor que en
        # test_bloque_de_n11 (12 nodos pendientes x 37 instrucciones).
        r = D.comparar_driver(self._bloque([2, 6, 7, 8, 11, 12, 15, 16, 21, 22, 23]), CARPETA)
        self._verificar(r)
        self.assertEqual(r.pendientes, ())
        self.assertEqual(len(r.comparacion.nativa.salida), 747)
        self.assertEqual(r.comparacion.lc3.instrucciones, 265_819)
        self.assertEqual(r.comparacion.nativa.instrucciones, 185_400)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3),
                         (229_105, 35_685, 1_029))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (144_407, 39_795, 1_198))

    def test_diez_operaciones_de_n9_4(self):
        # Las 10 operaciones de N9.4 (bloque filtrado): los mismos conteos que en N9.4
        # (259 818 LC-3 / 178 702 nativas; driver nativo 1 099).
        r = D.comparar_driver(self._bloque([2, 6, 7, 8, 11, 12, 15, 16, 21, 22]), CARPETA)
        self._verificar(r)
        self.assertEqual(r.pendientes, ())
        self.assertEqual(len(r.comparacion.nativa.salida), 689)
        self.assertEqual(r.comparacion.lc3.instrucciones, 259_818)
        self.assertEqual(r.comparacion.nativa.instrucciones, 178_702)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3), (228_891, 29_984, 943))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (144_187, 33_416, 1_099))

    def test_nueve_operaciones_de_n9_3(self):
        # Las 9 operaciones de N9.3 (bloque filtrado): los mismos conteos que en N9.3.
        r = D.comparar_driver(self._bloque([2, 6, 7, 8, 11, 12, 15, 16, 21]), CARPETA)
        self._verificar(r)
        self.assertEqual(len(r.comparacion.nativa.salida), 633)
        self.assertEqual(r.comparacion.lc3.instrucciones, 259_016)
        self.assertEqual(r.comparacion.nativa.instrucciones, 177_832)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3), (228_768, 29_401, 847))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (144_060, 32_785, 987))

    def test_ocho_operaciones_de_n9_2(self):
        # Las 8 operaciones de N9.2 (bloque filtrado): los mismos conteos que en N9.2.
        r = D.comparar_driver(self._bloque([2, 6, 7, 8, 11, 12, 15, 16]), CARPETA)
        self._verificar(r)
        self.assertEqual(len(r.comparacion.nativa.salida), 580)
        self.assertEqual(r.comparacion.lc3.instrucciones, 258_302)
        self.assertEqual(r.comparacion.nativa.instrucciones, 177_054)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3), (228_727, 28_824, 751))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (144_019, 32_160, 875))

    def test_siete_operaciones_de_n8(self):
        # Las 7 operaciones de N8 (bloque filtrado): los mismos conteos que en N8.
        r = D.comparar_driver(self._bloque([2, 6, 7, 8, 11, 12, 15]), CARPETA)
        self._verificar(r)
        self.assertEqual(len(r.comparacion.nativa.salida), 498)
        self.assertEqual(r.comparacion.lc3.instrucciones, 249_290)
        self.assertEqual(r.comparacion.nativa.instrucciones, 167_033)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3), (228_438, 20_197, 655))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (143_753, 22_517, 763))

    def test_cinco_operaciones_de_n5(self):
        # Las 5 operaciones de N5 (bloque filtrado): los mismos conteos que en N5, en las dos
        # arquitecturas (N8 no cambió el código que ejecutan).
        r = D.comparar_driver(self._bloque([2, 8, 11, 12, 15]), CARPETA)
        self._verificar(r)
        self.assertEqual(r.comparacion.lc3.instrucciones, 248_357)
        self.assertEqual(r.comparacion.nativa.instrucciones, 165_988)
        self.assertEqual((r.rutinas_lc3, r.impresion_lc3, r.driver_lc3), (228_131, 19_723, 503))
        self.assertEqual((r.rutinas_nativas, r.impresion_nativa, r.driver_nativo),
                         (143_386, 22_011, 591))
        self.assertEqual(r.pendientes_total, 0)


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class AbiTest(unittest.TestCase):
    """MENU_AUTO como rutina: llamar() de N1 comprueba R6, el retorno por R7 y R0-R5."""

    def test_menu_auto_respeta_la_abi(self):
        _, ops = D.bloque_real(CARPETA)
        imagen = D.imagen_driver(1, D.seleccionar(ops, [12]))
        bloque = imagen.direccion("principal", "BLOQUE")
        r = llamar(imagen, "MENU_AUTO", {0: bloque, 1: 0x1111, 2: 0x2222, 3: 0x3333,
                                         4: 0x4444, 5: 0x5555})
        self.assertTrue(r.ok, r.problemas)
        self.assertEqual(r.salida_texto.encode("ascii"), SALIDA_OP12)
        self.assertEqual(r.salida[6], r.entrada[6])
        self.assertEqual(r.salida[:6], r.entrada[:6])


# ======================================================================
# N6.1: capacidad de mm_pend_lista, campos de pendientes, camino D2 y ABI por operación
# ======================================================================
PENDIENTES = tuple(i for i in range(1, 24) if i not in D.INTEGRADAS)        # 18 índices
CENTINELA = (0xBEEF, 0xCAFE)

SALIDAS = {
    4: b"\n\n==SENO TRIGONOMETRICO (CHEVYSHEV-PADE)==\n(Q3.12) 1.04711914\n(Q1.14) 0.865905761\n",
    1: b"\n\n==REDUCCION DE ARGUMENTO (CORDIC)==\n(Q3.12) 2.356201171\n(Q3.12) -0.78515625\n",
    3: b"\n\n==SENO TRIGONOMETRICO (TABLE)==\n(Q3.12) 1.04711914\n(Q1.14) 0.865966796\n",
    5: b"\n\n==COSENO TRIGONOMETRICO (TABLE)==\n(Q3.12) 1.04711914\n(Q1.14) 0.500061035\n",
    2: SALIDA_OP2,
    6: b"\n\n==EXPRESION CON BASE (HEX)==\n(int) 1342\nHexadecimal: 053E\n",
    7: b"\n\n==EXPRESION CON BASE (BIN)==\n(int) -1078\nBinario: 1111101111001010\n",
    16: b"\n\n==DIVISION (LONG DIVISION)==\n"
        b"(Q7.8) 6.3671875\n(Q7.8) 3.234375\n(Q7.8) 1.96484375\n",
    21: b"\n\n==MAXIMO COMUN DIVISOR==\n(int) 48\n(int) 18\n(int) 6\n",
    22: b"\n\n==MINIMO COMUN MULTIPLO==\n(int) 16\n(int) 38\n(int) 304\n",
    23: b"\n\n==Q3.12 -> Q7.8==\n(Q3.12) 5.366210937\n(Q7.8) 5.36328125\n",
    8: b"\n\n==RAIZ CUADRADA (NON RESTORING)==\n(Q7.8) 4.35546875\n(Q6.9) 2.087890625\n",
    9: b"\n\n==RAIZ CUADRADA (NEWTON-RAPHSON)==\n(Q15.16) 4.356979368\n(Q15.16) 2.08984375\n",
    10: b"\n\n==EXPONENCIACION==\n(Q3.12) 1\n(Q7.8) 2.71875\n",
    11: b"\n\n==POTENCIACION (MULTIPLICACIONES SUCESIVAS)==\n"
        b"(Q7.8) -2\n(int) 5\n(Q7.8) -32\n",
    12: SALIDA_OP12,
    13: b"\n\n==MULTIPLICACION (CORDIC)==\n"
        b"(Q7.8) 13.828125\n(Q7.8) -7.23828125\n(Q7.8) -100.09375\n",
    14: b"\n\n==MULTIPLICACION (BASIC)==\n"
        b"(Q7.8) 13.828125\n(Q7.8) -7.23828125\n(Q15.16) -100.09185791\n",
    15: b"\n\n==MULTIPLICACION (BOOTH)==\n"
        b"(Q7.8) 13.828125\n(Q7.8) -7.23828125\n(Q7.8) -100.09375\n",
    17: b"\n\n==DIVISION (NEWTON-RAPHSON)==\n"
        b"(Q7.8) 6.3671875\n(Q7.8) 3.234375\n(Q7.8) 1.96875\n",
    18: b"\n\n==DIVISION (CORDIC)==\n"
        b"(Q0.15) 0.25\n(Q0.15) 0.700012206\n(Q0.15) 0.357147215\n",
    19: b"\n\n==LOGARITMO== (BORCHARDT)\n(Q8.7) 2\n(Q8.7) 0.6953125\n",
    20: b"\n\n==LOGARITMO== (CORDIC)\n(Q3.12) 2\n(Q3.12) 0.693359375\n",
}


def pendientes(n):
    """n operaciones pendientes (índices reales no integrados, en ciclo), con a = b = 0."""
    return [(PENDIENTES[k % len(PENDIENTES)], 0, 0) for k in range(n)]


def bytes_de(memoria, desde, hasta):
    return bytes(memoria.read_byte(d) for d in range(desde, hasta))


class CapacidadPendientesTest(unittest.TestCase):
    """M1: mm_pend_lista guarda 24 índices y no escribe fuera de [mm_pend_lista, mm_pend_fin)."""

    def _zona_posterior(self, estado):
        # Desde mm_pend_fin hasta el fin del módulo menu_auto: vector de prefijos y textos.
        inicio = estado.imagen.direccion("menu_auto", "mm_pend_fin")
        fin = estado.imagen.modulo("menu_auto").fin
        original = bytes(estado.imagen.datos[inicio - estado.imagen.origen:
                                             fin - estado.imagen.origen])
        return original, bytes_de(estado.cpu.memory, inicio, fin)

    def test_capacidad_en_las_etiquetas(self):
        imagen = D.imagen_driver(1, [])
        self.assertEqual(imagen.direccion("menu_auto", "mm_pend_fin")
                         - imagen.direccion("menu_auto", "mm_pend_lista"),
                         2 * D.CAPACIDAD_PENDIENTES)
        self.assertEqual(imagen.direccion("menu_auto", "mm_pend_fin"),
                         imagen.direccion("menu_auto", "mm_prompt_q_text_vec"))

    @unittest.skipIf(not PENDIENTES, "todas las operaciones están integradas (23/23)")
    def test_exactamente_24(self):
        ops = pendientes(24)
        e = D.ejecutar_nativo(1, ops)
        self.assertTrue(e.halted)
        self.assertEqual(e.pendientes, tuple(i for i, _, _ in ops))
        self.assertEqual(e.pendientes_total, 24)
        self.assertEqual(e.salida, "")
        original, final = self._zona_posterior(e)
        self.assertEqual(final, original)

    @unittest.skipIf(not PENDIENTES, "todas las operaciones están integradas (23/23)")
    def test_mas_de_24(self):
        ops = pendientes(31)
        e = D.ejecutar_nativo(1, ops)
        self.assertTrue(e.halted)
        self.assertEqual(e.pendientes, tuple(i for i, _, _ in ops[:24]))   # las 24 primeras
        self.assertEqual(e.pendientes_total, 31)                            # desborde: 7
        self.assertEqual(e.salida, "")
        original, final = self._zona_posterior(e)
        self.assertEqual(final, original)                                   # prefijos intactos

    @unittest.skipIf(CARPETA is None or not PENDIENTES,
                     SIN_BENCHMARK if CARPETA is None else "todas las operaciones están integradas (23/23)")
    def test_prefijos_utilizables_despues_del_desborde(self):
        # 26 pendientes y después la operación 12: los prefijos "(int) " se imprimen bien y la
        # salida es la de LC-3 con el bloque filtrado (solo la 12).
        _, ops = D.bloque_real(CARPETA)
        bloque = pendientes(26) + D.seleccionar(ops, [12])
        r = D.comparar_driver(bloque, CARPETA, medir_costos=False)
        self.assertTrue(r.coinciden, r.comparacion.informe())
        self.assertEqual(r.comparacion.nativa.salida, SALIDA_OP12)
        self.assertEqual((r.pendientes_total, r.pendientes_sin_registrar), (26, 2))
        self.assertEqual(r.pendientes, tuple(i for i, _, _ in bloque[:24]))
        self.assertIn("2 sin lugar en la lista", r.informe())


class CamposPendientesTest(unittest.TestCase):
    """M2.1: una operación pendiente no modifica sus campos de resultado."""

    @unittest.skipIf(not PENDIENTES, "todas las operaciones están integradas (23/23)")
    def test_solo_pendientes(self):
        ops = pendientes(18)
        e = D.ejecutar_nativo(1, ops, centinela=CENTINELA)
        self.assertTrue(e.halted)
        self.assertEqual(e.campos, (CENTINELA,) * 18)

    @unittest.skipIf(CARPETA is None or not PENDIENTES,
                     SIN_BENCHMARK if CARPETA is None else "todas las operaciones están integradas (23/23)")
    def test_bloque_mixto(self):
        _, reales = D.bloque_real(CARPETA)
        por_indice = {i: (i, a, b) for i, a, b in reales}
        # N9.3: la 21 pasó a integrada; N9.4: también la 22. En su lugar va la 19 (pendiente).
        # N11: la 23 pasó a integrada. En su lugar va la 20 (pendiente).
        # N12: la 1 pasó a integrada. En su lugar va la 13 (pendiente).
        # N13: la 3 pasó a integrada. En su lugar va la 4 (pendiente).
        # N14: la 4 pasó a integrada. En su lugar va la 9 (pendiente).
        orden = (13, 12, 19, 8, 20, 11, 9, 15)           # pendientes e integradas (sin la 2)
        ops = [por_indice[i] for i in orden]
        e = D.ejecutar_nativo(1, ops, centinela=CENTINELA)
        self.assertTrue(e.halted)
        for (indice, _, _), campos in zip(ops, e.campos):
            with self.subTest(indice=indice):
                if indice in D.INTEGRADAS:
                    self.assertEqual(campos, RESULTADOS_C6[indice])   # R1 pasa a 0 (n != 16)
                else:
                    self.assertEqual(campos, CENTINELA)
        self.assertEqual(e.pendientes, (13, 19, 20, 9))
        self.assertEqual(e.salida.encode("ascii"), SALIDAS[12] + SALIDAS[8] + SALIDAS[11]
                         + SALIDAS[15])


class CaminoD2Test(unittest.TestCase):
    """M2.2: MENU_AUTO con R0 = 0 (modo interactivo, no implementado: D2)."""

    def test_r0_cero(self):
        imagen = D.imagen_driver(1, [(12, 0xFFFE, 5)])
        entrada = {0: 0, 1: 0x1111, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555}
        r = llamar(imagen, "MENU_AUTO", entrada)
        self.assertTrue(r.ok, r.problemas)               # R6, retorno por R7, R0-R5
        self.assertEqual(r.salida[:6], r.entrada[:6])
        self.assertEqual(r.salida[6], r.entrada[6])
        self.assertEqual(r.salida[7], r.entrada[7])
        self.assertTrue(r.cpu.halted)
        self.assertEqual(r.salida_texto, "")
        # 36 instrucciones de MENU_AUTO (prólogo, show_menu con cursor 0, retorno) + el HALT
        # de la dirección de retorno.
        self.assertEqual(r.instrucciones, 37)
        # Estado final: solo cambian cuatro variables del menú, con los valores esperados.
        variables = {
            "mm_op_verbose": 1,
            "mm_op_cursor": 0,
            "mm_state": imagen.direccion("menu_auto", "mm_init"),
            "mm_pend_cursor": imagen.direccion("menu_auto", "mm_pend_lista"),
        }
        cambiadas = set()
        for etiqueta, valor in variables.items():
            direccion = imagen.direccion("menu_auto", etiqueta)
            self.assertEqual(r.cpu.memory.read_word(direccion), valor, etiqueta)
            cambiadas |= {direccion, direccion + 1}
        # Ningún otro byte de la imagen cambió (el bloque, en particular, queda igual).
        memoria = bytes_de(r.cpu.memory, imagen.origen, imagen.fin)
        for k, (antes, despues) in enumerate(zip(imagen.datos, memoria)):
            if imagen.origen + k not in cambiadas:
                self.assertEqual(antes, despues, f"x{imagen.origen + k:04X}")


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class AbiPorOperacionTest(unittest.TestCase):
    """M2.3: llamar() de N1 sobre MENU_AUTO con cada operación integrada.

    llamar() deja R6 en el tope de la pila y R7 en una dirección con HALT, y marca problema si
    R6 no vuelve igual, si no vuelve por R7 o si cambia un registro declarado preservado
    (MENU_AUTO declara preservados R0-R5). Además se comprueban aquí, explícitamente, R0-R7,
    la salida, el resultado guardado y el HALT. Los registros que la rutina de la operación
    devuelve o preserva (R1 en particular) no son observables a este nivel, porque MENU_AUTO
    los restaura; se prueban en las suites de E6, E9, E10, E11 y S1 y en N3.
    """

    def test_cada_operacion(self):
        _, reales = D.bloque_real(CARPETA)
        entrada = {1: 0x1111, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555}
        for indice in D.INTEGRADAS:
            with self.subTest(indice=indice):
                ops = D.seleccionar(reales, [indice])
                imagen = D.imagen_driver(1, ops)
                bloque = imagen.direccion("principal", "BLOQUE")
                r = llamar(imagen, "MENU_AUTO", {**entrada, 0: bloque})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual(r.salida[:6], r.entrada[:6])        # R0-R5
                self.assertEqual(r.salida[6], r.entrada[6])          # R6
                self.assertEqual(r.salida[7], r.entrada[7])          # R7 = dirección de retorno
                self.assertTrue(r.cpu.halted)                        # HALT en el retorno
                self.assertEqual(r.salida_texto.encode("ascii"), SALIDAS[indice])
                campos = (r.cpu.memory.read_word(bloque + 2 + 6),
                          r.cpu.memory.read_word(bloque + 2 + 8))
                self.assertEqual(campos, RESULTADOS_C6[indice])


# ======================================================================
# N8: operaciones 6 (SUB_BASE_HEX) y 7 (SUB_BASE_BIN)
# ======================================================================
@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class Operaciones6y7Test(unittest.TestCase):
    """Operaciones 6 y 7 contra el MAIN_MENU LC-3 original (N2: HALT y salida byte por byte)."""

    @classmethod
    def setUpClass(cls):
        _, cls.ops = D.bloque_real(CARPETA)

    def _verificar(self, r):
        c = r.comparacion
        self.assertTrue(c.coinciden, c.informe())
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(r.resultados_lc3, r.resultados_nativos)
        self.assertTrue(r.coinciden)
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_operacion_6_aislada(self):
        r = D.comparar_driver(D.seleccionar(self.ops, [6]), CARPETA)
        self._verificar(r)
        self.assertEqual(r.comparacion.nativa.salida, SALIDAS[6])
        self.assertEqual(r.resultados_nativos, {6: (0x053E, 0)})
        self.assertEqual(r.comparacion.lc3.instrucciones, TOTALES_C6[6])          # 510
        # g24 en el recorrido: 175 instrucciones (informe.md, C6-06).
        self.assertEqual((r.driver_lc3, r.impresion_lc3, r.rutinas_lc3), (119, 216, 175))
        self.assertEqual((r.comparacion.nativa.instrucciones, r.driver_nativo,
                          r.impresion_nativa, r.rutinas_nativas), (589, 143, 232, 214))

    def test_operacion_7_aislada(self):
        r = D.comparar_driver(D.seleccionar(self.ops, [7]), CARPETA)
        self._verificar(r)
        self.assertEqual(r.comparacion.nativa.salida, SALIDAS[7])
        self.assertEqual(r.resultados_nativos, {7: (0xFBCA, 0)})
        self.assertEqual(r.comparacion.lc3.instrucciones, TOTALES_C6[7])          # 509
        self.assertEqual((r.driver_lc3, r.impresion_lc3, r.rutinas_lc3), (119, 258, 132))
        self.assertEqual((r.comparacion.nativa.instrucciones, r.driver_nativo,
                          r.impresion_nativa, r.rutinas_nativas), (570, 143, 274, 153))

    def test_ambas_en_orden(self):
        r = D.comparar_driver(D.seleccionar(self.ops, [6, 7]), CARPETA, medir_costos=False)
        self._verificar(r)
        self.assertEqual(r.comparacion.nativa.salida, SALIDAS[6] + SALIDAS[7])
        self.assertEqual(r.resultados_nativos, {6: (0x053E, 0), 7: (0xFBCA, 0)})
        invertido = list(reversed(D.seleccionar(self.ops, [6, 7])))
        r = D.comparar_driver(invertido, CARPETA, medir_costos=False)
        self._verificar(r)
        self.assertEqual(r.comparacion.nativa.salida, SALIDAS[7] + SALIDAS[6])

    def test_ambas_abi(self):
        imagen = D.imagen_driver(1, D.seleccionar(self.ops, [6, 7]))
        bloque = imagen.direccion("principal", "BLOQUE")
        r = llamar(imagen, "MENU_AUTO", {0: bloque, 1: 0x1111, 2: 0x2222, 3: 0x3333,
                                         4: 0x4444, 5: 0x5555})
        self.assertTrue(r.ok, r.problemas)
        self.assertEqual(r.salida[:8], r.entrada[:8])        # R0-R7 (R6 pila, R7 retorno)
        self.assertTrue(r.cpu.halted)
        self.assertEqual(r.salida_texto.encode("ascii"), SALIDAS[6] + SALIDAS[7])

    def test_modo_silencioso(self):
        # Las rutinas imprimen por sí mismas: en modo silencioso queda solo su línea, igual
        # que en LC-3 (C6: "Modo silencioso: ... salida 'Hexadecimal: 053E\n'").
        r = D.comparar_driver(D.seleccionar(self.ops, [6, 7]), CARPETA, verbosidad=0,
                              medir_costos=False)
        self._verificar(r)
        self.assertEqual(r.comparacion.lc3.salida,
                         b"Hexadecimal: 053E\nBinario: 1111101111001010\n")
        self.assertEqual(r.comparacion.nativa.salida, r.comparacion.lc3.salida)
        self.assertEqual(r.resultados_nativos, {6: (0x053E, 0), 7: (0xFBCA, 0)})

    def test_modulo_compartido_una_sola_vez(self):
        nombres = [m.nombre for m in D.modulos_menu()]
        self.assertEqual(nombres.count("conversor_base"), 1)
        self.assertEqual(len(nombres), len(set(nombres)))
        imagen = D.imagen_driver(1, [])
        self.assertIn("SUB_BASE_HEX", imagen.exportados)
        self.assertIn("SUB_BASE_BIN", imagen.exportados)

    def test_bloque_real_campos_de_pendientes(self):
        # Bloque real con centinelas en todos los campos de resultado: las 7 integradas
        # escriben el resultado de C6 y las 16 pendientes no tocan sus campos.
        _, reales = D.bloque_real(CARPETA)
        e = D.ejecutar_nativo(1, reales, centinela=CENTINELA)
        self.assertTrue(e.halted)
        for (indice, _, _), campos in zip(reales, e.campos):
            with self.subTest(indice=indice):
                esperado = RESULTADOS_C6[indice] if indice in D.INTEGRADAS else CENTINELA
                self.assertEqual(campos, esperado)
        self.assertEqual(e.pendientes, ())
        self.assertEqual(e.pendientes_total, 0)         # 23/23 integradas


# ======================================================================
# N9.2: operación 16 (DIV_LONG = adaptador sobre DIVIDIR de E5)
# ======================================================================
def _casos_div_long():
    """Pares (a, b) en Q7.8: el del recorrido, divisor 0, signos, truncamiento, saturación,
    -32768 y 120 pares pseudoaleatorios (LCG fijo)."""
    casos = [
        (0x065E, 0x033C),                                   # recorrido: 1.96484375
        (0x0100, 0x0000), (0xFF00, 0x0000), (0x0000, 0x0000), (0x8000, 0x0000),
        (0x0300, 0x0200), (0xFD00, 0x0200), (0x0300, 0xFE00), (0xFD00, 0xFE00),
        (0x0100, 0x0300), (0xFF00, 0x0300), (0x0100, 0xFD00), (0xFF00, 0xFD00),
        (0x7FFF, 0x0001), (0x7FFF, 0xFFFF), (0x8000, 0x0001), (0x8000, 0xFFFF),
        (0x8000, 0x8000), (0x8000, 0x0100), (0x8000, 0xFF00), (0x7FFF, 0x7FFF),
        (0x0001, 0x7FFF), (0xFFFF, 0x7FFF), (0x0001, 0x8000), (0x0001, 0x0001),
        (0x4000, 0x0080), (0xC000, 0x0080), (0x4000, 0xFF80), (0x0000, 0x0123),
    ]
    x = 12345
    for _ in range(120):
        x = (1103515245 * x + 12345) % (1 << 31)
        casos.append(((x >> 8) & 0xFFFF, (x >> 3) & 0xFFFF))
    return casos


def _div_long_lc3(casos, carpeta):
    """R0 de DIV_LONG ORIGINAL (g10) para cada caso, en el simulador LC-3."""
    from benchmark_nativo.arnes import construir_lc3
    from lc3.simulator.runner import create_cpu
    tabla = "\n".join(f"        .FILL x{a:04X}\n        .FILL x{b:04X}" for a, b in casos)
    fuente = f"""\
.EXTERNAL g10_division_larga-DIV_LONG
        .ORIG x3000
        LEA R4, TABLA
        LEA R5, RES
        LD R3, N
LAZO    LDR R0, R4, #0
        LDR R1, R4, #1
        LD R2, P
        JSRR R2
        STR R0, R5, #0
        ADD R4, R4, #2
        ADD R5, R5, #1
        ADD R3, R3, #-1
        BRp LAZO
        HALT
P       .FILL g10_division_larga-DIV_LONG
N       .FILL #{len(casos)}
RES     .BLKW #{len(casos)}
TABLA
{tabla}
        .END
"""
    imagen = construir_lc3(fuente, carpetas_biblioteca=(os.path.join(carpeta, "lib"),),
                           nombre_raiz="prueba_div_long")
    cpu = create_cpu(imagen)
    cpu.run(2_000_000)
    res = imagen.address_of("prueba_div_long", "RES")
    return cpu.halted, [cpu.memory.read(res + k) for k in range(len(casos))]


def _imagen_div_long_nativa(fuente_driver):
    from benchmark_nativo.construir import Modulo, construir
    adaptador = D.OPERACIONES[16].nativa
    return construir([Modulo("driver", fuente_driver),
                      Modulo(adaptador[0], adaptador[2](), exporta={
                          "DIV_LONG": D.rutina("DIV_LONG", preserva=D.PRESERVA,
                                               destruye=("R0",))}),
                      D.DEPENDENCIAS["division_e5"]()])


def _div_long_nativo(casos):
    """R0 del adaptador nativo (DIV_LONG + DIVIDIR de E5) para cada caso."""
    import io as _io
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    tabla = "\n".join(f"    .FILL x{a:04X}\n    .FILL x{b:04X}" for a, b in casos)
    fuente = f"""\
.EXTERNAL DIV_LONG
    LEA R6, D_PILA
    LDW R6, R6, #0
    LEA R4, D_PT
    LDW R4, R4, #0
    LEA R5, D_PR
    LDW R5, R5, #0
    LEA R3, D_N
    LDW R3, R3, #0
D_LAZO:
    LDW R0, R4, #0
    LDW R1, R4, #2
    LEA R2, D_P
    LDW R2, R2, #0
    JSRR R2
    STW R0, R5, #0
    ADD R4, R4, #4
    ADD R5, R5, #2
    ADD R3, R3, #-1
    BRp D_LAZO
    HALT
D_PILA:
    .FILL xFE00
D_P:
    .FILL DIV_LONG
D_N:
    .FILL #{len(casos)}
D_PT:
    .FILL D_TABLA
D_PR:
    .FILL D_RES
D_RES:
    .BLKW #{len(casos)}
D_TABLA:
{tabla}
"""
    imagen = _imagen_div_long_nativa(fuente)
    cpu = CPU(io=ConsoleIO(_io.StringIO(""), _io.StringIO()))
    cpu.load_program(imagen.datos, imagen.origen)
    cpu.run(2_000_000)
    res = imagen.direccion("driver", "D_RES")
    return cpu.halted, [cpu.memory.read_word(res + 2 * k) for k in range(len(casos))]


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class Operacion16Test(unittest.TestCase):
    """Operación 16: menú contra LC-3, adaptador contra el DIV_LONG original y ABI."""

    @classmethod
    def setUpClass(cls):
        _, cls.ops = D.bloque_real(CARPETA)

    def test_aislada(self):
        r = D.comparar_driver(D.seleccionar(self.ops, [16]), CARPETA)
        c = r.comparacion
        self.assertTrue(r.coinciden, c.informe())
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, SALIDAS[16])
        self.assertEqual(c.lc3.salida, SALIDAS[16])
        self.assertEqual(r.resultados_nativos, {16: (0x01F7, 0)})
        self.assertEqual(c.lc3.instrucciones, TOTALES_C6[16])                    # 9055
        # g10 en el recorrido: 289 instrucciones (informe.md, MAIN).
        self.assertEqual((r.driver_lc3, r.impresion_lc3, r.rutinas_lc3), (139, 8_627, 289))
        self.assertEqual((c.nativa.instrucciones, r.driver_nativo, r.impresion_nativa,
                          r.rutinas_nativas), (10_078, 169, 9_643, 266))
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_adaptador_contra_div_long_original(self):
        casos = _casos_div_long()
        halted_lc3, lc3 = _div_long_lc3(casos, CARPETA)
        halted_nat, nativo = _div_long_nativo(casos)
        self.assertTrue(halted_lc3)
        self.assertTrue(halted_nat)
        for (a, b), x, y in zip(casos, lc3, nativo):
            with self.subTest(a=f"x{a:04X}", b=f"x{b:04X}"):
                self.assertEqual(y, x)
        # Algunos valores conocidos del contrato (los dos lados ya coinciden):
        esperado = {(0x065E, 0x033C): 0x01F7, (0x0100, 0x0000): 0x0000,
                    (0x7FFF, 0x0001): 0x7FFF, (0x7FFF, 0xFFFF): 0x8000,
                    (0x8000, 0x0100): 0x8000, (0x8000, 0x8000): 0x0100,
                    (0xFD00, 0x0200): 0xFE80, (0xFF00, 0x0300): 0xFFAB}
        obtenido = dict(zip(casos, nativo))
        for par, valor in esperado.items():
            self.assertEqual(obtenido[par], valor, par)

    def test_abi_del_adaptador(self):
        imagen = _imagen_div_long_nativa(".EXTERNAL DIV_LONG\n    HALT\n    .FILL DIV_LONG\n")
        for a, b in ((0x065E, 0x033C), (0x0100, 0x0000), (0x7FFF, 0x0001), (0x8000, 0xFFFF)):
            with self.subTest(a=f"x{a:04X}", b=f"x{b:04X}"):
                r = llamar(imagen, "DIV_LONG", {0: a, 1: b, 2: 0x2222, 3: 0x3333,
                                                4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)          # R6 y retorno por R7
                self.assertEqual(r.salida[1:6], r.entrada[1:6])   # R1-R5 (contrato de g10)
                self.assertEqual(r.salida[6], r.entrada[6])
                self.assertEqual(r.salida[7], r.entrada[7])
                self.assertTrue(r.cpu.halted)


# ======================================================================
# N9.3: operación 21 (MCD_G7 = adaptador sobre MCD de E2)
# ======================================================================
def _casos_mcd():
    """Pares (a, b) del dominio de g7 ([-32767, 32767]). -32768 está fuera de dominio en g7 y
    en E2 (ninguno lo valida): no se prueba."""
    casos = [
        (48, 18), (18, 48), (12, 12), (17, 5), (1, 1), (1, 32767), (100, 75),
        (-48, 18), (48, -18), (-48, -18), (-1, 1), (-12, -12),
        (0, 7), (7, 0), (0, -7), (-7, 0), (0, 0),
        (32767, 32767), (-32767, 32767), (32767, 0), (-32767, 0), (0, -32767),
        (32767, 1), (30000, 12345), (-30030, 2310), (32766, 16383),
    ]
    x = 2024
    for _ in range(60):
        x = (1103515245 * x + 12345) % (1 << 31)
        a = (x >> 4) % 65535 - 32767
        x = (1103515245 * x + 12345) % (1 << 31)
        b = (x >> 4) % 65535 - 32767
        casos.append((a, b))
    return [(a & 0xFFFF, b & 0xFFFF) for a, b in casos]


def _mcd_lc3(casos, carpeta):
    """R0 y R1 al volver del MCD ORIGINAL (g7) para cada caso, en el simulador LC-3."""
    from benchmark_nativo.arnes import construir_lc3
    from lc3.simulator.runner import create_cpu
    tabla = "\n".join(f"        .FILL x{a:04X}\n        .FILL x{b:04X}" for a, b in casos)
    fuente = f"""\
.EXTERNAL g7_mcd-MCD
        .ORIG x3000
        LEA R4, TABLA
        LEA R5, RES
        LD R3, N
LAZO    LDR R0, R4, #0
        LDR R1, R4, #1
        LD R2, P
        JSRR R2
        STR R0, R5, #0
        STR R1, R5, #1
        ADD R4, R4, #2
        ADD R5, R5, #2
        ADD R3, R3, #-1
        BRp LAZO
        HALT
P       .FILL g7_mcd-MCD
N       .FILL #{len(casos)}
RES     .BLKW #{2 * len(casos)}
TABLA
{tabla}
        .END
"""
    imagen = construir_lc3(fuente, carpetas_biblioteca=(os.path.join(carpeta, "lib"),),
                           nombre_raiz="prueba_mcd")
    cpu = create_cpu(imagen)
    cpu.run(20_000_000)
    res = imagen.address_of("prueba_mcd", "RES")
    return cpu.halted, [(cpu.memory.read(res + 2 * k), cpu.memory.read(res + 2 * k + 1))
                        for k in range(len(casos))]


def _imagen_mcd_nativa(fuente_driver):
    from benchmark_nativo.construir import Modulo, construir
    adaptador = D.OPERACIONES[21].nativa
    return construir([Modulo("driver", fuente_driver),
                      Modulo(adaptador[0], adaptador[2](), exporta={
                          "MCD_G7": D.rutina("MCD_G7", preserva=D.PRESERVA,
                                             destruye=("R0",))}),
                      D.DEPENDENCIAS["mcd_e2"]()])


def _mcd_nativo(casos):
    """R0 y R1 al volver del adaptador nativo (MCD_G7 + MCD de E2) para cada caso."""
    import io as _io
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    tabla = "\n".join(f"    .FILL x{a:04X}\n    .FILL x{b:04X}" for a, b in casos)
    fuente = f"""\
.EXTERNAL MCD_G7
    LEA R6, M_PILA
    LDW R6, R6, #0
    LEA R4, M_PT
    LDW R4, R4, #0
    LEA R5, M_PR
    LDW R5, R5, #0
    LEA R3, M_N
    LDW R3, R3, #0
M_LAZO:
    LDW R0, R4, #0
    LDW R1, R4, #2
    LEA R2, M_P
    LDW R2, R2, #0
    JSRR R2
    STW R0, R5, #0
    STW R1, R5, #2
    ADD R4, R4, #4
    ADD R5, R5, #4
    ADD R3, R3, #-1
    BRp M_LAZO
    HALT
M_PILA:
    .FILL xFE00
M_P:
    .FILL MCD_G7
M_N:
    .FILL #{len(casos)}
M_PT:
    .FILL M_TABLA
M_PR:
    .FILL M_RES
M_RES:
    .BLKW #{2 * len(casos)}
M_TABLA:
{tabla}
"""
    imagen = _imagen_mcd_nativa(fuente)
    cpu = CPU(io=ConsoleIO(_io.StringIO(""), _io.StringIO()))
    cpu.load_program(imagen.datos, imagen.origen)
    cpu.run(20_000_000)
    res = imagen.direccion("driver", "M_RES")
    return cpu.halted, [(cpu.memory.read_word(res + 4 * k), cpu.memory.read_word(res + 4 * k + 2))
                        for k in range(len(casos))]


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class Operacion21Test(unittest.TestCase):
    """Operación 21: menú contra LC-3, adaptador contra el MCD original y ABI."""

    @classmethod
    def setUpClass(cls):
        _, cls.ops = D.bloque_real(CARPETA)

    def test_aislada(self):
        r = D.comparar_driver(D.seleccionar(self.ops, [21]), CARPETA)
        c = r.comparacion
        self.assertTrue(r.coinciden, c.informe())
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, SALIDAS[21])
        self.assertEqual(c.lc3.salida, SALIDAS[21])
        self.assertEqual(r.resultados_nativos, {21: (0x0006, 0)})
        self.assertEqual(c.lc3.instrucciones, TOTALES_C6[21])                    # 757
        # g7_mcd en el recorrido: 41 instrucciones (informe.md, MAIN).
        self.assertEqual((r.driver_lc3, r.impresion_lc3, r.rutinas_lc3), (139, 577, 41))
        self.assertEqual((c.nativa.instrucciones, r.driver_nativo, r.impresion_nativa,
                          r.rutinas_nativas), (835, 169, 625, 41))
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_adaptador_contra_mcd_original(self):
        casos = _casos_mcd()
        halted_lc3, lc3 = _mcd_lc3(casos, CARPETA)
        halted_nat, nativo = _mcd_nativo(casos)
        self.assertTrue(halted_lc3)
        self.assertTrue(halted_nat)
        for (a, b), x, y in zip(casos, lc3, nativo):
            with self.subTest(a=f"x{a:04X}", b=f"x{b:04X}"):
                self.assertEqual(y, x)                   # R0 (MCD) y R1 (b, preservado)
                self.assertEqual(y[1], b)
        obtenido = dict(zip(casos, (r0 for r0, _ in nativo)))
        for (a, b), mcd in {(48, 18): 6, (-48, 18): 6, (48, -18): 6, (0, 7): 7, (-7, 0): 7,
                            (0, 0): 0, (32767, 1): 1, (-30030, 2310): 2310}.items():
            self.assertEqual(obtenido[(a & 0xFFFF, b & 0xFFFF)], mcd, (a, b))

    def test_abi_del_adaptador(self):
        imagen = _imagen_mcd_nativa(".EXTERNAL MCD_G7\n    HALT\n    .FILL MCD_G7\n")
        for a, b in ((48, 18), (0xFFD0, 18), (0, 0), (7, 0), (0, 0xFFF9)):
            with self.subTest(a=f"x{a:04X}", b=f"x{b:04X}"):
                r = llamar(imagen, "MCD_G7", {0: a, 1: b, 2: 0x2222, 3: 0x3333,
                                              4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)                # R6 y retorno por R7
                self.assertEqual(r.salida[1:6], r.entrada[1:6])   # R1-R3 (g7) y R4, R5
                self.assertEqual(r.salida[6], r.entrada[6])
                self.assertEqual(r.salida[7], r.entrada[7])
                self.assertTrue(r.cpu.halted)


# ======================================================================
# N9.4: operación 22 (MCM, traducción de g7_mcm)
# ======================================================================
def _casos_mcm():
    """Pares (a, b) del dominio de g7_mcm ([-32767, 32767]): positivos, signos, ceros,
    límites, el borde exacto 32767 y desbordes. -32768 está fuera de dominio (g7_mcm no lo
    valida): no se prueba."""
    casos = [
        (16, 38), (38, 16), (4, 6), (12, 12), (1, 1), (7, 13), (21, 6),
        (-16, 38), (16, -38), (-16, -38), (-1, 1), (-12, -12),
        (0, 7), (7, 0), (0, -7), (-7, 0), (0, 0),
        (32767, 1), (1, 32767), (-32767, 32767), (32767, 32767), (-32767, -1),
        (4681, 7), (16383, 2), (2, 16384), (181, 181),        # MCM = 32767, 32766, 16384, 181
        (3, 10924), (200, 199), (255, 256), (32767, 32766),   # desbordes -> x8000
        (3, 10923),                                           # 10923 = 3 x 3641: sin desborde
        (128, 256), (-30030, 2310), (300, 7),
    ]
    x = 4242
    for k in range(50):
        x = (1103515245 * x + 12345) % (1 << 31)
        limite = 32767 if k % 5 == 0 else 400             # la mayoría chicos (sin desborde)
        a = (x >> 4) % (2 * limite + 1) - limite
        x = (1103515245 * x + 12345) % (1 << 31)
        b = (x >> 4) % (2 * limite + 1) - limite
        casos.append((a, b))
    return [(a & 0xFFFF, b & 0xFFFF) for a, b in casos]


def _oraculo_mcm(a, b):
    """Contrato de g7_mcm: MCM(|a|, |b|) exacto; 0 si alguno es 0; x8000 si supera 32767."""
    import math
    def s16(v):
        return v - 0x10000 if v & 0x8000 else v
    a, b = abs(s16(a)), abs(s16(b))
    if a == 0 or b == 0:
        return 0
    m = math.lcm(a, b) if hasattr(math, "lcm") else a * b // math.gcd(a, b)
    return m if m <= 32767 else 0x8000


def _mcm_lc3(casos, carpeta):
    """R0 y R1 al volver del MCM ORIGINAL (g7_mcm) para cada caso, en el simulador LC-3."""
    from benchmark_nativo.arnes import construir_lc3
    from lc3.simulator.runner import create_cpu
    tabla = "\n".join(f"        .FILL x{a:04X}\n        .FILL x{b:04X}" for a, b in casos)
    fuente = f"""\
.EXTERNAL g7_mcm-MCM
        .ORIG x3000
        LEA R4, TABLA
        LEA R5, RES
        LD R3, N
LAZO    LDR R0, R4, #0
        LDR R1, R4, #1
        LD R2, P
        JSRR R2
        STR R0, R5, #0
        STR R1, R5, #1
        ADD R4, R4, #2
        ADD R5, R5, #2
        ADD R3, R3, #-1
        BRp LAZO
        HALT
P       .FILL g7_mcm-MCM
N       .FILL #{len(casos)}
RES     .BLKW #{2 * len(casos)}
TABLA
{tabla}
        .END
"""
    imagen = construir_lc3(fuente, carpetas_biblioteca=(os.path.join(carpeta, "lib"),),
                           nombre_raiz="prueba_mcm")
    cpu = create_cpu(imagen)
    cpu.run(50_000_000)
    res = imagen.address_of("prueba_mcm", "RES")
    return cpu.halted, [(cpu.memory.read(res + 2 * k), cpu.memory.read(res + 2 * k + 1))
                        for k in range(len(casos))]


def _imagen_mcm_nativa(fuente_driver):
    from benchmark_nativo.construir import Modulo, construir
    modulo = D.OPERACIONES[22].nativa
    return construir([Modulo("driver", fuente_driver),
                      Modulo(modulo[0], modulo[2](), exporta={
                          "MCM": D.rutina("MCM", preserva=D.PRESERVA, destruye=("R0",))})])


def _mcm_nativo(casos):
    """R0 y R1 al volver del MCM nativo para cada caso."""
    import io as _io
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    tabla = "\n".join(f"    .FILL x{a:04X}\n    .FILL x{b:04X}" for a, b in casos)
    fuente = f"""\
.EXTERNAL MCM
    LEA R6, M_PILA
    LDW R6, R6, #0
    LEA R4, M_PT
    LDW R4, R4, #0
    LEA R5, M_PR
    LDW R5, R5, #0
    LEA R3, M_N
    LDW R3, R3, #0
M_LAZO:
    LDW R0, R4, #0
    LDW R1, R4, #2
    LEA R2, M_P
    LDW R2, R2, #0
    JSRR R2
    STW R0, R5, #0
    STW R1, R5, #2
    ADD R4, R4, #4
    ADD R5, R5, #4
    ADD R3, R3, #-1
    BRp M_LAZO
    HALT
M_PILA:
    .FILL xFE00
M_P:
    .FILL MCM
M_N:
    .FILL #{len(casos)}
M_PT:
    .FILL M_TABLA
M_PR:
    .FILL M_RES
M_RES:
    .BLKW #{2 * len(casos)}
M_TABLA:
{tabla}
"""
    imagen = _imagen_mcm_nativa(fuente)
    cpu = CPU(io=ConsoleIO(_io.StringIO(""), _io.StringIO()))
    cpu.load_program(imagen.datos, imagen.origen)
    cpu.run(50_000_000)
    res = imagen.direccion("driver", "M_RES")
    return cpu.halted, [(cpu.memory.read_word(res + 4 * k), cpu.memory.read_word(res + 4 * k + 2))
                        for k in range(len(casos))]


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class Operacion22Test(unittest.TestCase):
    """Operación 22: menú contra LC-3, rutina contra el MCM original y el oráculo, y ABI."""

    @classmethod
    def setUpClass(cls):
        _, cls.ops = D.bloque_real(CARPETA)

    def test_aislada(self):
        r = D.comparar_driver(D.seleccionar(self.ops, [22]), CARPETA)
        c = r.comparacion
        self.assertTrue(r.coinciden, c.informe())
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, SALIDAS[22])
        self.assertEqual(c.lc3.salida, SALIDAS[22])
        self.assertEqual(r.resultados_nativos, {22: (0x0130, 0)})               # 304
        self.assertEqual(c.lc3.instrucciones, TOTALES_C6[22])                    # 845
        # g7_mcm en el recorrido: 123 instrucciones (informe.md, MAIN).
        self.assertEqual((r.driver_lc3, r.impresion_lc3, r.rutinas_lc3), (139, 583, 123))
        self.assertEqual((c.nativa.instrucciones, r.driver_nativo, r.impresion_nativa,
                          r.rutinas_nativas), (927, 169, 631, 127))
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_rutina_contra_mcm_original_y_oraculo(self):
        casos = _casos_mcm()
        halted_lc3, lc3 = _mcm_lc3(casos, CARPETA)
        halted_nat, nativo = _mcm_nativo(casos)
        self.assertTrue(halted_lc3)
        self.assertTrue(halted_nat)
        desbordes = 0
        for (a, b), x, y in zip(casos, lc3, nativo):
            with self.subTest(a=f"x{a:04X}", b=f"x{b:04X}"):
                self.assertEqual(y, x)                       # R0 y R1 iguales al original
                self.assertEqual(y[0], _oraculo_mcm(a, b))   # contrato
                self.assertEqual(y[1], b)                    # R1 preservado
                desbordes += y[0] == 0x8000
        self.assertGreaterEqual(desbordes, 4)               # el camino de desborde se ejercita
        obtenido = dict(zip(casos, (r0 for r0, _ in nativo)))
        for (a, b), mcm in {(16, 38): 304, (-16, 38): 304, (0, 7): 0, (0, 0): 0,
                            (4681, 7): 32767, (16383, 2): 32766, (3, 10924): 0x8000,
                            (3, 10923): 10923,
                            (32767, 32766): 0x8000}.items():
            self.assertEqual(obtenido[(a & 0xFFFF, b & 0xFFFF)], mcm, (a, b))

    def test_abi(self):
        imagen = _imagen_mcm_nativa(".EXTERNAL MCM\n    HALT\n    .FILL MCM\n")
        for a, b in ((16, 38), (0xFFF0, 38), (0, 0), (7, 0), (3, 10924), (32767, 32766)):
            with self.subTest(a=f"x{a:04X}", b=f"x{b:04X}"):
                r = llamar(imagen, "MCM", {0: a, 1: b, 2: 0x2222, 3: 0x3333,
                                           4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)                # R6 y retorno por R7
                self.assertEqual(r.salida[1:6], r.entrada[1:6])   # R1-R5 (contrato de g7_mcm)
                self.assertEqual(r.salida[6], r.entrada[6])
                self.assertEqual(r.salida[7], r.entrada[7])
                self.assertEqual(r.salida[0], _oraculo_mcm(a, b))
                self.assertTrue(r.cpu.halted)


# ======================================================================
# N11: operación 23 (G15_Q312_Q78 = traducción de g15_G15_Q312_Q78)
# ======================================================================
TRAMO_Q312 = 16_384                     # entradas por corrida en el barrido exhaustivo


def _s16(v):
    return v - 0x10000 if v & 0x8000 else v


def _oraculo_q312(x):
    """Q3.12 -> Q7.8: desplazamiento aritmético de 16 bits, x >> 4."""
    return (_s16(x) >> 4) & 0xFFFF


def _q312_lc3(desde, n, carpeta):
    """R0 al volver del G15_Q312_Q78 ORIGINAL para x = desde .. desde + n - 1 (LC-3)."""
    from benchmark_nativo.arnes import construir_lc3
    from lc3.simulator.runner import create_cpu
    fuente = f"""\
.EXTERNAL g15_G15_Q312_Q78-G15_Q312_Q78
        .ORIG x3000
        LD R1, DESDE
        LEA R4, RES
        LD R5, N
LAZO    ADD R0, R1, #0
        LD R2, P
        JSRR R2
        STR R0, R4, #0
        ADD R1, R1, #1
        ADD R4, R4, #1
        ADD R5, R5, #-1
        BRp LAZO
        HALT
P       .FILL g15_G15_Q312_Q78-G15_Q312_Q78
DESDE   .FILL x{desde:04X}
N       .FILL #{n}
RES     .BLKW #{n}
        .END
"""
    imagen = construir_lc3(fuente, carpetas_biblioteca=(os.path.join(carpeta, "lib"),),
                           nombre_raiz="prueba_q312")
    cpu = create_cpu(imagen)
    cpu.run(50_000_000)
    res = imagen.address_of("prueba_q312", "RES")
    return cpu.halted, [cpu.memory.read(res + k) for k in range(n)]


def _imagen_q312_nativa(fuente_driver):
    from benchmark_nativo.construir import Modulo, construir
    modulo = D.OPERACIONES[23].nativa
    return construir([Modulo("driver", fuente_driver),
                      Modulo(modulo[0], modulo[2](), exporta={
                          "G15_Q312_Q78": D.rutina("G15_Q312_Q78", preserva=D.PRESERVA,
                                                   destruye=("R0",))})])


def _q312_nativo(desde, n):
    """R0 al volver del G15_Q312_Q78 nativo para x = desde .. desde + n - 1."""
    import io as _io
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    fuente = f"""\
.EXTERNAL G15_Q312_Q78
    LEA R6, Q_PILA
    LDW R6, R6, #0
    LEA R1, Q_DESDE
    LDW R1, R1, #0
    LEA R4, Q_PR
    LDW R4, R4, #0
    LEA R5, Q_N
    LDW R5, R5, #0
Q_LAZO:
    ADD R0, R1, #0
    LEA R2, Q_P
    LDW R2, R2, #0
    JSRR R2
    STW R0, R4, #0
    ADD R1, R1, #1
    ADD R4, R4, #2
    ADD R5, R5, #-1
    BRp Q_LAZO
    HALT
Q_PILA:
    .FILL xFE00
Q_P:
    .FILL G15_Q312_Q78
Q_DESDE:
    .FILL x{desde:04X}
Q_N:
    .FILL #{n}
Q_PR:
    .FILL Q_RES
Q_RES:
    .BLKW #{n}
"""
    imagen = _imagen_q312_nativa(fuente)
    cpu = CPU(io=ConsoleIO(_io.StringIO(""), _io.StringIO()))
    cpu.load_program(imagen.datos, imagen.origen)
    cpu.run(50_000_000)
    res = imagen.direccion("driver", "Q_RES")
    return cpu.halted, [cpu.memory.read_word(res + 2 * k) for k in range(n)]


def _costo_q312(x, carpeta):
    """Instrucciones de la rutina (desde la entrada hasta el retorno) en LC-3 y en nativa."""
    from benchmark_comparativo.medicion import (ProgramaLC3, ProgramaNativo, VentanaLlamada,
                                                medir_lc3, medir_nativo)
    from benchmark_nativo.arnes import construir_lc3
    lc3 = construir_lc3(f"""\
.EXTERNAL g15_G15_Q312_Q78-G15_Q312_Q78
        .ORIG x3000
        LD R0, X
        LD R2, P
        JSRR R2
        HALT
P       .FILL g15_G15_Q312_Q78-G15_Q312_Q78
X       .FILL x{x:04X}
        .END
""", carpetas_biblioteca=(os.path.join(carpeta, "lib"),), nombre_raiz="costo_q312")
    m_lc3 = medir_lc3(ProgramaLC3(lc3, "costo_q312"),
                      VentanaLlamada(lc3.address_of("g15_G15_Q312_Q78", "G15_Q312_Q78")))
    nat = _imagen_q312_nativa(f"""\
.EXTERNAL G15_Q312_Q78
    LEA R6, C_PILA
    LDW R6, R6, #0
    LEA R0, C_X
    LDW R0, R0, #0
    LEA R2, C_P
    LDW R2, R2, #0
    JSRR R2
    HALT
C_PILA:
    .FILL xFE00
C_P:
    .FILL G15_Q312_Q78
C_X:
    .FILL x{x:04X}
""")
    m_nat = medir_nativo(ProgramaNativo(nat.origen, bytes(nat.datos), {}),
                         VentanaLlamada(nat.direccion(D.OPERACIONES[23].nativa[0],
                                                      "G15_Q312_Q78")))
    return m_lc3.dentro.instrucciones, m_nat.dentro.instrucciones


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class Operacion23Test(unittest.TestCase):
    """Operación 23: menú contra LC-3, rutina contra el original y el oráculo x >> 4 en las
    65 536 entradas, ABI y fidelidad de la traducción."""

    @classmethod
    def setUpClass(cls):
        _, cls.ops = D.bloque_real(CARPETA)

    def test_aislada(self):
        r = D.comparar_driver(D.seleccionar(self.ops, [23]), CARPETA)
        c = r.comparacion
        self.assertTrue(r.coinciden, c.informe())
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, SALIDAS[23])
        self.assertEqual(c.lc3.salida, SALIDAS[23])
        self.assertEqual(r.ejecutadas, ((23, 0x55DC, 0),))
        self.assertEqual(r.resultados_nativos, {23: (0x055D, 0)})
        self.assertEqual(r.pendientes, ())
        self.assertEqual(c.lc3.instrucciones, TOTALES_C6[23])                    # 6044
        # g15 en el recorrido: 214 instrucciones (informe.md, MAIN).
        self.assertEqual((r.driver_lc3, r.impresion_lc3, r.rutinas_lc3), (129, 5_701, 214))
        self.assertEqual((c.nativa.instrucciones, r.driver_nativo, r.impresion_nativa,
                          r.rutinas_nativas), (6_755, 156, 6_379, 220))
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_exhaustivo_contra_original_y_oraculo(self):
        # Las 65 536 entradas, en tramos de TRAMO_Q312: original LC-3 = nativa = x >> 4.
        diferencias = []
        for desde in range(0, 0x10000, TRAMO_Q312):
            halted_lc3, lc3 = _q312_lc3(desde, TRAMO_Q312, CARPETA)
            halted_nat, nativo = _q312_nativo(desde, TRAMO_Q312)
            self.assertTrue(halted_lc3)
            self.assertTrue(halted_nat)
            for k, (x, y) in enumerate(zip(lc3, nativo)):
                e = desde + k
                if not (x == y == _oraculo_q312(e)):
                    diferencias.append((e, x, y))
        self.assertEqual(diferencias, [])
        self.assertEqual(_oraculo_q312(516), 32)                          # C5-g15-1
        self.assertEqual(_oraculo_q312(0x55DC), 0x055D)                   # recorrido

    def test_abi(self):
        imagen = _imagen_q312_nativa(".EXTERNAL G15_Q312_Q78\n    HALT\n    .FILL G15_Q312_Q78\n")
        for x in (516, 0x55DC, 0, 1, 15, 16, 0x7FFF, 0x8000, 0xFFFF, 0xFFF0, 0xFFEF, 0x8001):
            with self.subTest(x=f"x{x:04X}"):
                r = llamar(imagen, "G15_Q312_Q78", {0: x, 1: 0x1111, 2: 0x2222, 3: 0x3333,
                                                    4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)                # R6 y retorno por R7
                self.assertEqual(r.salida[1:6], r.entrada[1:6])   # R1-R5
                self.assertEqual(r.salida[6], r.entrada[6])       # R6
                self.assertEqual(r.salida[7], r.entrada[7])       # R7 = dirección de retorno
                self.assertTrue(r.cpu.halted)                     # HALT en el retorno
                self.assertEqual(r.salida[0], _oraculo_q312(x))
        r = llamar(imagen, "G15_Q312_Q78", {0: 516})              # C5-g15-1: 516 -> 32
        self.assertTrue(r.ok, r.problemas)
        self.assertEqual(r.salida[0], 32)

    def test_traduccion_fiel(self):
        # Mismo algoritmo (16 sumas en 32 bits, sin desplazamientos) y costo nativo = costo
        # LC-3 + 6 en cada entrada: marco (ADD R6 #-8; ADD R6 #4, #4: +2 respecto de los
        # ST/LD), #15 -> #7 #7 #1 (+2), #8 -> #7 #1 (+1) y el ADD R6 de liberar (+1).
        with open(D.Q312_Q78_NATIVO, encoding="utf-8") as handle:
            codigo = [l.split(";")[0].split() for l in handle]
        mnemonicos = {l[0] for l in codigo if l and not l[0].endswith(":")
                      and not l[0].startswith(".")}
        self.assertFalse(mnemonicos & {"SHL", "SHR", "SAR"}, mnemonicos)
        for x in (0x55DC, 516, 0, 1, 0x7FFF, 0x8000, 0xFFFF, 0x4000, 0xC000, 0x0FFF, 0xF000,
                  0x1234, 0xEDCB, 0x2AAA, 0xD555, 0x0010):
            with self.subTest(x=f"x{x:04X}"):
                lc3, nativa = _costo_q312(x, CARPETA)
                self.assertEqual(nativa, lc3 + 6)
                self.assertTrue(194 <= lc3 <= 250)


# ======================================================================
# N12: operación 1 (Reduccion_Argumento = traducción de g20_Cordic_reduccion_de_argumento)
# ======================================================================
TRAMO_REDUCCION = 16_384                # entradas por corrida en el barrido exhaustivo
G20 = "g20_Cordic_reduccion_de_argumento"

# (entrada, salida) con signo: bordes de las constantes, desbordes y C5-g20-1.
BORDES_REDUCCION = [
    (0, 0), (12867, 0), (-12867, 0), (6433, 6433), (6434, 6434), (6435, -6432),
    (-6433, -6433), (-6434, 6433), (19301, 6434), (32168, 6434), (32767, -5834),
    (-26334, -600), (-26335, 600), (-32768, -5833), (25081, -653),
]


def _modelo_reduccion(x):
    """Modelo independiente de g20: sumas de 16 bits con desborde y las banderas que leen
    BRnz / BRzp. Devuelve (R0 final, k = iteraciones de los dos lazos)."""
    def suma(a, b):
        return _s16((a + b) & 0xFFFF)
    t, k = _s16(x & 0xFFFF), 0
    while suma(t, -6434) > 0:          # REDUCCION_POS: BRnz sale si tita - Pi/2 <= 0
        t, k = suma(t, -12867), k + 1
    while suma(t, 6433) < 0:           # REDUCCION_NEG: BRzp sale si tita + Pi/2 >= 0
        t, k = suma(t, 12867), k + 1
    return t & 0xFFFF, k


def _reduccion_ideal(x):
    """La misma reducción con enteros sin límite (sin desborde): solo para contar las
    entradas en las que el original se aparta de ella."""
    t = _s16(x & 0xFFFF)
    while t - 6434 > 0:
        t -= 12867
    while t + 6433 < 0:
        t += 12867
    return t


def _reduccion_lc3(desde, n, carpeta):
    """R0 al volver de Reduccion_Argumento ORIGINAL para x = desde .. desde + n - 1 (LC-3)."""
    from benchmark_nativo.arnes import construir_lc3
    from lc3.simulator.runner import create_cpu
    fuente = f"""\
.EXTERNAL {G20}-Reduccion_Argumento
        .ORIG x3000
        LD R1, DESDE
        LEA R4, RES
        LD R5, N
LAZO    ADD R0, R1, #0
        LD R2, P
        JSRR R2
        STR R0, R4, #0
        ADD R1, R1, #1
        ADD R4, R4, #1
        ADD R5, R5, #-1
        BRp LAZO
        HALT
P       .FILL {G20}-Reduccion_Argumento
DESDE   .FILL x{desde:04X}
N       .FILL #{n}
RES     .BLKW #{n}
        .END
"""
    imagen = construir_lc3(fuente, carpetas_biblioteca=(os.path.join(carpeta, "lib"),),
                           nombre_raiz="prueba_reduccion")
    cpu = create_cpu(imagen)
    cpu.run(50_000_000)
    res = imagen.address_of("prueba_reduccion", "RES")
    return cpu.halted, [cpu.memory.read(res + k) for k in range(n)]


def _imagen_reduccion_nativa(fuente_driver):
    from benchmark_nativo.construir import Modulo, construir
    modulo = D.OPERACIONES[1].nativa
    return construir([Modulo("driver", fuente_driver),
                      Modulo(modulo[0], modulo[2](), exporta={
                          "Reduccion_Argumento": D.rutina("Reduccion_Argumento",
                                                          preserva=D.PRESERVA,
                                                          destruye=("R0",))})])


def _reduccion_nativa(desde, n):
    """R0 al volver de Reduccion_Argumento nativa para x = desde .. desde + n - 1."""
    import io as _io
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    fuente = f"""\
.EXTERNAL Reduccion_Argumento
    LEA R6, R_PILA
    LDW R6, R6, #0
    LEA R1, R_DESDE
    LDW R1, R1, #0
    LEA R4, R_PR
    LDW R4, R4, #0
    LEA R5, R_N
    LDW R5, R5, #0
R_LAZO:
    ADD R0, R1, #0
    LEA R2, R_P
    LDW R2, R2, #0
    JSRR R2
    STW R0, R4, #0
    ADD R1, R1, #1
    ADD R4, R4, #2
    ADD R5, R5, #-1
    BRp R_LAZO
    HALT
R_PILA:
    .FILL xFE00
R_P:
    .FILL Reduccion_Argumento
R_DESDE:
    .FILL x{desde:04X}
R_N:
    .FILL #{n}
R_PR:
    .FILL R_RES
R_RES:
    .BLKW #{n}
"""
    imagen = _imagen_reduccion_nativa(fuente)
    cpu = CPU(io=ConsoleIO(_io.StringIO(""), _io.StringIO()))
    cpu.load_program(imagen.datos, imagen.origen)
    cpu.run(50_000_000)
    res = imagen.direccion("driver", "R_RES")
    return cpu.halted, [cpu.memory.read_word(res + 2 * k) for k in range(n)]


def _lc3_reduccion_una(x, r3, carpeta):
    """Una llamada al original: (R0, R1-R5, banderas 'N'/'Z'/'P') con R3 = r3 al entrar."""
    from benchmark_nativo.arnes import construir_lc3
    from lc3.simulator.runner import create_cpu
    imagen = construir_lc3(f"""\
.EXTERNAL {G20}-Reduccion_Argumento
        .ORIG x3000
        LD R0, X
        LD R1, C1
        LD R2, C2
        LD R3, C3
        LD R4, C4
        LD R5, P
        JSRR R5
        HALT
X       .FILL x{x:04X}
C1      .FILL x1111
C2      .FILL x2222
C3      .FILL x{r3:04X}
C4      .FILL x4444
P       .FILL {G20}-Reduccion_Argumento
        .END
""", carpetas_biblioteca=(os.path.join(carpeta, "lib"),), nombre_raiz="una_reduccion")
    cpu = create_cpu(imagen)
    cpu.run(10_000)
    estado = cpu.result().state
    return cpu.halted, estado.registers[0], estado.registers[1:5], estado.condition.name


def _costo_reduccion(x, carpeta):
    """Instrucciones de la rutina (desde la entrada hasta el retorno) en LC-3 y en nativa."""
    from benchmark_comparativo.medicion import (ProgramaLC3, ProgramaNativo, VentanaLlamada,
                                                medir_lc3, medir_nativo)
    from benchmark_nativo.arnes import construir_lc3
    lc3 = construir_lc3(f"""\
.EXTERNAL {G20}-Reduccion_Argumento
        .ORIG x3000
        LD R0, X
        LD R2, P
        JSRR R2
        HALT
P       .FILL {G20}-Reduccion_Argumento
X       .FILL x{x:04X}
        .END
""", carpetas_biblioteca=(os.path.join(carpeta, "lib"),), nombre_raiz="costo_reduccion")
    m_lc3 = medir_lc3(ProgramaLC3(lc3, "costo_reduccion"),
                      VentanaLlamada(lc3.address_of(G20, "Reduccion_Argumento")))
    nat = _imagen_reduccion_nativa(f"""\
.EXTERNAL Reduccion_Argumento
    LEA R6, C_PILA
    LDW R6, R6, #0
    LEA R0, C_X
    LDW R0, R0, #0
    LEA R2, C_P
    LDW R2, R2, #0
    JSRR R2
    HALT
C_PILA:
    .FILL xFE00
C_P:
    .FILL Reduccion_Argumento
C_X:
    .FILL x{x:04X}
""")
    m_nat = medir_nativo(ProgramaNativo(nat.origen, bytes(nat.datos), {}),
                         VentanaLlamada(nat.direccion(D.OPERACIONES[1].nativa[0],
                                                      "Reduccion_Argumento")))
    return m_lc3.dentro.instrucciones, m_nat.dentro.instrucciones


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class Operacion1Test(unittest.TestCase):
    """Operación 1: menú contra LC-3, rutina contra el original y un modelo de 16 bits en las
    65 536 entradas, bordes, ABI con banderas y fidelidad de la traducción."""

    @classmethod
    def setUpClass(cls):
        _, cls.ops = D.bloque_real(CARPETA)

    def test_aislada(self):
        r = D.comparar_driver(D.seleccionar(self.ops, [1]), CARPETA)
        c = r.comparacion
        self.assertTrue(r.coinciden, c.informe())
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, SALIDAS[1])
        self.assertEqual(c.lc3.salida, SALIDAS[1])
        self.assertEqual(r.ejecutadas, ((1, 0x25B3, 0),))
        self.assertEqual(r.resultados_nativos, {1: (0xF370, 0)})                # -3216
        self.assertEqual(r.pendientes, ())
        self.assertEqual(c.lc3.instrucciones, TOTALES_C6[1])                     # 5587
        # g20 en el recorrido: 22 instrucciones (informe.md, MAIN); k = 1.
        self.assertEqual((r.driver_lc3, r.impresion_lc3, r.rutinas_lc3), (129, 5_436, 22))
        self.assertEqual((c.nativa.instrucciones, r.driver_nativo, r.impresion_nativa,
                          r.rutinas_nativas), (6_280, 156, 6_096, 28))
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_exhaustivo_contra_original_y_modelo(self):
        # Las 65 536 entradas, en tramos de TRAMO_REDUCCION: original LC-3 = nativa = modelo.
        diferencias_lc3_nativa, diferencias_modelo, salidas = [], [], {}
        for desde in range(0, 0x10000, TRAMO_REDUCCION):
            halted_lc3, lc3 = _reduccion_lc3(desde, TRAMO_REDUCCION, CARPETA)
            halted_nat, nativo = _reduccion_nativa(desde, TRAMO_REDUCCION)
            self.assertTrue(halted_lc3)
            self.assertTrue(halted_nat)
            for k, (x, y) in enumerate(zip(lc3, nativo)):
                e = desde + k
                salidas[e] = y
                if x != y:
                    diferencias_lc3_nativa.append((e, x, y))
                if y != _modelo_reduccion(e)[0]:
                    diferencias_modelo.append((e, y))
        self.assertEqual(diferencias_lc3_nativa, [])
        self.assertEqual(diferencias_modelo, [])
        self.assertEqual(len(salidas), 0x10000)
        valores = {_s16(v) for v in salidas.values()}
        self.assertEqual((min(valores), max(valores)), (-6433, 6434))
        # Exactamente 3 entradas producen 6434.
        self.assertEqual(sorted(_s16(e) for e, v in salidas.items() if _s16(v) == 6434),
                         [6434, 19301, 32168])
        # Exactamente 6434 entradas difieren de la reducción sin desborde: [-32768, -26335].
        desbordes = sorted(_s16(e) for e, v in salidas.items()
                           if _s16(v) != _reduccion_ideal(e))
        self.assertEqual(len(desbordes), 6434)
        self.assertEqual(desbordes, list(range(-32768, -26334)))

    def test_bordes(self):
        imagen = _imagen_reduccion_nativa(
            ".EXTERNAL Reduccion_Argumento\n    HALT\n    .FILL Reduccion_Argumento\n")
        for x, esperado in BORDES_REDUCCION:
            with self.subTest(x=x):
                self.assertEqual(_modelo_reduccion(x)[0], esperado & 0xFFFF)
                halted, r0, _, _ = _lc3_reduccion_una(x & 0xFFFF, 0x3333, CARPETA)
                self.assertTrue(halted)
                self.assertEqual(r0, esperado & 0xFFFF)                  # original
                r = llamar(imagen, "Reduccion_Argumento", {0: x & 0xFFFF})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual(r.salida[0], esperado & 0xFFFF)         # nativa

    def test_abi_y_banderas(self):
        imagen = _imagen_reduccion_nativa(
            ".EXTERNAL Reduccion_Argumento\n    HALT\n    .FILL Reduccion_Argumento\n")
        entradas = [x for x, _ in BORDES_REDUCCION] + [9651, 1, -1, 3000, -3000]
        for x in entradas:
            for r3 in (0x3333, 0x0000, 0x8000, 0xFFFF):          # banderas P, Z, N, N
                with self.subTest(x=x, r3=f"x{r3:04X}"):
                    r = llamar(imagen, "Reduccion_Argumento",
                               {0: x & 0xFFFF, 1: 0x1111, 2: 0x2222, 3: r3, 4: 0x4444,
                                5: 0x5555})
                    self.assertTrue(r.ok, r.problemas)                # R6 y retorno por R7
                    self.assertEqual(r.salida[1:6], r.entrada[1:6])   # R1-R5
                    self.assertEqual(r.salida[6], r.entrada[6])       # R6
                    self.assertEqual(r.salida[7], r.entrada[7])       # R7 = dirección de retorno
                    self.assertTrue(r.cpu.halted)                     # HALT en el retorno
                    self.assertEqual(r.salida[0], _modelo_reduccion(x)[0])
                    n, z, p = r.cpu.registers.condition_codes
                    nativas = "N" if n else "Z" if z else "P"
                    self.assertEqual((n, z, p).count(True), 1)
                    halted, r0, preservados, original = _lc3_reduccion_una(x & 0xFFFF, r3,
                                                                           CARPETA)
                    self.assertTrue(halted)
                    self.assertEqual(preservados, (0x1111, 0x2222, r3, 0x4444))
                    self.assertEqual(r0, r.salida[0])
                    self.assertEqual(nativas, original)               # banderas del original
                    self.assertEqual(original, "N" if r3 & 0x8000 else "Z" if r3 == 0
                                     else "P")                        # = signo del R3 original

    def test_traduccion_fiel(self):
        # Sin CMP (las comparaciones son ADD con desborde) ni desplazamientos; costo nativo
        # 18 + 10k y original 14 + 8k, con k = iteraciones (muestras con k = 0, 1, 2 y 3).
        with open(D.REDUCCION_NATIVO, encoding="utf-8") as handle:
            codigo = [l.split(";")[0].split() for l in handle]
        mnemonicos = {l[0] for l in codigo if l and not l[0].endswith(":")
                      and not l[0].startswith(".")}
        self.assertNotIn("CMP", mnemonicos)
        self.assertFalse(mnemonicos & {"SHL", "SHR", "SAR", "TRAP", "JSR", "JSRR"}, mnemonicos)
        vistos = set()
        for x in (0, 6434, -6433, 9651, 6435, -6434, 12867, 25081, 19301, -26334, 32767,
                  -32768, -26335, 32168):
            with self.subTest(x=x):
                k = _modelo_reduccion(x)[1]
                vistos.add(k)
                lc3, nativa = _costo_reduccion(x & 0xFFFF, CARPETA)
                self.assertEqual(lc3, 14 + 8 * k)
                self.assertEqual(nativa, 18 + 10 * k)
        self.assertEqual(vistos, {0, 1, 2, 3})


# ======================================================================
# N13: operaciones 3 y 5 (SENO_TABLA / COSENO_TABLA = traducción de g22_Tabla_SIN_y_COS)
# ======================================================================
TRAMO_TABLA = 16_384                    # entradas por corrida en el barrido exhaustivo
G22 = "g22_Tabla_SIN_y_COS"
TABLA_MUESTRAS = 203                    # palabras de TABLA_SENO_203
TABLA_VISTAS = 257                      # índice máximo leído (255) + 1, + 1
CONSTANTES_ANGULARES = (6434, 12868, 19302, 25736)

# (entrada, seno, coseno) con signo: los cuatro cuadrantes, sus bordes y la entrada del
# recorrido (x10C1). 32767 cae fuera del dominio pero lee dentro de la tabla.
BORDES_TABLA = [
    (0, 0, 16384), (1, 4, 16384), (6433, 16384, 4), (6434, 16384, 0), (6435, 16384, -4),
    (12867, 4, -16384), (12868, 0, -16384), (19301, -16384, -4), (19302, -16384, 0),
    (25735, -4, 16384), (25736, 0, 16384), (32767, -4582, 15730), (4289, 14188, 8193),
]


def _referencias_tabla(x):
    """Clasificación por cuadrante de CALCULAR_AMBOS_V3 (NOT/ADD + BRn, 16 bits): referencia
    del seno, referencia del coseno (pi/2 - r) y signos del seno y del coseno."""
    def menos(a, c):
        return _s16((a - c) & 0xFFFF)
    c1, c2, c3, c4 = CONSTANTES_ANGULARES
    t = _s16(x & 0xFFFF)
    if menos(t, c1) < 0:
        r, ss, sc = t, 1, 1
    elif menos(t, c2) < 0:
        r, ss, sc = _s16((c2 - t) & 0xFFFF), 1, -1
    elif menos(t, c3) < 0:
        r, ss, sc = menos(t, c2), -1, -1
    else:
        r, ss, sc = _s16((c4 - t) & 0xFFFF), -1, 1
    return r, _s16((c1 - r) & 0xFFFF), ss, sc


def _indice_tabla(v):
    return ((v & 0xFFFF) >> 5) & 0xFF                   # bits 12..5


def _lee_solo_la_tabla(x):
    r, rc, _, _ = _referencias_tabla(x)
    return max(_indice_tabla(r), _indice_tabla(rc)) + 1 < TABLA_MUESTRAS


def _modelo_tabla(x, memoria):
    """Modelo independiente de g22: memoria(i) = palabra en TABLA_SENO_203 + i (i hasta 256,
    también después de la tabla). Devuelve (seno, coseno) como patrones de 16 bits."""
    def interpolar(a):
        i, resto = _indice_tabla(a), a & 31
        m0, m1 = memoria(i), memoria(i + 1)
        producto = (((m1 - m0) & 0xFFFF) * resto) & 0xFFFF       # 5 etapas, 16 bits
        incremento = (((producto + 16) & 0xFFFF) >> 5) & 0x7F    # bits 11..5
        return (m0 + incremento) & 0xFFFF
    r, rc, ss, sc = _referencias_tabla(x)
    seno, coseno = interpolar(r), interpolar(rc)
    return (seno if ss > 0 else -seno & 0xFFFF), (coseno if sc > 0 else -coseno & 0xFFFF)


def _tabla_original():
    """Las 203 muestras de TABLA_SENO_203 leídas del fuente original (sin ensamblar)."""
    with open(os.path.join(CARPETA, "lib", "g22_Tabla_SIN_y_COS.asm"), encoding="utf-8") as h:
        lineas = h.read().splitlines()
    inicio = next(k for k, l in enumerate(lineas) if l.startswith("TABLA_SENO_203"))
    return [int(l.split(";")[0].split()[1].lstrip("#")) for l in lineas[inicio + 1:]
            if l.strip().startswith(".FILL")]


def _tabla_lc3(funcion, desde, n, carpeta):
    """R0 de la rutina ORIGINAL para x = desde .. desde + n - 1 (LC-3) y la memoria desde
    TABLA_SENO_203 (TABLA_VISTAS palabras) tal como la ve esa ejecución."""
    from benchmark_nativo.arnes import construir_lc3
    from lc3.simulator.runner import create_cpu
    fuente = f"""\
.EXTERNAL {G22}-{funcion}
        .ORIG x3000
        LD R6, PILA
        LD R1, DESDE
        LEA R4, RES
        LD R5, N
LAZO    ADD R0, R1, #0
        LD R2, P
        JSRR R2
        STR R0, R4, #0
        ADD R1, R1, #1
        ADD R4, R4, #1
        ADD R5, R5, #-1
        BRp LAZO
        HALT
PILA    .FILL xFE00
P       .FILL {G22}-{funcion}
DESDE   .FILL x{desde:04X}
N       .FILL #{n}
RES     .BLKW #{n}
        .END
"""
    imagen = construir_lc3(fuente, carpetas_biblioteca=(os.path.join(carpeta, "lib"),),
                           nombre_raiz="prueba_tabla")
    tabla = imagen.address_of(G22, "TABLA_SENO_203")
    res = imagen.address_of("prueba_tabla", "RES")
    assert res + n <= tabla or res >= tabla + TABLA_VISTAS        # RES no pisa lo que se lee
    cpu = create_cpu(imagen)
    memoria = [cpu.memory.read(tabla + i) for i in range(TABLA_VISTAS)]
    cpu.run(200_000_000)
    return cpu.halted, [cpu.memory.read(res + k) for k in range(n)], memoria


def _imagen_tabla_nativa(fuente_driver):
    from benchmark_nativo.construir import Modulo, construir
    nombre, _, texto, _ = D.OPERACIONES[3].nativa
    return construir([Modulo("driver", fuente_driver),
                      Modulo(nombre, texto(), exporta={
                          f: D.rutina(f, preserva=D.PRESERVA, destruye=("R0",))
                          for f in ("SENO_TABLA", "COSENO_TABLA")})])


def _tabla_nativa(funcion, desde, n):
    """R0 de la rutina nativa para x = desde .. desde + n - 1 y la memoria desde
    TABLA_SENO_203 (TABLA_VISTAS palabras) tal como la ve esa ejecución."""
    import io as _io
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    fuente = f"""\
.EXTERNAL {funcion}
    LEA R6, T_PILA
    LDW R6, R6, #0
    LEA R1, T_DESDE
    LDW R1, R1, #0
    LEA R4, T_PR
    LDW R4, R4, #0
    LEA R5, T_N
    LDW R5, R5, #0
T_LAZO:
    ADD R0, R1, #0
    LEA R2, T_P
    LDW R2, R2, #0
    JSRR R2
    STW R0, R4, #0
    ADD R1, R1, #1
    ADD R4, R4, #2
    ADD R5, R5, #-1
    BRp T_LAZO
    HALT
T_PILA:
    .FILL xFE00
T_P:
    .FILL {funcion}
T_DESDE:
    .FILL x{desde:04X}
T_N:
    .FILL #{n}
T_PR:
    .FILL T_RES
T_RES:
    .BLKW #{n}
"""
    imagen = _imagen_tabla_nativa(fuente)
    tabla = imagen.direccion(D.OPERACIONES[3].nativa[0], "TABLA_SENO_203")
    res = imagen.direccion("driver", "T_RES")
    assert res + 2 * n <= tabla or res >= tabla + 2 * TABLA_VISTAS
    cpu = CPU(io=ConsoleIO(_io.StringIO(""), _io.StringIO()))
    cpu.load_program(imagen.datos, imagen.origen)
    memoria = [cpu.memory.read_word(tabla + 2 * i) for i in range(TABLA_VISTAS)]
    cpu.run(200_000_000)
    return cpu.halted, [cpu.memory.read_word(res + 2 * k) for k in range(n)], memoria


def _tabla_lc3_una(funcion, x, r6, carpeta):
    """Una llamada al original con R1-R5 centinela y R6 = r6: (halted, R0, R1-R6, banderas)."""
    from benchmark_nativo.arnes import construir_lc3
    from lc3.simulator.runner import create_cpu
    imagen = construir_lc3(f"""\
.EXTERNAL {G22}-{funcion}
        .ORIG x3000
        LD R6, PILA
        LD R0, X
        LD R1, C1
        LD R2, C2
        LD R3, C3
        LD R4, C4
        LD R5, C5
        LD R7, P
        JSRR R7
        HALT
PILA    .FILL x{r6:04X}
X       .FILL x{x:04X}
C1      .FILL x1111
C2      .FILL x2222
C3      .FILL x3333
C4      .FILL x4444
C5      .FILL x5555
P       .FILL {G22}-{funcion}
        .END
""", carpetas_biblioteca=(os.path.join(carpeta, "lib"),), nombre_raiz="una_tabla")
    cpu = create_cpu(imagen)
    cpu.run(20_000)
    e = cpu.result().state
    return cpu.halted, e.registers[0], e.registers[1:7], e.condition.name


def _costo_tabla(funcion, x, carpeta):
    """Instrucciones de la rutina (desde la entrada hasta el retorno) en LC-3 y en nativa."""
    from benchmark_comparativo.medicion import (ProgramaLC3, ProgramaNativo, VentanaLlamada,
                                                medir_lc3, medir_nativo)
    from benchmark_nativo.arnes import construir_lc3
    lc3 = construir_lc3(f"""\
.EXTERNAL {G22}-{funcion}
        .ORIG x3000
        LD R6, PILA
        LD R0, X
        LD R2, P
        JSRR R2
        HALT
PILA    .FILL xFE00
P       .FILL {G22}-{funcion}
X       .FILL x{x:04X}
        .END
""", carpetas_biblioteca=(os.path.join(carpeta, "lib"),), nombre_raiz="costo_tabla")
    m_lc3 = medir_lc3(ProgramaLC3(lc3, "costo_tabla"),
                      VentanaLlamada(lc3.address_of(G22, funcion)))
    nat = _imagen_tabla_nativa(f"""\
.EXTERNAL {funcion}
    LEA R6, C_PILA
    LDW R6, R6, #0
    LEA R0, C_X
    LDW R0, R0, #0
    LEA R2, C_P
    LDW R2, R2, #0
    JSRR R2
    HALT
C_PILA:
    .FILL xFE00
C_P:
    .FILL {funcion}
C_X:
    .FILL x{x:04X}
""")
    m_nat = medir_nativo(ProgramaNativo(nat.origen, bytes(nat.datos), {}),
                         VentanaLlamada(nat.direccion(D.OPERACIONES[3].nativa[0], funcion)))
    return m_lc3.dentro.instrucciones, m_nat.dentro.instrucciones


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class Operacion3y5Test(unittest.TestCase):
    """Operaciones 3 y 5 (un módulo): menú contra LC-3, rutinas contra el original y contra un
    modelo de memoria parametrizada en las 65 536 entradas, bordes, ABI, banderas y fidelidad.

    Contrato de equivalencia (N13): dominio funcional [0, 25736] (0 a 2*pi en Q3.12). Las
    54 994 entradas que leen solo dentro de TABLA_SENO_203 deben dar lo mismo en LC-3 y en
    nativa. Las 10 542 restantes leen hasta 54 palabras después de la tabla: su resultado
    depende del enlazado (ya difiere en LC-3 entre la prueba aislada y el menú), así que no se
    exige igualdad entre arquitecturas; cada implementación se compara con el modelo
    alimentado con SU memoria. Eso prueba fidelidad algorítmica, no un resultado garantizado."""

    @classmethod
    def setUpClass(cls):
        _, cls.ops = D.bloque_real(CARPETA)

    def _aislada(self, indice, resultado, rutina_lc3, rutina_nativa, total_nativo,
                 impresion_nativa):
        r = D.comparar_driver(D.seleccionar(self.ops, [indice]), CARPETA)
        c = r.comparacion
        self.assertTrue(r.coinciden, c.informe())
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, SALIDAS[indice])
        self.assertEqual(c.lc3.salida, SALIDAS[indice])
        self.assertEqual(r.ejecutadas, ((indice, 0x10C1, 0),))
        self.assertEqual(r.resultados_nativos, {indice: (resultado, 0)})
        self.assertEqual(r.pendientes, ())
        self.assertEqual(c.lc3.instrucciones, TOTALES_C6[indice])
        self.assertEqual((r.driver_lc3, r.rutinas_lc3), (129, rutina_lc3))
        # Driver: + 1 (ADD R2, R2, #2 para el 14); rutina: + 4 (dos interpolaciones x
        # (puntero a la tabla + índice en bytes)).
        self.assertEqual((c.nativa.instrucciones, r.driver_nativo, r.impresion_nativa,
                          r.rutinas_nativas),
                         (total_nativo, 157, impresion_nativa, rutina_lc3 + 4))
        self.assertEqual(rutina_nativa, rutina_lc3 + 4)
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_aislada_3(self):
        self._aislada(3, 0x376C, 331, 335, 7_772, 7_280)          # 6926 LC-3 (= C6)

    def test_aislada_5(self):
        self._aislada(5, 0x2001, 337, 341, 5_357, 4_859)          # 4821 LC-3 (= C6)

    def test_ambas_en_un_bloque_y_un_modulo(self):
        r = D.comparar_driver(D.seleccionar(self.ops, [3, 5]), CARPETA)
        self.assertTrue(r.coinciden, r.comparacion.informe())
        self.assertEqual(r.comparacion.nativa.salida, SALIDAS[3] + SALIDAS[5])
        self.assertEqual(r.resultados_nativos, {3: (0x376C, 0), 5: (0x2001, 0)})
        self.assertEqual(r.comparacion.lc3.instrucciones, 11_704)
        self.assertEqual(r.comparacion.nativa.instrucciones, 13_072)
        # Un solo módulo nativo con los dos exportados; el algoritmo no se duplica.
        modulos = [m for m in D.modulos_menu() if m.nombre == "tabla_sin_cos_g22"]
        self.assertEqual(len(modulos), 1)
        self.assertEqual(set(modulos[0].exporta), {"SENO_TABLA", "COSENO_TABLA"})
        self.assertEqual(D.OPERACIONES[3].nativa[0], D.OPERACIONES[5].nativa[0])

    def test_exhaustivo_contra_original_y_modelo(self):
        dentro = [x for x in range(0x10000) if _lee_solo_la_tabla(x)]
        self.assertEqual(len(dentro), 54_994)
        self.assertTrue(all(_lee_solo_la_tabla(x) for x in range(0, 25737)))   # [0, 25736]
        dentro = set(dentro)
        for k, funcion in enumerate(("SENO_TABLA", "COSENO_TABLA")):
            with self.subTest(funcion=funcion):
                dif_dentro, dif_modelo_lc3, dif_modelo_nat, fuera = [], [], [], 0
                for desde in range(0, 0x10000, TRAMO_TABLA):
                    halted_lc3, lc3, mem_lc3 = _tabla_lc3(funcion, desde, TRAMO_TABLA, CARPETA)
                    halted_nat, nat, mem_nat = _tabla_nativa(funcion, desde, TRAMO_TABLA)
                    self.assertTrue(halted_lc3)
                    self.assertTrue(halted_nat)
                    # Las 203 muestras son las mismas en las dos imágenes y en el fuente.
                    self.assertEqual(mem_lc3[:TABLA_MUESTRAS], mem_nat[:TABLA_MUESTRAS])
                    self.assertEqual(mem_lc3[:TABLA_MUESTRAS],
                                     [v & 0xFFFF for v in _tabla_original()])
                    for j, (a, b) in enumerate(zip(lc3, nat)):
                        x = desde + j
                        if x in dentro:
                            if a != b:
                                dif_dentro.append((x, a, b))
                        else:
                            fuera += 1
                        if a != _modelo_tabla(x, mem_lc3.__getitem__)[k]:
                            dif_modelo_lc3.append((x, a))
                        if b != _modelo_tabla(x, mem_nat.__getitem__)[k]:
                            dif_modelo_nat.append((x, b))
                self.assertEqual(dif_dentro, [])        # 54 994: identidad LC-3 / nativa
                self.assertEqual(fuera, 10_542)         # sin exigencia entre arquitecturas
                self.assertEqual(dif_modelo_lc3, [])    # LC-3 = modelo con memoria LC-3
                self.assertEqual(dif_modelo_nat, [])    # nativa = modelo con memoria nativa

    def test_bordes(self):
        imagen = _imagen_tabla_nativa(".EXTERNAL SENO_TABLA\n.EXTERNAL COSENO_TABLA\n"
                                      "    HALT\n    .FILL SENO_TABLA\n    .FILL COSENO_TABLA\n")
        for x, seno, coseno in BORDES_TABLA:
            self.assertTrue(_lee_solo_la_tabla(x))
            for funcion, esperado in (("SENO_TABLA", seno), ("COSENO_TABLA", coseno)):
                with self.subTest(x=x, funcion=funcion):
                    halted, r0, _, _ = _tabla_lc3_una(funcion, x & 0xFFFF, 0xFE00, CARPETA)
                    self.assertTrue(halted)
                    self.assertEqual(r0, esperado & 0xFFFF)                    # original
                    r = llamar(imagen, funcion, {0: x & 0xFFFF})
                    self.assertTrue(r.ok, r.problemas)
                    self.assertEqual(r.salida[0], esperado & 0xFFFF)           # nativa
        modelo = [_modelo_tabla(x, lambda i: _tabla_original()[i] & 0xFFFF)
                  for x, _, _ in BORDES_TABLA]
        self.assertEqual(modelo, [(s & 0xFFFF, c & 0xFFFF) for _, s, c in BORDES_TABLA])

    def test_abi_y_banderas(self):
        imagen = _imagen_tabla_nativa(".EXTERNAL SENO_TABLA\n.EXTERNAL COSENO_TABLA\n"
                                      "    HALT\n    .FILL SENO_TABLA\n    .FILL COSENO_TABLA\n")
        entradas = [x for x, _, _ in BORDES_TABLA] + [3000, 9000, 16000, 22000, -1, 25737,
                                                       -32768]
        for funcion in ("SENO_TABLA", "COSENO_TABLA"):
            for x in entradas:
                with self.subTest(funcion=funcion, x=x):
                    r = llamar(imagen, funcion, {0: x & 0xFFFF, 1: 0x1111, 2: 0x2222,
                                                 3: 0x3333, 4: 0x4444, 5: 0x5555})
                    self.assertTrue(r.ok, r.problemas)                # R6 y retorno por R7
                    self.assertEqual(r.salida[1:6], r.entrada[1:6])   # R1-R5
                    self.assertEqual(r.salida[6], r.entrada[6])       # R6
                    self.assertEqual(r.salida[7], r.entrada[7])       # R7 = dirección de retorno
                    self.assertTrue(r.cpu.halted)                     # HALT en el retorno
                    # Banderas: las del último ADD R6 (R6 del llamador), como en el original
                    # llamado con el mismo R6.
                    n, z, p = r.cpu.registers.condition_codes
                    nativas = "N" if n else "Z" if z else "P"
                    self.assertEqual((n, z, p).count(True), 1)
                    halted, r0, regs, original = _tabla_lc3_una(funcion, x & 0xFFFF,
                                                                r.entrada[6], CARPETA)
                    self.assertTrue(halted)
                    self.assertEqual(regs, (0x1111, 0x2222, 0x3333, 0x4444, 0x5555,
                                            r.entrada[6]))
                    self.assertEqual(nativas, original)
                    self.assertEqual(original, "N" if r.entrada[6] & 0x8000 else "P")
                    if _lee_solo_la_tabla(x):
                        self.assertEqual(r.salida[0], r0)

    def test_traduccion_fiel(self):
        # Mismo algoritmo: sin CMP (la clasificación es NOT/ADD + BRn) ni desplazamientos, y la
        # tabla con los mismos valores. Costo nativo = original + 4 en cada entrada (dos
        # interpolaciones x (LDW del puntero a la tabla + ADD R4, R4, R4)), en los cuatro
        # cuadrantes y fuera del dominio.
        with open(D.TABLA_SIN_COS_NATIVO, encoding="utf-8") as handle:
            texto = handle.read()
        codigo = [l.split(";")[0].split() for l in texto.splitlines()]
        mnemonicos = {l[0] for l in codigo if l and not l[0].endswith(":")
                      and not l[0].startswith(".")}
        self.assertNotIn("CMP", mnemonicos)
        self.assertFalse(mnemonicos & {"SHL", "SHR", "SAR", "TRAP"}, mnemonicos)
        inicio = texto.index("\nTABLA_SENO_203:")
        nativa = [int(l.split(";")[0].split()[1].lstrip("#"))
                  for l in texto[inicio:].splitlines() if l.strip().startswith(".FILL")]
        self.assertEqual(nativa, _tabla_original())
        self.assertEqual(len(nativa), TABLA_MUESTRAS)
        for funcion in ("SENO_TABLA", "COSENO_TABLA"):
            for x in (4289, 0, 6434, 9000, 12868, 16000, 19302, 22000, 25736, 32767, -1):
                with self.subTest(funcion=funcion, x=x):
                    lc3, nativa_costo = _costo_tabla(funcion, x & 0xFFFF, CARPETA)
                    self.assertEqual(nativa_costo, lc3 + 4)


# ======================================================================
# N14: operación 4 (SEN_CHEB_PADE = traducción de g30_seno_cheb_pade)
# ======================================================================
TRAMO_CHEB = 16_384                     # entradas por corrida en el barrido exhaustivo
G30 = "g30_seno_cheb_pade"

# (entrada, salida) con signo: ceros, signos, x8000, límites de la reducción y múltiplos de pi.
BORDES_CHEB = [
    (0, 0), (1, 4), (-1, -4), (4289, 14187), (6433, 16382), (6434, 16382), (6435, 16382),
    (12867, 4), (12868, 0), (12869, -4), (19302, -16382), (25735, -4), (25736, 0), (25737, 4),
    (32767, 16213), (-32768, -16211), (-25736, 0), (-12868, 0), (-6434, -16382),
]


def _modelo_cheb(x):
    """Modelo independiente de g30 con la aritmética de 16 bits del original."""
    def m16(v):
        return v & 0xFFFF

    def positivo(v):                     # BRnz no salta: resultado > 0 en 16 bits
        return v != 0 and not v & 0x8000
    r0, signo = m16(x), 0
    if r0 & 0x8000:
        r0, signo = m16(-r0), 1
    if positivo(m16(r0 - 25736)):        # |x| - 2pi
        r0 = m16(r0 - 25736)
    if positivo(m16(r0 - 12868)):        # |x| - pi
        r0, signo = m16(r0 - 12868), signo ^ 1
    if positivo(m16(r0 - 6434)):         # |x| - pi/2
        r0 = m16(-r0 + 12868)
    r0 = m16(r0 * 4)                     # Q3.12 -> Q1.14
    if r0 == 0:
        return 0
    u = (r0 * r0 + (1 << 14)) >> 15                       # MULS15
    num = m16(16384 - ((u * 3672 + (1 << 13)) >> 14))     # 1 - A*u
    den = m16(16384 + ((u * 1814 + (1 << 13)) >> 14))     # 1 + B*u
    resto, q = num, 0                                     # DIVF: 14 pasos + redondeo
    for _ in range(14):
        q, resto = m16(q * 2), m16(resto * 2)
        if not m16(resto - den) & 0x8000:
            resto, q = m16(resto - den), m16(q + 1)
    if not m16(m16(resto * 2) - den) & 0x8000:
        q = m16(q + 1)
    sen = (r0 * q + (1 << 13)) >> 14                      # MULU_Q14(x, cociente)
    if positivo(m16(sen - 16384)):                        # saturación a 1.0
        sen = 16384
    return m16(-sen) if signo else sen


def _cheb_lc3(desde, n, carpeta):
    """R0 al volver de SEN_CHEB_PADE ORIGINAL para x = desde .. desde + n - 1 (LC-3)."""
    from benchmark_nativo.arnes import construir_lc3
    from lc3.simulator.runner import create_cpu
    fuente = f"""\
.EXTERNAL {G30}-SEN_CHEB_PADE
        .ORIG x3000
        LD R1, DESDE
        LEA R4, RES
        LD R5, N
LAZO    ADD R0, R1, #0
        LD R2, P
        JSRR R2
        STR R0, R4, #0
        ADD R1, R1, #1
        ADD R4, R4, #1
        ADD R5, R5, #-1
        BRp LAZO
        HALT
P       .FILL {G30}-SEN_CHEB_PADE
DESDE   .FILL x{desde:04X}
N       .FILL #{n}
RES     .BLKW #{n}
        .END
"""
    imagen = construir_lc3(fuente, carpetas_biblioteca=(os.path.join(carpeta, "lib"),),
                           nombre_raiz="prueba_cheb")
    cpu = create_cpu(imagen)
    cpu.run(200_000_000)
    res = imagen.address_of("prueba_cheb", "RES")
    return cpu.halted, [cpu.memory.read(res + k) for k in range(n)]


def _imagen_cheb_nativa(fuente_driver):
    from benchmark_nativo.construir import Modulo, construir
    nombre, _, texto, _ = D.OPERACIONES[4].nativa
    return construir([Modulo("driver", fuente_driver),
                      Modulo(nombre, texto(), exporta={
                          "SEN_CHEB_PADE": D.rutina("SEN_CHEB_PADE", preserva=D.PRESERVA,
                                                    destruye=("R0",))})])


def _cheb_nativa(desde, n):
    """R0 al volver de SEN_CHEB_PADE nativa para x = desde .. desde + n - 1 y R6 al final."""
    import io as _io
    from simulator.cpu import CPU
    from simulator.traps import ConsoleIO
    fuente = f"""\
.EXTERNAL SEN_CHEB_PADE
    LEA R6, S_PILA
    LDW R6, R6, #0
    LEA R1, S_DESDE
    LDW R1, R1, #0
    LEA R4, S_PR
    LDW R4, R4, #0
    LEA R5, S_N
    LDW R5, R5, #0
S_LAZO:
    ADD R0, R1, #0
    LEA R2, S_P
    LDW R2, R2, #0
    JSRR R2
    STW R0, R4, #0
    ADD R1, R1, #1
    ADD R4, R4, #2
    ADD R5, R5, #-1
    BRp S_LAZO
    HALT
S_PILA:
    .FILL xFE00
S_P:
    .FILL SEN_CHEB_PADE
S_DESDE:
    .FILL x{desde:04X}
S_N:
    .FILL #{n}
S_PR:
    .FILL S_RES
S_RES:
    .BLKW #{n}
"""
    imagen = _imagen_cheb_nativa(fuente)
    cpu = CPU(io=ConsoleIO(_io.StringIO(""), _io.StringIO()))
    cpu.load_program(imagen.datos, imagen.origen)
    cpu.run(200_000_000)
    res = imagen.direccion("driver", "S_RES")
    return (cpu.halted, [cpu.memory.read_word(res + 2 * k) for k in range(n)],
            cpu.registers.read(6))


def _cheb_lc3_una(x, carpeta):
    """Una llamada al original, paso a paso: (halted, R0, R1-R6, banderas, costo de la rutina,
    LD/ST ejecutados en g30, ADD #15 ejecutados, ADD #14 ejecutados)."""
    from benchmark_nativo.arnes import construir_lc3
    from lc3.simulator.runner import create_cpu
    imagen = construir_lc3(f"""\
.EXTERNAL {G30}-SEN_CHEB_PADE
        .ORIG x3000
        LD R6, PILA
        LD R0, X
        LD R1, C1
        LD R2, C2
        LD R3, C3
        LD R4, C4
        LD R5, C5
        LD R7, P
        JSRR R7
        HALT
PILA    .FILL xFE00
X       .FILL x{x:04X}
C1      .FILL x1111
C2      .FILL x2222
C3      .FILL x3333
C4      .FILL x4444
C5      .FILL x5555
P       .FILL {G30}-SEN_CHEB_PADE
        .END
""", carpetas_biblioteca=(os.path.join(carpeta, "lib"),), nombre_raiz="una_cheb")
    cpu = create_cpu(imagen)
    costo = ldst = n15 = n14 = 0
    while not cpu.halted:
        pc = cpu.registers.pc
        modulo = imagen.module_at(pc)
        if modulo is not None and modulo.name == G30:
            ir = cpu.memory.read(pc)
            op = ir >> 12
            costo += 1
            ldst += op in (0x2, 0x3)                            # LD, ST (relativos al PC)
            if op == 0x1 and ir & 0x20:                         # ADD con inmediato
                n15 += (ir & 0x1F) == 15
                n14 += (ir & 0x1F) == 14
        cpu.step()
    e = cpu.result().state
    return (cpu.halted, e.registers[0], e.registers[1:7], e.condition.name, costo, ldst, n15,
            n14)


def _costo_cheb_nativo(x):
    """Instrucciones de SEN_CHEB_PADE nativa (desde la entrada hasta el retorno)."""
    from benchmark_comparativo.medicion import ProgramaNativo, VentanaLlamada, medir_nativo
    nat = _imagen_cheb_nativa(f"""\
.EXTERNAL SEN_CHEB_PADE
    LEA R6, C_PILA
    LDW R6, R6, #0
    LEA R0, C_X
    LDW R0, R0, #0
    LEA R2, C_P
    LDW R2, R2, #0
    JSRR R2
    HALT
C_PILA:
    .FILL xFE00
C_P:
    .FILL SEN_CHEB_PADE
C_X:
    .FILL x{x:04X}
""")
    m = medir_nativo(ProgramaNativo(nat.origen, bytes(nat.datos), {}),
                     VentanaLlamada(nat.direccion(D.OPERACIONES[4].nativa[0], "SEN_CHEB_PADE")))
    return m.dentro.instrucciones


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class Operacion4Test(unittest.TestCase):
    """Operación 4: menú contra LC-3, rutina contra el original y un modelo de 16 bits en las
    65 536 entradas, bordes, ABI con banderas y fidelidad del costo.

    test_exhaustivo_contra_original_y_modelo es costoso (unos minutos): ejecuta las 65 536
    entradas en los dos simuladores. Se corre solo con
    python3 -B -m unittest benchmark_nativo.test_driver_auto.Operacion4Test -v"""

    @classmethod
    def setUpClass(cls):
        _, cls.ops = D.bloque_real(CARPETA)

    def test_aislada(self):
        r = D.comparar_driver(D.seleccionar(self.ops, [4]), CARPETA)
        c = r.comparacion
        self.assertTrue(r.coinciden, c.informe())
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, SALIDAS[4])
        self.assertEqual(c.lc3.salida, SALIDAS[4])
        self.assertEqual(r.ejecutadas, ((4, 0x10C1, 0),))
        self.assertEqual(r.resultados_nativos, {4: (0x376B, 0)})
        self.assertEqual(r.pendientes, ())
        self.assertEqual(c.lc3.instrucciones, TOTALES_C6[4])                     # 6886
        # Rutina: 909 LC-3 -> 992 nativas (+83 = 72 LD/ST + 4 x 2 por ADD #15 + 1 por ADD #14
        # + 2 del marco). Driver: + 1 del controlador (ADD R2, R2, #2 para el 14).
        self.assertEqual((r.driver_lc3, r.impresion_lc3, r.rutinas_lc3), (129, 5_848, 909))
        self.assertEqual((c.nativa.instrucciones, r.driver_nativo, r.impresion_nativa,
                          r.rutinas_nativas), (7_726, 157, 6_577, 992))
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_exhaustivo_contra_original_y_modelo(self):
        # Las 65 536 entradas, en tramos de TRAMO_CHEB: original LC-3 = nativa = modelo.
        dif_lc3_nativa, dif_modelo, total = [], [], 0
        for desde in range(0, 0x10000, TRAMO_CHEB):
            halted_lc3, lc3 = _cheb_lc3(desde, TRAMO_CHEB, CARPETA)
            halted_nat, nat, r6 = _cheb_nativa(desde, TRAMO_CHEB)
            self.assertTrue(halted_lc3)
            self.assertTrue(halted_nat)
            self.assertEqual(r6, 0xFE00)                  # el marco se libera en cada llamada
            for k, (a, b) in enumerate(zip(lc3, nat)):
                x = desde + k
                total += 1
                if a != b:
                    dif_lc3_nativa.append((x, a, b))
                if b != _modelo_cheb(x):
                    dif_modelo.append((x, b))
        self.assertEqual(total, 0x10000)
        self.assertEqual(dif_lc3_nativa, [])
        self.assertEqual(dif_modelo, [])

    def test_bordes(self):
        imagen = _imagen_cheb_nativa(
            ".EXTERNAL SEN_CHEB_PADE\n    HALT\n    .FILL SEN_CHEB_PADE\n")
        for x, esperado in BORDES_CHEB:
            with self.subTest(x=x):
                self.assertEqual(_modelo_cheb(x), esperado & 0xFFFF)
                halted, r0, *_ = _cheb_lc3_una(x & 0xFFFF, CARPETA)
                self.assertTrue(halted)
                self.assertEqual(r0, esperado & 0xFFFF)                  # original
                r = llamar(imagen, "SEN_CHEB_PADE", {0: x & 0xFFFF})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual(r.salida[0], esperado & 0xFFFF)         # nativa

    def test_abi_y_banderas(self):
        imagen = _imagen_cheb_nativa(
            ".EXTERNAL SEN_CHEB_PADE\n    HALT\n    .FILL SEN_CHEB_PADE\n")
        for x in [x for x, _ in BORDES_CHEB] + [3000, 9000, 16000, 22000, -3000, -20000]:
            with self.subTest(x=x):
                r = llamar(imagen, "SEN_CHEB_PADE",
                           {0: x & 0xFFFF, 1: 0x1111, 2: 0x2222, 3: 0x3333, 4: 0x4444,
                            5: 0x5555})
                self.assertTrue(r.ok, r.problemas)                # R6 y retorno por R7
                self.assertEqual(r.salida[1:6], r.entrada[1:6])   # R1-R5
                self.assertEqual(r.salida[6], r.entrada[6])       # R6
                self.assertEqual(r.salida[7], r.entrada[7])       # R7 = dirección de retorno
                self.assertTrue(r.cpu.halted)                     # HALT en el retorno
                self.assertEqual(r.salida[0], _modelo_cheb(x))
                # Banderas: las de la carga de R7 (dirección de retorno), como el LD R7 final
                # del original.
                n, z, p = r.cpu.registers.condition_codes
                nativas = "N" if n else "Z" if z else "P"
                self.assertEqual(nativas, "N" if r.entrada[7] & 0x8000 else
                                 "Z" if r.entrada[7] == 0 else "P")
                halted, r0, regs, original, *_ = _cheb_lc3_una(x & 0xFFFF, CARPETA)
                self.assertTrue(halted)
                self.assertEqual(regs, (0x1111, 0x2222, 0x3333, 0x4444, 0x5555, 0xFE00))
                self.assertEqual(r0, r.salida[0])
                self.assertEqual(nativas, original)               # P en los dos (retorno > 0)

    def test_costo_fiel(self):
        # Costo nativo = costo original + 2 (marco) + LD/ST ejecutados fuera del guardado de
        # registros (cada uno pasa a LEA + LDW/STW) + 2 por ADD #15 + 1 por ADD #14, medido
        # instrumentando la ejecución LC-3, en entradas que cubren todos los caminos.
        for x in (0x10C1, 0, 1, 0xFFFF, 0x8000, 0x7FFF, 6434, 12868, 12869, 19302, 25735,
                  25736, 0x0400, 0xC000, 0x2AAA, 0xD555, 3000):
            with self.subTest(x=f"x{x:04X}"):
                halted, _, _, _, costo, ldst, n15, n14 = _cheb_lc3_una(x, CARPETA)
                self.assertTrue(halted)
                # 7 ST y 7 LD de guardado/restauración se ejecutan siempre
                self.assertGreaterEqual(ldst, 14)
                self.assertEqual(_costo_cheb_nativo(x),
                                 costo + 2 + (ldst - 14) + 2 * n15 + n14)

    def test_traduccion_fiel(self):
        # Sin CMP, SHL, SHR ni SAR; las mismas constantes del original.
        with open(D.SENO_CHEB_PADE_NATIVO, encoding="utf-8") as handle:
            texto = handle.read()
        codigo = [l.split(";")[0].split() for l in texto.splitlines()]
        mnemonicos = {l[0] for l in codigo if l and not l[0].endswith(":")
                      and not l[0].startswith(".")}
        self.assertFalse(mnemonicos & {"CMP", "SHL", "SHR", "SAR", "TRAP"}, mnemonicos)
        for constante in ("#-25736", "#12868", "#-12868", "#-6434", "#16384", "#-16384",
                          "#3672", "#1814", "#8192", "#32767"):
            self.assertIn(".FILL " + constante, texto)


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class MultBasicOp14Test(unittest.TestCase):
    """Op 14: MULTIPLICARSHIFTANDADD (mult_basic_adapter.asm + E4a) en el driver y ABI."""

    def test_solo_operacion_14(self):
        # E4a calcula el producto exacto de 3540 * (-1853) = -6 559 620 (0xFF9BE87C ->
        # (0xFF9B, 0xE87C) = -100.09185791). En LC-3, g3_MultiplicacionSHIFTandADD tiene un
        # error de detección de acarreo (líneas 70-71: cuando old_R0 >= 0, R3 >= 0 y R0 + R3
        # deja bit 15 en 1, salta erróneamente a Q8_ACARREO), produciendo (0xFF9A, 0xE87C) =
        # -101.09185791. Por decisión explícita se mantiene E4a con el resultado exacto.
        _, ops = D.bloque_real(CARPETA)
        r = D.comparar_driver(D.seleccionar(ops, [14]), CARPETA)
        c = r.comparacion
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(
            c.nativa.salida,
            b"\n\n==MULTIPLICACION (BASIC)==\n(Q7.8) 13.828125\n"
            b"(Q7.8) -7.23828125\n(Q15.16) -100.09185791\n",
        )
        self.assertEqual(r.resultados_nativos, {14: (0xFF9B, 0xE87C)})
        self.assertEqual(r.resultados_lc3, {14: (0xFF9A, 0xE87C)})
        self.assertEqual(r.pendientes, ())
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_abi_y_casos_borde(self):
        from benchmark_nativo.construir import Modulo, construir
        principal = Modulo(
            "principal",
            ".EXTERNAL MULTIPLICARSHIFTANDADD\n    HALT\n    .FILL MULTIPLICARSHIFTANDADD\n",
        )
        imagen = construir([
            principal,
            Modulo("mult_basic_adapter", D._leer(D.MULT_BASIC_ADAPTADOR),
                   exporta={"MULTIPLICARSHIFTANDADD": D.OPERACIONES[14].nativa and
                            __import__("benchmark_nativo.construir", fromlist=["rutina"]).rutina(
                                "MULTIPLICARSHIFTANDADD",
                                preserva=("R2", "R3", "R4", "R5"),
                                destruye=("R0", "R1"))}),
            D.DEPENDENCIAS["multiplicacion_e4a"](),
        ])
        casos = [
            (0x0000, 0x0000),
            (0x0100, 0x0100),
            (0x0280, 0xFE80),
            (0x8000, 0x0100),
            (0x8000, 0x8000),
            (0x7FFF, 0x7FFF),
            (0xFFFF, 0x0001),
        ]
        for a, b in casos:
            with self.subTest(a=f"x{a:04X}", b=f"x{b:04X}"):
                sa = a - 0x10000 if a & 0x8000 else a
                sb = b - 0x10000 if b & 0x8000 else b
                prod = (sa * sb) & 0xFFFFFFFF
                hi, lo = (prod >> 16) & 0xFFFF, prod & 0xFFFF
                r = llamar(imagen, "MULTIPLICARSHIFTANDADD",
                           {0: a, 1: b, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual((r.salida[0], r.salida[1]), (hi, lo))
                self.assertEqual(r.salida[2:6], r.entrada[2:6])
                self.assertEqual(r.salida[6], r.entrada[6])


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class CordicMultOp13Test(unittest.TestCase):
    """Op 13: CORDIC_MUL (cordic_multiplicacion.asm, traducción de g19) en el driver y ABI."""

    def test_solo_operacion_13(self):
        _, ops = D.bloque_real(CARPETA)
        r = D.comparar_driver(D.seleccionar(ops, [13]), CARPETA)
        c = r.comparacion
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, c.lc3.salida)
        self.assertEqual(r.resultados_nativos, r.resultados_lc3)
        self.assertEqual(r.pendientes, ())
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_abi_y_casos_borde(self):
        from benchmark_nativo.construir import Modulo, construir, rutina
        principal = Modulo(
            "principal",
            ".EXTERNAL CORDIC_MUL\n    HALT\n    .FILL CORDIC_MUL\n",
        )
        imagen = construir([
            principal,
            Modulo("cordic_mult_g19", D._leer(D.CORDIC_MULT_NATIVO),
                   exporta={"CORDIC_MUL": rutina(
                       "CORDIC_MUL",
                       preserva=("R2", "R3", "R4", "R5"),
                       destruye=("R0", "R1"))}),
        ])
        casos = [
            (0x0000, 0x0000, 0x0000, 0),    # 0 * 0 = 0
            (0x0100, 0x0100, 0x0100, 0),    # 1.0 * 1.0 = 1.0
            (0x0280, 0xFE80, 0xFC40, 0),    # 2.5 * -1.5 = -3.75
            (0x0DD4, 0xF8C3, 0x9BE8, 0),    # 13.828125 * -7.23828125 = -100.09375 (bloque real)
            (0x4000, 0x0200, 0x0000, 1),    # 64.0 * 2.0 = 128.0 -> desborde (R1=1)
            (0x0100, 0x8000, 0x0000, 2),    # b = -32768 -> b_q8 invalido (R1=2)
        ]
        for a, b, esp_r0, esp_r1 in casos:
            with self.subTest(a=f"x{a:04X}", b=f"x{b:04X}"):
                r = llamar(imagen, "CORDIC_MUL",
                           {0: a, 1: b, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual((r.salida[0], r.salida[1]), (esp_r0, esp_r1))
                self.assertEqual(r.salida[2:6], r.entrada[2:6])
                self.assertEqual(r.salida[6], r.entrada[6])


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class Operacion10Test(unittest.TestCase):
    """Op 10: EXP_Q3_12 (exp_q3_12.asm, traducción de g6_EXP) en el driver y ABI."""

    def test_solo_operacion_10(self):
        _, ops = D.bloque_real(CARPETA)
        r = D.comparar_driver(D.seleccionar(ops, [10]), CARPETA)
        c = r.comparacion
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, c.lc3.salida)
        self.assertEqual(r.resultados_nativos, r.resultados_lc3)
        self.assertEqual(r.pendientes, ())
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_abi_y_casos_borde(self):
        from benchmark_nativo.construir import Modulo, construir, rutina
        principal = Modulo(
            "principal",
            ".EXTERNAL EXP_Q3_12\n    HALT\n    .FILL EXP_Q3_12\n",
        )
        imagen = construir([
            principal,
            Modulo("exp_g6", D._leer(D.EXP_NATIVO),
                   exporta={"EXP_Q3_12": rutina(
                       "EXP_Q3_12",
                       preserva=D.PRESERVA,
                       destruye=("R0",))}),
        ])
        casos = [
            (0x0000, 0x0100),    # exp(0) = 1.0
            (0x1000, 0x02B8),    # exp(1) = 2.71875 (696/256)
            (0x3000, 0x1416),    # exp(3) = 20.0859375 (5142/256)
            (0xF000, 0x005E),    # exp(-1) ~ 0.3671875 (94/256)
            (0x4DA1, 32761),    # 19873 -> ultimo normal (exp(4.8518) * 256 = 32761)
            (0x4DA2, 0x7FFF),    # 19874 > limite -> saturado
            (0x7FFF, 0x7FFF),    # max positivo -> saturado
            (0x8000, 0x0000),    # min negativo (-8.0) -> redondeado a cero
        ]
        for x, esp_r0 in casos:
            with self.subTest(x=f"x{x:04X}"):
                r = llamar(imagen, "EXP_Q3_12",
                           {0: x, 1: 0x1111, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual(r.salida[0], esp_r0)
                self.assertEqual(r.salida[1:6], r.entrada[1:6])
                self.assertEqual(r.salida[6], r.entrada[6])


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class DivNewtonOp17Test(unittest.TestCase):
    """Op 17: DIV_NEWTON (div_newton.asm, traducción de g12) en el driver y ABI."""

    def test_solo_operacion_17(self):
        _, ops = D.bloque_real(CARPETA)
        r = D.comparar_driver(D.seleccionar(ops, [17]), CARPETA)
        c = r.comparacion
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, c.lc3.salida)
        self.assertEqual(r.resultados_nativos, r.resultados_lc3)
        self.assertEqual(r.pendientes, ())
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_abi_y_casos_borde(self):
        from benchmark_nativo.construir import Modulo, construir, rutina
        principal = Modulo(
            "principal",
            ".EXTERNAL DIV_NEWTON\n    HALT\n    .FILL DIV_NEWTON\n",
        )
        imagen = construir([
            principal,
            Modulo("div_newton_g12", D._leer(D.DIV_NEWTON_NATIVO),
                   exporta={"DIV_NEWTON": rutina(
                       "DIV_NEWTON",
                       preserva=D.PRESERVA,
                       destruye=("R0",))}),
        ])
        casos = [
            (0x0000, 0x0100, 0x0000),   # 0 / 1.0 = 0
            (0x0400, 0x0200, 0x0200),   # 4.0 / 2.0 = 2.0
            (0xFC00, 0x0200, 0xFE00),   # -4.0 / 2.0 = -2.0
            (0x0400, 0xFE00, 0xFE00),   # 4.0 / -2.0 = -2.0
            (0xFC00, 0xFE00, 0x0200),   # -4.0 / -2.0 = 2.0
            (0x0100, 0x0000, 0xFFFF),   # division por cero -> xFFFF
        ]
        for a, b, esperado in casos:
            with self.subTest(a=f"x{a:04X}", b=f"x{b:04X}"):
                r = llamar(imagen, "DIV_NEWTON",
                           {0: a, 1: b, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual(r.salida[1:6], r.entrada[1:6])
                self.assertEqual(r.salida[6], r.entrada[6])
                if b == 0:
                    self.assertEqual(r.salida[0], 0xFFFF)
                else:
                    sr0 = r.salida[0] - 0x10000 if r.salida[0] & 0x8000 else r.salida[0]
                    sexp = esperado - 0x10000 if esperado & 0x8000 else esperado
                    self.assertLessEqual(abs(sr0 - sexp), 2)


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class CordicDivOp18Test(unittest.TestCase):
    """Op 18: CORDIC_DIV (cordic_division.asm, traducción de g1) en el driver y ABI."""

    def test_solo_operacion_18(self):
        _, ops = D.bloque_real(CARPETA)
        r = D.comparar_driver(D.seleccionar(ops, [18]), CARPETA)
        c = r.comparacion
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, c.lc3.salida)
        self.assertEqual(r.resultados_nativos, r.resultados_lc3)
        self.assertEqual(r.pendientes, ())
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_abi_y_casos_borde(self):
        from benchmark_nativo.construir import Modulo, construir, rutina
        principal = Modulo(
            "principal",
            ".EXTERNAL CORDIC_DIV\n    HALT\n    .FILL CORDIC_DIV\n",
        )
        imagen = construir([
            principal,
            Modulo("cordic_div_g1", D._leer(D.CORDIC_DIV_NATIVO),
                   exporta={"CORDIC_DIV": rutina(
                       "CORDIC_DIV",
                       preserva=D.PRESERVA,
                       destruye=("R0",))}),
        ])
        casos = [
            (0x0000, 0x4000),    # 0 / 0.5
            (0x2000, 0x4000),    # 0.25 / 0.5 = 0.5
            (0xE000, 0x4000),    # -0.25 / 0.5 = -0.5
            (0x3000, 0x6000),    # 0.375 / 0.75 = 0.5
            (0xD000, 0x6000),    # -0.375 / 0.75 = -0.5
            (0x7FFE, 0x7FFF),    # cerca de +1.0
            (0x8002, 0x7FFF),    # cerca de -1.0
        ]
        for y0, x0 in casos:
            with self.subTest(y0=f"x{y0:04X}", x0=f"x{x0:04X}"):
                r = llamar(imagen, "CORDIC_DIV",
                           {0: y0, 1: x0, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual(r.salida[1:6], r.entrada[1:6])
                self.assertEqual(r.salida[6], r.entrada[6])
                sy = y0 - 0x10000 if y0 & 0x8000 else y0
                sx = x0 - 0x10000 if x0 & 0x8000 else x0
                sr0 = r.salida[0] - 0x10000 if r.salida[0] & 0x8000 else r.salida[0]
                esperado = round((sy * 32768) / sx)
                self.assertLessEqual(abs(sr0 - esperado), 1)


class Operacion9Test(unittest.TestCase):
    """Op 9: SQRT_NR_DQ16 (sqrt_nr_dq16.asm, traducción de g9) en el driver y ABI."""

    @unittest.skipUnless(CARPETA, "requiere carpeta del benchmark")
    def test_op9_en_driver(self):
        _, ops = D.bloque_real(CARPETA)
        r = D.comparar_driver(D.seleccionar(ops, [9]), CARPETA)
        self.assertEqual(r.comparacion.nativa.salida, r.comparacion.lc3.salida)
        self.assertEqual(
            r.comparacion.nativa.salida,
            b"\n\n==RAIZ CUADRADA (NEWTON-RAPHSON)==\n"
            b"(Q15.16) 4.356979368\n(Q15.16) 2.08984375\n",
        )
        self.assertEqual(r.resultados_nativos, r.resultados_lc3)
        self.assertEqual(r.resultados_nativos, {9: (2, 5888)})

    def test_abi_y_casos_q15_16(self):
        from benchmark_nativo.construir import Modulo, construir, rutina
        imagen = construir([
            Modulo("p", ".EXTERNAL SQRT_NR_DQ16\n    HALT\n    .FILL SQRT_NR_DQ16\n"),
            Modulo("sqrt_nr_dq16_g9", D._leer(D.SQRT_NR_DQ16_NATIVO),
                   exporta={"SQRT_NR_DQ16": rutina(
                       "SQRT_NR_DQ16",
                       preserva=("R2", "R3", "R4", "R5"),
                       destruye=("R0", "R1"))}),
        ])
        casos = [
            (0, 0, 0.0, 0.0),
            (0xFFFF, 0x0000, 0.0, 0.0),
            (1, 0, 1.0, 0.02),
            (4, 0, 2.0, 0.02),
            (16, 0, 4.0, 0.02),
            (100, 0, 10.0, 0.1),
        ]
        for r0_in, r1_in, esperado, tol in casos:
            with self.subTest(r0=r0_in, r1=r1_in):
                r = llamar(imagen, "SQRT_NR_DQ16",
                           {0: r0_in, 1: r1_in, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual(r.salida[2:6], r.entrada[2:6])
                self.assertEqual(r.salida[6], r.entrada[6])
                val = ((r.salida[0] << 16) | r.salida[1]) / 65536.0
                self.assertAlmostEqual(val, esperado, delta=tol)


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class LogBorchardtOp19Test(unittest.TestCase):
    """Op 19: LN_GENERAL_Q8_7 (log_borchardt_q8_7.asm, traducción de g14) en el driver y ABI."""

    def test_solo_operacion_19(self):
        _, ops = D.bloque_real(CARPETA)
        r = D.comparar_driver(D.seleccionar(ops, [19]), CARPETA)
        c = r.comparacion
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, c.lc3.salida)
        self.assertEqual(r.resultados_nativos, r.resultados_lc3)
        self.assertEqual(r.pendientes, ())
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_abi_y_casos_borde(self):
        import math
        from benchmark_nativo.construir import Modulo, construir, rutina
        principal = Modulo(
            "principal",
            ".EXTERNAL LN_GENERAL_Q8_7\n    HALT\n    .FILL LN_GENERAL_Q8_7\n",
        )
        imagen = construir([
            principal,
            Modulo("log_borchardt_g14", D._leer(D.LOG_BORCHARDT_NATIVO),
                   exporta={"LN_GENERAL_Q8_7": rutina(
                       "LN_GENERAL_Q8_7",
                       preserva=D.PRESERVA,
                       destruye=("R0",))}),
        ])
        casos = [64, 128, 192, 256, 348, 512, 1024]
        for x in casos:
            with self.subTest(x=f"x{x:04X}"):
                r = llamar(imagen, "LN_GENERAL_Q8_7",
                           {0: x, 1: 0x1111, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual(r.salida[1:6], r.entrada[1:6])
                self.assertEqual(r.salida[6], r.entrada[6])
                s0 = r.salida[0] - 0x10000 if r.salida[0] & 0x8000 else r.salida[0]
                self.assertAlmostEqual(s0 / 128.0, math.log(x / 128.0), delta=0.03)


@unittest.skipIf(CARPETA is None, SIN_BENCHMARK)
class CordicLogOp20Test(unittest.TestCase):
    """Op 20: CORDIC_LOG_BASE (cordic_log.asm, traducción de g11) en el driver y ABI."""

    def test_solo_operacion_20(self):
        _, ops = D.bloque_real(CARPETA)
        r = D.comparar_driver(D.seleccionar(ops, [20]), CARPETA)
        c = r.comparacion
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, c.lc3.salida)
        self.assertEqual(r.resultados_nativos, r.resultados_lc3)
        self.assertEqual(r.pendientes, ())
        self.assertEqual(c.nativa.resultado.registers[6], D.PILA_NATIVA)

    def test_abi_y_casos_borde(self):
        import math
        from benchmark_nativo.construir import Modulo, construir, rutina
        principal = Modulo(
            "principal",
            ".EXTERNAL CORDIC_LOG_BASE\n    HALT\n    .FILL CORDIC_LOG_BASE\n",
        )
        imagen = construir([
            principal,
            Modulo("cordic_log_g11", D._leer(D.CORDIC_LOG_NATIVO),
                   exporta={"CORDIC_LOG_BASE": rutina(
                       "CORDIC_LOG_BASE",
                       preserva=D.PRESERVA,
                       destruye=("R0",))}),
        ])
        for m in (0x0400, 0x0800, 0x1000, 0x1800, 0x2000, 0x2B71, 0x4000, 0x7FFF):
            with self.subTest(m=f"x{m:04X}"):
                r = llamar(imagen, "CORDIC_LOG_BASE",
                           {0: m, 1: 0x1111, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual(r.salida[1:6], r.entrada[1:6])
                self.assertEqual(r.salida[6], r.entrada[6])
                s0 = r.salida[0] - 0x10000 if r.salida[0] & 0x8000 else r.salida[0]
                self.assertAlmostEqual(s0 / 4096.0, math.log(m / 4096.0), delta=0.02)
        for m in (0x0000, 0xFFFF, 0x0001):
            with self.subTest(borde=f"x{m:04X}"):
                r = llamar(imagen, "CORDIC_LOG_BASE",
                           {0: m, 1: 0x1111, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555})
                self.assertTrue(r.ok, r.problemas)
                self.assertEqual(r.salida[1:6], r.entrada[1:6])
                self.assertEqual(r.salida[6], r.entrada[6])
                self.assertEqual(r.salida[0], 0x8000)


if __name__ == "__main__":
    unittest.main()
