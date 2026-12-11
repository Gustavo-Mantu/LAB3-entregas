"""
test_arnes.py - Pruebas del arnés diferencial LC-3 / ISA nativa (etapa N2).

Todos los programas son pequeños y están escritos acá: no se usa ningún archivo del benchmark.

Ejecutar desde la raíz del proyecto:
    python3 -B -m unittest benchmark_nativo.test_arnes -v
"""

import os
import tempfile
import unittest
from unittest import mock

from benchmark_nativo.arnes import (
    ARQUITECTURA_LC3,
    ARQUITECTURA_NATIVA,
    Comparacion,
    Ejecucion,
    ErrorDeConstruccion,
    Estado,
    comparar,
    construir_lc3,
    ejecutar_lc3,
    ejecutar_nativo,
    ejecutar_y_comparar,
    ensamblar_nativo,
)
from benchmark_nativo.construir import Modulo, construir
from lc3.linker.image import LinkedImage
from lc3.simulator.cpu import LC3CPU
from lc3.toolchain import build
from simulator.loader import LoadedProgram

# ----------------------------------------------------------------------
# Programas de prueba
# ----------------------------------------------------------------------
# Imprimen MENSAJE con PUTS: 3 instrucciones (LEA, PUTS/TRAP x22, HALT).
LC3_PUTS = """
        .ORIG x3000
        LEA R0, MSG
        PUTS
        HALT
MSG     .STRINGZ "{mensaje}"
        .END
"""

NATIVO_PUTS = """
.ORIG x3000
    LEA R0, MSG
    TRAP x22
    HALT
MSG:
    .STRINGZ "{mensaje}"
.END
"""

# Imprimen MENSAJE carácter por carácter. Con un mensaje de n caracteres ejecutan
# 1 (LEA) + 5n (carga, BRz, OUT, ADD, BR) + 2 (carga y BRz del terminador) + 1 (HALT) = 5n + 4.
LC3_LAZO = """
        .ORIG x3000
        LEA R1, MSG
LAZO    LDR R0, R1, #0
        BRz FIN
        OUT
        ADD R1, R1, #1
        BR LAZO
FIN     HALT
MSG     .STRINGZ "{mensaje}"
        .END
"""

NATIVO_LAZO = """
.ORIG x3000
    LEA R1, MSG
LAZO:
    LDBL R0, R1, #0
    BRz FIN
    TRAP x21
    ADD R1, R1, #1
    BR LAZO
FIN:
    HALT
MSG:
    .STRINGZ "{mensaje}"
.END
"""

# Imprimen MENSAJE y después fallan: LC-3 con RTI (instrucción privilegiada), la ISA nativa con
# un vector TRAP que no existe en ella.
LC3_FALLA = """
        .ORIG x3000
        LEA R0, MSG
        PUTS
        RTI
MSG     .STRINGZ "{mensaje}"
        .END
"""

NATIVO_FALLA = """
.ORIG x3000
    LEA R0, MSG
    TRAP x22
    TRAP x23
MSG:
    .STRINGZ "{mensaje}"
.END
"""

# Imprimen MENSAJE y quedan en un bucle sin fin.
LC3_SIN_FIN = """
        .ORIG x3000
        LEA R0, MSG
        PUTS
BUCLE   BR BUCLE
MSG     .STRINGZ "{mensaje}"
        .END
"""

NATIVO_SIN_FIN = """
.ORIG x3000
    LEA R0, MSG
    TRAP x22
BUCLE:
    BR BUCLE
MSG:
    .STRINGZ "{mensaje}"
.END
"""

# No imprimen nada.
LC3_VACIO = """
        .ORIG x3000
        HALT
        .END
"""

NATIVO_VACIO = """
.ORIG x3000
    HALT
.END
"""

# Leen un carácter y lo repiten (eco): 3 instrucciones.
LC3_ECO = """
        .ORIG x3000
        GETC
        OUT
        HALT
        .END
"""

NATIVO_ECO = """
.ORIG x3000
    TRAP x20
    TRAP x21
    HALT
.END
"""

# Módulo para el constructor de N1 (sin .ORIG ni .END).
MODULO_NATIVO = """
    LEA R0, MSG
    TRAP x22
    HALT
MSG:
    .STRINGZ "OK: 42"
"""

LIMITE = 10_000


def lc3(plantilla, mensaje="OK: 42"):
    return construir_lc3(plantilla.format(mensaje=mensaje))


def nativo(plantilla, mensaje="OK: 42"):
    return ensamblar_nativo(plantilla.format(mensaje=mensaje))


def ejecucion(arquitectura, salida, estado=Estado.HALTED, instrucciones=10, **campos):
    """Ejecucion fabricada a mano, para probar comparar() sin simuladores."""
    unidad = "palabra" if arquitectura == ARQUITECTURA_LC3 else "byte"
    return Ejecucion(arquitectura=arquitectura, estado=estado, salida=salida,
                     instrucciones=instrucciones, max_instrucciones=LIMITE, pc=None,
                     unidad_pc=unidad, **campos)


# ======================================================================
# 1. Programas equivalentes
# ======================================================================
class EquivalentesTest(unittest.TestCase):

    def test_ok_42_coinciden(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_PUTS), max_instrucciones=LIMITE)
        self.assertIsInstance(c, Comparacion)
        self.assertTrue(c.coinciden)
        self.assertEqual(c.motivos, ())
        self.assertEqual(c.lc3.salida, b"OK: 42")
        self.assertEqual(c.nativa.salida, b"OK: 42")
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertTrue(c.salidas_iguales)
        self.assertIsNone(c.primera_diferencia)
        self.assertIsNone(c.byte_lc3)
        self.assertIsNone(c.byte_nativo)
        self.assertEqual((c.longitud_lc3, c.longitud_nativa), (6, 6))

    def test_ok_42_con_lazo_coinciden(self):
        c = ejecutar_y_comparar(lc3(LC3_LAZO), nativo(NATIVO_LAZO), max_instrucciones=LIMITE)
        self.assertTrue(c.coinciden)
        self.assertEqual(c.lc3.salida, b"OK: 42")

    def test_acepta_build_outcome_e_imagen_de_n1(self):
        resultado_build = build(LC3_PUTS.format(mensaje="OK: 42"))
        imagen = construir([Modulo("principal", MODULO_NATIVO)])
        c = ejecutar_y_comparar(resultado_build, imagen, max_instrucciones=LIMITE)
        self.assertTrue(c.coinciden)
        self.assertEqual(c.nativa.salida, b"OK: 42")

    def test_construir_devuelve_los_tipos_de_cada_simulador(self):
        self.assertIsInstance(lc3(LC3_PUTS), LinkedImage)
        self.assertIsInstance(nativo(NATIVO_PUTS), LoadedProgram)

    def test_estado_final_y_pc(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_PUTS), max_instrucciones=LIMITE)
        # Después de HALT el PC apunta a la instrucción siguiente.
        self.assertEqual((c.lc3.pc, c.lc3.unidad_pc), (0x3003, "palabra"))
        self.assertEqual((c.nativa.pc, c.nativa.unidad_pc), (0x3006, "byte"))
        self.assertIsNone(c.lc3.error_tipo)
        self.assertIsNone(c.nativa.excepcion)


# ======================================================================
# 2 y 3. Salidas distintas
# ======================================================================
class SalidasDistintasTest(unittest.TestCase):

    def test_caracter_distinto(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_PUTS, "OK: 43"),
                                max_instrucciones=LIMITE)
        self.assertFalse(c.coinciden)
        self.assertTrue(c.lc3.ok and c.nativa.ok)       # las dos terminan: difiere la salida
        self.assertEqual(c.primera_diferencia, 5)
        self.assertEqual((c.byte_lc3, c.byte_nativo), (ord("2"), ord("3")))
        self.assertEqual(c.motivos, ("las salidas difieren desde el byte 5",))

    def test_primer_byte_distinto(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_PUTS, "ok: 42"),
                                max_instrucciones=LIMITE)
        self.assertEqual(c.primera_diferencia, 0)
        self.assertEqual((c.byte_lc3, c.byte_nativo), (ord("O"), ord("o")))

    def test_salida_nativa_mas_larga(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_PUTS, "OK: 420"),
                                max_instrucciones=LIMITE)
        self.assertFalse(c.coinciden)
        self.assertEqual((c.longitud_lc3, c.longitud_nativa), (6, 7))
        self.assertEqual(c.primera_diferencia, 6)
        self.assertIsNone(c.byte_lc3)
        self.assertEqual(c.byte_nativo, ord("0"))

    def test_salida_lc3_mas_larga(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS, "OK: 42!"), nativo(NATIVO_PUTS),
                                max_instrucciones=LIMITE)
        self.assertEqual((c.longitud_lc3, c.longitud_nativa), (7, 6))
        self.assertEqual(c.primera_diferencia, 6)
        self.assertEqual(c.byte_lc3, ord("!"))
        self.assertIsNone(c.byte_nativo)

    def test_no_se_normalizan_espacios_ni_saltos(self):
        casos = [(b"OK\r\n", b"OK\n", 2), (b"OK ", b"OK", 2), (b"OK\t", b"OK ", 2),
                 (b"ok", b"OK", 0), (b"\x00", b"", 0)]
        for salida_lc3, salida_nativa, posicion in casos:
            with self.subTest(lc3=salida_lc3, nativa=salida_nativa):
                c = comparar(ejecucion(ARQUITECTURA_LC3, salida_lc3),
                             ejecucion(ARQUITECTURA_NATIVA, salida_nativa))
                self.assertFalse(c.coinciden)
                self.assertEqual(c.primera_diferencia, posicion)

    def test_bytes_altos_se_comparan_sin_perdida(self):
        c = comparar(ejecucion(ARQUITECTURA_LC3, b"\xff\x80"),
                     ejecucion(ARQUITECTURA_NATIVA, b"\xff\x81"))
        self.assertEqual(c.primera_diferencia, 1)
        self.assertEqual((c.byte_lc3, c.byte_nativo), (0x80, 0x81))


# ======================================================================
# 4, 5 y 7. Una ejecución no termina bien
# ======================================================================
class TerminacionTest(unittest.TestCase):

    def test_nativa_falla_con_la_misma_salida(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_FALLA), max_instrucciones=LIMITE)
        self.assertTrue(c.salidas_iguales)              # misma salida...
        self.assertFalse(c.coinciden)                   # ...pero no son equivalentes
        self.assertIs(c.lc3.estado, Estado.HALTED)
        self.assertIs(c.nativa.estado, Estado.ERROR)
        self.assertFalse(c.nativa.ok)
        self.assertEqual(c.nativa.error_tipo, "UnknownTrapError")
        self.assertIn("x23", c.nativa.error_mensaje)
        self.assertEqual(c.nativa.salida, b"OK: 42")    # la salida previa al error se conserva
        self.assertEqual(c.nativa.instrucciones, 2)     # la instrucción que falla no cuenta
        self.assertEqual(c.nativa.pc, 0x3004)           # PC en la instrucción que falló
        self.assertEqual(c.motivos, ("nativa no terminó con HALT (ERROR)",))

    def test_lc3_falla_con_la_misma_salida(self):
        c = ejecutar_y_comparar(lc3(LC3_FALLA), nativo(NATIVO_PUTS), max_instrucciones=LIMITE)
        self.assertTrue(c.salidas_iguales)
        self.assertFalse(c.coinciden)
        self.assertIs(c.lc3.estado, Estado.ERROR)
        self.assertEqual(c.lc3.error_tipo, "PrivilegeViolationError")
        self.assertEqual(c.lc3.instrucciones, 2)
        self.assertEqual(c.lc3.pc, 0x3002)

    def test_las_dos_fallan_igual_no_es_equivalencia(self):
        c = ejecutar_y_comparar(lc3(LC3_FALLA), nativo(NATIVO_FALLA), max_instrucciones=LIMITE)
        self.assertTrue(c.salidas_iguales)
        self.assertFalse(c.coinciden)
        self.assertEqual(len(c.motivos), 2)
        self.assertIsNone(c.diferencia_porcentual)

    def test_limite_de_instrucciones_no_es_exito(self):
        c = ejecutar_y_comparar(lc3(LC3_SIN_FIN), nativo(NATIVO_PUTS), max_instrucciones=50)
        self.assertIs(c.lc3.estado, Estado.LIMITE_INSTRUCCIONES)
        self.assertFalse(c.lc3.ok)
        self.assertEqual(c.lc3.instrucciones, 50)       # exactamente el límite
        self.assertEqual(c.lc3.max_instrucciones, 50)
        self.assertIsNone(c.lc3.error_tipo)
        self.assertTrue(c.salidas_iguales)
        self.assertFalse(c.coinciden)
        self.assertIsNone(c.diferencia_porcentual)
        self.assertIn("contadores parciales", c.informe())

    def test_limite_en_la_isa_nativa(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_SIN_FIN), max_instrucciones=50)
        self.assertIs(c.nativa.estado, Estado.LIMITE_INSTRUCCIONES)
        self.assertEqual(c.nativa.instrucciones, 50)
        self.assertFalse(c.coinciden)

    def test_las_dos_en_el_limite_no_es_equivalencia(self):
        c = ejecutar_y_comparar(lc3(LC3_SIN_FIN), nativo(NATIVO_SIN_FIN), max_instrucciones=40)
        self.assertTrue(c.salidas_iguales)
        self.assertFalse(c.coinciden)

    def test_limite_justo_en_las_dos_arquitecturas(self):
        # Con 3 instrucciones y límite 3, las dos terminan; con límite 2, ninguna.
        justo = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_PUTS), max_instrucciones=3)
        self.assertTrue(justo.coinciden)
        corto = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_PUTS), max_instrucciones=2)
        self.assertIs(corto.lc3.estado, Estado.LIMITE_INSTRUCCIONES)
        self.assertIs(corto.nativa.estado, Estado.LIMITE_INSTRUCCIONES)
        self.assertEqual((corto.lc3.instrucciones, corto.nativa.instrucciones), (2, 2))

    def test_excepcion_del_simulador_nativo(self):
        with mock.patch("benchmark_nativo.arnes.run_program",
                        side_effect=RuntimeError("falla interna")):
            c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_PUTS), max_instrucciones=LIMITE)
        self.assertIs(c.nativa.estado, Estado.EXCEPCION)
        self.assertFalse(c.nativa.ok)
        self.assertIsInstance(c.nativa.excepcion, RuntimeError)
        self.assertEqual((c.nativa.error_tipo, c.nativa.error_mensaje),
                         ("RuntimeError", "falla interna"))
        self.assertIsNone(c.nativa.instrucciones)
        self.assertFalse(c.coinciden)
        self.assertIsNone(c.diferencia_instrucciones)
        self.assertIn("no disponible", c.informe())

    def test_excepcion_del_simulador_lc3(self):
        with mock.patch.object(LC3CPU, "run", side_effect=RuntimeError("falla interna")):
            e = ejecutar_lc3(lc3(LC3_PUTS), max_instrucciones=LIMITE)
        self.assertIs(e.estado, Estado.EXCEPCION)
        self.assertFalse(e.ok)
        self.assertEqual(e.error_tipo, "RuntimeError")
        self.assertEqual(e.instrucciones, 0)            # la CPU existe: su contador se conserva
        self.assertEqual(e.salida, b"")

    def test_entrada_agotada_en_lc3(self):
        e = ejecutar_lc3(construir_lc3(LC3_ECO), entrada="", max_instrucciones=LIMITE)
        self.assertIs(e.estado, Estado.ENTRADA_AGOTADA)
        self.assertFalse(e.ok)
        self.assertEqual(e.error_tipo, "InputExhaustedError")
        self.assertEqual(e.instrucciones, 0)


# ======================================================================
# 6. Contadores de instrucciones
# ======================================================================
class ContadoresTest(unittest.TestCase):

    def test_contadores_con_puts(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_PUTS), max_instrucciones=LIMITE)
        self.assertEqual((c.lc3.instrucciones, c.nativa.instrucciones), (3, 3))
        self.assertEqual(c.diferencia_instrucciones, 0)
        self.assertEqual(c.diferencia_absoluta, 0)
        self.assertEqual(c.diferencia_porcentual, 0.0)

    def test_contadores_con_lazo(self):
        c = ejecutar_y_comparar(lc3(LC3_LAZO), nativo(NATIVO_LAZO), max_instrucciones=LIMITE)
        esperado = 5 * len("OK: 42") + 4                   # 34
        self.assertEqual((c.lc3.instrucciones, c.nativa.instrucciones), (esperado, esperado))

    def test_contadores_son_los_de_cada_simulador(self):
        c = ejecutar_y_comparar(lc3(LC3_LAZO), nativo(NATIVO_LAZO), max_instrucciones=LIMITE)
        self.assertEqual(c.lc3.instrucciones, c.lc3.resultado.instruction_count)
        self.assertEqual(c.nativa.instrucciones, c.nativa.resultado.instruction_count)
        self.assertEqual(c.lc3.resultado.instruction_counts["LDR"], 7)
        self.assertEqual(c.lc3.resultado.trap_counts[0x21], 6)

    def test_diferencia_absoluta_y_porcentual(self):
        # Misma salida con 3 instrucciones (LC-3) y con 34 (nativa).
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_LAZO), max_instrucciones=LIMITE)
        self.assertTrue(c.coinciden)
        self.assertEqual(c.diferencia_instrucciones, 31)
        self.assertEqual(c.diferencia_absoluta, 31)
        self.assertAlmostEqual(c.diferencia_porcentual, 31 / 3 * 100)
        # Al revés, la diferencia es negativa y la absoluta no cambia.
        r = ejecutar_y_comparar(lc3(LC3_LAZO), nativo(NATIVO_PUTS), max_instrucciones=LIMITE)
        self.assertEqual(r.diferencia_instrucciones, -31)
        self.assertEqual(r.diferencia_absoluta, 31)
        self.assertAlmostEqual(r.diferencia_porcentual, -31 / 34 * 100)

    def test_sin_porcentaje_si_las_salidas_difieren(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_LAZO, "OK: 43"),
                                max_instrucciones=LIMITE)
        self.assertEqual(c.diferencia_absoluta, 31)
        self.assertIsNone(c.diferencia_porcentual)

    def test_sin_porcentaje_con_cero_instrucciones_lc3(self):
        c = comparar(ejecucion(ARQUITECTURA_LC3, b"", instrucciones=0),
                     ejecucion(ARQUITECTURA_NATIVA, b"", instrucciones=1))
        self.assertTrue(c.coinciden)
        self.assertIsNone(c.diferencia_porcentual)


# ======================================================================
# 8. Salida vacía
# ======================================================================
class SalidaVaciaTest(unittest.TestCase):

    def test_dos_salidas_vacias_coinciden(self):
        c = ejecutar_y_comparar(construir_lc3(LC3_VACIO), ensamblar_nativo(NATIVO_VACIO),
                                max_instrucciones=LIMITE)
        self.assertTrue(c.coinciden)
        self.assertEqual((c.lc3.salida, c.nativa.salida), (b"", b""))
        self.assertEqual((c.longitud_lc3, c.longitud_nativa), (0, 0))
        self.assertIsNone(c.primera_diferencia)
        self.assertEqual((c.lc3.instrucciones, c.nativa.instrucciones), (1, 1))

    def test_vacia_contra_no_vacia(self):
        c = ejecutar_y_comparar(construir_lc3(LC3_VACIO), nativo(NATIVO_PUTS),
                                max_instrucciones=LIMITE)
        self.assertFalse(c.coinciden)
        self.assertEqual(c.primera_diferencia, 0)
        self.assertIsNone(c.byte_lc3)
        self.assertEqual(c.byte_nativo, ord("O"))


# ======================================================================
# Entrada
# ======================================================================
class EntradaTest(unittest.TestCase):

    def test_misma_entrada_para_las_dos(self):
        c = ejecutar_y_comparar(construir_lc3(LC3_ECO), ensamblar_nativo(NATIVO_ECO),
                                entrada_lc3="A", max_instrucciones=LIMITE)
        self.assertTrue(c.coinciden)
        self.assertEqual(c.lc3.salida, b"A")

    def test_entradas_separadas(self):
        c = ejecutar_y_comparar(construir_lc3(LC3_ECO), ensamblar_nativo(NATIVO_ECO),
                                entrada_lc3="A", entrada_nativa="B", max_instrucciones=LIMITE)
        self.assertFalse(c.coinciden)
        self.assertEqual((c.byte_lc3, c.byte_nativo), (ord("A"), ord("B")))

    def test_entrada_en_bytes(self):
        e = ejecutar_nativo(ensamblar_nativo(NATIVO_ECO), entrada=b"\xe9",
                            max_instrucciones=LIMITE)
        self.assertEqual(e.salida, b"\xe9")

    def test_eof_nativo_contra_entrada_agotada_lc3(self):
        # Sin entrada: LC-3 se detiene (ENTRADA_AGOTADA); la nativa recibe EOF = xFFFF y
        # escribe su byte bajo, xFF. El arnés no lo considera equivalente.
        c = ejecutar_y_comparar(construir_lc3(LC3_ECO), ensamblar_nativo(NATIVO_ECO),
                                max_instrucciones=LIMITE)
        self.assertIs(c.lc3.estado, Estado.ENTRADA_AGOTADA)
        self.assertIs(c.nativa.estado, Estado.HALTED)
        self.assertEqual(c.nativa.salida, b"\xff")
        self.assertFalse(c.coinciden)

    def test_rechaza_caracteres_de_mas_de_8_bits(self):
        with self.assertRaises(ValueError):
            ejecutar_lc3(construir_lc3(LC3_ECO), entrada="€")
        with self.assertRaises(ValueError):
            ejecutar_nativo(ensamblar_nativo(NATIVO_ECO), entrada="€")


# ======================================================================
# Errores de uso y de construcción
# ======================================================================
class UsoTest(unittest.TestCase):

    def test_limite_invalido(self):
        for valor, error in ((0, ValueError), (-1, ValueError), (True, TypeError),
                             (1.5, TypeError)):
            with self.subTest(valor=valor):
                with self.assertRaises(error):
                    ejecutar_lc3(lc3(LC3_PUTS), max_instrucciones=valor)
                with self.assertRaises(error):
                    ejecutar_nativo(nativo(NATIVO_PUTS), max_instrucciones=valor)

    def test_tipos_de_programa(self):
        with self.assertRaises(TypeError):
            ejecutar_lc3(nativo(NATIVO_PUTS))
        with self.assertRaises(TypeError):
            ejecutar_nativo(lc3(LC3_PUTS))
        with self.assertRaises(TypeError):
            ejecutar_nativo(b"\x00\x30")

    def test_build_outcome_fallido(self):
        fallido = build("        .ORIG x3000\n        NOEXISTE R1\n        .END\n")
        self.assertFalse(fallido.ok)
        with self.assertRaises(ValueError):
            ejecutar_lc3(fallido)

    def test_errores_de_construccion(self):
        with self.assertRaises(ErrorDeConstruccion) as caso:
            construir_lc3("        .ORIG x3000\n        NOEXISTE R1\n        .END\n")
        self.assertEqual(caso.exception.arquitectura, ARQUITECTURA_LC3)
        self.assertTrue(caso.exception.diagnosticos)
        with self.assertRaises(ErrorDeConstruccion) as caso:
            ensamblar_nativo(".ORIG x3000\n    NOEXISTE R1\n.END\n")
        self.assertEqual(caso.exception.arquitectura, ARQUITECTURA_NATIVA)
        self.assertTrue(caso.exception.diagnosticos)

    def test_comparar_exige_el_orden(self):
        a = ejecucion(ARQUITECTURA_LC3, b"")
        b = ejecucion(ARQUITECTURA_NATIVA, b"")
        with self.assertRaises(ValueError):
            comparar(b, a)
        with self.assertRaises(TypeError):
            comparar(a, None)

    def test_invariantes_de_ejecucion(self):
        with self.assertRaises(ValueError):
            ejecucion(ARQUITECTURA_LC3, b"", estado=Estado.EXCEPCION, error_tipo="X")
        with self.assertRaises(ValueError):
            ejecucion(ARQUITECTURA_LC3, b"", estado=Estado.ERROR)
        with self.assertRaises(ValueError):
            ejecucion(ARQUITECTURA_LC3, b"", error_tipo="X")
        with self.assertRaises(TypeError):
            ejecucion(ARQUITECTURA_LC3, "texto")


# ======================================================================
# Informe
# ======================================================================
class InformeTest(unittest.TestCase):

    def test_informe_de_salidas_distintas(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_PUTS, "OK: 43"),
                                max_instrucciones=LIMITE)
        texto = c.informe()
        self.assertIn("NO COINCIDEN", texto)
        self.assertIn("Primera diferencia en el byte 5", texto)
        self.assertIn("x32 '2'", texto)
        self.assertIn("x33 '3'", texto)
        self.assertIn("LC-3 6 bytes, nativa 6 bytes", texto)
        self.assertIn("no tiempos ni ciclos", texto)
        self.assertNotIn("porcentual", texto)

    def test_informe_de_coincidencia(self):
        c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_LAZO), max_instrucciones=LIMITE)
        texto = c.informe()
        self.assertIn("COINCIDEN", texto)
        self.assertNotIn("NO COINCIDEN", texto)
        self.assertIn("idénticas byte por byte", texto)
        self.assertIn("+31", texto)
        self.assertIn("+1033.33 %", texto)

    def test_no_escribe_archivos(self):
        anterior = os.getcwd()
        with tempfile.TemporaryDirectory() as carpeta:
            os.chdir(carpeta)
            try:
                c = ejecutar_y_comparar(lc3(LC3_PUTS), nativo(NATIVO_PUTS),
                                        max_instrucciones=LIMITE)
                c.informe()
                self.assertEqual(os.listdir(carpeta), [])
            finally:
                os.chdir(anterior)


if __name__ == "__main__":
    unittest.main()
