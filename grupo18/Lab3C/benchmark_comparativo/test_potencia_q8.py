"""
test_potencia_q8.py - Pruebas de E11: POTENCIA Q7.8 (g5), LC-3 y nativas A (datos
estáticos) y B (datos en el marco).

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_potencia_q8 -v

Ejecuta el Assembly real con los ensambladores y simuladores de cada ISA.

- Los 241 casos pasan, en las tres implementaciones, por las ejecuciones A y B, la ventana de
  MULT y la verificación de memoria (potencia_q8.medir_todos, una sola vez).
- El subconjunto detallado (64 casos) pasa además por las ventanas por bloque y la de
  accesos a datos (potencia_q8.medir_subconjunto).
- La batería auxiliar de MULT se llama directamente (potencia_q8.medir_mult_directos).
- Mutaciones: el texto se modifica EN MEMORIA; nunca se usan los casos largos.
- La referencia del original g5 se prueba solo si su carpeta está disponible.
"""

import random
import unittest

from benchmark_comparativo import potencia_q8 as e11

W = 0xFFFF
G = e11.GRUPOS_DICT
CASOS_MUTACION = tuple(dict.fromkeys(
    G["c5"] + tuple(c for c in G["grilla"] if c[1] <= 3) + G["truncamiento"] + G["desborde"]
    + G["error"] + G["corte"]))
CASOS_R7 = tuple(dict.fromkeys(G["c5"] + tuple(c for c in G["grilla"] if c[1] <= 2)))


def trunc_hacia_cero(p, d):
    return p // d if p >= 0 else -((-p) // d)


class OraculoTest(unittest.TestCase):
    def test_mult_contrato(self):
        s = e11.s16
        r = random.Random(7)
        pares = [(r.randint(0, W), r.randint(0, W)) for _ in range(20000)]
        pares += [(a, b) for a in (0, 1, 0xFF, 0x100, 0x7FFF, 0x8000, 0x8001, 0xFFFF)
                  for b in (0, 1, 0xFF, 0x100, 0x7FFF, 0x8000, 0x8001, 0xFFFF)]
        for a, b in pares:
            v = e11.mult_oraculo(a, b)
            if s(a) == -32768 or s(b) == -32768:
                self.assertEqual(v, 0x8000)
                continue
            exacto = trunc_hacia_cero(s(a) * s(b), 256)
            if abs(exacto) >= 32768:
                self.assertEqual(v, 0x8000, (a, b))
            else:
                self.assertEqual(s(v), exacto, (a, b))

    def test_potencia_contrato_y_c5(self):
        esperados = {(0x0200, 3): 0x0800, (0x0180, 2): 0x0240, (0xFE00, 5): 0xE000,
                     (0x0300, 0): 0x0100, (0x0000, 0): 0x8000, (0x0200, -1): 0x8000,
                     (0x0000, 5): 0x0000, (0x1000, 2): 0x8000}
        for c, v in esperados.items():
            self.assertEqual(e11.oraculo(*c)[0], v, c)
        self.assertEqual(e11.oraculo(0x8000, 0)[0], 0x0100)
        self.assertEqual(e11.oraculo(0x8000, 1)[0], 0x8000)
        self.assertEqual(e11.oraculo(0x8000, 5)[0], 0x8000)
        self.assertEqual(e11.oraculo(0x0200, -32768)[0], 0x8000)
        self.assertEqual(e11.oraculo(0x0101, 2)[0], 0x0102)          # 258.004 truncado

    def test_control_cruzado_con_c6(self):
        from benchmark_lc3.casos_c6 import _pow_q8
        # _pow_q8 (C6) solo da el valor matemático cuando es representable y no modela los
        # errores del contrato: la única diferencia admitida es 0^0 (C6: 1.0; g5: x8000).
        n, distintos = 0, set()
        for a, b in e11.TODOS:
            if b >= 0:
                v = _pow_q8(a, b)
                if v is not None:
                    n += 1
                    if e11.oraculo(a, b)[0] != v:
                        distintos.add((a, b))
        self.assertGreater(n, 50)
        self.assertEqual(distintos, {(0x0000, 0)})
        self.assertEqual(e11.oraculo(0xFE00, 5)[0], _pow_q8(0xFE00, 5))     # vector de C6

    def test_modelo_igual_al_oraculo(self):
        for i in e11.IMPLS:
            for c in e11.TODOS:
                self.assertEqual(e11.modelo(i, *c).r0, e11.oraculo(*c)[0], (i, c))
            for c in e11.MULT_DIRECTOS:
                self.assertEqual(e11.modelo_directo(i, *c).r0, e11.mult_oraculo(*c), (i, c))

    def test_formula_cerrada_de_mult_igual_al_modelo(self):
        r = random.Random(8)
        for _ in range(3000):
            a, b = r.randint(0, W), r.randint(0, W)
            f = e11.mult_formula_lc3(a, b)
            if f is not None:
                self.assertEqual(f, e11.modelo_directo("LC-3", a, b).total, (a, b))


class CasosTest(unittest.TestCase):
    def test_tamanos_y_reproducibilidad(self):
        self.assertEqual({k: len(v) for k, v in G.items()},
                         {"c5": 8, "grilla": 138, "truncamiento": 22, "desborde": 21,
                          "error": 1, "largos": 4, "aleatorios": 40, "corte": 7})
        self.assertEqual(len(e11.TODOS), 241)
        self.assertEqual(len(set(e11.TODOS)), 241)
        self.assertEqual(e11._generar(), G)
        self.assertEqual(e11.SEMILLA, 2026)
        self.assertEqual(len(e11.SUBCONJUNTO), 64)
        self.assertTrue(set(e11.SUBCONJUNTO) <= set(e11.TODOS))

    def test_desborde_y_corte(self):
        for j in range(1, 8):
            a, a_neg, a_menos = G["desborde"][3 * (j - 1):3 * j]
            self.assertEqual(e11.oraculo(*a)[2], j)
            self.assertEqual(e11.oraculo(*a_neg)[2], j)
            self.assertIsNone(e11.oraculo(*a_menos)[2])
            c = G["corte"][j - 1]
            self.assertEqual(c[1], j + 3)
            self.assertEqual(e11.oraculo(*c)[2], j)              # quedan 2 llamadas sin hacer

    def test_cobertura(self):
        t = set(e11.TODOS)
        s = e11.s16
        self.assertIn((0x0200, -1), t)
        self.assertIn((0x0200, -32768), t)
        for v in (0x7FFF, 0x8001, 0x8000):
            for b in (0, 1, 2):
                self.assertIn((v, b), t)
        self.assertTrue(any(b == 0 for _, b in t) and any(b == 1 for _, b in t))
        self.assertTrue(any(s(a) < 0 and a & 0xFF == 0 for a, _ in t))   # entera negativa
        self.assertTrue(any(s(a) < 0 and a & 0xFF for a, _ in t))        # fraccionaria neg.
        no_exactos = [c for c in t if c[1] >= 2 and e11.oraculo(*c)[2] is None
                      and (e11.s16(c[0]) / 256) ** c[1] * 256
                      != e11.s16(e11.oraculo(*c)[0])]
        self.assertGreater(len(no_exactos), 20)
        self.assertTrue(all(b <= 1000 for _, b in G["largos"]))
        self.assertTrue(all(abs(s(a)) <= 0x300 and 1 <= b <= 8 for a, b in G["aleatorios"]))

    def test_bateria_auxiliar_de_mult(self):
        s = e11.s16
        d = e11.MULT_DIRECTOS
        self.assertTrue(any(a == 0x8000 for a, _ in d) and any(b == 0x8000 for _, b in d))
        self.assertTrue(any(s(a) < 0 and s(b) < 0 for a, b in d))
        self.assertTrue(any((s(a) < 0) != (s(b) < 0) for a, b in d))
        q = {(a, b): abs(s(a)) * abs(s(b)) // 256 for a, b in d
             if a != 0x8000 and b != 0x8000}
        self.assertTrue(any(v == 0 and s(a) and s(b) for (a, b), v in q.items()))
        self.assertIn(32767, q.values())
        self.assertIn(32768, q.values())
        self.assertTrue(any(((abs(s(b)) & 0xFF) * (abs(s(a)) & 0xFF)) // 256 > 0 for a, b in q))


class EstructuraTest(unittest.TestCase):
    def test_estaticas(self):
        for i, n, tam in (("LC-3", 109, 115), ("nativa A", 123, 258), ("nativa B", 126, 252)):
            self.assertEqual(e11.estaticas(i), n)
            self.assertEqual(sum(e11.estaticas_por_bloque(i).values()), n)
            self.assertEqual(e11.tamano_ensamblado(i), tam)

    def test_mismo_algoritmo_y_almacenamiento(self):
        cuerpo = lambda t: "\n".join(l.split(";")[0] for l in t.splitlines())
        a, b = cuerpo(e11.rutina("nativa A")), cuerpo(e11.rutina("nativa B"))
        for t in (a, b):
            for m in ("SHR", "SAR", "SUB", "OR ", "XOR", "CMP"):
                self.assertNotIn(m, t, m)          # separaciones por restas, como LC-3
        self.assertIn("LEA", a)
        self.assertNotIn(".FILL", b)               # B no tiene datos estáticos
        self.assertNotIn("LEA", b)
        for linea in ("STW R3, R6, #14", "LDW R2, R6, #14", "STW R0, R6, #10",
                      "LDW R1, R6, #10", "STW R3, R6, #12", "LDW R1, R6, #12",
                      "STW R2, R6, #8", "LDW R2, R6, #8"):
            self.assertIn(linea, b)
        for i in ("nativa A", "nativa B"):
            prog = e11.construir(i, e11.fuente(i, 0, 0))
            for pc in e11.direcciones_de_datos(i, prog):
                d = e11._decodificar(i, prog, pc)
                if d.mnemonic == "LEA":
                    self.assertTrue(-128 <= d.offset <= 127)


class EjecucionTest(unittest.TestCase):
    """Los 241 casos, en las tres implementaciones."""

    def test_todas_validas(self):
        for c, r in e11.medir_todos().items():
            for i in e11.IMPLS:
                with self.subTest(caso=c, impl=i):
                    self.assertTrue(r[i].valido, r[i].motivo)
                    self.assertTrue(r[i].memoria_verificada)

    def test_r0_registros_y_retorno(self):
        for c, r in e11.medir_todos().items():
            v = e11.entradas(*c)
            for i in e11.IMPLS:
                prog_b = e11.construir(i, e11.fuente(i, 0, 0, "B"))
                with self.subTest(caso=c, impl=i):
                    self.assertEqual(r[i].obtenido, e11.oraculo(*c)[0])
                    self.assertEqual(list(r[i].medicion.registros[1:7]), v[1:7])
                    self.assertEqual(r[i].medicion_b.registros[1], prog_b.direccion(e11.RETORNO))

    def test_conteos_contra_el_modelo_y_las_formulas(self):
        for c, r in e11.medir_todos().items():
            for i in e11.IMPLS:
                m = e11.modelo(i, *c)
                with self.subTest(caso=c, impl=i):
                    self.assertEqual(r[i].dentro.instrucciones, m.total)
                    self.assertEqual(r[i].mult.instrucciones, m.mult)
            self.assertEqual(r["LC-3"].dentro.instrucciones, e11.potencia_formula_lc3(*c))

    def test_estimaciones_nativas(self):
        n = 0
        for c, r in e11.medir_todos().items():
            for i in ("nativa A", "nativa B"):
                est = e11.estimacion_nativa(i, *c)
                if est is not None:
                    n += 1
                    self.assertEqual(r[i].dentro.instrucciones, est, (c, i))
        self.assertGreater(n, 200)


class SubconjuntoTest(unittest.TestCase):
    def test_bloques_suman_y_coinciden_con_el_modelo(self):
        for c, r in e11.medir_subconjunto().items():
            for i in e11.IMPLS:
                m = e11.modelo(i, *c)
                with self.subTest(caso=c, impl=i):
                    self.assertTrue(r[i].valido, r[i].motivo)
                    self.assertEqual(set(r[i].bloques), set(e11.bloques_de(i)))
                    self.assertEqual(e11.sumar(r[i].bloques.values()).como_dict(),
                                     r[i].dentro.como_dict())
                    for n, cont in r[i].bloques.items():
                        self.assertEqual(cont.instrucciones, m.bloques.get(n, 0), n)
                    self.assertEqual(r[i].datos.instrucciones, m.datos)


class MultDirectaTest(unittest.TestCase):
    def test_contrato_auxiliar(self):
        for c, r in e11.medir_mult_directos().items():
            for i in e11.IMPLS:
                with self.subTest(caso=c, impl=i):
                    self.assertTrue(r[i].valido, r[i].motivo)
                    self.assertEqual(r[i].obtenido, e11.mult_oraculo(*c))
                    self.assertEqual(r[i].dentro.instrucciones, e11.modelo_directo(i, *c).total)
            f = e11.mult_formula_lc3(*c)
            if f is not None:
                self.assertEqual(r["LC-3"].dentro.instrucciones, f)


class MutacionesTest(unittest.TestCase):
    CAMBIOS = {
        "acarreo": {"LC-3": [("        ADD R0, R0, #1          ; acarreo\n", "")],
                    "nativa": [("    ADD R0, R0, #1          ; acarreo\n", "")]},
        "sin_corte": {"LC-3": [("        BRz PQ_FIN              ; desborde: se corta\n", "")],
                      "nativa": [("    BRz PQ_FIN              ; desborde: se corta\n", "")]},
        "signo": {"LC-3": [("        ADD R0, R0, #1          ; R0 = 1 -> resultado negativo\n",
                            "")],
                  "nativa": [("    BRnp PM_SGNSET\n    ADD R0, R0, #1          ; resultado "
                              "negativo\n", "    BRnp PM_SGNSET\n")]},
        "sin_r7": {"LC-3": [("        STR R7, R6, #3          ; R7 se pisa con el JSR\n", ""),
                            ("        LDR R7, R6, #3\n", "")],
                   "nativa": [("    STW R7, R6, #6          ; R7 se pisa con el JSR\n", ""),
                              ("    LDW R7, R6, #6\n", "")]},
        "offset": {"LC-3": [("        LDR R4, R6, #3\n", "        LDR R4, R6, #4\n")],
                   "nativa": [("    LDW R4, R6, #6\n", "    LDW R4, R6, #8\n")]},
        "carga_fase2": {
            "LC-3": [("        LD R2, PM_NEG256        ; carga de -256 en la fase 2\n",
                      "        LD R2, PM_BFV\n")],
            "nativa A": [("    LEA R2, PM_NEG256       ; carga de -256 en la fase 2\n",
                          "    LEA R2, PM_BFV\n")],
            "nativa B": [("    LDW R2, R6, #14         ; carga de -256 en la fase 2\n",
                          "    LDW R2, R6, #12\n")]},
    }

    def _cambios(self, mut, impl):
        tabla = self.CAMBIOS[mut]
        return tabla.get(impl) or tabla[e11.familia(impl)]

    def _invalidos(self, impl, mut, casos, memoria=False, max_pasos=e11.MAX_PASOS):
        original = e11.rutina

        def mutada(i):
            t = original(i)
            if i == impl:
                for viejo, nuevo in self._cambios(mut, impl):
                    self.assertEqual(t.count(viejo), 1, (impl, viejo))
                    t = t.replace(viejo, nuevo)
            return t

        e11.rutina = mutada
        try:
            return {c for c in casos if not e11.medir(
                impl, *c, con_b=False, con_mult=False, memoria=memoria,
                max_pasos=max_pasos).valido}
        finally:
            e11.rutina = original

    def _comprobar(self, mut, predichos, casos=CASOS_MUTACION, **kw):
        self.assertTrue(predichos)
        self.assertFalse(set(casos) & set(G["largos"]))
        for i in e11.IMPLS:
            self.assertEqual(self._invalidos(i, mut, casos, **kw), predichos, (mut, i))

    @staticmethod
    def _llama(c):
        return bool(e11.modelo("LC-3", *c).llamadas)

    def test_perder_el_acarreo(self):
        p = {c for c in CASOS_MUTACION
             if e11.modelo("LC-3", *c, mut="acarreo").r0 != e11.oraculo(*c)[0]}
        for c in p:          # cada caso tuvo algún acarreo en la ejecución correcta
            self.assertTrue(any((abs(e11.s16(c[0])) & 0xFF) * (abs(e11.s16(r)) & 0xFF) >= 256
                                for r, _, _ in e11.modelo("LC-3", *c).llamadas), c)
        self._comprobar("acarreo", p)

    def test_no_cortar_ante_x8000(self):
        # R0 sigue siendo x8000: solo lo detectan la memoria (marcos de las llamadas de más).
        p = {c for c in CASOS_MUTACION
             if e11.oraculo(*c)[2] is not None and e11.oraculo(*c)[2] < c[1] - 1}
        self.assertTrue(set(G["corte"]) <= p)
        for c in p:
            self.assertEqual(e11.modelo("LC-3", *c, mut="sin_corte").r0, e11.oraculo(*c)[0])
        self._comprobar("sin_corte", p, memoria=True)

    def test_signo(self):
        p = {c for c in CASOS_MUTACION
             if e11.modelo("LC-3", *c, mut="signo").r0 != e11.oraculo(*c)[0]}
        self.assertTrue(all(e11.s16(c[0]) < 0 for c in p))
        self._comprobar("signo", p)

    def test_no_guardar_r7(self):
        # Sin JSR, R7 no cambia y el caso sigue siendo válido; con JSR no vuelve al driver.
        p = {c for c in CASOS_R7 if self._llama(c)}
        self.assertTrue(p and set(CASOS_R7) - p)
        self._comprobar("sin_r7", p, casos=CASOS_R7, max_pasos=20_000)

    def test_offset_de_marco(self):
        # MULT restaura R4 desde la ranura de R5: falla la preservación si hubo llamadas.
        p = {c for c in CASOS_MUTACION if self._llama(c)}
        self._comprobar("offset", p)

    def test_carga_de_menos_256_en_la_fase_2(self):
        p = {c for c in CASOS_MUTACION
             if e11.modelo("LC-3", *c, mut="carga_fase2").r0 != e11.oraculo(*c)[0]}
        self.assertTrue(all(abs(e11.s16(c[0])) & 0xFF for c in p))   # la fase 2 se ejecuta
        self._comprobar("carga_fase2", p)


@unittest.skipIf(e11.carpeta_original() is None,
                 "no está g5_Mul_Sucesiva_POW.asm (variable LC3_BENCHMARK_DIR)")
class OriginalTest(unittest.TestCase):
    def test_original(self):
        self.assertEqual(e11.estaticas_original(), 109)
        refs = e11.medir_originales()
        propios = e11.medir_todos()
        for c in e11.TODOS:
            with self.subTest(caso=c):
                self.assertTrue(refs[c]["valido"], refs[c]["motivos"])
                self.assertEqual(refs[c]["medicion"].dentro.instrucciones,
                                 e11.potencia_formula_lc3(*c))
                self.assertEqual(refs[c]["medicion"].dentro.como_dict(),
                                 propios[c]["LC-3"].dentro.como_dict())


if __name__ == "__main__":
    unittest.main()
