"""
test_construir.py - Pruebas del constructor de imágenes nativas (etapa N1).

Ejecutar desde la raíz del proyecto:

    python3 -B -m unittest benchmark_nativo.test_construir -v

Los módulos de prueba están escritos aquí mismo. La prueba de integración arma una imagen con
dos módulos: PRINCIPAL lee un dato del segundo módulo y llama a su rutina con .EXTERNAL,
.FILL, LDW y JSRR; la imagen fusionada se ejecuta en el simulador nativo real.
"""

import io
import os
import tempfile
import unittest

from assembler.assembler import assemble
from simulator.cpu import CPU
from simulator.loader import read_binary
from simulator.runner import RunStatus, run_program
from simulator.traps import ConsoleIO

from benchmark_nativo.construir import (
    MEMORIA, ConstruccionError, Modulo, PILA_PREDETERMINADA, ZonaPila, construir, dato, llamar,
    rutina,
)

TODOS = ("R0", "R1", "R2", "R3", "R4", "R5")

PRINCIPAL = """\
; Lee VALOR_BASE (dato de AUXILIAR), llama a DOBLE (rutina de AUXILIAR) y guarda el resultado.
.EXTERNAL DOBLE
.EXTERNAL VALOR_BASE
INICIO:
    LEA R1, P_PILA
    LDW R6, R1, #0          ; R6 = tope de la pila
    LEA R1, P_VALOR
    LDW R1, R1, #0          ; R1 = dirección de VALOR_BASE (dato externo)
    LDW R0, R1, #0          ; R0 = 21
    LEA R2, P_DOBLE
    LDW R2, R2, #0          ; R2 = dirección de DOBLE (rutina externa)
    JSRR R2                 ; R0 = 42
    LEA R1, RESULTADO
    STW R0, R1, #0
    HALT
P_PILA:
    .FILL xFE00
P_VALOR:
    .FILL VALOR_BASE
P_DOBLE:
    .FILL DOBLE
RESULTADO:
    .FILL #0
"""

AUXILIAR = """\
; DOBLE: R0 = 2 * R0. Usa la pila para guardar R1 (lo preserva).
DOBLE:
    ADD R6, R6, #-2
    STW R1, R6, #0
    ADD R1, R0, #0
    ADD R0, R0, R1
    LDW R1, R6, #0
    ADD R6, R6, #2
    JMP R7
VALOR_BASE:
    .FILL #21
"""

EXPORTA_AUXILIAR = {
    "DOBLE": rutina("DOBLE", preserva=("R1", "R2", "R3", "R4", "R5"), destruye=("R0",)),
    "VALOR_BASE": dato("VALOR_BASE"),
}


def principal(**cambios):
    return Modulo("principal", cambios.pop("fuente", PRINCIPAL), cambios.pop("exporta", {}),
                  **cambios)


def auxiliar(**cambios):
    return Modulo("auxiliar", cambios.pop("fuente", AUXILIAR),
                  cambios.pop("exporta", EXPORTA_AUXILIAR), **cambios)


def ejecutar(imagen, max_pasos=10_000):
    salida = io.StringIO()
    cpu = CPU(io=ConsoleIO(io.StringIO(""), salida))
    cpu.load_program(imagen.datos, imagen.origen)
    cpu.run(max_pasos)
    return cpu, salida.getvalue()


def una_rutina(nombre, fuente, preserva=TODOS[1:], destruye=("R0",), **cambios):
    return Modulo(nombre, fuente, {nombre.upper(): rutina(nombre.upper(), preserva, destruye)},
                  **cambios)


class IntegracionTest(unittest.TestCase):
    """Dos módulos reales, fusionados y ejecutados en el simulador."""

    def setUp(self):
        self.imagen = construir([principal(), auxiliar()])

    def test_la_imagen_fusionada_calcula_el_resultado(self):
        cpu, salida = ejecutar(self.imagen)
        self.assertTrue(cpu.halted)
        self.assertEqual(salida, "")
        resultado = self.imagen.direccion("principal", "RESULTADO")
        self.assertEqual(cpu.memory.read_word(resultado), 42)
        self.assertEqual(cpu.registers.read(6), 0xFE00)            # R6 volvió al tope

    def test_run_program_y_el_archivo_bin(self):
        resultado = run_program(self.imagen.programa(), max_steps=10_000)
        self.assertIs(resultado.status, RunStatus.HALTED)
        self.assertEqual(resultado.registers[0], 42)
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = os.path.join(carpeta, "imagen.bin")
            self.imagen.escribir_bin(ruta)
            leido = read_binary(ruta)
        self.assertEqual((leido.origin, leido.data), (self.imagen.origen, self.imagen.datos))
        self.assertEqual(run_program(leido, max_steps=10_000), resultado)

    def test_los_externos_apuntan_al_otro_modulo(self):
        aux = self.imagen.modulo("auxiliar")
        pri = self.imagen.modulo("principal")
        self.assertEqual(dict(pri.externos), {"DOBLE": aux.simbolos["DOBLE"],
                                              "VALOR_BASE": aux.simbolos["VALOR_BASE"]})
        self.assertEqual(dict(self.imagen.exportados), dict(pri.externos))
        cpu, _ = ejecutar(self.imagen)
        self.assertEqual(cpu.memory.read_word(self.imagen.direccion("principal", "P_DOBLE")),
                         aux.simbolos["DOBLE"])

    def test_llamar_comprueba_la_abi(self):
        r = llamar(self.imagen, "DOBLE", {0: 5, 1: 0x1234, 5: 0x5555})
        self.assertEqual(r.problemas, ())
        self.assertEqual(r.salida[0], 10)
        self.assertEqual(r.salida[1], 0x1234)
        self.assertEqual(r.salida[6], PILA_PREDETERMINADA.tope)
        self.assertEqual(r.r6_minimo, PILA_PREDETERMINADA.tope - 2)


class UbicacionTest(unittest.TestCase):

    def test_tamanos_reales_y_origenes_pares(self):
        texto = Modulo("texto", 'MSG:\n    .STRINGZ "AB"\n', {"MSG": dato("MSG")})   # 3 bytes
        imagen = construir([principal(), texto, auxiliar()])
        pri, tex, aux = imagen.modulos
        self.assertEqual(pri.origen, 0x3000)
        self.assertEqual(tex.origen, pri.fin + pri.fin % 2)
        self.assertEqual(tex.fin - tex.origen, 3)
        self.assertEqual(aux.origen, tex.fin + 1)                    # el siguiente par
        self.assertEqual(imagen.datos[tex.fin - imagen.origen], 0)   # hueco de alineación
        for m in imagen.modulos:
            self.assertEqual(m.origen % 2, 0)

    def test_la_fusion_tiene_un_solo_origen(self):
        imagen = construir([principal(), auxiliar()])
        self.assertEqual(len(imagen.datos), imagen.fin - imagen.origen)
        self.assertEqual(imagen.binario(), imagen.origen.to_bytes(2, "little") + imagen.datos)
        for m in imagen.modulos:
            fuente = {"principal": PRINCIPAL, "auxiliar": AUXILIAR}[m.nombre]
            solo = assemble(f".ORIG x{m.origen:04X}\n{fuente}", dict(m.externos))
            self.assertEqual(solo.data, m.datos)
            self.assertEqual(imagen.datos[m.origen - imagen.origen:m.fin - imagen.origen], m.datos)

    def test_origen_fijo(self):
        imagen = construir([principal(), auxiliar(origen=0x4000)])
        self.assertEqual(imagen.modulo("auxiliar").origen, 0x4000)
        cpu, _ = ejecutar(imagen)
        self.assertEqual(cpu.memory.read_word(imagen.direccion("principal", "RESULTADO")), 42)

    def test_las_etiquetas_locales_no_chocan(self):
        # Los dos módulos definen FIN: cada uno se ensambla por separado.
        a = una_rutina("uno", "UNO:\n    BR FIN\nFIN:\n    JMP R7\n")
        b = una_rutina("dos", "DOS:\n    BR FIN\nFIN:\n    JMP R7\n")
        imagen = construir([a, b])
        self.assertNotEqual(imagen.direccion("uno", "FIN"), imagen.direccion("dos", "FIN"))


class RechazosTest(unittest.TestCase):

    def assertRechaza(self, modulos, fragmento, **opciones):
        with self.assertRaises(ConstruccionError) as error:
            construir(modulos, **opciones)
        self.assertTrue(any(fragmento in p for p in error.exception.problemas),
                        error.exception.problemas)

    def test_orig_y_end_en_el_fuente(self):
        self.assertRechaza([principal(fuente=".ORIG x3000\n" + PRINCIPAL), auxiliar()],
                           "principal:1: un módulo no lleva .ORIG")
        self.assertRechaza([principal(), auxiliar(fuente=AUXILIAR + ".END\n")],
                           "no lleva .END")

    def test_lineas_del_fuente_del_modulo_en_los_errores(self):
        self.assertRechaza([principal(), auxiliar(fuente="DOBLE:\n    ADD R0, R0\n")],
                           "auxiliar:2:")

    def test_nombres_y_exportaciones(self):
        self.assertRechaza([principal(), auxiliar(), auxiliar()], "repetido")
        otro = Modulo("otro", "X1:\n    JMP R7\n", {"DOBLE": rutina("X1", TODOS[1:], ("R0",))})
        self.assertRechaza([principal(), auxiliar(), otro], "nombre global 'DOBLE'")
        falta = {"DOBLE": rutina("NO_EXISTE", TODOS[1:], ("R0",)),
                 "VALOR_BASE": dato("VALOR_BASE")}
        self.assertRechaza([principal(), auxiliar(exporta=falta)], "no existe en el módulo")

    def test_externo_sin_exportar_y_autoimportado(self):
        solo_dato = {"VALOR_BASE": dato("VALOR_BASE")}
        self.assertRechaza([principal(), auxiliar(exporta=solo_dato)],
                           ".EXTERNAL DOBLE no lo exporta ningún módulo")
        # Exporta la etiqueta Y con el nombre global DATO_Y y a la vez lo importa.
        propio = Modulo("propio", ".EXTERNAL DATO_Y\nX:\n    JMP R7\nY:\n    .FILL DATO_Y\n",
                        {"DATO_Y": dato("Y")})
        self.assertRechaza([propio], "propio: importa DATO_Y, que exporta él mismo")

    def test_declaracion_de_la_abi(self):
        incompleta = {"DOBLE": rutina("DOBLE", ("R1",), ("R0",)), "VALOR_BASE": dato("VALOR_BASE")}
        self.assertRechaza([principal(), auxiliar(exporta=incompleta)], "falta declarar")
        doble = {"DOBLE": rutina("DOBLE", TODOS, ("R0",)), "VALOR_BASE": dato("VALOR_BASE")}
        self.assertRechaza([principal(), auxiliar(exporta=doble)], "dos veces")
        con_r6 = {"DOBLE": rutina("DOBLE", TODOS[1:] + ("R6",), ("R0",)),
                  "VALOR_BASE": dato("VALOR_BASE")}
        self.assertRechaza([principal(), auxiliar(exporta=con_r6)], "R6 y R7 los fija la ABI")

    def test_origenes_invalidos_y_solapamientos(self):
        self.assertRechaza([principal(), auxiliar(origen=0x4001)], "origen fijo inválido")
        self.assertRechaza([principal(), auxiliar(origen=0x3002)], "se solapa con")
        self.assertRechaza([principal(origen=0x5000), auxiliar(origen=0x4000)],
                           "dirección más baja")
        self.assertRechaza([principal()], "origen inválido x3001", origen=0x3001)

    def test_fuera_de_los_64_kib(self):
        fuera = ZonaPila(0x1000, 0x2000)
        # La primera pasada del ensamblador rechaza un módulo que no entra.
        chico = Modulo("chico", "A:\n    HALT\n", {})
        grande = Modulo("grande", "ZONA:\n    .BLKW #200\n", {})
        self.assertRechaza([chico, grande], "grande:2: desbordamiento de memoria", origen=0xFF00,
                           pila=fuera)
        # Un módulo que termina justo en x10000 es válido; el siguiente ya no tiene lugar.
        hasta_el_final = Modulo("final", "Z:\n    .BLKW #128\n", {})
        imagen = construir([chico, hasta_el_final], origen=0xFEFE, pila=fuera)
        self.assertEqual(imagen.fin, MEMORIA)
        self.assertRechaza([chico, hasta_el_final, Modulo("otro", "Y:\n    HALT\n", {})],
                           "otro: no queda lugar", origen=0xFEFE, pila=fuera)
        self.assertEqual(MEMORIA, 0x10000)

    def test_solapamiento_con_la_pila(self):
        self.assertRechaza([principal(), auxiliar()], "zona de pila",
                           pila=ZonaPila(0x3010, 0x3100))

    def test_jsr_fuera_de_alcance(self):
        llamador = Modulo("llamador", ".EXTERNAL LEJOS\nX:\n    JSR LEJOS\n    HALT\n")
        lejos = una_rutina("lejos", "LEJOS:\n    JMP R7\n", origen=0x9000)
        self.assertRechaza([llamador, lejos], "llamador:")
        # Con .FILL + LDW + JSRR la misma llamada funciona.
        cerca = Modulo("llamador", ".EXTERNAL LEJOS\nX:\n    LEA R2, P\n    LDW R2, R2, #0\n"
                       "    JSRR R2\n    HALT\nP:\n    .FILL LEJOS\n")
        cpu, _ = ejecutar(construir([cerca, lejos]))
        self.assertTrue(cpu.halted)


class LlamarTest(unittest.TestCase):
    """llamar() detecta las violaciones de la ABI."""

    def imagen(self, fuente, preserva=TODOS[1:], destruye=("R0",)):
        return construir([una_rutina("r", fuente, preserva, destruye)])

    def test_r6_no_restaurado(self):
        r = llamar(self.imagen("R:\n    ADD R6, R6, #-2\n    JMP R7\n"), "R")
        self.assertTrue(any("R6 no se restauró" in p for p in r.problemas), r.problemas)

    def test_registro_preservado_que_cambia(self):
        r = llamar(self.imagen("R:\n    ADD R1, R1, #1\n    JMP R7\n"), "R", {1: 7})
        self.assertTrue(any("R1 se declara preservado" in p for p in r.problemas), r.problemas)

    def test_r7_perdido_por_una_llamada_interna(self):
        # Llama a una subrutina sin guardar R7: vuelve a la instrucción siguiente al JSR, no
        # al llamador, y termina en el HALT que sigue.
        fuente = "R:\n    JSR AUXR\n    HALT\nAUXR:\n    JMP R7\n"
        r = llamar(self.imagen(fuente), "R")
        self.assertTrue(any("no volvió por R7" in p for p in r.problemas), r.problemas)

    def test_pila_debajo_de_la_zona(self):
        fuente = "R:\n    ADD R6, R6, #-8\n    ADD R6, R6, #7\n    ADD R6, R6, #1\n    JMP R7\n"
        imagen = construir([una_rutina("r", fuente)], pila=ZonaPila(0xFDFC, 0xFE00))
        r = llamar(imagen, "R")
        self.assertTrue(any("debajo de la zona" in p for p in r.problemas), r.problemas)

    def test_no_termina(self):
        r = llamar(self.imagen("R:\n    BR R\n"), "R", max_pasos=50)
        self.assertTrue(any("no terminó" in p for p in r.problemas), r.problemas)

    def test_rutina_correcta(self):
        r = llamar(self.imagen("R:\n    ADD R0, R0, #1\n    JMP R7\n"), "R", {0: 4})
        self.assertTrue(r.ok, r.problemas)
        self.assertEqual(r.salida[0], 5)
        self.assertEqual(r.instrucciones, 3)            # ADD, JMP y el HALT de retorno


if __name__ == "__main__":
    unittest.main()
