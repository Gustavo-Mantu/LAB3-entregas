"""
test_multiplicacion_n2.py - Pruebas de E4b: multiplicación N2-b (producto desplazado a la
derecha), solo ISA nativa.

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_multiplicacion_n2 -v

Ejecuta el Assembly real con el ensamblador y el simulador nativos. Primero se comprueba el
resultado funcional; después el invariante de la suma, los contadores y el modelo de costos.
"""

import io
import unittest

from benchmark_comparativo import multiplicacion as e4a
from benchmark_comparativo import multiplicacion_n2 as n2
from benchmark_comparativo.medicion import construir_nativo, medir_nativo

CASOS = tuple(dict.fromkeys(n2.E4A_664 + n2.CHICOS))
_RES = None


def resultados():
    """{(a, b): Resultado de N2-b}, medido una sola vez."""
    global _RES
    if _RES is None:
        _RES = {c: n2.medir(*c) for c in CASOS}
    return _RES


REVISION = ((0, 0), (1, 1), (3, 5), (-1, 1), (-1, -1), (-32768, 1), (-32768, -1),
            (-32768, -32768), (32767, 32767), (-32768, 32767))


class EstructuraTest(unittest.TestCase):
    def test_estaticas(self):
        self.assertEqual(n2.estaticas(), 32)
        programa = construir_nativo(".ORIG x3000\n" + n2.rutina() + "\n.END\n")
        self.assertEqual(len(programa.data) // 2, 32)      # sin datos: 1 palabra por instrucción

    def test_usa_shr_y_no_sar(self):
        from assembler.parser import Instruction, parse_program
        programa = parse_program(".ORIG x3000\n" + n2.rutina() + "\n.END\n")
        mnem = [l.statement.mnemonic for l in programa.lines if isinstance(l.statement, Instruction)]
        self.assertIn("SHR", mnem)
        self.assertNotIn("SAR", mnem)
        self.assertNotIn("TRAP", mnem)
        for acceso in ("LDW", "STW", "LDBL", "LDBH", "STBL", "STBH", "LDI", "STI", "JSR", "JSRR"):
            self.assertNotIn(acceso, mnem)

    def test_shr_es_logico_y_shl_or_transfieren_el_bit(self):
        # En el simulador real: SHR mete 0, SAR replica el signo; SHL #15 + OR pasan el
        # bit 0 de HI al bit 15 de LO.
        m = medir_nativo(".ORIG x3000\n"
                         "    LEA R6, D\n    LDW R0, R6, #0\n    LDW R1, R6, #2\n"
                         "    SHR R2, R0, #1\n    SAR R3, R0, #1\n"
                         "    SHL R4, R0, #15\n    SHR R5, R1, #1\n    OR R5, R5, R4\n"
                         "    HALT\nD:\n    .FILL x8001\n    .FILL x0006\n.END\n")
        r = m.registros
        self.assertEqual(r[2], 0x4000)        # SHR x8001 = x4000 (lógico)
        self.assertEqual(r[3], 0xC000)        # SAR x8001 = xC000 (aritmético)
        self.assertEqual(r[4], 0x8000)        # bit 0 de x8001 -> bit 15
        self.assertEqual(r[5], 0x8003)        # (x0006 >> 1) | x8000


class FuncionalTest(unittest.TestCase):
    def test_todas_validas(self):
        for (a, b), r in resultados().items():
            with self.subTest(a=a, b=b):
                self.assertTrue(r.valido, r.motivo)
                self.assertEqual(r.medicion.estado, "HALTED")

    def test_hi_lo_y_producto(self):
        for (a, b), r in resultados().items():
            hi, lo = e4a.oraculo(a, b)
            self.assertEqual(r.medicion.registros[0], hi, (a, b))
            self.assertEqual(r.medicion.registros[1], lo, (a, b))
            self.assertEqual(e4a.como_entero(hi, lo), a * b)

    def test_revision_matematica(self):
        esperados = {(0, 0): (0x0000, 0x0000), (1, 1): (0x0000, 0x0001), (3, 5): (0x0000, 0x000F),
                     (-1, 1): (0xFFFF, 0xFFFF), (-1, -1): (0x0000, 0x0001),
                     (-32768, 1): (0xFFFF, 0x8000), (-32768, -1): (0x0000, 0x8000),
                     (-32768, -32768): (0x4000, 0x0000), (32767, 32767): (0x3FFF, 0x0001),
                     (-32768, 32767): (0xC000, 0x8000)}
        for caso in REVISION:
            r = n2.medir(*caso)
            self.assertTrue(r.valido, r.motivo)
            self.assertEqual(r.obtenido, esperados[caso], caso)

    def test_r6_y_r7(self):
        d1 = construir_nativo(n2.fuente(0, 0)).direccion(n2.RETORNO)
        d2 = construir_nativo(n2.fuente(-32768, 32767)).direccion(n2.RETORNO)
        self.assertEqual(d1, d2)
        for (a, b), r in resultados().items():
            self.assertEqual(r.medicion.registros[6], e4a.CENTINELA_R6, (a, b))
            self.assertEqual(r.medicion.registros[2], d1, (a, b))   # R7 al volver, en R2

    def test_mismas_entradas_que_e4a(self):
        for a, b in e4a.COLECCION:
            p = construir_nativo(n2.fuente(a, b))
            base = p.direccion("MUL_DRV_DATOS") - p.origin
            palabras = tuple(int.from_bytes(p.data[base + 2 * k:base + 2 * k + 2], "little")
                             for k in range(7))
            self.assertEqual(palabras[:2], (a & 0xFFFF, b & 0xFFFF))
            self.assertEqual(palabras[6], e4a.CENTINELA_R6)

    def test_rechaza_fuera_de_dominio(self):
        for a, b in ((32768, 1), (1, -32769)):
            with self.assertRaises(ValueError):
                n2.fuente(a, b)


class InvarianteTest(unittest.TestCase):
    """Ejecuta la CPU nativa real paso a paso y mira cada suma HI <- HI + |A|."""

    def test_hi_menor_que_a_y_sin_acarreo(self):
        from simulator.cpu import CPU
        from simulator.traps import ConsoleIO
        # Invariante exacto: si |A| > 0, HI < |A| antes de cada suma; si |A| = 0, HI = 0.
        # En los dos casos HI + |A| <= xFFFF: la suma nunca sale de 16 bits.
        sumas = con_a_cero = 0
        for a, b in CASOS:
            programa = construir_nativo(n2.fuente(a, b))
            suma = programa.direccion(n2.SUMA)
            cpu = CPU(io=ConsoleIO(io.StringIO(""), io.StringIO()))
            cpu.load_program(programa.data, programa.origin)
            while not cpu.halted:
                if cpu.registers.pc == suma:
                    hi, mag = cpu.registers.read(0), cpu.registers.read(2)
                    if mag:
                        self.assertLess(hi, mag, (a, b))            # HI < |A|
                    else:
                        self.assertEqual(hi, 0, (a, b))             # |A| = 0: HI = 0
                        con_a_cero += 1
                    self.assertLessEqual(hi + mag, 0xFFFF, (a, b))  # no sale de 16 bits
                    sumas += 1
                cpu.step()
        self.assertGreater(sumas, 0)
        self.assertGreater(con_a_cero, 0)       # el caso |A| = 0 se ejercita


class MedicionTest(unittest.TestCase):
    def test_ventana_y_memoria(self):
        for (a, b), r in resultados().items():
            m = r.medicion
            self.assertEqual(m.llamadas, 1)
            self.assertEqual((m.dentro.lecturas_datos, m.dentro.escrituras_datos), (0, 0))
            self.assertEqual(dict(m.fuera.por_mnemonico), e4a.DRIVER["nativa"])
            self.assertEqual(m.dentro.instrucciones + m.fuera.instrucciones, m.total.instrucciones)

    def test_conteos_igual_al_modelo(self):
        for (a, b), r in resultados().items():
            self.assertEqual(r.dentro.instrucciones, n2.costo_modelo(a, b), (a, b))

    def test_valores_previstos_en_las_664(self):
        instr = [resultados()[c].dentro.instrucciones for c in n2.E4A_664]
        self.assertEqual((min(instr), max(instr), sum(instr)), (140, 163, 100650))

    def test_saltos_y_mnemonicos_por_llamada(self):
        # 2 BR de prólogo + 16 vueltas * 2 (BRz, BRn) + 1 BR de epílogo (2 si se niega).
        for (a, b), r in resultados().items():
            d = r.dentro
            negativo = (a < 0) != (b < 0)
            self.assertEqual(d.saltos_br, 34 + (2 if negativo else 1), (a, b))
            self.assertEqual(d.por_mnemonico["SHR"], 32)
            self.assertEqual(d.por_mnemonico["SHL"], 16)
            self.assertEqual(d.por_mnemonico["OR"], 16)
            self.assertNotIn("SAR", d.por_mnemonico)

    def test_n2b_ejecuta_menos_que_n1_en_las_664(self):
        # Propiedad observada (no una ley general): en todas las entradas de E4a,
        # N2-b ejecuta menos instrucciones que N1 en cualquiera de las dos ISA.
        for a, b in n2.E4A_664:
            n2b = resultados()[(a, b)].dentro.instrucciones
            self.assertLess(n2b, e4a.costo_modelo("LC-3", a, b))
            self.assertLess(n2b, e4a.costo_modelo("nativa", a, b))


if __name__ == "__main__":
    unittest.main()
