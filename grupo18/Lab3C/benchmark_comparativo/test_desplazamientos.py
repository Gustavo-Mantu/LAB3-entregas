"""
test_desplazamientos.py - Pruebas de E3: SHL, SHR y SAR en LC-3 y en la ISA nativa.

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_desplazamientos -v

Primero se comprueba el resultado funcional (HALT, R0 contra el oráculo, R4-R6 preservados);
después los contadores, contra fórmulas calculadas a mano a partir de los fuentes.
"""

import unittest

from benchmark_comparativo import desplazamientos as d

# Una sola medición de todos los casos, compartida por las pruebas.
_RESULTADOS = None


def resultados():
    global _RESULTADOS
    if _RESULTADOS is None:
        _RESULTADOS = d.medir_todo()
    return _RESULTADOS


def negativo(a):
    return bool(a & 0x8000)


def popcount(n):
    return bin(n).count("1")


# ----------------------------------------------------------------------
# Fórmulas a mano (ver los comentarios de los fuentes y de desplazamientos.py)
# ----------------------------------------------------------------------
def dinamicas_esperadas(modo, isa, op, a, n):
    r = 16 - n
    if isa == "nativa":
        return (0 if n == 0 else 1) if modo == "fija" else 9 + popcount(n)
    if modo == "fija":
        if n == 0:
            return 0
        if op == "SHL":
            return n
        mascara = 1 if n >= 12 else 2                 # AND inmediato, o LD + AND
        if op == "SHR":
            return 1 + 3 * r + mascara
        return 2 + 3 * r + mascara + 2 + (2 if negativo(a) else 0)
    if op == "SHL":
        return 9 + n
    if n == 0:
        return 3
    if op == "SHR":
        return 8 + 6 * r
    return 12 + 6 * r + (2 if negativo(a) else 0)


def estaticas_esperadas(modo, isa, op, n):
    if isa == "nativa":
        return (0 if n == 0 else 1) if modo == "fija" else 13
    if modo == "variable":
        return {"SHL": 24, "SHR": 16, "SAR": 22}[op]
    if n == 0:
        return 0
    if op == "SHL":
        return n
    r, mascara = 16 - n, (1 if n >= 12 else 2)
    if op == "SHR":
        return 1 + 5 * r + mascara
    return 3 + 5 * r + mascara + 3


DRIVER = {
    ("fija", "LC-3"): {"LD": 7, "TRAP": 1},
    ("fija", "nativa"): {"LEA": 1, "LDW": 7, "HALT": 1},
    ("variable", "LC-3"): {"LD": 7, "JSR": 1, "TRAP": 1},
    ("variable", "nativa"): {"LEA": 1, "LDW": 7, "JSR": 1, "HALT": 1},
}


class OraculoYRangoTest(unittest.TestCase):
    def test_oraculo_valores_a_mano(self):
        self.assertEqual(d.oraculo("SHL", 0x8001, 1), 0x0002)     # el bit 15 se pierde
        self.assertEqual(d.oraculo("SHL", 0x0001, 15), 0x8000)
        self.assertEqual(d.oraculo("SHR", 0x8000, 15), 0x0001)
        self.assertEqual(d.oraculo("SAR", 0x8000, 15), 0xFFFF)
        self.assertEqual(d.oraculo("SHR", 0xABCD, 4), 0x0ABC)
        self.assertEqual(d.oraculo("SAR", 0xABCD, 4), 0xFABC)
        self.assertEqual(d.oraculo("SAR", 0x7FFF, 15), 0x0000)
        self.assertEqual(d.oraculo("SHR", 0xFFFF, 8), 0x00FF)
        self.assertEqual(d.oraculo("SAR", 0xFFFF, 8), 0xFFFF)

    def test_rechaza_fuera_de_rango(self):
        for op, a, n in (("SHL", 1, 16), ("SHR", 1, -1), ("SAR", 0x10000, 1),
                         ("SHL", -1, 1), ("ROL", 1, 1), ("SHL", 1, 1.0)):
            with self.subTest(caso=(op, a, n)):
                with self.assertRaises(ValueError):
                    d.validar(op, a, n)
                for modo in d.MODOS:
                    for isa in d.ISAS:
                        with self.assertRaises(ValueError):
                            d.fuente(modo, isa, op, a, n)

    def test_cobertura_de_la_coleccion(self):
        self.assertEqual({op for op, _, _ in d.CASOS}, {"SHL", "SHR", "SAR"})
        self.assertEqual({n for _, _, n in d.CASOS}, {0, 1, 4, 8, 15})
        valores = {a for _, a, _ in d.CASOS}
        self.assertEqual(valores, {0x0000, 0x0001, 0x0003, 0x7FFF, 0x8000, 0x8001, 0xFFFF,
                                   0x1234, 0xABCD})
        self.assertTrue(any(negativo(a) for a in valores))
        self.assertTrue(any(not negativo(a) and a for a in valores))
        # Cada (operación, n) se prueba con todos los valores, en las dos modalidades.
        self.assertEqual(len(d.CASOS), 3 * 5 * 9)
        self.assertEqual(len(resultados()), 2 * len(d.CASOS))


class FuncionalTest(unittest.TestCase):
    def test_ensamblan(self):
        for modo in d.MODOS:
            for isa in d.ISAS:
                for op in d.OPERACIONES:
                    for n in d.CANTIDADES:
                        d.construir(isa, d.fuente(modo, isa, op, 0xABCD, n))

    def test_todos_los_casos_correctos(self):
        for clave, por_isa in resultados().items():
            for isa, r in por_isa.items():
                with self.subTest(caso=clave, isa=isa):
                    self.assertEqual(r.estado, "HALTED")
                    self.assertEqual(r.obtenido, d.oraculo(r.op, r.a, r.n))
                    self.assertTrue(r.valido, r.motivo)

    def test_mismas_entradas(self):
        # Las palabras de A (y n) del driver son iguales en las dos imágenes.
        for modo in d.MODOS:
            for op, a, n in d.CASOS[::7]:
                p_lc3 = d.construir("LC-3", d.fuente(modo, "LC-3", op, a, n))
                p_nat = d.construir("nativa", d.fuente(modo, "nativa", op, a, n))
                base = p_nat.direccion("DSP_DRV_DATOS") - p_nat.origin
                for r in (0, 1):
                    lc3 = p_lc3.image.word_at(p_lc3.direccion(f"DSP_DRV_R{r}"))
                    nat = int.from_bytes(p_nat.data[base + 2 * r:base + 2 * r + 2], "little")
                    self.assertEqual(lc3, nat)
                self.assertEqual(p_lc3.image.word_at(p_lc3.direccion("DSP_DRV_R0")), a)
                if modo == "variable":
                    self.assertEqual(p_lc3.image.word_at(p_lc3.direccion("DSP_DRV_R1")), n)

    def test_cero_conserva_el_valor(self):
        for (modo, op, a, n), por_isa in resultados().items():
            if n == 0:
                for r in por_isa.values():
                    self.assertEqual(r.obtenido, a)

    def test_shr_y_sar_difieren_con_bit_de_signo(self):
        for modo in d.MODOS:
            for a in d.VALORES:
                for n in d.CANTIDADES:
                    shr = resultados()[(modo, "SHR", a, n)]
                    sar = resultados()[(modo, "SAR", a, n)]
                    for isa in d.ISAS:
                        if negativo(a) and n > 0:
                            self.assertNotEqual(shr[isa].obtenido, sar[isa].obtenido)
                            self.assertEqual(shr[isa].obtenido >> (16 - n), 0)
                            self.assertEqual(sar[isa].obtenido >> (16 - n), (1 << n) - 1)
                        else:
                            self.assertEqual(shr[isa].obtenido, sar[isa].obtenido)

    def test_bordes_de_signo(self):
        for modo in d.MODOS:
            for isa in d.ISAS:
                res = resultados()
                self.assertEqual(res[(modo, "SAR", 0x8000, 15)][isa].obtenido, 0xFFFF)
                self.assertEqual(res[(modo, "SHR", 0x8000, 15)][isa].obtenido, 0x0001)
                self.assertEqual(res[(modo, "SAR", 0x8001, 1)][isa].obtenido, 0xC000)
                self.assertEqual(res[(modo, "SHR", 0x8001, 1)][isa].obtenido, 0x4000)
                self.assertEqual(res[(modo, "SAR", 0x7FFF, 15)][isa].obtenido, 0x0000)
                self.assertEqual(res[(modo, "SHL", 0x8001, 1)][isa].obtenido, 0x0002)
                self.assertEqual(res[(modo, "SHL", 0x0003, 15)][isa].obtenido, 0x8000)


class MedicionTest(unittest.TestCase):
    def test_instrucciones_dinamicas(self):
        for (modo, op, a, n), por_isa in resultados().items():
            for isa, r in por_isa.items():
                with self.subTest(modo=modo, isa=isa, op=op, a=hex(a), n=n):
                    self.assertEqual(r.dentro.instrucciones,
                                     dinamicas_esperadas(modo, isa, op, a, n))

    def test_saltos(self):
        for (modo, op, a, n), por_isa in resultados().items():
            nat, lc3 = por_isa["nativa"].dentro, por_isa["LC-3"].dentro
            # Nativa: sin saltos en la fija; 4 BR en la variable, tomados = bits de n en 0.
            if modo == "fija":
                self.assertEqual((nat.saltos_br, nat.saltos_br_tomados), (0, 0))
            else:
                self.assertEqual((nat.saltos_br, nat.saltos_br_tomados), (4, 4 - popcount(n)))
            # LC-3: SHL sin saltos (fija) o 4 BR (variable); en las rotaciones hay 1 BRn
            # tomado por cada bit en 1 que rota, más los BR de control.
            if op == "SHL":
                esperado = (0, 0) if modo == "fija" else (4, 4 - popcount(n))
                self.assertEqual((lc3.saltos_br, lc3.saltos_br_tomados), esperado)
            self.assertLessEqual(lc3.saltos_br_tomados, lc3.saltos_br)
            self.assertEqual(lc3.por_mnemonico.get("BR", 0), lc3.saltos_br)

    def test_accesos(self):
        for (modo, op, a, n), por_isa in resultados().items():
            nat, lc3 = por_isa["nativa"].dentro, por_isa["LC-3"].dentro
            self.assertEqual((nat.lecturas_datos, nat.escrituras_datos), (0, 0))
            if op == "SHL" or n == 0:
                lecturas = 0
            elif modo == "fija":
                lecturas = 0 if n >= 12 else 1              # LD de la máscara
            else:
                lecturas = 1                                # LDR de la tabla
            self.assertEqual((lc3.lecturas_datos, lc3.escrituras_datos), (lecturas, 0))

    def test_driver_fuera_de_la_ventana(self):
        for (modo, op, a, n), por_isa in resultados().items():
            for isa, r in por_isa.items():
                self.assertEqual(dict(r.fuera.por_mnemonico), DRIVER[(modo, isa)])
                if modo == "variable":
                    self.assertEqual(r.medicion.llamadas, 1)
                self.assertEqual(r.dentro.instrucciones + r.fuera.instrucciones,
                                 r.medicion.total.instrucciones)

    def test_instrucciones_estaticas(self):
        for modo in d.MODOS:
            for isa in d.ISAS:
                for op in d.OPERACIONES:
                    for n in d.CANTIDADES:
                        self.assertEqual(d.estaticas(modo, isa, op, n),
                                         estaticas_esperadas(modo, isa, op, n))

    def test_estaticas_contra_tamano_ensamblado(self):
        # Rutinas variables: LC-3 = 62 instrucciones + 16 palabras de tabla; nativa = 39.
        lc3 = d.construir("LC-3", ".ORIG x3000\n" + d.rutinas("LC-3") + "\n.END\n")
        nat = d.construir("nativa", ".ORIG x3000\n" + d.rutinas("nativa") + "\n.END\n")
        total_lc3 = sum(d.estaticas_variable("LC-3", op) for op in d.OPERACIONES)
        total_nat = sum(d.estaticas_variable("nativa", op) for op in d.OPERACIONES)
        self.assertEqual(len(lc3.image.words), total_lc3 + 16)
        self.assertEqual(len(nat.data) // 2, total_nat)


if __name__ == "__main__":
    unittest.main()
