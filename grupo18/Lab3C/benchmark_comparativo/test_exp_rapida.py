"""
test_exp_rapida.py - Pruebas de E10: EXP_RAPIDA (potencia por exponenciación binaria).

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_exp_rapida -v

Ejecuta el Assembly real con los ensambladores y simuladores de cada ISA.

- Los 243 casos pasan, en las dos ISA, por las ejecuciones A y B, las ventanas por bloque
  (con su fórmula de costo) y la verificación de memoria. Se miden UNA vez
  (exp_rapida.medir_todos) y las comparten todas las pruebas.
- Mutaciones: el texto se modifica EN MEMORIA y se corre sobre casos moderados (C5,
  exhaustivo y bordes con costo LC-3 <= 5000); nunca sobre los 4 pesados.
- La referencia del original g4 se prueba solo si su carpeta está disponible.
"""

import random
import unittest

from benchmark_comparativo import exp_rapida as e10

CASOS_MUTACION = tuple(c for c in e10.C5 + e10.EXHAUSTIVO + e10.BORDES
                       if e10.costo_total("LC-3", *c) <= 5000)


class OraculoTest(unittest.TestCase):
    def test_casos_c5_y_cero_a_la_cero(self):
        esperados = {(-2, 5): -32, (7, 0): 1, (3, 4): 81, (-3, 3): -27, (2, 14): 16384}
        for c, v in esperados.items():
            self.assertEqual(e10.potencia(*c), v)
            self.assertEqual(e10.oraculo(*c), v & 0xFFFF)
        self.assertEqual(e10.oraculo(0, 0), 1)
        self.assertEqual(e10.oraculo(-32768, 0), 1)
        self.assertEqual(e10.oraculo(0, 5), 0)

    def test_los_tres_menos_32768(self):
        for c in e10.MENOS_32768:
            self.assertEqual(e10.potencia(*c), -32768)
            self.assertEqual(e10.oraculo(*c), 0x8000)

    def test_fuera_del_dominio_no_se_enmascara(self):
        for c in ((2, 15), (255, 2), (-2, -1), (5, -3), (-32768, 1), (182, 2), (13, 5)):
            with self.subTest(caso=c):
                self.assertFalse(e10.en_dominio(*c))
                with self.assertRaises(ValueError):
                    e10.oraculo(*c)
                with self.assertRaises(ValueError):
                    e10.costo("LC-3", *c)
        for mal in (32768, -32769, True):
            with self.assertRaises(ValueError):
                e10.oraculo(mal, 1)

    def test_modelo_del_algoritmo_igual_al_oraculo_en_el_dominio(self):
        r = random.Random(1)
        extra = [(r.randint(-181, 181), 2) for _ in range(300)]
        extra += [(r.randint(-32767, 32767), 1) for _ in range(300)]
        for c in e10.TODOS + tuple(x for x in extra if e10.en_dominio(*x)):
            self.assertEqual(e10.modelo(*c), e10.oraculo(*c), c)


class CasosTest(unittest.TestCase):
    def test_tamanos_unicos_y_disjuntos(self):
        self.assertEqual([len(c) for _, _, c in e10.GRUPOS], [5, 152, 42, 40, 4])
        self.assertEqual(len(e10.TODOS), 243)
        self.assertEqual(len(set(e10.TODOS)), 243)
        self.assertEqual((e10.EXHAUSTIVO, e10.BORDES, e10.ALEATORIOS), e10._generar())
        self.assertEqual(e10.PESADOS, ((1, 32767), (-181, 2), (13, 4), (32767, 1)))
        self.assertTrue(all(e10.en_dominio(*c) for c in e10.TODOS))

    def test_costos_moderados_y_pesados(self):
        for c in e10.MODERADOS:
            self.assertLessEqual(e10.costo_total("LC-3", *c), e10.UMBRAL, c)
        for c in e10.PESADOS:
            self.assertGreater(e10.costo_total("LC-3", *c), e10.UMBRAL, c)

    def test_exhaustivo_dentro_del_subconjunto_moderado(self):
        # Se recorre TODO el rango de B (no -32..32) para comprobar que la selección es
        # exhaustiva DENTRO del subconjunto moderado (E = 3..15, costo LC-3 <= UMBRAL).
        dominio = {(b, e) for e in range(3, 16) for b in range(-32767, 32768)
                   if -32768 <= b ** e <= 32767}
        self.assertEqual(len(dominio), 170)
        moderado = {c for c in dominio if e10.costo_total("LC-3", *c) <= e10.UMBRAL}
        excluidos = dominio - moderado
        self.assertEqual(len(excluidos), 14)
        self.assertEqual(excluidos, {(s * b, 4) for s in (1, -1) for b in range(9, 14)}
                         | {(s * 3, e) for s in (1, -1) for e in (8, 9)})
        c5 = {c for c in e10.C5 if c[1] >= 3}
        self.assertEqual(set(e10.EXHAUSTIVO) | c5, moderado)
        self.assertIn((13, 4), e10.PESADOS)            # uno de los excluidos, como pesado

    def test_cobertura(self):
        t = e10.TODOS
        self.assertIn((0, 0), t)
        self.assertTrue(any(b > 0 for b, _ in t) and any(b < 0 for b, _ in t)
                        and any(b == 0 and e > 0 for b, e in t))
        self.assertTrue(any(e % 2 == 0 and e > 0 for _, e in t) and any(e % 2 for _, e in t))
        self.assertTrue(any(e10.potencia(*c) > 0 for c in t)
                        and any(e10.potencia(*c) < 0 for c in t))
        self.assertTrue(set(e10.MENOS_32768) <= set(t))
        self.assertTrue(set(e10.C5) <= set(t))
        self.assertIn((-32768, 0), t)
        self.assertTrue(all(e >= 3 for _, e in e10.EXHAUSTIVO))
        self.assertTrue(all(e == 2 and abs(b) <= 70 for b, e in e10.ALEATORIOS[:20]))
        self.assertTrue(all(e == 1 and abs(b) <= 4990 for b, e in e10.ALEATORIOS[20:]))


class EstructuraTest(unittest.TestCase):
    def test_estaticas_coinciden_con_el_ensamblado(self):
        for isa, total, tam in (("LC-3", 61, 61 + 6), ("nativa", 59, 2 * 59)):
            self.assertEqual(e10.estaticas(isa), total)
            self.assertEqual(sum(e10.estaticas_por_bloque(isa).values()), total)
            self.assertEqual(e10.tamano_ensamblado(isa), tam)

    def test_bloques_contiguos(self):
        for isa in e10.ISAS:
            prog = e10.construir(isa, e10.fuente(isa, 0, 0))
            r = e10.rangos_bloques(isa, prog)
            for a, b in zip(e10.NOMBRES_BLOQUES, e10.NOMBRES_BLOQUES[1:]):
                self.assertEqual(r[a][1], r[b][0], (isa, a, b))

    def test_unica_sustitucion_y_marco(self):
        est = {isa: e10.estaticas_por_bloque(isa) for isa in e10.ISAS}
        for b in ("EX_INI", "EX_LAZO", "EX_MUL", "EX_CUAD", "EX_POST"):
            self.assertEqual(est["LC-3"][b], est["nativa"][b], b)
        mn = {isa: e10.mnemonicos_estaticos(isa) for isa in e10.ISAS}
        self.assertEqual(mn["nativa"]["SHR"], 1)
        for m in ("SHL", "SAR", "OR", "XOR", "SUB", "CMP", "JSR", "JSRR"):
            self.assertEqual(mn["nativa"][m], 0, m)
        nat = e10.rutina("nativa")
        self.assertIn("SHR R3, R3, #1          ; R3 = R3 / 2\n"
                      "    ADD R3, R3, #0", nat)               # se conserva la redundancia
        for linea in ("ADD R6, R6, #-8", "ADD R6, R6, #-4", "ADD R6, R6, #7",
                      "ADD R6, R6, #5", "STW R0, R6, #10", "LDW R1, R6, #10"):
            self.assertEqual(nat.count(linea), 1, linea)
        for k, r in enumerate((1, 2, 3, 4, 5)):
            self.assertIn(f"STW R{r}, R6, #{2 * k}", nat)
            self.assertIn(f"LDW R{r}, R6, #{2 * k}", nat)


class EjecucionTest(unittest.TestCase):
    """Los 243 casos, en las dos ISA."""

    def test_todas_validas(self):
        for c, r in e10.medir_todos().items():
            for isa in e10.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertTrue(r[isa].valido, r[isa].motivo)

    def test_r0_exacto(self):
        for c, r in e10.medir_todos().items():
            for isa in e10.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(e10.s16(r[isa].obtenido), e10.potencia(*c))

    def test_preservacion_r1_a_r6(self):
        for c, r in e10.medir_todos().items():
            v = e10.entradas(*c)
            for isa in e10.ISAS:
                regs = r[isa].medicion.registros
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(list(regs[1:7]), v[1:7])
                    self.assertEqual(regs[6], e10.PILA)

    def test_retorno_y_r7(self):
        retorno = {isa: e10.construir(isa, e10.fuente(isa, 0, 0, "B")).direccion(e10.RETORNO)
                   for isa in e10.ISAS}
        for c, r in e10.medir_todos().items():
            for isa in e10.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].medicion.llamadas, 1)
                    self.assertEqual(r[isa].medicion_b.registros[1], retorno[isa])
                    self.assertEqual(r[isa].medicion.dentro.como_dict(),
                                     r[isa].medicion_b.dentro.como_dict())


class BloquesYMemoriaTest(unittest.TestCase):
    def test_suma_de_bloques_y_formulas(self):
        for c, r in e10.medir_todos().items():
            for isa in e10.ISAS:
                formula = e10.costo(isa, *c)
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(e10.sumar(r[isa].bloques.values()).como_dict(),
                                     r[isa].dentro.como_dict())
                    self.assertEqual(r[isa].dentro.instrucciones, e10.costo_total(isa, *c))
                    for nombre, cont in r[isa].bloques.items():
                        self.assertEqual((cont.instrucciones, cont.lecturas_datos,
                                          cont.escrituras_datos), formula[nombre], nombre)

    def test_estimacion_nativa_de_la_inspeccion(self):
        for c, r in e10.medir_todos().items():
            with self.subTest(caso=c):
                self.assertEqual(r["nativa"].dentro.instrucciones, e10.estimacion_nativa(*c))

    def test_bloques_neutros_identicos(self):
        for c, r in e10.medir_todos().items():
            for nombre in ("EX_INI", "EX_LAZO", "EX_MUL", "EX_CUAD", "EX_POST"):
                with self.subTest(caso=c, bloque=nombre):
                    self.assertEqual(r["LC-3"].bloques[nombre].instrucciones,
                                     r["nativa"].bloques[nombre].instrucciones)

    def test_memoria_escrita(self):
        for c, r in e10.medir_todos().items():
            for isa in e10.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertTrue(r[isa].memoria_verificada)
                    self.assertEqual(r[isa].memoria, [])


class MutacionesTest(unittest.TestCase):
    """Cada mutación debe invalidar EXACTAMENTE los casos que predice el modelo del
    algoritmo, y esos casos deben ejercer la condición alterada."""

    CAMBIOS = {
        "paridad": {
            "LC-3": [("        AND R0, R3, #1          ; paridad del exponente original\n"
                      "        ST R0, EX_PARIDAD\n", ""),
                     ("        ADD R3, R0, #0          ; R3 = R3 / 2\n",
                      "        ADD R3, R0, #0          ; R3 = R3 / 2\n"
                      "        AND R0, R3, #1\n        ST R0, EX_PARIDAD\n")],
            "nativa": [("    AND R0, R3, #1          ; paridad del exponente original\n"
                        "    STW R0, R6, #10\n", ""),
                       ("    SHR R3, R3, #1          ; R3 = R3 / 2\n",
                        "    SHR R3, R3, #1          ; R3 = R3 / 2\n"
                        "    AND R0, R3, #1\n    STW R0, R6, #10\n")],
        },
        "mitad": {
            "LC-3": [("BRn EX_DFIN", "BRnz EX_DFIN")],
            "nativa": [("    SHR R3, R3, #1          ; R3 = R3 / 2\n",
                        "    ADD R3, R3, #-1\n    SHR R3, R3, #1          ; R3 = R3 / 2\n")],
        },
        "brn": {isa: [("BRnz EX_MFIN1", "BRn EX_MFIN1")] for isa in e10.ISAS},
        "signo": {
            "LC-3": [("        LD R1, EX_PARIDAD\n        ADD R1, R1, #0\n"
                      "        BRz EX_E                ; exponente par\n", "")],
            "nativa": [("    LDW R1, R6, #10         ; paridad\n    ADD R1, R1, #0\n"
                        "    BRz EX_E                ; exponente par\n", "")],
        },
    }

    def _invalidos(self, isa, cambios):
        original = e10.rutina

        def mutada(i):
            t = original(i)
            if i == isa:
                for viejo, nuevo in cambios:
                    self.assertEqual(t.count(viejo), 1, viejo)
                    t = t.replace(viejo, nuevo)
            return t

        e10.rutina = mutada
        try:
            return {c for c in CASOS_MUTACION
                    if not e10.medir(isa, *c, con_b=False, bloques=False, memoria=False).valido}
        finally:
            e10.rutina = original

    def _comprobar(self, mut, condicion, ejemplo):
        self.assertFalse(set(CASOS_MUTACION) & set(e10.PESADOS))
        predichos = {c for c in CASOS_MUTACION if e10.modelo(*c, mut=mut) != e10.oraculo(*c)}
        self.assertTrue(predichos)
        self.assertIn(ejemplo, predichos)
        for c in predichos:                     # los casos que fallan ejercen la condición
            self.assertTrue(condicion(*c), (mut, c))
        for isa in e10.ISAS:
            self.assertEqual(self._invalidos(isa, self.CAMBIOS[mut][isa]), predichos,
                             (mut, isa))
        return predichos

    def test_paridad_despues_de_dividir(self):
        # La última mitad deja R3 = 0: la paridad guardada es 0 y nunca se niega. Excepción:
        # -32768 (p. ej. (-2, 15)), cuya negación en 16 bits es x8000 otra vez: la mutación
        # no cambia R0 y el caso NO se invalida.
        p = self._comprobar("paridad", lambda b, e: b < 0 and e % 2 == 1, (-2, 5))
        self.assertEqual(p, {c for c in CASOS_MUTACION if c[0] < 0 and c[1] % 2 == 1
                             and e10.potencia(*c) != -32768})
        self.assertIn((-2, 15), CASOS_MUTACION)
        self.assertNotIn((-2, 15), p)

    def test_error_de_uno_en_la_mitad(self):
        # floor((R3 - 1) / 2) difiere de floor(R3 / 2) solo si R3 es par.
        def halla_par(b, e):
            r3 = e
            while r3 > 0:
                if r3 % 2 == 0:
                    return True
                r3 //= 2
            return False
        self._comprobar("mitad", halla_par, (3, 4))

    def test_brn_en_el_contador_de_la_multiplicacion(self):
        # Con BRn el bucle suma R2 + 1 veces: solo afecta si hay alguna multiplicación (E >= 1).
        p = self._comprobar("brn", lambda b, e: e >= 1, (2, 14))
        self.assertTrue(all(e == 0 for _, e in set(CASOS_MUTACION) - p))

    def test_signo_sin_comprobar_la_paridad(self):
        p = self._comprobar("signo", lambda b, e: b < 0 and e % 2 == 0, (-3, 4))
        self.assertEqual(p, {c for c in CASOS_MUTACION if c[0] < 0 and c[1] % 2 == 0})


@unittest.skipIf(e10.carpeta_original() is None,
                 "no está g4_potencia.asm (variable LC3_BENCHMARK_DIR)")
class OriginalTest(unittest.TestCase):
    """Referencia de nivel 3: el original sin modificar, solo su llamada."""

    def test_estaticas(self):
        self.assertEqual(e10.estaticas_original(), 61)

    def test_original_cumple_e_iguala_a_la_lc3_propia(self):
        refs = e10.medir_originales()
        propios = e10.medir_todos()
        for c in e10.TODOS:
            with self.subTest(caso=c):
                self.assertTrue(refs[c]["valido"], refs[c]["motivos"])
                self.assertEqual(refs[c]["medicion"].dentro.instrucciones,
                                 e10.costo_total("LC-3", *c))
                self.assertEqual(refs[c]["medicion"].dentro.como_dict(),
                                 propios[c]["LC-3"].dentro.como_dict())


if __name__ == "__main__":
    unittest.main()
