"""
test_booth.py - Pruebas de E9: MULT_BOOTH (Booth 16x16, resultado Q7.8), LC-3 y nativa.

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_booth -v

Ejecuta el Assembly real con los ensambladores y simuladores de cada ISA.

- Los 150 casos pasan, en las dos ISA, por las ejecuciones A y B, las ventanas por bloque
  (con su fórmula de costo) y la verificación de memoria y diagnósticos. Se miden UNA vez
  (booth.medir_todos) y las comparten todas las pruebas.
- Mutaciones: el texto se modifica EN MEMORIA y se corre sobre los 100 bordes.
- La referencia del original g18 se prueba solo si su carpeta está disponible.
"""

import random
import re
import unittest

from benchmark_comparativo import booth as e9


class OraculoTest(unittest.TestCase):
    def test_casos_c5(self):
        from benchmark_lc3.casos_c5 import booth_res
        for x, y in e9.C5:
            with self.subTest(x=x, y=y):
                self.assertEqual(e9.oraculo(x, y), booth_res(x, y))
        self.assertEqual(e9.oraculo(0x0200, 0x0300), 0x0600)           # 2.0 x 3.0 = 6.0
        self.assertEqual(e9.oraculo(0xFF00, 0x0100), 0xFF00)           # -1.0 x 1.0
        self.assertEqual([e9.oraculo_completo(*c)["OVFV"] for c in e9.C5], [0, 0, 0, 0, 1])

    def test_redondeo_hacia_menos_infinito_y_bordes(self):
        self.assertEqual(e9.oraculo(0xFFFF, 0x0001), 0xFFFF)           # -1/65536 -> -1/256
        self.assertEqual(e9.oraculo(0x0001, 0x0001), 0x0000)
        o = e9.oraculo_completo(0x8000, 0x8000)                         # P = 2^30
        self.assertEqual((o["R0"], o["PH"], o["PL"], o["OVFV"]), (0, 0x4000, 0, 1))
        o = e9.oraculo_completo(0x8000, 0x0001)
        self.assertEqual((o["R0"], o["PH"], o["PL"], o["OVFV"]), (0xFF80, 0xFFFF, 0x8000, 0))
        for mal in (-1, 0x10000, True):
            with self.assertRaises(ValueError):
                e9.oraculo(mal, 0)

    def test_diagnosticos_coherentes(self):
        for x, y in e9.TODOS:
            o = e9.oraculo_completo(x, y)
            p = e9.s16(x) * e9.s16(y)
            self.assertEqual(o["PH"] * 65536 + o["PL"], p % 2 ** 32)
            self.assertEqual(o["RES"], o["R0"])
            # fórmula del original: OVF = ((PH + x0080) AND xFF00) != 0
            self.assertEqual(o["OVFV"], int(((o["PH"] + 0x0080) & 0xFF00) != 0), (x, y))

    def test_modelo_del_algoritmo_igual_al_oraculo(self):
        r = random.Random(1)
        casos = e9.TODOS + tuple((r.randint(0, 0xFFFF), r.randint(0, 0xFFFF))
                                 for _ in range(3000))
        for x, y in casos:
            _, a, q = e9.traza(x, y)
            o = e9.oraculo_completo(x, y)
            self.assertEqual((a, q), (o["PH"], o["PL"]), (x, y))
            self.assertEqual(e9.modelo(x, y), o["R0"], (x, y))


class CasosTest(unittest.TestCase):
    def test_tamanos_unicos_y_reproducibles(self):
        self.assertEqual([len(c) for _, _, c in e9.GRUPOS], [100, 40, 10])
        self.assertEqual(len(e9.TODOS), 150)
        self.assertEqual(len(set(e9.TODOS)), 150)
        self.assertEqual((e9.GENERALES, e9.SIN_DESBORDE), e9._generar())
        self.assertEqual(e9.SEMILLA, 2026)

    def test_cobertura(self):
        self.assertTrue(set(e9.C5) <= set(e9.TODOS))
        self.assertTrue(set(e9.ESPECIALES) <= set(e9.GENERALES))
        self.assertIn((0x8000, 0x0001), e9.BORDES)
        self.assertIn((0x0200, 0x0300), e9.SIN_DESBORDE)
        self.assertTrue(all(e9.oraculo_completo(*c)["OVFV"] == 0 for c in e9.SIN_DESBORDE))
        ovf = [e9.oraculo_completo(*c)["OVFV"] for c in e9.TODOS]
        self.assertIn(0, ovf)
        self.assertIn(1, ovf)
        clases = {cl for c in e9.TODOS for _, _, _, cl, _, _ in e9.traza(*c)[0]}
        self.assertEqual(clases, {"pos", "neg", "x8000"})               # incluye A' = x8000


class EstructuraTest(unittest.TestCase):
    def test_estaticas_coinciden_con_el_ensamblado(self):
        for isa, total, tam in (("LC-3", 104, 104 + 11), ("nativa", 73, 2 * 73 + 8)):
            self.assertEqual(e9.estaticas(isa), total)
            self.assertEqual(sum(e9.estaticas_por_bloque(isa).values()), total)
            self.assertEqual(e9.tamano_ensamblado(isa), tam)

    def test_bloques_contiguos(self):
        for isa in e9.ISAS:
            prog = e9.construir(isa, e9.fuente(isa, 0, 0))
            r = e9.rangos_bloques(isa, prog)
            nombres = [b[0] for b in e9.BLOQUES[isa] if b[0] != "BT_SHR"]
            for a, b in zip(nombres, nombres[1:]):
                self.assertEqual(r[a][1], r[b][0], (isa, a, b))

    def test_marco_y_offsets(self):
        lc3 = e9.accesos_de_la_rutina("LC-3")
        for pc, mnem, base, off in lc3:
            if mnem in ("LDR", "STR"):
                self.assertEqual(base, 6)
                self.assertIn(off, range(7))                             # marco de 7 palabras
            else:
                self.assertTrue(-256 <= off <= 255)
        nat = e9.accesos_de_la_rutina("nativa")
        for pc, mnem, base, off in nat:
            with self.subTest(pc=pc, mnem=mnem):
                if mnem == "LEA":
                    self.assertTrue(-128 <= off <= 127)
                elif base == 6:
                    self.assertIn(off, (0, 2, 4, 6, 8))
                else:
                    self.assertEqual(base, 1)                            # diagnósticos
                    self.assertIn(off, (0, 2, 4, 6))
        ajustes = [int(v) for v in re.findall(r"ADD R6, R6, #(-?\d+)", e9.rutina("nativa"))]
        self.assertEqual(ajustes, [-8, -2, -8, 7, 1, 7, 3])
        self.assertEqual(sum(ajustes), 0)
        self.assertEqual(sum(ajustes[:3]), -e9.MARCO["nativa"])

    def test_primitivas(self):
        nat = e9.rutina("nativa")
        lc3 = e9.rutina("LC-3")
        cuerpo = lambda t: "\n".join(l.split(";")[0] for l in t.splitlines())
        self.assertNotIn("SAR", cuerpo(nat))          # SAR daría E = 1 con A' = x8000
        self.assertNotIn("JSR", cuerpo(nat))
        self.assertIn("SHL R0, R4, #8", nat)
        self.assertIn("SHR R3, R5, #8", nat)
        self.assertEqual(len(re.findall(r"\bJSR BT_(SHR1|ASR1)\b", cuerpo(lc3))), 4)


class EjecucionTest(unittest.TestCase):
    """Los 150 casos, en las dos ISA."""

    def test_todas_validas(self):
        for c, r in e9.medir_todos().items():
            for isa in e9.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertTrue(r[isa].valido, r[isa].motivo)

    def test_r0_contra_el_oraculo(self):
        for c, r in e9.medir_todos().items():
            for isa in e9.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].obtenido, e9.oraculo(*c))

    def test_diagnosticos(self):
        for c, r in e9.medir_todos().items():
            o = e9.oraculo_completo(*c)
            for isa in e9.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertTrue(r[isa].memoria_verificada)
                    self.assertEqual(r[isa].diagnosticos, {k: o[k] for k in e9.DIAGNOSTICOS})

    def test_preservacion_r1_a_r6(self):
        for c, r in e9.medir_todos().items():
            v = e9.entradas(*c)
            for isa in e9.ISAS:
                regs = r[isa].medicion.registros
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(list(regs[1:7]), v[1:7])
                    self.assertEqual(regs[6], e9.PILA)

    def test_retorno_y_r7(self):
        retorno = {isa: e9.construir(isa, e9.fuente(isa, 0, 0, "B")).direccion(e9.RETORNO)
                   for isa in e9.ISAS}
        for c, r in e9.medir_todos().items():
            for isa in e9.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].medicion.llamadas, 1)
                    self.assertEqual(r[isa].medicion_b.registros[1], retorno[isa])

    def test_a_y_b_cuentan_lo_mismo(self):
        for c, r in e9.medir_todos().items():
            for isa in e9.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].medicion.dentro.como_dict(),
                                     r[isa].medicion_b.dentro.como_dict())


class BloquesYMemoriaTest(unittest.TestCase):
    def test_suma_de_bloques_igual_al_total(self):
        for c, r in e9.medir_todos().items():
            for isa in e9.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(set(r[isa].bloques), {b[0] for b in e9.BLOQUES[isa]})
                    self.assertEqual(e9.sumar(r[isa].bloques.values()).como_dict(),
                                     r[isa].dentro.como_dict())

    def test_formulas_de_costo(self):
        for c, r in e9.medir_todos().items():
            for isa in e9.ISAS:
                formula = e9.costo(isa, *c)
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].dentro.instrucciones, e9.costo_total(isa, *c))
                    for nombre, cont in r[isa].bloques.items():
                        self.assertEqual((cont.instrucciones, cont.lecturas_datos,
                                          cont.escrituras_datos), formula[nombre], nombre)

    def test_marco_y_direcciones_escritas(self):
        for c, r in e9.medir_todos().items():
            for isa in e9.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].memoria, [])
        prog = e9.construir("nativa", e9.fuente("nativa", 0x1234, 0x8765))
        esperado = e9.memoria_esperada("nativa", prog, 0x1234, 0x8765)
        marco = {a for a in esperado if a < e9.PILA and a >= e9.PILA - 18}
        self.assertEqual(marco, set(range(e9.PILA - 18, e9.PILA, 2)))   # 9 palabras, 18 bytes


class MutacionesTest(unittest.TestCase):
    """Cada mutación debe hacer fallar EXACTAMENTE los bordes que predice el modelo."""

    def _invalidos(self, isa, cambios):
        original = e9.rutina

        def mutada(i):
            t = original(i)
            if i == isa:
                for viejo, nuevo in cambios:
                    self.assertEqual(t.count(viejo), 1, viejo)
                    t = t.replace(viejo, nuevo)
            return t

        e9.rutina = mutada
        try:
            return {c for c in e9.BORDES
                    if not e9.medir(isa, *c, con_b=False, bloques=False, memoria=False).valido}
        finally:
            e9.rutina = original

    def _predichos(self, **mut):
        return {c for c in e9.BORDES if e9.modelo(*c, **mut) != e9.oraculo(*c)}

    def test_excepcion_e_x8000(self):
        esperado = self._predichos(mut_e=True)
        self.assertEqual(esperado, {(0x8000, 0x0001), (0x8000, 0xFFFF), (0x8000, 0x7FFF),
                                    (0x8000, 0x8001)})
        for c in e9.ESPECIALES:
            self.assertNotEqual(e9.modelo(*c, mut_e=True), e9.oraculo(*c))
        for isa in e9.ISAS:
            self.assertEqual(self._invalidos(isa, [("BRnp BT_ECUNO", "BRnzp BT_ECUNO")]),
                             esperado, isa)

    def test_ocho_vueltas_de_conversion(self):
        esperado = self._predichos(corrimiento=7)
        self.assertEqual(len(esperado), 68)
        self.assertEqual(self._invalidos("LC-3", [("ADD R0, R0, #-8\n", "ADD R0, R0, #-7\n")]),
                         esperado)
        self.assertEqual(self._invalidos("nativa", [("SHL R0, R4, #8", "SHL R0, R4, #9"),
                                                    ("SHR R3, R5, #8", "SHR R3, R5, #7")]),
                         esperado)

    def test_complemento_a_dos_de_mneg(self):
        esperado = self._predichos(mut_mneg=True)
        self.assertEqual(len(esperado), 81)
        for isa, viejo in (("LC-3", "        ADD R1, R1, #1          ; MNEG = NOT(M) + 1\n"),
                           ("nativa", "    ADD R1, R1, #1          ; MNEG = NOT(M) + 1\n")):
            self.assertEqual(self._invalidos(isa, [(viejo, "")]), esperado, isa)


@unittest.skipIf(e9.carpeta_original() is None,
                 "no está g18_booth.asm (variable LC3_BENCHMARK_DIR)")
class OriginalTest(unittest.TestCase):
    """Referencia de nivel 3: el original sin modificar, solo su llamada."""

    def test_estaticas(self):
        self.assertEqual(e9.estaticas_original(), 104)
        self.assertEqual(e9.estaticas_original(), e9.estaticas("LC-3"))

    def test_original_cumple_e_iguala_a_la_lc3_propia(self):
        refs = e9.medir_originales()
        propios = e9.medir_todos()
        for c in e9.TODOS:
            with self.subTest(caso=c):
                self.assertTrue(refs[c]["valido"], refs[c]["motivos"])
                self.assertEqual(refs[c]["medicion"].llamadas, 1)
                self.assertEqual(refs[c]["medicion"].dentro.como_dict(),
                                 propios[c]["LC-3"].dentro.como_dict())


if __name__ == "__main__":
    unittest.main()
