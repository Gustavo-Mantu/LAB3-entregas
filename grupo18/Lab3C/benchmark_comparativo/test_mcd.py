"""
test_mcd.py - Pruebas de E2: MCD por restas sucesivas en LC-3 y en la ISA nativa.

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_mcd -v

Primero se comprueba el resultado funcional (HALT, R0 contra el oráculo, R2-R6 preservados);
recién después se miran los contadores.
"""

import unittest

from benchmark_comparativo import mcd
from benchmark_comparativo.medicion import (
    VentanaLlamada, construir_lc3, construir_nativo, medir_lc3, medir_nativo,
)

# Instrucciones del driver (fuera de la ventana), contadas a mano en mcd.fuente_*.
DRIVER_LC3 = {"LD": 7, "JSR": 1, "TRAP": 1}
DRIVER_NATIVO = {"LEA": 1, "LDW": 7, "JSR": 1, "HALT": 1}


def negativos(a, b):
    return int(a < 0) + int(b < 0)


class OraculoTest(unittest.TestCase):
    def test_valores_del_contrato(self):
        # Valores fijados en la consigna, calculados a mano.
        for a, b, esperado in ((48, 18, 6), (-48, 18, 6), (0, -7, 7), (1071, 462, 21)):
            self.assertEqual(mcd.oraculo_mcd(a, b), esperado)

    def test_casos_minimos_presentes(self):
        for caso in ((48, 18), (-48, 18), (0, -7), (1071, 462)):
            self.assertIn(caso, mcd.CASOS)

    def test_menos_32768_fuera_de_dominio(self):
        self.assertNotIn(-32768, [v for caso in mcd.CASOS for v in caso])
        with self.assertRaises(ValueError):
            mcd.fuente_lc3(-32768, 5)
        with self.assertRaises(ValueError):
            mcd.fuente_nativa(5, -32768)


class FuncionalTest(unittest.TestCase):
    """Ensamblado, terminación, resultado y preservación, en las dos ISA y todos los casos."""

    def test_ensamblan(self):
        for a, b in mcd.CASOS:
            construir_lc3(mcd.fuente_lc3(a, b))
            construir_nativo(mcd.fuente_nativa(a, b))

    def test_resultados_y_preservacion(self):
        for a, b in mcd.CASOS:
            for medir in (mcd.medir_caso_lc3, mcd.medir_caso_nativo):
                with self.subTest(caso=(a, b), isa=medir.__name__):
                    r = medir(a, b)
                    self.assertEqual(r.estado, "HALTED")
                    self.assertEqual(r.obtenido, mcd.oraculo_mcd(a, b))
                    self.assertTrue(r.valido, r.motivo)

    def test_mismas_entradas(self):
        # Las palabras A y B del driver son las mismas en las dos imágenes.
        for a, b in mcd.CASOS:
            p_lc3 = construir_lc3(mcd.fuente_lc3(a, b))
            lc3 = (p_lc3.image.word_at(p_lc3.direccion("MCD_DRV_R0")),
                   p_lc3.image.word_at(p_lc3.direccion("MCD_DRV_R1")))
            p_nat = construir_nativo(mcd.fuente_nativa(a, b))
            base = p_nat.direccion("MCD_DRV_DATOS") - p_nat.origin
            nat = (int.from_bytes(p_nat.data[base:base + 2], "little"),
                   int.from_bytes(p_nat.data[base + 2:base + 4], "little"))
            self.assertEqual(lc3, (a & 0xFFFF, b & 0xFFFF))
            self.assertEqual(nat, lc3)

    def test_fila_invalida_se_marca_error(self):
        r = mcd.medir_caso_lc3(48, 18)
        malo = mcd._evaluar("LC-3", r.medicion, 7)        # esperado incorrecto a propósito
        self.assertFalse(malo.valido)
        tabla = mcd.tabla_principal([(48, 18, malo, mcd.medir_caso_nativo(48, 18))])
        self.assertIn("ERROR", tabla)
        self.assertIn("fila no válida", tabla)


class MedicionTest(unittest.TestCase):
    """Ventana, driver excluido, contadores coherentes e iteraciones reales."""

    def test_driver_fuera_de_la_ventana(self):
        for a, b in mcd.CASOS:
            l, n = mcd.medir_caso_lc3(a, b).medicion, mcd.medir_caso_nativo(a, b).medicion
            self.assertEqual(dict(l.fuera.por_mnemonico), DRIVER_LC3)
            self.assertEqual(dict(n.fuera.por_mnemonico), DRIVER_NATIVO)
            for m in (l, n):
                self.assertEqual(m.llamadas, 1)
                self.assertEqual(m.dentro.instrucciones + m.fuera.instrucciones,
                                 m.total.instrucciones)
                self.assertEqual(m.dentro.por_mnemonico + m.fuera.por_mnemonico,
                                 m.total.por_mnemonico)
                self.assertEqual(sum(m.dentro.por_mnemonico.values()), m.dentro.instrucciones)

    def test_la_rutina_itera(self):
        # Con A y B distintos de cero, cada resta ejecuta 5 instrucciones en las dos ISA.
        # Instrucciones = prólogo + 5 * restas + 2 (comparación final) + retorno, más 2 por
        # cada operando negativo. Las restas salen de una simulación Python del algoritmo,
        # no de los programas: un resultado precalculado no cumpliría esta relación.
        for a, b in mcd.CASOS:
            if a == 0 or b == 0:
                continue
            k, neg = mcd.restas_esperadas(a, b), negativos(a, b)
            with self.subTest(caso=(a, b)):
                lc3 = mcd.medir_caso_lc3(a, b).medicion.dentro
                nat = mcd.medir_caso_nativo(a, b).medicion.dentro
                self.assertEqual(lc3.instrucciones, 15 + 5 * k + 2 * neg)
                self.assertEqual(nat.instrucciones, 11 + 5 * k + 2 * neg)
                self.assertEqual(nat.por_mnemonico["SUB"], k)
        self.assertEqual(mcd.restas_esperadas(1071, 462), 11)

    def test_caso_grande_escala_con_las_restas(self):
        # (1000, 1): 999 restas. Comprueba la escala sin agregar el caso a la tabla.
        for medir, construir, fuente, base in (
                (medir_lc3, construir_lc3, mcd.fuente_lc3, 15),
                (medir_nativo, construir_nativo, mcd.fuente_nativa, 11)):
            programa = construir(fuente(1000, 1))
            m = medir(programa, VentanaLlamada(programa.direccion(mcd.ENTRADA)))
            self.assertEqual(m.registros[0], 1)
            self.assertEqual(m.dentro.instrucciones, base + 5 * 999)

    def test_ceros(self):
        # Caminos sin bucle, contados a mano.
        self.assertEqual(mcd.medir_caso_lc3(0, -7).medicion.dentro.instrucciones, 13)
        self.assertEqual(mcd.medir_caso_nativo(0, -7).medicion.dentro.instrucciones, 11)
        self.assertEqual(mcd.medir_caso_lc3(9, 0).medicion.dentro.instrucciones, 11)
        self.assertEqual(mcd.medir_caso_nativo(9, 0).medicion.dentro.instrucciones, 9)

    def test_accesos(self):
        # LC-3 guarda y restaura R2 (ST + LD); la nativa no usa memoria de datos.
        for a, b in mcd.CASOS:
            l, n = mcd.medir_caso_lc3(a, b).medicion.dentro, mcd.medir_caso_nativo(a, b).medicion.dentro
            self.assertEqual((l.lecturas_datos, l.escrituras_datos), (1, 1))
            self.assertEqual((n.lecturas_datos, n.escrituras_datos), (0, 0))


class EstaticasTest(unittest.TestCase):
    def test_conteo_del_parser(self):
        # Contadas a mano en los fuentes: LC-3 26, nativa 22.
        self.assertEqual(mcd.estaticas_lc3(), 26)
        self.assertEqual(mcd.estaticas_nativa(), 22)

    def test_coincide_con_el_tamano_ensamblado(self):
        # Cada instrucción ocupa una palabra en las dos ISA. La rutina LC-3 tiene además
        # una palabra de datos (MCD_GUARDA_R2); la nativa no tiene datos.
        texto_lc3 = ".ORIG x3000\n" + mcd.rutina_lc3() + "\n.END\n"
        texto_nat = ".ORIG x3000\n" + mcd.rutina_nativa() + "\n.END\n"
        self.assertEqual(len(construir_lc3(texto_lc3).image.words), mcd.estaticas_lc3() + 1)
        self.assertEqual(len(construir_nativo(texto_nat).data) // 2, mcd.estaticas_nativa())


if __name__ == "__main__":
    unittest.main()
