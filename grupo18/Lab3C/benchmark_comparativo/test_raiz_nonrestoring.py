"""
test_raiz_nonrestoring.py - Pruebas de E6: raíz cuadrada non-restoring (SQRT_NR de g23).

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_raiz_nonrestoring -v

Ejecuta el Assembly real con los ensambladores y simuladores de cada ISA.

- Todos los casos de todos los grupos pasan por las ejecuciones A y B.
- Un subconjunto pasa además por las ocho ventanas por bloque y la verificación de memoria.
- El modo exhaustivo (--exhaustivo del módulo) NO se ejecuta aquí.
- La referencia del original g23 se prueba solo si su carpeta está disponible.
"""

import unittest
from math import isqrt

from benchmark_comparativo import raiz_nonrestoring as e6

TODOS = tuple(dict.fromkeys(x for _, _, casos in e6.GRUPOS for x in casos))
COMPLETOS = tuple(dict.fromkeys(
    e6.COLECCION + e6.BORDES + e6.EXACTAS[::6] + e6.FRONTERA[::5] + e6.ALEATORIOS[:40]
    + e6.NEGATIVOS[:20]))
SEGUIDOS = tuple(dict.fromkeys(
    e6.COLECCION[:10] + e6.EXACTAS[::30] + e6.FRONTERA[::40] + (0x5555, 0x2AAA, 0x7000)))

_AB = None
_FULL = None


def resultados_ab():
    global _AB
    if _AB is None:
        _AB = {x: {isa: e6.medir(isa, x, bloques=False, memoria=False) for isa in e6.ISAS}
               for x in TODOS}
    return _AB


def resultados_completos():
    global _FULL
    if _FULL is None:
        _FULL = {x: {isa: e6.medir(isa, x) for isa in e6.ISAS} for x in COMPLETOS}
    return _FULL


class OraculoTest(unittest.TestCase):
    def test_valores_conocidos(self):
        # Casos C5 del benchmark original y la operación 8 de C6
        self.assertEqual(e6.oraculo(0x0400), 1024)        # sqrt(4) = 2 -> 2 * 512
        self.assertEqual(e6.oraculo(0x0200), 724)
        self.assertEqual(e6.oraculo(0x0000), 0)
        self.assertEqual(e6.oraculo(0x7FFF), 5793)
        self.assertEqual(e6.oraculo(0x045B), 0x042D)
        self.assertEqual(e6.oraculo(0xFFFF), 0x8000)
        self.assertEqual(e6.oraculo(0x8000), 0x8000)

    def test_cota_y_redondeo_en_todo_el_dominio(self):
        for x in range(0x8000):
            q = e6.oraculo(x)
            self.assertTrue(e6.cumple_cota(x, q), x)
        # redondear no es truncar: hay entradas donde difieren
        self.assertTrue(any(e6.oraculo(x) != isqrt(1024 * x) for x in range(0x8000)))

    def test_dominio(self):
        for mal in (-1, 0x10000, True, 1.0):
            with self.assertRaises(ValueError):
                e6.oraculo(mal)


class CasosTest(unittest.TestCase):
    def test_tamanos_y_reproducibilidad(self):
        tam = {k: len(c) for k, _, c in e6.GRUPOS}
        self.assertEqual(tam["coleccion"], 12)
        self.assertTrue(50 <= tam["bordes"] <= 70)
        self.assertEqual(tam["exactas"], 182)
        self.assertEqual(tam["frontera"], 200)
        self.assertEqual(tam["aleatorios"], 500)
        self.assertGreater(len(set(e6.ALEATORIOS)), 490)          # no repetidos en masa
        self.assertEqual(tam["negativos"], 100)
        self.assertEqual(e6.FRONTERA, e6._frontera())
        self.assertEqual(e6.NEGATIVOS, e6._negativos())
        self.assertEqual(e6.BORDES, e6._bordes())

    def test_contenido_de_los_grupos(self):
        for m, x in enumerate(e6.EXACTAS):
            self.assertEqual(e6.oraculo(x), 32 * m)             # raíz exacta: m/16
        abajo, arriba = e6.FRONTERA[:100], e6.FRONTERA[100:]
        self.assertTrue(all(e6.oraculo(x) == isqrt(1024 * x) for x in abajo))
        self.assertTrue(all(e6.oraculo(x) == isqrt(1024 * x) + 1 for x in arriba))
        self.assertTrue(all(x & 0x8000 for x in e6.NEGATIVOS))
        self.assertEqual(len(set(e6.NEGATIVOS)), 100)
        self.assertTrue(all(not x & 0x8000 for x in e6.ALEATORIOS + e6.EXACTAS + e6.FRONTERA))
        self.assertIn(1023, e6.FRONTERA)                       # R = Q exacto (ver mutaciones)


class EstructuraTest(unittest.TestCase):
    def test_estaticas_coinciden_con_el_ensamblado(self):
        for isa, total, palabras in (("LC-3", 53, 54), ("nativa", 49, 49)):
            self.assertEqual(e6.estaticas(isa), total)
            self.assertEqual(sum(e6.estaticas_por_bloque(isa).values()), total)
            self.assertEqual(e6.palabras_ensambladas(isa), palabras)   # LC-3: + SQ_ERR

    def test_bloques_contiguos(self):
        for isa in e6.ISAS:
            prog = e6.construir(isa, e6.fuente(isa, 1))
            r = e6.rangos_bloques(isa, prog)
            for x, y in zip(e6.NOMBRES_BLOQUES, e6.NOMBRES_BLOQUES[1:]):
                self.assertEqual(r[x][1], r[y][0], (isa, x, y))

    def test_nativa_shr_y_un_solo_cmp(self):
        from assembler.parser import Instruction, parse_program
        programa = parse_program(".ORIG x3000\n" + e6.rutina("nativa") + "\n.END\n")
        mnem = [l.statement.mnemonic for l in programa.lines
                if isinstance(l.statement, Instruction)]
        self.assertIn("SHR", mnem)
        self.assertNotIn("SAR", mnem)
        self.assertEqual(mnem.count("CMP"), 1)                 # solo R > Q en el redondeo
        for m in ("STW", "LDW", "SHL", "OR", "NOT"):
            self.assertIn(m, mnem)


class EjecucionTest(unittest.TestCase):
    """Todos los casos de todos los grupos, ejecuciones A y B."""

    def test_resultado_exacto_y_cota(self):
        for x, r in resultados_ab().items():
            for isa in e6.ISAS:
                with self.subTest(x=x, isa=isa):
                    self.assertEqual(r[isa].obtenido, e6.oraculo(x), r[isa].motivo)
                    if not x & 0x8000:
                        self.assertTrue(e6.cumple_cota(x, r[isa].obtenido))

    def test_preservacion_r1_r6(self):
        for x, r in resultados_ab().items():
            for isa in e6.ISAS:
                with self.subTest(x=x, isa=isa):
                    self.assertEqual(tuple(r[isa].medicion.registros[1:7]),
                                     tuple(e6.entradas(x)[1:7]))

    def test_r7_es_la_direccion_de_retorno(self):
        retorno = {isa: e6.construir(isa, e6.fuente(isa, 1, "B")).direccion(e6.RETORNO)
                   for isa in e6.ISAS}
        for x, r in resultados_ab().items():
            for isa in e6.ISAS:
                with self.subTest(x=x, isa=isa):
                    self.assertEqual(r[isa].medicion_b.registros[1], retorno[isa])

    def test_a_y_b_cuentan_lo_mismo(self):
        for x, r in resultados_ab().items():
            for isa in e6.ISAS:
                with self.subTest(x=x, isa=isa):
                    self.assertEqual(r[isa].medicion.dentro.como_dict(),
                                     r[isa].medicion_b.dentro.como_dict())

    def test_todas_validas_y_lc3_igual_a_nativa(self):
        for x, r in resultados_ab().items():
            with self.subTest(x=x):
                self.assertTrue(r["LC-3"].valido, r["LC-3"].motivo)
                self.assertTrue(r["nativa"].valido, r["nativa"].motivo)
                self.assertEqual(r["LC-3"].obtenido, r["nativa"].obtenido)


class BloquesYMemoriaTest(unittest.TestCase):
    """Subconjunto: ocho ventanas por bloque y verificación de memoria."""

    def test_suma_de_bloques_igual_al_total(self):
        for x, r in resultados_completos().items():
            for isa in e6.ISAS:
                with self.subTest(x=x, isa=isa):
                    self.assertEqual(set(r[isa].bloques), set(e6.NOMBRES_BLOQUES))
                    self.assertEqual(e6.sumar(r[isa].bloques.values()).como_dict(),
                                     r[isa].dentro.como_dict())

    def test_accesos_por_bloque(self):
        for x, r in resultados_completos().items():
            for isa in e6.ISAS:
                for nombre, c in r[isa].bloques.items():
                    with self.subTest(x=x, isa=isa, bloque=nombre):
                        self.assertEqual((c.lecturas_datos, c.escrituras_datos),
                                         e6.accesos_esperados(isa, nombre, x))

    def test_negativo_sin_pila_y_positivo_con_cuatro_palabras(self):
        for x, r in resultados_completos().items():
            for isa in e6.ISAS:
                b = r[isa].bloques
                with self.subTest(x=x, isa=isa):
                    self.assertTrue(r[isa].memoria_verificada)
                    self.assertEqual(r[isa].memoria, [])          # incluye valores apilados
                    if x & 0x8000:
                        self.assertEqual(b["SQ_P"].instrucciones, 0)
                        self.assertEqual(b["SQ_P"].escrituras_datos, 0)
                    else:
                        self.assertEqual(b["SQ_P"].escrituras_datos, 4)
                        self.assertEqual(b["SQ_E"].lecturas_datos, 4)
                        self.assertEqual(b["SQ_NEG"].instrucciones, 0)


class AlgoritmoTest(unittest.TestCase):
    """En el simulador: 13 vueltas, los 26 bits del radicando, corrección y redondeo."""

    def test_trece_vueltas(self):
        for x in (0, 1, 0x045B, 0x7FFF, 0xFFFF):
            for isa in e6.ISAS:
                with self.subTest(x=x, isa=isa):
                    cola = e6.medir_subrango(isa, x, "SQ_SIG", "SQ_CORR")
                    self.assertEqual(cola, 0 if x & 0x8000 else 2 * e6.ITERACIONES)

    def test_26_bits_resto_y_raiz_parcial_vuelta_por_vuelta(self):
        # La CPU real se detiene en SQ_PASO (justo después de bajar el par) en cada vuelta:
        # R = 4R + par, Q' = 2Q y x desplazado 2(i+1) bits deben coincidir con el método.
        for x in SEGUIDOS:
            if x & 0x8000:
                continue
            pasos, corrige, redondea = e6.traza_algoritmo(x)
            for isa in e6.ISAS:
                with self.subTest(x=x, isa=isa):
                    vistos, corrigio, redondeo = e6.seguir_pasos(isa, x)
                    self.assertEqual(len(vistos), e6.ITERACIONES)
                    self.assertEqual([(r, q) for r, q, _ in vistos],
                                     [(r, q) for r, q, _ in pasos])
                    self.assertEqual([x0 for *_, x0 in vistos],
                                     [e6._con_signo((x << 2 * (i + 1)) & 0xFFFF)
                                      for i in range(e6.ITERACIONES)])
                    self.assertEqual(corrigio, corrige)            # corrección final
                    self.assertEqual(redondeo, redondea)           # redondeo hacia arriba

    def test_corrección_y_redondeo_se_ejercitan(self):
        casos = [e6.traza_algoritmo(x)[1:] for x in e6.FRONTERA]
        self.assertTrue(any(c for c, _ in casos) and not all(c for c, _ in casos))
        self.assertTrue(any(r for _, r in casos) and not all(r for _, r in casos))


class MutacionesTest(unittest.TestCase):
    """Las pruebas detectan errores típicos (se modifica el texto EN MEMORIA)."""

    CASOS = (1023, 1025, 0x7FFF, 0x045B, 0x0200, 0x4000, 0x7000, 0x1234) + e6.FRONTERA[100:104]

    def _validos(self, isa, viejo, nuevo):
        original = e6.rutina

        def mutada(i):
            t = original(i)
            if i == isa:
                self.assertEqual(t.count(viejo), 1, viejo)
                t = t.replace(viejo, nuevo)
            return t

        e6.rutina = mutada
        try:
            return [e6.medir(isa, x, b=False, bloques=False, memoria=False).valido
                    for x in self.CASOS]
        finally:
            e6.rutina = original

    def test_sar_en_vez_de_shr(self):
        self.assertFalse(all(self._validos("nativa", "SHR R4, R0, #14", "SAR R4, R0, #14")))

    def test_sin_redondeo_es_truncamiento(self):
        for isa, viejo in (("LC-3", "BRnz SQ_R0"), ("nativa", "BRnz SQ_R0")):
            self.assertFalse(all(self._validos(isa, viejo, "BRnzp SQ_R0")), isa)

    def test_comparacion_incorrecta_r_mayor_o_igual_q(self):
        # R >= Q en lugar de R > Q: falla cuando R = Q (por ejemplo x = 1023 y 1025)
        for isa in e6.ISAS:
            self.assertFalse(all(self._validos(isa, "BRnz SQ_R0", "BRn SQ_R0")), isa)

    def test_doce_vueltas(self):
        for isa, viejo, nuevo in (("LC-3", "ADD R1, R1, #13", "ADD R1, R1, #12"),
                                  ("nativa", "ADD R1, R1, #6 ", "ADD R1, R1, #5 ")):
            self.assertFalse(any(self._validos(isa, viejo, nuevo)), isa)


@unittest.skipIf(e6.carpeta_original() is None,
                 "no está g23_modulo_sqrt_nr.asm (variable LC3_BENCHMARK_DIR)")
class OriginalTest(unittest.TestCase):
    """Referencia de nivel 3: el original sin modificar, solo su llamada."""

    def test_original_cumple_y_se_mide_aparte(self):
        self.assertEqual(e6.estaticas_original(), 57)
        for x in e6.COLECCION + e6.FRONTERA[::50]:
            r = e6.medir_original(x)
            with self.subTest(x=x):
                self.assertTrue(r["valido"], r["motivos"])
                self.assertEqual(r["medicion"].llamadas, 1)


if __name__ == "__main__":
    unittest.main()
