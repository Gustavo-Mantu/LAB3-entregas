"""
test_seno_taylor.py - Pruebas de S1 (seno de Taylor, CALCULAR_SENO de g21): modelo, L-F, N-F,
L-D y N-D (diseño 2x2).

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    LC3_BENCHMARK_DIR=/ruta/al/benchmark python3 -B -m unittest benchmark_comparativo.test_seno_taylor -v

- ModeloTest: el modelo aritmético y de costo, sin simular (rápido).
- LFFuncionalTest: los 30 casos de L-F (R0 = modelo, registros, estado, cierre de la ventana y
  conteo dinámico = modelo de costo). Cada caso se mide una sola vez (caché del módulo).
- LFBloquesTest: los 10 bloques de L-F frente al modelo, en CASOS_BLOQUES (una ejecución por
  bloque: es la parte más cara después de los casos funcionales).
- OriginalTest: L-F frente al original enlazado desde LC3_BENCHMARK_DIR (palabras ensambladas,
  R0, intermedios, conteo y bloques). Solo esta clase se omite si no está el original.
- NFFuncionalTest: N-F en los 30 casos (modelo aritmético, R0 = L-F, registros, estado,
  ventana, conteo = modelo de costo NATIVO, mismos saltos y accesos a datos que L-F),
  instrucciones estáticas, alcances de LEA/BR/LDW/STW y datos que no se ejecutan.
- NFBloquesTest: los 10 bloques de N-F frente al modelo nativo en CASOS_BLOQUES_NF (incluye
  869, frontera x5 >= 32768), e intermedios de N-F en CASOS_ORIGINAL.
- DivisionDirectaTest: la división directa de L-D y N-D, ejecutada en el simulador para todos
  los R4 de 0 a 32767 (con varios R5), y la forma de las rutinas generadas.
- DFuncionalTest: L-D y N-D en los 30 casos (modelo aritmético, R0 = L-F / N-F, registros,
  R7, estado, ventana y conteo = su propio modelo de costo), datos y alcances.
- DBloquesTest: los 10 bloques de L-D y N-D en CASOS_BLOQUES_NF y sus intermedios; las fases
  que no contienen una división por 4096 cuestan lo mismo que en L-F / N-F.
- R7Test: la captura de R7 del driver detecta una rutina que vuelve con R7 cambiado.

R7 se verifica en las cuatro variantes con la captura del driver (ADD R7 / JMP R7 antes del
HALT): ver fuente_lf y verificar_lf en seno_taylor.py.
"""

import unittest

from benchmark_comparativo import seno_taylor as st

_CACHE = {}


CASOS_BLOQUES_NF = (869, 2250)


def medicion_nf(entrada, intermedios=False, bloques=False):
    clave = ("nf", entrada, intermedios, bloques)
    if clave not in _CACHE:
        _CACHE[clave] = st.medir_nf(entrada, intermedios=intermedios, bloques=bloques)
    return _CACHE[clave]


def medicion(variante, entrada, intermedios=False, bloques=False):
    clave = (variante, entrada, intermedios, bloques)
    if clave not in _CACHE:
        _CACHE[clave] = st.medir_variante(variante, entrada, intermedios=intermedios,
                                          bloques=bloques)
    return _CACHE[clave]


def medicion_lf(entrada, intermedios=False, bloques=False):
    clave = ("lf", entrada, intermedios, bloques)
    if clave not in _CACHE:
        _CACHE[clave] = st.medir_lf(entrada, intermedios=intermedios, bloques=bloques)
    return _CACHE[clave]


class ModeloTest(unittest.TestCase):
    """Modelo aritmético y de costo, sin ejecutar Assembly."""

    def test_valores_registrados_por_el_benchmark(self):
        # Resultados registrados por benchmark_lc3 con el original (C6 op. 2 y R-g21-1..3).
        for entrada, r0 in ((600, 0x0DDB), (900, 0x1000), (455, 0x0B69)):
            self.assertEqual(st.modelo_aritmetico(entrada)["R0"], r0, entrada)

    def test_invalidos(self):
        for entrada in st.CASOS["invalidos"]:
            v = st.modelo_aritmetico(entrada)
            self.assertTrue(v["error"])
            self.assertEqual(v["R0"], 0xFFFF)
        # Camino de error: 10 (guardar) + 2 o 7 (validar) + 3 (ERROR) + 7 (restaurar y RET).
        self.assertEqual(sum(st.modelo_costo(0xFFFF).values()), 22)
        self.assertEqual(sum(st.modelo_costo(3601).values()), 27)

    def test_cuadrantes_y_simetrias(self):
        # sen(180 - a) = sen(a); sen(180 + a) = sen(360 - a) = -sen(a), con el mismo reducido.
        for a in (1, 300, 455, 869, 900):
            r = st.modelo_aritmetico(a)["R0"]
            self.assertEqual(st.modelo_aritmetico(1800 - a)["R0"], r)
            self.assertEqual(st.modelo_aritmetico(1800 + a)["R0"], (-r) & 0xFFFF)
            self.assertEqual(st.modelo_aritmetico(3600 - a)["R0"], (-r) & 0xFFFF)

    def test_frontera_de_x5(self):
        # 868 es el último ángulo del cuadrante 1 con x5 < 32768 y 869 el primero con x5 >= 32768.
        self.assertLess(st.modelo_aritmetico(868)["QUINTA_Q12"], 0x8000)
        self.assertGreaterEqual(st.modelo_aritmetico(869)["QUINTA_Q12"], 0x8000)
        self.assertEqual(st.modelo_costo(869)["B7_X5"] - st.modelo_costo(868)["B7_X5"],
                         249595 - 248346)

    def test_modelo_cubre_todo_el_dominio(self):
        # Ningún valor intermedio sale del rango que el modelo representa (si no, ValueError).
        for a in range(0, 3601):
            st.modelo_aritmetico(a)

    def test_casos(self):
        self.assertEqual(len(st.TODOS), 30)
        self.assertEqual(len(set(st.TODOS)), 30)
        self.assertEqual(st.ALEATORIO, 514)          # random.Random(20261203).randrange(0, 3601)


class LFFuncionalTest(unittest.TestCase):
    """L-F en los 30 casos: R0, registros, estado, ventana cerrada y conteo dinámico."""

    def test_treinta_casos(self):
        for entrada in st.TODOS:
            with self.subTest(entrada=entrada):
                r = medicion_lf(entrada)
                self.assertEqual(st.verificar_lf(entrada, r), [])
                m = r["medicion"]
                self.assertEqual((m.estado, m.llamadas), ("HALTED", 1))
                # Driver fuera de la ventana: 7 LD, JSR, captura de R7 (ADD, JMP) y HALT (TRAP).
                self.assertEqual(dict(m.fuera.por_mnemonico), st.FUERA_LC3)

    def test_invalidos_devuelven_xffff_y_preservan(self):
        for entrada in st.CASOS["invalidos"]:
            with self.subTest(entrada=entrada):
                m = medicion_lf(entrada)["medicion"]
                self.assertEqual(m.registros[0], 0xFFFF)
                for reg, valor in {**st.CENTINELAS, 5: 0x5F5F}.items():
                    self.assertEqual(m.registros[reg], valor)

    def test_estaticas(self):
        # Contadas en el fuente: 295 instrucciones (de CALCULAR_SENO al RET final).
        self.assertEqual(st.estaticas_lf(), 295)


class LFBloquesTest(unittest.TestCase):
    """Los 10 bloques de L-F medidos con VentanaRangos frente al modelo de costo."""

    def test_bloques(self):
        for entrada in st.CASOS_BLOQUES:
            with self.subTest(entrada=entrada):
                r = medicion_lf(entrada, bloques=True)
                self.assertEqual(st.verificar_lf(entrada, r), [])
                self.assertEqual(sum(r["bloques"].values()), r["medicion"].dentro.instrucciones)


@unittest.skipIf(st.carpeta_original() is None,
                 "no está g21_senotaylor_subrutina.asm (variable LC3_BENCHMARK_DIR)")
class OriginalTest(unittest.TestCase):
    """L-F frente al original enlazado (solo lectura del benchmark)."""

    @classmethod
    def setUpClass(cls):
        cls.carpeta = st.carpeta_original()

    def test_palabras_identicas(self):
        self.assertEqual(st.palabras_lf(), st.palabras_original(self.carpeta))

    def test_casos_de_referencia(self):
        for entrada in st.CASOS_ORIGINAL:
            with self.subTest(entrada=entrada):
                original, problemas = st.comparar(entrada, self.carpeta)
                self.assertEqual(problemas, [])
                lf = medicion_lf(entrada, intermedios=True)
                self.assertEqual(st.verificar_lf(entrada, lf), [])
                mo, ml = original["medicion"], lf["medicion"]
                self.assertEqual(ml.registros[0], mo.registros[0])
                self.assertEqual(lf["intermedios"], original["intermedios"])
                self.assertEqual(ml.dentro.como_dict(), mo.dentro.como_dict())

    def test_bloques_iguales(self):
        for entrada in st.CASOS_BLOQUES:
            with self.subTest(entrada=entrada):
                original, problemas = st.comparar(entrada, self.carpeta, bloques=True)
                self.assertEqual(problemas, [])
                lf = medicion_lf(entrada, bloques=True)
                self.assertEqual(lf["bloques"], original["bloques"])


class NFFuncionalTest(unittest.TestCase):
    """N-F en los 30 casos, frente al modelo, al modelo de costo nativo y a L-F."""

    def test_treinta_casos(self):
        for entrada in st.TODOS:
            with self.subTest(entrada=entrada):
                rn = medicion_nf(entrada)
                self.assertEqual(st.verificar_nf(entrada, rn), [])
                mn, ml = rn["medicion"], medicion_lf(entrada)["medicion"]
                self.assertEqual((mn.estado, mn.llamadas), ("HALTED", 1))
                self.assertEqual(mn.registros[0], ml.registros[0])          # bit a bit con L-F
                # Mismo control y mismos accesos a datos que L-F (LD/ST/LDR/STR -> LDW/STW).
                self.assertEqual((mn.dentro.saltos_br, mn.dentro.saltos_br_tomados),
                                 (ml.dentro.saltos_br, ml.dentro.saltos_br_tomados))
                self.assertEqual((mn.dentro.lecturas_datos, mn.dentro.escrituras_datos),
                                 (ml.dentro.lecturas_datos, ml.dentro.escrituras_datos))
                # Driver fuera de la ventana: LEA, 7 LDW, JSR, captura de R7 (ADD, JMP) y HALT.
                self.assertEqual(dict(mn.fuera.por_mnemonico), st.FUERA_NATIVA)

    def test_invalidos_devuelven_xffff_y_preservan(self):
        for entrada in st.CASOS["invalidos"]:
            with self.subTest(entrada=entrada):
                m = medicion_nf(entrada)["medicion"]
                self.assertEqual(m.registros[0], 0xFFFF)
                self.assertEqual(m.registros[1:7],
                                 (0x1B1B, 0x2C2C, 0x3D3D, 0x4E4E, 0x5F5F, st.PILA_NF))

    def test_estaticas(self):
        # Contadas en el fuente: 319 instrucciones (de CALCULAR_SENO al JMP R7 final).
        self.assertEqual(st.estaticas_nf(), 319)

    def test_alcances(self):
        a = st.alcances_nf()
        self.assertTrue(-128 <= a["LEA"][0] and a["LEA"][1] <= 127, a)   # bytes
        self.assertTrue(-128 <= a["BR"][0] and a["BR"][1] <= 127, a)     # palabras
        for m in ("LDW", "STW"):
            self.assertTrue(-16 <= a[m][0] and a[m][1] <= 15, a)          # bytes

    def test_datos_no_se_ejecutan(self):
        for entrada in (2250, 0xFFFF):
            self.assertEqual(st.datos_ejecutados_nf(entrada), 0)


class NFBloquesTest(unittest.TestCase):
    """Bloques de N-F (mismas fases que L-F) e intermedios de N-F."""

    def test_bloques(self):
        for entrada in CASOS_BLOQUES_NF:
            with self.subTest(entrada=entrada):
                r = medicion_nf(entrada, bloques=True)
                self.assertEqual(st.verificar_nf(entrada, r), [])
                self.assertEqual(sum(r["bloques"].values()), r["medicion"].dentro.instrucciones)

    def test_intermedios(self):
        for entrada in st.CASOS_ORIGINAL:
            with self.subTest(entrada=entrada):
                r = medicion_nf(entrada, intermedios=True)
                self.assertEqual(st.verificar_nf(entrada, r), [])


CONTROL = {"L-D": "L-F", "N-D": "N-F"}
# Fases sin división por 4096: el código es el mismo en F y en D.
FASES_SIN_DIVISION = ("B1_PRO", "B2_CUAD", "B3_CONV", "B6_T2", "B8_T3", "B10_FIN")


class DivisionDirectaTest(unittest.TestCase):
    """La división directa, probada para todo el dominio de R4 en los dos simuladores."""

    def test_exhaustiva_en_el_simulador(self):
        # R5 = 0, 1, 4895 (el máximo que alcanza la rutina, en x5 con 90°) y 8191 (8*R5 aún
        # entra en 16 bits); R4 = 0..32767 (la parte baja siempre es < 32768).
        for isa in ("LC-3", "nativa"):
            with self.subTest(isa=isa):
                self.assertEqual(st.division_directa_exhaustiva(isa), [])

    def test_maximo_de_r5(self):
        maximo = max(st.modelo_aritmetico(a)["_productos"][k] // st.BASE
                     for a in range(0, 901) for k in ("p2", "p3", "p5", "p7"))
        self.assertEqual(maximo, 4895)

    def test_rutinas_generadas(self):
        # Solo cambian las cuatro divisiones (y L-D agrega tres máscaras).
        ld, nd = st.rutina_ld(), st.rutina_nd()
        for texto in (ld, nd):
            for _, bucle, _, _ in st.DIVISIONES_4096:
                self.assertNotIn(bucle, texto)
        self.assertEqual(ld.count("ADD R2, R5, R5"), 4)
        self.assertEqual(nd.count("SHR R7, R4, #12"), 4)
        self.assertEqual(st.estaticas_ld(), 295)       # 295 - 4 x 15 + 4 x 15
        self.assertEqual(st.estaticas_nd(), 263)       # 319 - 4 x 17 + 4 x 3


class DFuncionalTest(unittest.TestCase):
    """L-D y N-D en los 30 casos."""

    def test_treinta_casos(self):
        for variante, control in CONTROL.items():
            for entrada in st.TODOS:
                with self.subTest(variante=variante, entrada=entrada):
                    r = medicion(variante, entrada)
                    self.assertEqual(st.verificar_variante(variante, entrada, r), [])
                    m, mc = r["medicion"], medicion(control, entrada)["medicion"]
                    self.assertEqual((m.estado, m.llamadas), ("HALTED", 1))
                    self.assertEqual(m.registros[0], mc.registros[0])        # bit a bit
                    self.assertEqual(m.registros[1:7], mc.registros[1:7])    # R1-R6

    def test_datos_y_alcances(self):
        self.assertEqual(st.datos_ejecutados_lc3(2250, st.rutina_ld()), 0)
        self.assertEqual(st.datos_ejecutados_lc3(2250), 0)
        self.assertEqual(st.datos_ejecutados_nf(2250, st.rutina_nd()), 0)
        a = st.alcances_nf(st.rutina_nd())
        self.assertTrue(-128 <= a["LEA"][0] and a["LEA"][1] <= 127, a)
        self.assertTrue(-128 <= a["BR"][0] and a["BR"][1] <= 127, a)
        for m in ("LDW", "STW"):
            self.assertTrue(-16 <= a[m][0] and a[m][1] <= 15, a)
        p = st.programa_lf(600, st.rutina_ld())
        self.assertEqual([p.image.word_at(p.direccion(f"DD_M1{b}")) for b in (2, 3, 4)],
                         [0x1000, 0x2000, 0x4000])


class DBloquesTest(unittest.TestCase):
    """Bloques e intermedios de L-D y N-D."""

    def test_bloques(self):
        for variante, control in CONTROL.items():
            for entrada in CASOS_BLOQUES_NF:
                with self.subTest(variante=variante, entrada=entrada):
                    r = medicion(variante, entrada, bloques=True)
                    self.assertEqual(st.verificar_variante(variante, entrada, r), [])
                    rc = medicion(control, entrada, bloques=True)
                    for fase in FASES_SIN_DIVISION:
                        self.assertEqual(r["bloques"][fase], rc["bloques"][fase], fase)

    def test_intermedios(self):
        for variante in CONTROL:
            for entrada in st.CASOS_ORIGINAL:
                with self.subTest(variante=variante, entrada=entrada):
                    r = medicion(variante, entrada, intermedios=True)
                    self.assertEqual(st.verificar_variante(variante, entrada, r), [])


class R7Test(unittest.TestCase):
    """La captura de R7 distingue «volvió» de «preservó R7»: con una rutina que vuelve al
    driver por otro registro y deja R7 = retorno - 1 instrucción, la ventana se cierra pero la
    verificación de R7 falla."""

    def test_lc3_detecta_r7_cambiado(self):
        fin = "    LDR R7, R3, #5\n    LDR R3, R3, #2\n\n\n    RET"
        texto = st.rutina_lf()
        self.assertEqual(texto.count(fin), 1)
        mutada = texto.replace(fin, "    LDR R6, R3, #5\n    LDR R3, R3, #2\n"
                                    "    ADD R7, R6, #-2\n    JMP R6")
        r = st.medir_lf(300, rutina=mutada)
        self.assertEqual(r["medicion"].llamadas, 1)              # volvió al driver
        problemas = st.verificar_lf(300, r)
        self.assertTrue(any("R7" in p for p in problemas), problemas)

    def test_nativa_detecta_r7_cambiado(self):
        fin = "    LDW R7, R3, #10\n    LDW R3, R3, #4\n    JMP R7\nNF_FIN:"
        texto = st.rutina_nf()
        self.assertEqual(texto.count(fin), 1)
        mutada = texto.replace(fin, "    LDW R6, R3, #10\n    LDW R3, R3, #4\n"
                                    "    ADD R7, R6, #-4\n    JMP R6\nNF_FIN:")
        r = st.medir_nf(300, rutina=mutada)
        self.assertEqual(r["medicion"].llamadas, 1)
        problemas = st.verificar_nf(300, r)
        self.assertTrue(any("R7" in p for p in problemas), problemas)


if __name__ == "__main__":
    unittest.main()
