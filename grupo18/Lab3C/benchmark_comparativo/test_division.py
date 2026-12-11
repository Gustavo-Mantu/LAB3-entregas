"""
test_division.py - Pruebas de E5: división restoring con signo (DIVIDIR), LC-3 y nativa.

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_division -v

Ejecuta el Assembly real con los ensambladores y simuladores de cada ISA.

- Todos los casos de todos los grupos pasan por las ejecuciones A y B (resultado, ESTADO,
  registros, R6, R7, igualdad de A y B, igualdad LC-3 = nativa).
- Un subconjunto pasa además por las siete ventanas por bloque y la verificación de
  memoria. `python3 -B -m benchmark_comparativo.division` lo hace con todos.
"""

import unittest

from benchmark_comparativo import division as e5

TODOS = tuple(dict.fromkeys(c for _, _, casos in e5.GRUPOS for c in casos))
COMPLETOS = tuple(dict.fromkeys(
    e5.COLECCION + e5.FRONTERA + e5.BARRIDO + e5.BORDES[::7] + e5.ALEATORIOS[:60]
    + e5.ESTRATIFICADO[::5]))

_AB = None
_FULL = None


def resultados_ab():
    """{(a, b, s): {isa: Resultado}} sin bloques ni memoria, para todos los casos."""
    global _AB
    if _AB is None:
        _AB = {c: {isa: e5.medir(isa, *c, bloques=False, memoria=False) for isa in e5.ISAS}
               for c in TODOS}
    return _AB


def resultados_completos():
    """{(a, b, s): {isa: Resultado}} con bloques y memoria, para el subconjunto."""
    global _FULL
    if _FULL is None:
        _FULL = {c: {isa: e5.medir(isa, *c) for isa in e5.ISAS} for c in COMPLETOS}
    return _FULL


class OraculoTest(unittest.TestCase):
    def test_valores_conocidos(self):
        # C5 del benchmark original y DIV_LONG como entrada directa (s = 8)
        self.assertEqual(e5.oraculo(6, 3, 0), (2, 0))
        self.assertEqual(e5.oraculo(-7, 2, 0), (0xFFFD, 0))          # truncado hacia cero
        self.assertEqual(e5.oraculo(1630, 828, 8), (503, 0))
        self.assertEqual(e5.oraculo(-1630, 828, 8), (65033, 0))
        self.assertEqual(e5.oraculo(5, 0, 0), (0, 1))
        self.assertEqual(e5.oraculo(256, 0, 8), (0, 1))
        self.assertEqual(e5.oraculo(16384, 1, 8), (0x7FFF, 2))
        self.assertEqual(e5.oraculo(-16384, 1, 8), (0x8000, 2))

    def test_bordes_de_saturacion(self):
        self.assertEqual(e5.oraculo(-1, 2, 16), (0x8000, 0))        # -32768 no satura
        self.assertEqual(e5.oraculo(1, 2, 16), (0x7FFF, 2))         # 32768 satura
        self.assertEqual(e5.oraculo(-32768, 1, 0), (0x8000, 0))
        self.assertEqual(e5.oraculo(-32768, -1, 0), (0x7FFF, 2))
        self.assertEqual(e5.desborde(1, 2, 16), "posterior")
        self.assertEqual(e5.desborde(1, 1, 16), "previo")
        self.assertIsNone(e5.desborde(-1, 2, 16))

    def test_dominio(self):
        for mal in ((32768, 1, 0), (1, -32769, 0), (1, 1, 17), (1, 1, -1), (True, 1, 0)):
            with self.assertRaises(ValueError):
                e5.oraculo(*mal)


class CasosTest(unittest.TestCase):
    def test_tamanos_y_reproducibilidad(self):
        tam = {k: len(c) for k, _, c in e5.GRUPOS}
        self.assertEqual(tam["aleatorios"], 500)
        self.assertEqual(tam["estratificado"], sum(n for _, n in e5.ESTRATOS))
        self.assertEqual(e5.ESTRATIFICADO, e5._estratificado())
        self.assertEqual(e5.FRONTERA, e5._frontera())
        self.assertEqual(tam["barrido"], 51)

    def test_estratos(self):
        cuenta = {}
        for c in e5.ESTRATIFICADO:
            cuenta[e5._estrato(*c)] = cuenta.get(e5._estrato(*c), 0) + 1
        self.assertEqual(cuenta, dict(e5.ESTRATOS))

    def test_cobertura_exigida(self):
        casos = [c for clave, _, g in e5.GRUPOS if clave in e5.GRUPOS_GENERALES for c in g]
        q = [e5.cociente_exacto(*c) for c in casos]
        self.assertTrue(any(b == 0 for _, b, _ in casos))
        self.assertTrue(any(a == -32768 for a, _, _ in casos))
        self.assertTrue(any(b == -32768 for _, b, _ in casos))
        self.assertIn(-32768, q)
        self.assertIn(32767, q)
        self.assertTrue(any(x is not None and x > 32767 for x in q))
        self.assertTrue(any(x is not None and x < -32768 for x in q))
        tipos = {e5.desborde(*c) for c in casos}
        self.assertTrue({"previo", "posterior"} <= tipos)
        self.assertEqual({s for *_, s in casos} >= {0, 16}, True)
        self.assertTrue(set(e5.COLECCION[:6]) <= set(casos))       # los 6 C5 originales


class EstructuraTest(unittest.TestCase):
    def test_estaticas(self):
        for isa, total in (("LC-3", 82), ("nativa", 84)):
            bloques = e5.estaticas_por_bloque(isa)
            self.assertEqual(e5.estaticas(isa), total)
            self.assertEqual(sum(bloques.values()), total)

    def test_bloques_contiguos(self):
        for isa in e5.ISAS:
            prog = e5.construir(isa, e5.fuente(isa, 1, 1, 0))
            r = e5.rangos_bloques(isa, prog)
            orden = ("DIV_P", "DIV_INI", "DIV_PRE", "DIV_LAZO", "DIV_POST", "DIV_E")
            for x, y in zip(orden, orden[1:]):
                self.assertEqual(r[x][1], r[y][0], (isa, x, y))
            self.assertEqual(r["DIV_ERR"][1], prog.direccion("DIV_ESTADO"))
            self.assertLess(r["DIV_ERR"][0], r["DIV_P"][0])      # errores antes de la entrada

    def test_nativa_no_compara_magnitudes_con_cmp(self):
        from assembler.parser import Instruction, parse_program
        programa = parse_program(".ORIG x3000\n" + e5.rutina("nativa") + "\n.END\n")
        mnem = [l.statement.mnemonic for l in programa.lines
                if isinstance(l.statement, Instruction)]
        self.assertNotIn("CMP", mnem)
        self.assertNotIn("SAR", mnem)
        for m in ("SHR", "SHL", "OR", "XOR", "SUB", "STW", "LDW", "LEA"):
            self.assertIn(m, mnem)


class EjecucionTest(unittest.TestCase):
    """Todos los casos de todos los grupos, ejecuciones A y B."""

    def test_aritmetica_y_estado_contra_el_oraculo(self):
        for c, r in resultados_ab().items():
            for isa in e5.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].obtenido, e5.oraculo(*c), r[isa].motivo)

    def test_preservacion_r1_r6(self):
        for c, r in resultados_ab().items():
            valores = e5.entradas(*c)
            for isa in e5.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(tuple(r[isa].medicion.registros[1:7]), tuple(valores[1:7]))

    def test_r7_es_la_direccion_de_retorno(self):
        # El driver tiene la misma longitud en todos los casos: la dirección de retorno
        # es una por ISA. B copia R7 en R1 antes de HALT.
        retorno = {isa: e5.construir(isa, e5.fuente(isa, 1, 1, 0, "B")).direccion(e5.RETORNO)
                   for isa in e5.ISAS}
        for c, r in resultados_ab().items():
            for isa in e5.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].medicion_b.registros[1], retorno[isa])
                    self.assertEqual(r[isa].medicion_b.registros[2], e5.oraculo(*c)[1])

    def test_a_y_b_cuentan_lo_mismo(self):
        for c, r in resultados_ab().items():
            for isa in e5.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].medicion.dentro.como_dict(),
                                     r[isa].medicion_b.dentro.como_dict())
                    self.assertEqual(r[isa].medicion.llamadas, 1)

    def test_todas_validas_y_lc3_igual_a_nativa(self):
        for c, r in resultados_ab().items():
            with self.subTest(caso=c):
                self.assertTrue(r["LC-3"].valido, r["LC-3"].motivo)
                self.assertTrue(r["nativa"].valido, r["nativa"].motivo)
                self.assertEqual(r["LC-3"].obtenido, r["nativa"].obtenido)


class BloquesYMemoriaTest(unittest.TestCase):
    """Subconjunto: siete ventanas por bloque y verificación de memoria."""

    def test_suma_de_bloques_igual_al_total(self):
        for c, r in resultados_completos().items():
            for isa in e5.ISAS:
                x = r[isa]
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(set(x.bloques), set(e5.NOMBRES_BLOQUES))
                    self.assertEqual(e5._sumar(x.bloques.values()).como_dict(),
                                     x.dentro.como_dict())

    def test_accesos_por_bloque(self):
        for c, r in resultados_completos().items():
            for isa in e5.ISAS:
                for nombre, cont in r[isa].bloques.items():
                    with self.subTest(caso=c, isa=isa, bloque=nombre):
                        self.assertEqual((cont.lecturas_datos, cont.escrituras_datos),
                                         e5.accesos_esperados(isa, nombre, e5.oraculo(*c)[1]))

    def test_prologo_y_epilogo_constantes(self):
        for c, r in resultados_completos().items():
            self.assertEqual(r["LC-3"].bloques["DIV_P"].instrucciones, 5)
            self.assertEqual(r["LC-3"].bloques["DIV_E"].instrucciones, 6)
            self.assertEqual(r["nativa"].bloques["DIV_P"].instrucciones, 7)
            self.assertEqual(r["nativa"].bloques["DIV_E"].instrucciones, 8)

    def test_memoria(self):
        for c, r in resultados_completos().items():
            for isa in e5.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertTrue(r[isa].memoria_verificada)
                    self.assertEqual(r[isa].memoria, [])
                    self.assertTrue(r[isa].valido, r[isa].motivo)


class AlgoritmoTest(unittest.TestCase):
    """16 vueltas, s pre-desplazamientos y la rama de resto >= x8000, en el simulador."""

    CASOS = ((1630, 828, 8), (-1, 3, 0), (-32768, 32767, 16), (32767, -32768, 0),
             (-1, 2, 16), (12345, 3, 5), (1, 0, 9), (1, 1, 16))

    def test_dieciseis_vueltas_y_s_desplazamientos(self):
        for c in self.CASOS:
            a, b, s = c
            for isa in e5.ISAS:
                with self.subTest(caso=c, isa=isa):
                    pre = e5.medir_subrango(isa, a, b, s, "DIV_PRE_SIG", "DIV_PRE_FIN")
                    cola = e5.medir_subrango(isa, a, b, s, "DIV_SIG", "DIV_POST")
                    self.assertEqual(pre, 0 if b == 0 else 2 * s)
                    corre_lazo = b != 0 and e5.desborde(a, b, s) != "previo"
                    self.assertEqual(cola, 32 if corre_lazo else 0)

    def test_rama_resto_mayor_o_igual_a_x8000(self):
        # Con B grande el resto desplazado llega a tener el bit 15 en 1: se ejecuta
        # DIV_SIEMPRE y el resultado sigue siendo el del oráculo.
        usados = 0
        for c in ((-32768, -32768, 0), (32767, 32767, 0), (-32767, 32767, 1),
                  (30000, -32768, 0), (-12345, 32767, 15)):
            for isa in e5.ISAS:
                n = e5.medir_subrango(isa, *c, "DIV_SIEMPRE", "DIV_SIG")
                usados += n > 0
                r = e5.medir(isa, *c, bloques=False, memoria=False)
                self.assertTrue(r.valido, (c, isa, r.motivo))
        self.assertGreater(usados, 0)


class MutacionesTest(unittest.TestCase):
    """Las pruebas detectan errores típicos (se modifica el texto EN MEMORIA)."""

    def _con(self, isa, viejo, nuevo, casos):
        original = e5.rutina

        def mutada(i):
            t = original(i)
            if i == isa:
                self.assertIn(viejo, t)
                t = t.replace(viejo, nuevo, 1)
            return t

        e5.rutina = mutada
        try:
            return [e5.medir(isa, *c, bloques=False, memoria=False).valido for c in casos]
        finally:
            e5.rutina = original

    def test_cmp_con_signo_falla_con_b_x8000(self):
        # La resta de prueba decide con su signo; la mutación decide con CMP (con signo):
        # con B = x8000, CMP dice resto > B y confirma restas que no corresponden.
        validos = self._con("nativa",
                            "    SUB R4, R1, R3          ; resta de prueba (resto <= x7FFF: "
                            "no desborda)\n    BRn DIV_SIG             ; resto < B: bit 0",
                            "    CMP R1, R3\n    BRn DIV_SIG\n    SUB R4, R1, R3",
                            ((1, -32768, 0), (100, -32768, 3)))
        self.assertFalse(any(validos))

    def test_sin_el_caso_x8000_negativo_falla(self):
        for isa, viejo in (("LC-3", "        BRnp DIV_DESB\n"), ("nativa", "    BRnp DIV_DESB\n")):
            validos = self._con(isa, viejo, viejo.replace("BRnp", "BRnzp"),
                                ((-1, 2, 16), (-32768, 1, 0)))
            self.assertFalse(any(validos), isa)


if __name__ == "__main__":
    unittest.main()
