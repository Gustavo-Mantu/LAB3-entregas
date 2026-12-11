"""
test_sumover.py - Pruebas de E8: SUMOVER (suma de 16 bits con acarreo), LC-3 y nativa.

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_sumover -v

Ejecuta el Assembly real con los ensambladores y simuladores de cada ISA.

- Todos los casos distintos de todos los grupos pasan por las ejecuciones A y B.
- Un subconjunto pasa además por las seis ventanas por bloque y la verificación de memoria.
- La referencia del original g27 se prueba solo si su carpeta está disponible.
"""

import unittest

from benchmark_comparativo import sumover as e8

TODOS = tuple(dict.fromkeys(c for _, _, casos in e8.GRUPOS for c in casos))
COMPLETOS = tuple(dict.fromkeys(
    e8.COLECCION + e8.BORDES[::3] + e8.POR_CLASE[::10] + e8.OPUESTOS[::5] + e8.ALEATORIOS[:40]))

_AB = None
_FULL = None


def resultados_ab():
    global _AB
    if _AB is None:
        _AB = {c: {isa: e8.medir(isa, *c, bloques=False, memoria=False) for isa in e8.ISAS}
               for c in TODOS}
    return _AB


def resultados_completos():
    global _FULL
    if _FULL is None:
        _FULL = {c: {isa: e8.medir(isa, *c) for isa in e8.ISAS} for c in COMPLETOS}
    return _FULL


class OraculoTest(unittest.TestCase):
    def test_casos_c5(self):
        self.assertEqual(e8.oraculo(0xFFFF, 0x0001, 0), (0x0000, 1))
        self.assertEqual(e8.oraculo(0x0001, 0x0002, 1), (0x0004, 0))
        self.assertEqual(e8.oraculo(0x8000, 0x8000, 1), (0x0001, 1))
        self.assertEqual(e8.oraculo(0x7FFF, 0x0000, 1), (0x8000, 0))

    def test_acarreo_no_es_desborde_con_signo(self):
        self.assertEqual(e8.oraculo(0x7FFF, 1, 0), (0x8000, 0))
        self.assertTrue(e8.desborde_con_signo(0x7FFF, 1, 0))      # C = 0, V = 1
        self.assertEqual(e8.oraculo(0xFFFF, 1, 0), (0x0000, 1))
        self.assertFalse(e8.desborde_con_signo(0xFFFF, 1, 0))     # C = 1, V = 0
        self.assertEqual(e8.oraculo(0x8000, 0x8000, 0)[1], 1)     # C = 1 (y V = 1)
        self.assertEqual(e8.oraculo(0xFFFF, 0xFFFF, 1), (0xFFFF, 1))

    def test_dominio_del_acarreo_de_entrada(self):
        for mal in (2, 3, -1, 0xFFFF, True):
            with self.assertRaises(ValueError):
                e8.oraculo(1, 1, mal)
            with self.assertRaises(ValueError):
                e8.fuente("LC-3", 1, 1, mal)
        for mal in (-1, 0x10000):
            with self.assertRaises(ValueError):
                e8.oraculo(mal, 0, 0)

    def test_descomposicion_del_algoritmo(self):
        # k = a15 + b15 + c15; resultado = 2^15 (k mod 2) + (T mod 2^15); C = k // 2
        for a, b, cin in e8.BORDES + e8.ALEATORIOS:
            k = e8.k_del_algoritmo(a, b, cin)
            t = (a & 0x7FFF) + (b & 0x7FFF) + cin
            self.assertLessEqual(t, 0xFFFF)                        # sin desborde intermedio
            self.assertEqual(e8.oraculo(a, b, cin), (((k & 1) << 15) | (t & 0x7FFF), k >> 1))


class CasosTest(unittest.TestCase):
    def test_tamanos_y_reproducibilidad(self):
        tam = {k: len(c) for k, _, c in e8.GRUPOS}
        self.assertEqual(tam["bordes"], 200)
        self.assertEqual(tam["clases"], 200)
        self.assertEqual(tam["opuestos"], 100)
        self.assertEqual(tam["aleatorios"], 500)
        self.assertEqual(e8.POR_CLASE, e8._clases())
        self.assertEqual(e8.OPUESTOS, e8._opuestos())

    def test_cobertura(self):
        self.assertTrue(set(e8.C5) <= set(e8.COLECCION))
        self.assertTrue(all(cin == 0 for _, _, cin in e8.LLAMADORES))
        for exigido in ((0x7FFF, 1, 0), (0xFFFF, 1, 0), (0x8000, 0x8000, 0), (0xFFFF, 0xFFFF, 1)):
            self.assertIn(exigido, e8.COLECCION)
        clases = [e8.clase(*c) for c in e8.POR_CLASE]
        self.assertEqual({c: clases.count(c) for c in set(clases)},
                         {c: 50 for c in e8.CLASES})
        self.assertTrue(any(a == b for a, b, _ in e8.OPUESTOS))
        self.assertTrue(any(b == (-a) & 0xFFFF and a != 0 for a, b, _ in e8.OPUESTOS))
        self.assertTrue(any(e8.oraculo(*c)[0] == 0 for c in TODOS))       # resultado cero


class EstructuraTest(unittest.TestCase):
    def test_estaticas_coinciden_con_el_ensamblado(self):
        for isa, total, tam in (("LC-3", 34, 34 + 5), ("nativa", 38, 2 * 38 + 4)):
            self.assertEqual(e8.estaticas(isa), total)
            self.assertEqual(sum(e8.estaticas_por_bloque(isa).values()), total)
            self.assertEqual(e8.tamano_ensamblado(isa), tam)

    def test_bloques_contiguos(self):
        for isa in e8.ISAS:
            prog = e8.construir(isa, e8.fuente(isa, 0, 0, 0))
            r = e8.rangos_bloques(isa, prog)
            for x, y in zip(e8.NOMBRES_BLOQUES, e8.NOMBRES_BLOQUES[1:]):
                self.assertEqual(r[x][1], r[y][0], (isa, x, y))

    def test_offsets_e_inmediatos(self):
        for isa in e8.ISAS:
            for pc, mnem, off, destino in e8.accesos_de_la_rutina(isa):
                with self.subTest(isa=isa, pc=pc, mnem=mnem):
                    if mnem == "LEA":
                        self.assertTrue(-128 <= off <= 127)
                        self.assertIn(destino, e8.CONSTANTES)
                    elif mnem in ("LD", "ST"):
                        self.assertTrue(-256 <= off <= 255)
                        self.assertIn(destino, e8.ZONA_LC3 + e8.CONSTANTES)
                    else:
                        self.assertIn(off, (0, 2, 4))                       # marco de pila
        texto = e8.rutina("nativa")
        self.assertIn("ADD R6, R6, #-6", texto)
        self.assertIn("ADD R6, R6, #6", texto)

    def test_misma_estructura_de_ramas(self):
        # Alternativa F: mismos BR y mismas operaciones aritméticas en las dos ISA.
        from assembler.parser import Instruction, parse_program
        from lc3.assembler.lexer import lex
        from lc3.assembler.parser import Instruction as InstLC3, parse
        nat = [l.statement for l in parse_program(".ORIG x3000\n" + e8.rutina("nativa")
                                                  + "\n.END\n").lines
               if isinstance(l.statement, Instruction)]
        lc3 = [l.statement for l in parse(lex(".ORIG x3000\n" + e8.rutina("LC-3")
                                              + "\n.END\n")[0])[0].lines
               if isinstance(l.statement, InstLC3)]
        cuenta = lambda xs, m: sum(1 for x in xs if x.mnemonic.upper().startswith(m))
        for m in ("BR", "AND", "ADD"):
            self.assertEqual(cuenta(lc3, m) + (2 if m == "ADD" else 0), cuenta(nat, m), m)
        for m in ("SHL", "SHR", "SAR", "OR", "XOR", "CMP", "SUB"):
            self.assertEqual(cuenta(nat, m), 0, m)


class EjecucionTest(unittest.TestCase):
    """Todos los casos distintos, ejecuciones A y B."""

    def test_resultado_y_acarreo_contra_el_oraculo(self):
        for c, r in resultados_ab().items():
            for isa in e8.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].obtenido, e8.oraculo(*c), r[isa].motivo)
                    self.assertIn(r[isa].obtenido[1], (0, 1))

    def test_preservacion_r1_r3_r4_r5_r6(self):
        for c, r in resultados_ab().items():
            v = e8.entradas(*c)
            for isa in e8.ISAS:
                regs = r[isa].medicion.registros
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual([regs[k] for k in (1, 3, 4, 5, 6)],
                                     [v[k] for k in (1, 3, 4, 5, 6)])

    def test_retorno_y_r7(self):
        retorno = {isa: e8.construir(isa, e8.fuente(isa, 0, 0, 0, "B")).direccion(e8.RETORNO)
                   for isa in e8.ISAS}
        for c, r in resultados_ab().items():
            for isa in e8.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].medicion.llamadas, 1)
                    self.assertEqual(r[isa].medicion_b.registros[1], retorno[isa])

    def test_a_y_b_cuentan_lo_mismo(self):
        for c, r in resultados_ab().items():
            for isa in e8.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(r[isa].medicion.dentro.como_dict(),
                                     r[isa].medicion_b.dentro.como_dict())

    def test_todas_validas_lc3_igual_a_nativa_y_diferencia_exacta(self):
        for c, r in resultados_ab().items():
            with self.subTest(caso=c):
                self.assertTrue(r["LC-3"].valido, r["LC-3"].motivo)
                self.assertTrue(r["nativa"].valido, r["nativa"].motivo)
                self.assertEqual(r["LC-3"].obtenido, r["nativa"].obtenido)
                # pila (+1 +1) y LEA de la máscara (+1); LEA de x8000 si k es impar (+1)
                self.assertEqual(r["nativa"].dentro.instrucciones - r["LC-3"].dentro.instrucciones,
                                 3 + e8.k_del_algoritmo(*c) % 2)


class BloquesYMemoriaTest(unittest.TestCase):
    """Subconjunto: seis ventanas por bloque y verificación de memoria."""

    def test_suma_de_bloques_igual_al_total(self):
        for c, r in resultados_completos().items():
            for isa in e8.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertEqual(set(r[isa].bloques), set(e8.NOMBRES_BLOQUES))
                    self.assertEqual(e8.sumar(r[isa].bloques.values()).como_dict(),
                                     r[isa].dentro.como_dict())

    def test_accesos_por_bloque(self):
        for c, r in resultados_completos().items():
            for isa in e8.ISAS:
                for nombre, cont in r[isa].bloques.items():
                    with self.subTest(caso=c, isa=isa, bloque=nombre):
                        self.assertEqual((cont.lecturas_datos, cont.escrituras_datos),
                                         e8.accesos_esperados(nombre, *c))

    def test_memoria_solo_la_autorizada(self):
        for c, r in resultados_completos().items():
            for isa in e8.ISAS:
                with self.subTest(caso=c, isa=isa):
                    self.assertTrue(r[isa].memoria_verificada)
                    self.assertEqual(r[isa].memoria, [])


class MutacionesTest(unittest.TestCase):
    """Las pruebas detectan errores típicos (se modifica el texto EN MEMORIA)."""

    CASOS = e8.COLECCION + ((0x4000, 0x4000, 0), (0x7FFF, 0x7FFF, 1), (0x8001, 0x7FFF, 0))

    def _validos(self, isa, viejo, nuevo):
        original = e8.rutina

        def mutada(i):
            t = original(i)
            if i == isa:
                self.assertEqual(t.count(viejo), 1, viejo)
                t = t.replace(viejo, nuevo)
            return t

        e8.rutina = mutada
        try:
            return [e8.medir(isa, *c, con_b=False, bloques=False, memoria=False).valido
                    for c in self.CASOS]
        finally:
            e8.rutina = original

    def test_sin_contar_c15(self):
        for isa, viejo in (("LC-3", "        ADD R2, R2, #1          ; c15\n"),
                           ("nativa", "    ADD R2, R2, #1          ; c15\n")):
            self.assertFalse(all(self._validos(isa, viejo, "")), isa)

    def test_acarreo_con_el_bit_0_de_k(self):
        for isa, viejo in (("LC-3", "        AND R4, R2, #2"), ("nativa", "    AND R4, R2, #2")):
            self.assertFalse(all(self._validos(isa, viejo, viejo.replace("#2", "#1"))), isa)

    def test_offset_de_pila_equivocado(self):
        self.assertFalse(all(self._validos("nativa", "    LDW R3, R6, #2",
                                           "    LDW R3, R6, #4")))


@unittest.skipIf(e8.carpeta_original() is None,
                 "no está g27_sumover.asm (variable LC3_BENCHMARK_DIR)")
class OriginalTest(unittest.TestCase):
    """Referencia de nivel 3: el original sin modificar, solo su llamada."""

    def test_original_cumple_y_se_mide_aparte(self):
        self.assertEqual(e8.estaticas_original(), 34)
        for c in e8.COLECCION + e8.BORDES[::20]:
            r = e8.medir_original(*c)
            with self.subTest(caso=c):
                self.assertTrue(r["valido"], r["motivos"])
                self.assertEqual(r["medicion"].llamadas, 1)


if __name__ == "__main__":
    unittest.main()
