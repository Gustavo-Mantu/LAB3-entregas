"""
test_multiplicacion.py - Pruebas de E4a: multiplicación 16 x 16 -> 32, nivel 1, LC-3 y nativa.

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_multiplicacion -v

Ejecuta el Assembly real con los ensambladores y simuladores del proyecto (a través de
benchmark_comparativo.medicion). Primero se comprueba el resultado funcional; después los
contadores, contra un modelo de costos Python que no ejecuta Assembly.
"""

import unittest

from benchmark_comparativo import multiplicacion as mul

_FILAS = None


def filas():
    """Las 664 ejecuciones por ISA, medidas una sola vez."""
    global _FILAS
    if _FILAS is None:
        _FILAS = mul.medir_todo()
    return _FILAS


def resultados():
    for a, b, por_isa in filas():
        for isa, r in por_isa.items():
            yield a, b, isa, r


class OraculoYCasosTest(unittest.TestCase):
    def test_oraculo_a_mano(self):
        for a, b, hi, lo in ((1, 1, 0x0000, 0x0001), (1, 2, 0x0000, 0x0002),
                             (3, 5, 0x0000, 0x000F), (-1, 1, 0xFFFF, 0xFFFF),
                             (-32768, 1, 0xFFFF, 0x8000), (32767, 32767, 0x3FFF, 0x0001),
                             (-32768, -32768, 0x4000, 0x0000), (-32768, 32767, 0xC000, 0x8000)):
            self.assertEqual(mul.oraculo(a, b), (hi, lo))
            self.assertEqual(mul.como_entero(hi, lo), a * b)

    def test_rechaza_fuera_de_dominio(self):
        for a, b in ((32768, 1), (1, -32769), (1.5, 2), (1, None)):
            with self.assertRaises(ValueError):
                mul.validar(a, b)
            for isa in mul.ISAS:
                with self.assertRaises(ValueError):
                    mul.fuente(isa, a, b)

    def test_colecciones(self):
        self.assertEqual(len(mul.COLECCION), 20)
        self.assertEqual(len(mul.PARES_BORDE), 144)
        self.assertEqual(len(mul.ALEATORIOS), 500)
        self.assertEqual(len(filas()), 664)
        exigidos = ((0, 0), (0, 123), (1, -1), (32767, 32767), (-32768, 32767),
                    (-32768, -32768), (-32768, -1))
        for caso in exigidos:
            self.assertIn(caso, mul.COLECCION)
        # Dos positivos, positivo por negativo y dos negativos.
        self.assertTrue(any(a > 0 and b > 0 for a, b in mul.COLECCION))
        self.assertTrue(any((a > 0) != (b > 0) and a and b for a, b in mul.COLECCION))
        self.assertTrue(any(a < 0 and b < 0 for a, b in mul.COLECCION))
        # Los aleatorios son reproducibles (semilla fija).
        import random
        r = random.Random(mul.SEMILLA)
        self.assertEqual(mul.ALEATORIOS[0], (r.randint(-32768, 32767), r.randint(-32768, 32767)))


class FuncionalTest(unittest.TestCase):
    def test_ensamblan(self):
        for isa in mul.ISAS:
            mul.construir(isa, mul.fuente(isa, -32768, 32767))

    def test_todas_las_ejecuciones_son_validas(self):
        for a, b, isa, r in resultados():
            with self.subTest(isa=isa, a=a, b=b):
                self.assertTrue(r.valido, r.motivo)
                self.assertEqual(r.medicion.estado, "HALTED")

    def test_hi_y_lo_por_separado(self):
        for a, b, isa, r in resultados():
            hi, lo = mul.oraculo(a, b)
            self.assertEqual(r.medicion.registros[0], hi, (isa, a, b))
            self.assertEqual(r.medicion.registros[1], lo, (isa, a, b))
            self.assertEqual(mul.como_entero(r.medicion.registros[0], r.medicion.registros[1]),
                             a * b)

    def test_r6_y_r7(self):
        # El driver tiene el mismo largo en todos los casos: MUL_DRV_RETORNO tiene la misma
        # dirección para todas las ejecuciones de una ISA (se comprueba con dos casos).
        retorno = {}
        for isa in mul.ISAS:
            d1 = mul.construir(isa, mul.fuente(isa, 0, 0)).direccion(mul.RETORNO)
            d2 = mul.construir(isa, mul.fuente(isa, -32768, 32767)).direccion(mul.RETORNO)
            self.assertEqual(d1, d2)
            retorno[isa] = d1
        for a, b, isa, r in resultados():
            self.assertEqual(r.medicion.registros[6], mul.CENTINELA_R6, (isa, a, b))
            # R7 al volver, copiado en R2 por el driver = dirección de retorno.
            self.assertEqual(r.medicion.registros[2], retorno[isa], (isa, a, b))

    def test_mismas_entradas(self):
        for a, b in mul.COLECCION + mul.PARES_BORDE[::11] + mul.ALEATORIOS[::50]:
            p_lc3 = mul.construir("LC-3", mul.fuente("LC-3", a, b))
            p_nat = mul.construir("nativa", mul.fuente("nativa", a, b))
            base = p_nat.direccion("MUL_DRV_DATOS") - p_nat.origin
            lc3 = tuple(p_lc3.image.word_at(p_lc3.direccion(f"MUL_DRV_R{r}")) for r in (0, 1))
            nat = tuple(int.from_bytes(p_nat.data[base + 2 * r:base + 2 * r + 2], "little")
                        for r in (0, 1))
            self.assertEqual(lc3, (a & 0xFFFF, b & 0xFFFF))
            self.assertEqual(nat, lc3)


class MedicionTest(unittest.TestCase):
    def test_una_llamada_y_sin_memoria(self):
        for a, b, isa, r in resultados():
            self.assertEqual(r.medicion.llamadas, 1)
            self.assertEqual((r.dentro.lecturas_datos, r.dentro.escrituras_datos), (0, 0))

    def test_driver_fuera_de_la_ventana(self):
        for a, b, isa, r in resultados():
            m = r.medicion
            self.assertEqual(dict(m.fuera.por_mnemonico), mul.DRIVER[isa])
            self.assertEqual(m.dentro.instrucciones + m.fuera.instrucciones,
                             m.total.instrucciones)
            self.assertEqual(m.dentro.por_mnemonico + m.fuera.por_mnemonico,
                             m.total.por_mnemonico)

    def test_conteos_igual_al_modelo(self):
        for a, b, isa, r in resultados():
            with self.subTest(isa=isa, a=a, b=b):
                self.assertEqual(r.dentro.instrucciones, mul.costo_modelo(isa, a, b))

    def test_diferencia_entre_isas(self):
        # Hipótesis de diseño: la nativa ejecuta exactamente 1 instrucción más por llamada
        # (el contador -16 necesita dos ADD #-8). Mismos saltos en las dos.
        for a, b, por_isa in filas():
            l, n = por_isa["LC-3"].dentro, por_isa["nativa"].dentro
            self.assertEqual(n.instrucciones - l.instrucciones, 1, (a, b))
            self.assertEqual((l.saltos_br, l.saltos_br_tomados),
                             (n.saltos_br, n.saltos_br_tomados), (a, b))
            # ADD de LC-3 = ADD + SHL + CMP de la nativa, menos el ADD extra del contador.
            self.assertEqual(l.por_mnemonico["ADD"] + 1,
                             n.por_mnemonico["ADD"] + n.por_mnemonico["SHL"]
                             + n.por_mnemonico["CMP"], (a, b))
            for comun in ("AND", "NOT", "BR", "JMP"):
                self.assertEqual(l.por_mnemonico.get(comun, 0), n.por_mnemonico.get(comun, 0))

    def test_saltos_por_vuelta(self):
        # Por llamada: 2 BR de prólogo + 16 vueltas (4 BR si el bit es 0, 5 si es 1)
        # + 1 BR de epílogo si el producto es >= 0, 2 si es negativo.
        for a, b, isa, r in resultados():
            unos = bin(abs(b) & 0xFFFF).count("1")
            negativo = (a < 0) != (b < 0)
            self.assertEqual(r.dentro.saltos_br, 2 + 16 * 4 + unos + (2 if negativo else 1))
            self.assertLessEqual(r.dentro.saltos_br_tomados, r.dentro.saltos_br)

    def test_instrucciones_estaticas(self):
        self.assertEqual(mul.estaticas("LC-3"), 45)
        self.assertEqual(mul.estaticas("nativa"), 46)
        # La rutina no tiene datos: su tamaño ensamblado es exactamente sus instrucciones.
        for isa in mul.ISAS:
            programa = mul.construir(isa, ".ORIG x3000\n" + mul.rutina(isa) + "\n.END\n")
            palabras = (len(programa.image.words) if isa == "LC-3" else len(programa.data) // 2)
            self.assertEqual(palabras, mul.estaticas(isa))

    def test_rango_dinamico(self):
        for isa, (lo, hi) in (("LC-3", (172, 223)), ("nativa", (173, 224))):
            valores = [r.dentro.instrucciones for _, _, i, r in resultados() if i == isa]
            self.assertEqual((min(valores), max(valores)), (lo, hi))


if __name__ == "__main__":
    unittest.main()
