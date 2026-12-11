"""
test_medicion.py - Pruebas de la infraestructura de medición (benchmark comparativo, E1).

Ejecutar desde la raíz del proyecto, sin generar __pycache__:

    python3 -B -m unittest benchmark_comparativo.test_medicion -v

Los valores esperados están calculados a mano en los comentarios de cada programa de
validacion_e1/. Además se compara el conteo de step() con los runners existentes:
lc3.simulator.runner.run_image y simulator.runner.run_program.
"""

import os
import unittest

from benchmark_comparativo.medicion import (
    MedicionError, VentanaLlamada, VentanaRangos, construir_lc3, construir_nativo,
    medir_lc3, medir_nativo,
)

AQUI = os.path.dirname(os.path.abspath(__file__))


def fuente(nombre):
    with open(os.path.join(AQUI, "validacion_e1", nombre), encoding="utf-8") as handle:
        return handle.read()


def runner_lc3(programa, max_pasos=2_000_000):
    from lc3.simulator.runner import run_image
    return run_image(programa.image, max_steps=max_pasos)


def runner_nativo(programa, max_pasos=2_000_000):
    from simulator.loader import LoadedProgram
    from simulator.runner import run_program
    return run_program(LoadedProgram(programa.origin, programa.data), max_steps=max_pasos)


# LDI y STI: operaciones con más de un acceso a memoria.
LC3_INDIRECTO = """
        .ORIG x3000
        LDI R1, PTR          ; 2 lecturas: R1 = M[M[PTR]] = 7
        ADD R1, R1, #1       ; R1 = 8
        STI R1, PTR          ; 1 lectura (puntero) + 1 escritura: VAL = 8
        LDI R2, PTR          ; 2 lecturas: R2 = 8 (confirma la escritura)
        HALT
PTR     .FILL VAL
VAL     .FILL #7
        .END
"""
NATIVO_INDIRECTO = """
.ORIG x3000
    LEA R3, PTR
    LDI R1, R3, #0
    ADD R1, R1, #1
    STI R1, R3, #0
    LDI R2, R3, #0
    HALT
PTR:
    .FILL VAL
VAL:
    .FILL #7
.END
"""
LC3_BUCLE_INFINITO = """
        .ORIG x3000
BUCLE   BRnzp BUCLE
        .END
"""
NATIVO_BUCLE_INFINITO = """
.ORIG x3000
BUCLE:
    BRnzp BUCLE
.END
"""
# xD000: opcode reservado en las dos ISA (LC-3 1101; nativa 0b11010).
LC3_ERROR = """
        .ORIG x3000
        ADD R0, R0, #1
        .FILL xD000
        .END
"""
NATIVO_ERROR = """
.ORIG x3000
    ADD R0, R0, #1
    .FILL xD000
.END
"""


class BasicoTest(unittest.TestCase):
    """Aritmética, BR no tomado, BR tomado hacia la siguiente, bucle, lectura, escritura, HALT."""

    def test_lc3(self):
        m = medir_lc3(fuente("lc3_basico.asm"))
        t = m.total
        self.assertEqual(m.estado, "HALTED")
        self.assertEqual(t.instrucciones, 17)
        self.assertEqual(dict(t.por_mnemonico),
                         {"AND": 2, "ADD": 7, "BR": 5, "LD": 1, "ST": 1, "TRAP": 1})
        self.assertEqual((t.saltos_br, t.saltos_br_tomados), (5, 3))
        self.assertEqual((t.lecturas_datos, t.escrituras_datos), (1, 1))
        self.assertEqual(dict(t.traps), {0x25: 1})
        self.assertEqual((m.registros[1], m.registros[2]), (5, 15))
        self.assertEqual(m.pc_inicial, 0x3000)

    def test_nativo(self):
        m = medir_nativo(fuente("nativo_basico.asm"))
        t = m.total
        self.assertEqual(m.estado, "HALTED")
        self.assertEqual(t.instrucciones, 18)
        self.assertEqual(dict(t.por_mnemonico),
                         {"AND": 2, "ADD": 7, "BR": 5, "LEA": 1, "LDW": 1, "STW": 1,
                          "HALT": 1})
        self.assertEqual((t.saltos_br, t.saltos_br_tomados), (5, 3))
        self.assertEqual((t.lecturas_datos, t.escrituras_datos), (1, 1))
        self.assertEqual(dict(t.traps), {})
        self.assertEqual((m.registros[1], m.registros[2]), (5, 15))
        self.assertEqual(m.pc_inicial, 0x3000)


class LlamadasTest(unittest.TestCase):
    """Subrutina, auxiliar fuera del rango y llamada directa del driver al auxiliar."""

    def comprobar(self, medir, programa, rutina, fin_rutina, aux, fin_aux, esperado):
        total, dentro_llamada, mnem_dentro, solo_rutina, rutina_y_aux = esperado
        m = medir(programa, VentanaLlamada(programa.direccion(rutina)))
        self.assertEqual(m.estado, "HALTED")
        self.assertEqual(m.registros[0], 10)
        self.assertEqual(m.total.instrucciones, total)
        self.assertEqual(m.llamadas, 1)
        self.assertEqual(m.dentro.instrucciones, dentro_llamada)
        self.assertEqual(m.fuera.instrucciones, total - dentro_llamada)
        self.assertEqual(dict(m.dentro.por_mnemonico), mnem_dentro)
        self.assertEqual((m.dentro.lecturas_datos, m.dentro.escrituras_datos), (1, 1))
        # dentro + fuera = total, mnemónico por mnemónico
        self.assertEqual(m.dentro.por_mnemonico + m.fuera.por_mnemonico, m.total.por_mnemonico)

        r = medir(programa, VentanaRangos(((programa.direccion(rutina),
                                            programa.direccion(fin_rutina)),)))
        self.assertEqual(r.dentro.instrucciones, solo_rutina)
        r2 = medir(programa, VentanaRangos((
            (programa.direccion(rutina), programa.direccion(fin_rutina)),
            (programa.direccion(aux), programa.direccion(fin_aux)))))
        self.assertEqual(r2.dentro.instrucciones, rutina_y_aux)

    def test_lc3(self):
        programa = construir_lc3(fuente("lc3_llamadas.asm"))
        self.comprobar(medir_lc3, programa, "RUTINA", "GUARDA_R7", "AUX", "FIN_AUX",
                       (14, 7, {"ADD": 2, "ST": 1, "JSR": 1, "LD": 1, "JMP": 2}, 5, 9))

    def test_nativo(self):
        programa = construir_nativo(fuente("nativo_llamadas.asm"))
        self.comprobar(medir_nativo, programa, "RUTINA", "GUARDA_R7", "AUX", "FIN_AUX",
                       (15, 8, {"ADD": 2, "LEA": 1, "STW": 1, "JSR": 1, "LDW": 1, "JMP": 2},
                        6, 10))

    def test_entrada_sin_llamada_es_error(self):
        # El driver llega a BUCLE sin JSR: la ventana por llamada no puede saber el retorno.
        programa = construir_lc3(LC3_BUCLE_INFINITO)
        with self.assertRaises(MedicionError):
            medir_lc3(programa, VentanaLlamada(programa.direccion("BUCLE")), max_pasos=5)


# Cierre de VentanaLlamada (C2). En todos, el driver es JSR RUTINA + HALT: el retorno
# esperado es la dirección del HALT del driver.
CIERRE = {
    "LC-3": {
        # RET a la dirección correcta: la ventana se cierra.
        "valido": """
        .ORIG x3000
        JSR RUTINA
        HALT
RUTINA  ADD R0, R0, #1
        RET
        .END
""",
        # RET a OTRO (no a la dirección que dejó el JSR), que termina en HALT.
        "retorno_incorrecto": """
        .ORIG x3000
        JSR RUTINA
        HALT
OTRO    HALT
RUTINA  ADD R0, R0, #1
        LEA R7, OTRO
        RET
        .END
""",
        # La rutina nunca vuelve: termina con su propio HALT.
        "sin_retorno": """
        .ORIG x3000
        JSR RUTINA
        HALT
RUTINA  ADD R0, R0, #1
        HALT
        .END
""",
        # Bucle infinito dentro de la rutina: LIMITE con la ventana abierta.
        "limite": """
        .ORIG x3000
        JSR RUTINA
        HALT
RUTINA  BRnzp RUTINA
        .END
""",
        # Opcode reservado dentro de la rutina: ERROR con la ventana abierta.
        "error": """
        .ORIG x3000
        JSR RUTINA
        HALT
RUTINA  ADD R0, R0, #1
        .FILL xD000
        .END
""",
    },
    "nativa": {
        "valido": """
.ORIG x3000
    JSR RUTINA
    HALT
RUTINA:
    ADD R0, R0, #1
    JMP R7
.END
""",
        "retorno_incorrecto": """
.ORIG x3000
    JSR RUTINA
    HALT
OTRO:
    HALT
RUTINA:
    ADD R0, R0, #1
    LEA R7, OTRO
    JMP R7
.END
""",
        "sin_retorno": """
.ORIG x3000
    JSR RUTINA
    HALT
RUTINA:
    ADD R0, R0, #1
    HALT
.END
""",
        "limite": """
.ORIG x3000
    JSR RUTINA
    HALT
RUTINA:
    BRnzp RUTINA
.END
""",
        "error": """
.ORIG x3000
    JSR RUTINA
    HALT
RUTINA:
    ADD R0, R0, #1
    .FILL xD000
.END
""",
    },
}
HERRAMIENTAS = {"LC-3": (construir_lc3, medir_lc3), "nativa": (construir_nativo, medir_nativo)}


class CierreVentanaTest(unittest.TestCase):
    """VentanaLlamada abierta al terminar en HALTED -> MedicionError; LIMITE y ERROR no."""

    def medir(self, isa, caso, ventana="llamada", max_pasos=2_000_000):
        construir, medir = HERRAMIENTAS[isa]
        programa = construir(CIERRE[isa][caso])
        rutina = programa.direccion("RUTINA")
        v = {"llamada": VentanaLlamada(rutina),
             "rangos": VentanaRangos(((rutina, rutina + 1),)),
             "ninguna": None}[ventana]
        return programa, medir(programa, v, max_pasos=max_pasos)

    def test_retorno_correcto_sin_error(self):
        for isa in HERRAMIENTAS:
            with self.subTest(isa=isa):
                _, m = self.medir(isa, "valido")
                self.assertEqual(m.estado, "HALTED")
                self.assertEqual(m.llamadas, 1)
                self.assertEqual((m.total.instrucciones, m.dentro.instrucciones,
                                  m.fuera.instrucciones), (4, 2, 2))
                self.assertEqual(m.registros[0], 1)

    def test_retorno_incorrecto_es_error(self):
        for isa in HERRAMIENTAS:
            with self.subTest(isa=isa):
                with self.assertRaisesRegex(MedicionError, "la ventana por llamada no se cerró"):
                    self.medir(isa, "retorno_incorrecto")

    def test_sin_retorno_es_error(self):
        for isa in HERRAMIENTAS:
            with self.subTest(isa=isa):
                with self.assertRaisesRegex(MedicionError, "la rutina no volvió al driver"):
                    self.medir(isa, "sin_retorno")

    def test_otras_ventanas_no_se_ven_afectadas(self):
        # La comprobación es solo de VentanaLlamada: los mismos programas, sin ventana o con
        # VentanaRangos, terminan en HALTED sin error.
        for isa in HERRAMIENTAS:
            for caso in ("retorno_incorrecto", "sin_retorno"):
                for ventana in ("rangos", "ninguna"):
                    with self.subTest(isa=isa, caso=caso, ventana=ventana):
                        _, m = self.medir(isa, caso, ventana)
                        self.assertEqual(m.estado, "HALTED")

    def test_limite_con_ventana_abierta_no_es_error(self):
        for isa in HERRAMIENTAS:
            with self.subTest(isa=isa):
                _, m = self.medir(isa, "limite", max_pasos=50)
                self.assertEqual(m.estado, "LIMITE")
                self.assertIsNone(m.error)
                self.assertEqual(m.llamadas, 1)
                self.assertEqual((m.total.instrucciones, m.dentro.instrucciones,
                                  m.fuera.instrucciones), (50, 49, 1))

    def test_error_con_ventana_abierta_no_es_error_de_cierre(self):
        for isa in HERRAMIENTAS:
            with self.subTest(isa=isa):
                programa, m = self.medir(isa, "error")
                self.assertEqual(m.estado, "ERROR")
                self.assertNotIn("no se cerró", m.error)
                self.assertEqual(m.llamadas, 1)
                self.assertEqual((m.total.instrucciones, m.dentro.instrucciones,
                                  m.fuera.instrucciones), (2, 1, 1))
                paso = 1 if isa == "LC-3" else 2
                self.assertEqual(m.pc_final, programa.direccion("RUTINA") + paso)


class IndirectoTest(unittest.TestCase):
    """LDI y STI: varias lecturas o lectura + escritura en una instrucción."""

    def test_lc3(self):
        m = medir_lc3(LC3_INDIRECTO)
        self.assertEqual(m.total.instrucciones, 5)
        self.assertEqual((m.total.lecturas_datos, m.total.escrituras_datos), (5, 1))
        self.assertEqual((m.registros[1], m.registros[2]), (8, 8))

    def test_nativo(self):
        m = medir_nativo(NATIVO_INDIRECTO)
        self.assertEqual(m.total.instrucciones, 6)
        self.assertEqual((m.total.lecturas_datos, m.total.escrituras_datos), (5, 1))
        self.assertEqual((m.registros[1], m.registros[2]), (8, 8))


class RunnersTest(unittest.TestCase):
    """El total de step() coincide con run_image y run_program (estado, conteo, registros, PC)."""

    def test_lc3(self):
        for texto, pasos in ((fuente("lc3_basico.asm"), 2_000_000),
                             (fuente("lc3_llamadas.asm"), 2_000_000),
                             (LC3_INDIRECTO, 2_000_000),
                             (LC3_BUCLE_INFINITO, 50),
                             (LC3_ERROR, 2_000_000)):
            programa = construir_lc3(texto)
            m = medir_lc3(programa, max_pasos=pasos)
            r = runner_lc3(programa, pasos)
            estados = {"HALTED": "HALTED", "STEP_LIMIT": "LIMITE", "ERROR": "ERROR"}
            self.assertEqual(m.estado, estados[r.stop_reason.name])
            self.assertEqual(m.total.instrucciones, r.instruction_count)
            self.assertEqual(m.registros, tuple(r.registers))
            self.assertEqual(m.pc_final, r.pc)
            self.assertEqual(dict(m.total.por_mnemonico), dict(r.instruction_counts))
            self.assertEqual(dict(m.total.traps), dict(r.trap_counts))

    def test_nativo(self):
        for texto, pasos in ((fuente("nativo_basico.asm"), 2_000_000),
                             (fuente("nativo_llamadas.asm"), 2_000_000),
                             (NATIVO_INDIRECTO, 2_000_000),
                             (NATIVO_BUCLE_INFINITO, 50),
                             (NATIVO_ERROR, 2_000_000)):
            programa = construir_nativo(texto)
            m = medir_nativo(programa, max_pasos=pasos)
            r = runner_nativo(programa, pasos)
            estados = {"HALTED": "HALTED", "INSTRUCTION_LIMIT": "LIMITE", "ERROR": "ERROR"}
            self.assertEqual(m.estado, estados[r.status.name])
            self.assertEqual(m.total.instrucciones, r.instruction_count)
            self.assertEqual(m.registros, tuple(r.registers))
            self.assertEqual(m.pc_final, r.pc)

    def test_halt_cuenta_igual(self):
        # HALT cuenta como una instrucción en las dos ISA.
        lc3 = medir_lc3(".ORIG x3000\nHALT\n.END\n")
        nat = medir_nativo(".ORIG x3000\nHALT\n.END\n")
        self.assertEqual((lc3.estado, lc3.total.instrucciones), ("HALTED", 1))
        self.assertEqual((nat.estado, nat.total.instrucciones), ("HALTED", 1))
        self.assertEqual(dict(lc3.total.por_mnemonico), {"TRAP": 1})
        self.assertEqual(dict(nat.total.por_mnemonico), {"HALT": 1})

    def test_limite_y_error(self):
        self.assertEqual(medir_lc3(LC3_BUCLE_INFINITO, max_pasos=50).total.instrucciones, 50)
        self.assertEqual(medir_nativo(NATIVO_BUCLE_INFINITO, max_pasos=50).estado, "LIMITE")
        e1, e2 = medir_lc3(LC3_ERROR), medir_nativo(NATIVO_ERROR)
        self.assertEqual((e1.estado, e1.total.instrucciones), ("ERROR", 1))
        self.assertEqual((e2.estado, e2.total.instrucciones), ("ERROR", 1))
        self.assertEqual((e1.pc_final, e2.pc_final), (0x3001, 0x3002))


if __name__ == "__main__":
    unittest.main()
