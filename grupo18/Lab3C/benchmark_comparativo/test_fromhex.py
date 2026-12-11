"""
test_fromhex.py - Pruebas de E7: FROMHEX (cadena hexadecimal -> valor), LC-3 y nativa.

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_fromhex -v

Ejecuta el Assembly real con los ensambladores y simuladores de cada ISA.

- Todas las cadenas distintas de todos los grupos pasan por las ejecuciones A y B.
- Un subconjunto pasa además por las diez ventanas por bloque y la verificación de memoria.
- El modo exhaustivo (--exhaustivo del módulo) NO se ejecuta aquí.
- La referencia del original g27 se prueba solo si su carpeta está disponible.

Se separa lo CONTRACTUAL (R5 siempre; R0 en cadenas válidas de 1 a 4 dígitos) de lo
DEDUCIDO del código del original (R0 con INVALID u OVERFLOW).
"""

import unittest

from benchmark_comparativo import fromhex as e7

TODAS = tuple(dict.fromkeys(s for _, _, casos in e7.GRUPOS for s in casos))
COMPLETAS = tuple(dict.fromkeys(
    e7.COLECCION + e7.UN_CARACTER + e7.VACIA + e7.INVALIDOS + e7.DESBORDE
    + e7.LONGITUDES[::10] + e7.ALEATORIOS[:40]))

_AB = None
_FULL = None


def resultados_ab():
    global _AB
    if _AB is None:
        _AB = {s: {isa: e7.medir(isa, s, bloques=False, memoria=False) for isa in e7.ISAS}
               for s in TODAS}
    return _AB


def resultados_completos():
    global _FULL
    if _FULL is None:
        _FULL = {s: {isa: e7.medir(isa, s) for isa in e7.ISAS} for s in COMPLETAS}
    return _FULL


class OraculoTest(unittest.TestCase):
    def test_c5_y_valores_conocidos(self):
        self.assertEqual(e7.oraculo("1F"), (0x001F, 0))
        self.assertEqual(e7.oraculo("a"), (0x000A, 0))
        self.assertEqual(e7.oraculo("1G")[1], 1)
        self.assertEqual(e7.oraculo("12345")[1], 2)
        self.assertEqual(e7.oraculo("FFFF"), (0xFFFF, 0))
        self.assertEqual(e7.oraculo("AbCd"), (0xABCD, 0))

    def test_semantica_de_errores(self):
        self.assertEqual(e7.oraculo(""), (0, 1))                  # vacía
        self.assertEqual(e7.oraculo("G12"), (0, 1))               # primer carácter inválido
        self.assertEqual(e7.oraculo("1aB2cG"), (0x1AB2C & 0xFFFF, 3))
        self.assertEqual(e7.oraculo("00001"), (1, 2))             # cuenta dígitos, no valor
        self.assertEqual(e7.oraculo("12345G"), (0x2345, 3))
        self.assertEqual(e7.oraculo("1F "), (0x1F, 1))

    def test_contractual(self):
        self.assertTrue(all(e7.r0_contractual(s) for s in ("0", "a", "FFFF", "AbCd")))
        self.assertFalse(any(e7.r0_contractual(s) for s in ("", "1G", "12345", "00001", " ")))

    def test_dominio(self):
        for mal in ("\x80", "\x00", "\x01", "ñ", 5):
            with self.assertRaises(ValueError):
                e7.oraculo(mal)


class CasosTest(unittest.TestCase):
    def test_tamanos_y_reproducibilidad(self):
        tam = {k: len(c) for k, _, c in e7.GRUPOS}
        self.assertEqual(tam["aleatorios"], 500)
        self.assertEqual(tam["longitudes"], 200)
        self.assertEqual(e7.ALEATORIOS, e7._aleatorios())
        self.assertEqual(e7.LONGITUDES, e7._longitudes())
        self.assertEqual(e7.DESBORDE, e7._desborde())

    def test_cobertura_exigida(self):
        todas = set(TODAS)
        self.assertTrue(set(e7.C5) <= todas)
        self.assertTrue(set("0123456789") <= todas)
        for n in range(1, 5):
            self.assertTrue(any(len(s) == n and e7.r0_contractual(s) for s in todas), n)
        self.assertTrue(any(c.isupper() for s in todas for c in s if c in e7.HEX))
        self.assertTrue(any(c.islower() for s in todas for c in s if c in e7.HEX))
        self.assertIn("", todas)
        self.assertTrue(set("/:@G`g") <= todas)                    # vecinos de los 6 límites
        for k in range(6):
            self.assertIn("1aB2c"[:k] + "G", todas)                # inválido en cada posición
        for s in ("0x1F", " 1F", "1F ", "-1", "+1", "1F\n", "1F\r", "00001", "12345G"):
            self.assertIn(s, todas)
        for n in range(5, 9):
            self.assertTrue(any(len(s) == n and e7.oraculo(s)[1] == 2 for s in todas), n)


class EstructuraTest(unittest.TestCase):
    def test_estaticas_coinciden_con_el_ensamblado(self):
        for isa, total, tam in (("LC-3", 68, 68 + 11), ("nativa", 71, 2 * 71 + 22)):
            self.assertEqual(e7.estaticas(isa), total)
            self.assertEqual(sum(e7.estaticas_por_bloque(isa).values()), total)
            self.assertEqual(e7.tamano_ensamblado(isa), tam)         # + 11 palabras de datos

    def test_bloques_contiguos_salvo_los_datos(self):
        for isa in e7.ISAS:
            prog = e7.construir(isa, e7.fuente(isa, "1"))
            r = e7.rangos_bloques(isa, prog)
            orden = e7.NOMBRES_BLOQUES
            for x, y in zip(orden, orden[1:]):
                if x == "FH_ACUM":                                   # entre ACUM y DESB: datos
                    self.assertEqual(r[y][0] - r[x][1], 11 * e7.PASO[isa])
                else:
                    self.assertEqual(r[x][1], r[y][0], (isa, x, y))

    def test_offsets_reales(self):
        datos = set(e7.ZONA) | {"FH_K0", "FH_K9", "FH_KA", "FH_KF", "FH_KUA", "FH_KUF"}
        for isa in e7.ISAS:
            accesos = e7.accesos_de_la_rutina(isa)
            for pc, mnem, off, destino in accesos:
                with self.subTest(isa=isa, pc=pc, mnem=mnem):
                    if mnem == "LEA" and isa == "nativa":
                        self.assertTrue(-128 <= off <= 127)
                        self.assertIn(destino, datos)
                    elif mnem in ("LD", "ST"):
                        self.assertTrue(-256 <= off <= 255)
                        self.assertIn(destino, datos)
                    else:                                            # LDW, STW, LDBL, LDR
                        self.assertTrue(-16 <= off <= 15)
            if isa == "nativa":
                self.assertEqual(sum(m == "LEA" for _, m, _, _ in accesos), 12)

    def test_instrucciones_usadas(self):
        from assembler.parser import Instruction, parse_program
        programa = parse_program(".ORIG x3000\n" + e7.rutina("nativa") + "\n.END\n")
        mnem = [l.statement.mnemonic for l in programa.lines
                if isinstance(l.statement, Instruction)]
        for m in ("LDBL", "SHL", "OR", "SUB", "LEA", "LDW", "STW"):
            self.assertIn(m, mnem)
        for m in ("CMP", "TRAP", "JSR", "JSRR", "LDBH", "STBL", "STBH"):
            self.assertNotIn(m, mnem)
        import re
        for isa in e7.ISAS:                       # sin llamadas, TRAP ni pila (sin comentarios)
            codigo = "\n".join(l.split(";")[0] for l in e7.rutina(isa).splitlines())
            for m in ("TRAP", "JSR", "JSRR", "HALT", "PUTS", "GETC", "OUT", "R6"):
                self.assertIsNone(re.search(rf"\b{m}\b", codigo), (isa, m))


class EjecucionTest(unittest.TestCase):
    """Todas las cadenas distintas de todos los grupos, ejecuciones A y B."""

    def test_contractual(self):
        for s, r in resultados_ab().items():
            for isa in e7.ISAS:
                with self.subTest(s=s, isa=isa):
                    self.assertTrue(r[isa].contractual, r[isa].motivo)
                    self.assertEqual(r[isa].obtenido[1], e7.oraculo(s)[1])      # R5 siempre
                    if e7.r0_contractual(s):
                        self.assertEqual(r[isa].obtenido[0], e7.oraculo(s)[0])

    def test_deducido_por_separado(self):
        # R0 con INVALID u OVERFLOW: comportamiento deducido del original, no contractual
        casos = [s for s in resultados_ab() if not e7.r0_contractual(s)]
        self.assertGreater(len(casos), 100)
        for s in casos:
            for isa in e7.ISAS:
                with self.subTest(s=s, isa=isa):
                    self.assertTrue(resultados_ab()[s][isa].deducido)

    def test_registros_r1_r4_r6_y_r7(self):
        retorno = {isa: e7.construir(isa, e7.fuente(isa, "1", "B")).direccion(e7.RETORNO)
                   for isa in e7.ISAS}
        for s, r in resultados_ab().items():
            for isa in e7.ISAS:
                regs = r[isa].medicion.registros
                with self.subTest(s=s, isa=isa):
                    self.assertEqual([regs[k] for k in (1, 2, 3, 4)],
                                     [e7.CENTINELAS[k] for k in (1, 2, 3, 4)])
                    self.assertEqual(regs[6], e7.CENTINELA_R6)
                    self.assertEqual(r[isa].medicion_b.registros[1], retorno[isa])  # R7

    def test_a_y_b_cuentan_lo_mismo(self):
        for s, r in resultados_ab().items():
            for isa in e7.ISAS:
                with self.subTest(s=s, isa=isa):
                    self.assertEqual(r[isa].medicion.dentro.como_dict(),
                                     r[isa].medicion_b.dentro.como_dict())

    def test_todas_validas_y_lc3_igual_a_nativa(self):
        for s, r in resultados_ab().items():
            with self.subTest(s=s):
                self.assertTrue(r["LC-3"].valido, r["LC-3"].motivo)
                self.assertTrue(r["nativa"].valido, r["nativa"].motivo)
                self.assertEqual(r["LC-3"].obtenido, r["nativa"].obtenido)


class BloquesYMemoriaTest(unittest.TestCase):
    """Subconjunto: diez ventanas por bloque y verificación de memoria."""

    def test_suma_de_bloques_igual_al_total(self):
        for s, r in resultados_completos().items():
            for isa in e7.ISAS:
                with self.subTest(s=s, isa=isa):
                    self.assertEqual(set(r[isa].bloques), set(e7.NOMBRES_BLOQUES))
                    self.assertEqual(e7.sumar(r[isa].bloques.values()).como_dict(),
                                     r[isa].dentro.como_dict())

    def test_accesos_por_bloque(self):
        for s, r in resultados_completos().items():
            for isa in e7.ISAS:
                for nombre, c in r[isa].bloques.items():
                    with self.subTest(s=s, isa=isa, bloque=nombre):
                        self.assertEqual((c.lecturas_datos, c.escrituras_datos),
                                         e7.accesos_esperados(nombre, s))

    def test_memoria_cadena_intacta_y_zona_estatica(self):
        for s, r in resultados_completos().items():
            for isa in e7.ISAS:
                with self.subTest(s=s, isa=isa):
                    self.assertTrue(r[isa].memoria_verificada)
                    self.assertEqual(r[isa].memoria, [])

    def test_vacia_sin_lecturas_indebidas(self):
        r = resultados_completos()[""]
        for isa in e7.ISAS:
            with self.subTest(isa=isa):
                d = r[isa].dentro
                self.assertEqual((d.lecturas_datos, d.escrituras_datos), (5, 5))  # 1 carácter
                self.assertEqual(r[isa].bloques["FH_VACIA"].lecturas_datos, 1)    # + 4 restaurar
                for b in ("FH_LEER", "FH_DIG", "FH_MIN", "FH_MAY", "FH_DESB"):
                    self.assertEqual(r[isa].bloques[b].instrucciones, 0)


class MutacionesTest(unittest.TestCase):
    """Las pruebas detectan errores típicos (se modifica el texto EN MEMORIA)."""

    CASOS = ("1F", "a", "FFFF", "AbCd", "12345", "00001", "1234", "1G", "f0", "C")

    def _validos(self, isa, viejo, nuevo):
        original = e7.rutina

        def mutada(i):
            t = original(i)
            if i == isa:
                self.assertEqual(t.count(viejo), 1, viejo)
                t = t.replace(viejo, nuevo)
            return t

        e7.rutina = mutada
        try:
            return [e7.medir(isa, s, b=False, bloques=False, memoria=False).valido
                    for s in self.CASOS]
        finally:
            e7.rutina = original

    def test_umbral_de_overflow(self):
        for isa, viejo in (("LC-3", "ADD R4, R4, #4"), ("nativa", "ADD R4, R4, #4")):
            self.assertFalse(all(self._validos(isa, viejo, viejo.replace("#4", "#3"))), isa)

    def test_multiplicar_por_8(self):
        self.assertFalse(all(self._validos("nativa", "    SHL R0, R0, #4          ; valor * 16",
                                          "    SHL R0, R0, #3")))

    def test_suma_de_10_incompleta_en_letras(self):
        self.assertFalse(all(self._validos(
            "nativa", "    ADD R2, R2, #3          ; desplazamiento = -97 + 10",
            "    ADD R2, R2, #2          ; mal")))

    def test_ldw_en_vez_de_ldbl(self):
        self.assertFalse(all(self._validos("nativa", "LDBL R3, R1, #0", "LDW R3, R1, #0")))


@unittest.skipIf(e7.carpeta_original() is None,
                 "no está g27_fromhex.asm (variable LC3_BENCHMARK_DIR)")
class OriginalTest(unittest.TestCase):
    """Referencia de nivel 3: el original sin modificar, solo su llamada."""

    def test_original_cumple_y_se_mide_aparte(self):
        self.assertEqual(e7.estaticas_original(), 68)
        for s in e7.COLECCION + e7.INVALIDOS[:6] + ("",):
            r = e7.medir_original(s)
            with self.subTest(s=s):
                self.assertTrue(r["valido"], r["motivos"])
                self.assertEqual(r["medicion"].llamadas, 1)


if __name__ == "__main__":
    unittest.main()
