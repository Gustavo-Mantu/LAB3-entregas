#!/usr/bin/env python3
"""
Bateria de pruebas de la ISA G23 (Lab 3c, Grupo 23).

Cada prueba ensambla un fragmento de assembly, lo ejecuta en el simulador
funcional y verifica registros, banderas, memoria y salida contra lo que dice
la especificacion (ESPECIFICACION_ISA.md). Tambien se prueban la codificacion
de cada instruccion, las excepciones (alineacion, saltos a direccion impar) y
el ensamblador (alineacion, formatos de archivo, errores de alcance).

Uso: python test_isa.py        (o python -m unittest -v test_isa)
"""
import os
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(AQUI, "..", "..", "simulador")   # carpeta del simulador entregado
sys.path.insert(0, SIM)
import ensamblador as A          # noqa: E402
import simulador as S            # noqa: E402

TMP = tempfile.mkdtemp(prefix="isa_g23_")
SO = S.cargar_imagen(os.path.join(SIM, "so_g23.hex"))


def ensamblar(src, nombre="t"):
    path = os.path.join(TMP, nombre + ".asm")
    with open(path, "w") as fh:
        fh.write(".ORIG x3000\n" + src + "\n.END\n")
    prog = A.Program(path)
    base = os.path.join(TMP, nombre)
    prog.write(base)
    return prog, base


def correr(src, regs=None, so=True, teclado=""):
    """Ensambla, carga registros iniciales y ejecuta hasta el HALT final, sin
    ejecutarlo (punto de parada): asi se ven los registros y las banderas del
    programa y no los que deja el sistema operativo."""
    prog, base = ensamblar(src + "\nFIN_DE_PRUEBA HALT")
    cpu = S.CPU(S.cargar_imagen(base + ".hex"), SO if so else None, teclado, 100000)
    for r, v in (regs or {}).items():
        cpu.R[r] = v & 0xFFFF
    cpu.parada.add(prog.entry.base + prog.entry.labels["FIN_DE_PRUEBA"])
    cpu.run()
    cpu.prog = prog
    return cpu


def palabra(prog, src_linea):
    """Codificacion de una sola instruccion."""
    prog, base = ensamblar(src_linea)
    return prog.image[0] | (prog.image[1] << 8)


def banderas(cpu):
    return ("N" if cpu.n else "") + ("Z" if cpu.z else "") + ("P" if cpu.p else "") + \
           ("C" if cpu.c else "") + ("V" if cpu.v else "")


# ===================================================================== ALU ====
class Aritmetica(unittest.TestCase):
    def test_addi_resultado_y_banderas(self):
        c = correr("ADD R1, R2, #5", {2: 10})
        self.assertEqual(c.R[1], 15)
        self.assertEqual(banderas(c), "P")

    def test_addi_inmediato_negativo(self):
        c = correr("ADD R1, R1, #-16", {1: 3})
        self.assertEqual(c.R[1], 0xFFF3)
        self.assertEqual(banderas(c), "N")

    def test_addi_acarreo(self):
        c = correr("ADD R1, R1, #1", {1: 0xFFFF})
        self.assertEqual(c.R[1], 0)
        self.assertEqual(banderas(c), "ZC")

    def test_addi_desborde(self):
        c = correr("ADD R1, R1, #1", {1: 0x7FFF})
        self.assertEqual(c.R[1], 0x8000)
        self.assertEqual(banderas(c), "NV")

    def test_add_registros(self):
        c = correr("ADD R3, R1, R2", {1: 0x8000, 2: 0x8000})
        self.assertEqual(c.R[3], 0)
        self.assertEqual(banderas(c), "ZCV")

    def test_sub_sin_prestamo_c1(self):
        c = correr("SUB R3, R1, R2", {1: 9, 2: 4})
        self.assertEqual(c.R[3], 5)
        self.assertEqual(banderas(c), "PC")          # C = 1: no hubo prestamo

    def test_sub_con_prestamo_c0(self):
        c = correr("SUB R3, R1, R2", {1: 4, 2: 9})
        self.assertEqual(c.R[3], 0xFFFB)
        self.assertEqual(banderas(c), "N")

    def test_sub_desborde(self):
        c = correr("SUB R3, R1, R2", {1: 0x8000, 2: 1})
        self.assertEqual(c.R[3], 0x7FFF)
        self.assertEqual(banderas(c), "PCV")

    def test_adc_suma_32_bits(self):
        # x0001FFFF + x00010001 = x00030000
        c = correr("ADD R0, R0, R2\nADC R1, R1, R3", {0: 0xFFFF, 1: 1, 2: 1, 3: 1})
        self.assertEqual((c.R[1], c.R[0]), (3, 0))

    def test_adc_sin_acarreo_previo(self):
        c = correr("ADD R0, R0, #1\nADC R1, R1, R2", {0: 5, 1: 10, 2: 20})
        self.assertEqual(c.R[1], 30)

    def test_addx_indice_en_palabras(self):
        c = correr("ADDX R3, R1, R2", {1: 0x4000, 2: 5})
        self.assertEqual(c.R[3], 0x400A)

    def test_addx_indice_negativo(self):
        c = correr("ADDX R3, R1, R2", {1: 0x4000, 2: 0xFFFF})
        self.assertEqual(c.R[3], 0x3FFE)


class Logica(unittest.TestCase):
    def test_and_or_xor_not(self):
        c = correr("AND R2, R0, R1\nOR R3, R0, R1\nXOR R4, R0, R1\nNOT R5, R0",
                   {0: 0x0FF0, 1: 0x00FF})
        self.assertEqual((c.R[2], c.R[3], c.R[4], c.R[5]), (0x00F0, 0x0FFF, 0x0F0F, 0xF00F))
        self.assertEqual(banderas(c), "N")           # NOT deja un negativo

    def test_andi_extension_de_signo(self):
        c = correr("AND R1, R1, #-2", {1: 0x1235})
        self.assertEqual(c.R[1], 0x1234)

    def test_logica_no_modifica_c_ni_v(self):
        c = correr("ADD R1, R1, #1\nAND R2, R2, #0\nXOR R3, R3, R3", {1: 0xFFFF})
        self.assertTrue(c.c)
        self.assertEqual(c.R[2], 0)


class Corrimientos(unittest.TestCase):
    def test_lsl(self):
        c = correr("LSL R1, R0, #4", {0: 0x9234})
        self.assertEqual(c.R[1], 0x2340)
        self.assertEqual(c.c, 1)                     # ultimo bit que salio: bit 12 = 1

    def test_lsl_16(self):
        c = correr("LSL R1, R0, #16", {0: 0x8001})
        self.assertEqual(c.R[1], 0)
        self.assertEqual(c.c, 1)

    def test_lsr(self):
        c = correr("LSR R1, R0, #8", {0: 0xF0F5})
        self.assertEqual(c.R[1], 0x00F0)
        self.assertEqual(c.c, 1)

    def test_asr_negativo(self):
        c = correr("ASR R1, R0, #3", {0: 0xFF00})
        self.assertEqual(c.R[1], 0xFFE0)
        self.assertEqual(banderas(c), "N")

    def test_asr_positivo(self):
        c = correr("ASR R1, R0, #15", {0: 0x7FFF})
        self.assertEqual(c.R[1], 0)
        self.assertEqual(c.c, 1)

    def test_rlc_rota_a_traves_del_acarreo(self):
        # C = 1 (por la suma), luego RLC: x4000 -> x8001, C = 0
        c = correr("ADD R2, R2, #1\nRLC R1, R0, #1", {0: 0x4000, 2: 0xFFFF})
        self.assertEqual(c.R[1], 0x8001)
        self.assertEqual(c.c, 0)

    def test_rlc_corrimiento_32_bits(self):
        # [R1:R0] = x00018000 << 1 = x00030000  (LSL baja + RLC alta)
        c = correr("LSL R0, R0, #1\nRLC R1, R1, #1", {0: 0x8000, 1: 1})
        self.assertEqual((c.R[1], c.R[0]), (3, 0))


class MultiplicacionDivision(unittest.TestCase):
    def test_mul_bajo_y_desborde(self):
        c = correr("MUL R3, R1, R2", {1: 100, 2: 0xFFFD})          # 100 * -3
        self.assertEqual(c.R[3], 0xFED4)
        self.assertEqual(banderas(c), "N")
        c = correr("MUL R3, R1, R2", {1: 300, 2: 200})             # 60000 no entra con signo
        self.assertEqual(c.R[3], 0xEA60)
        self.assertEqual(c.v, 1)

    def test_producto_de_32_bits_lab3a(self):
        # x = 1,7 en Q3.12 (6963) por y = -2,25 en Q7.8 (-576) = -4010688 = xFFC2CD40
        c = correr("MUL R3, R1, R2\nMULH R4, R1, R2", {1: 6963, 2: 0xFDC0})
        self.assertEqual((c.R[4], c.R[3]), (0xFFC2, 0xCD40))

    def test_mulh_con_signo(self):
        casos = [((0x7FFF, 0x7FFF), 0x3FFF), ((0xFFFF, 0xFFFF), 0), ((0x8000, 0x8000), 0x4000),
                 ((0xFFFE, 3), 0xFFFF)]
        for (a, b), hi in casos:
            self.assertEqual(correr("MULH R3, R1, R2", {1: a, 2: b}).R[3], hi, (a, b))

    def test_mulhu_sin_signo(self):
        self.assertEqual(correr("MULHU R3, R1, R2", {1: 0xFFFF, 2: 0xFFFF}).R[3], 0xFFFE)

    def test_div_y_rem_con_signo(self):
        casos = [(7, 2, 3, 1), (-7, 2, -3, -1), (7, -2, -3, 1), (-7, -2, 3, -1), (0, 5, 0, 0)]
        for x, y, q, r in casos:
            c = correr("DIV R3, R1, R2\nREM R4, R1, R2", {1: x, 2: y})
            self.assertEqual((c.R[3], c.R[4]), (q & 0xFFFF, r & 0xFFFF), (x, y))
            self.assertEqual(c.v, 0)

    def test_divu_remu(self):
        c = correr("DIVU R3, R1, R2\nREMU R4, R1, R2", {1: 0xFFFF, 2: 16})
        self.assertEqual((c.R[3], c.R[4]), (0x0FFF, 15))

    def test_division_por_cero(self):
        c = correr("DIV R3, R1, R2", {1: 9, 2: 0})
        self.assertEqual((c.R[3], c.v), (0xFFFF, 1))
        c = correr("REM R3, R1, R2", {1: 9, 2: 0})
        self.assertEqual((c.R[3], c.v), (9, 1))

    def test_desborde_menos_32768_por_menos_1(self):
        c = correr("DIV R3, R1, R2\nREM R4, R1, R2", {1: 0x8000, 2: 0xFFFF})
        self.assertEqual((c.R[3], c.R[4]), (0x8000, 0))
        self.assertEqual(c.v, 1)

    def test_mul_reservada_es_excepcion(self):
        with self.assertRaises(S.Excepcion):
            correr("BR S\nX .FILL xD94F\nS LEA R1, X\nJMP R1")


# ================================================================ memoria ====
class Memoria(unittest.TestCase):
    SRC = """
        LD R1, DATO
        LEA R2, DATO
        LDR R3, R2, #1
        ST R1, COPIA
        STR R1, R2, #2
        LD R4, COPIA
        BR FIN
DATO    .FILL x1234
        .FILL x5678
        .FILL #0
COPIA   .FILL #0
FIN     ADD R0, R0, #0
"""

    def test_ld_st_ldr_str_lea(self):
        c = correr(self.SRC)
        self.assertEqual(c.R[1], 0x1234)
        self.assertEqual(c.R[3], 0x5678)
        self.assertEqual(c.R[4], 0x1234)
        self.assertEqual(c.rw(c.R[2] + 4), 0x1234)
        self.assertEqual(c.R[2] % 2, 0)

    def test_lea_no_modifica_banderas(self):
        # N lo deja el ADD; si LEA tocara las banderas (direccion positiva) no se saltaria
        c = correr("ADD R1, R1, #-1\nLEA R2, X\nBRn SI\nBR F\nSI ADD R3, R3, #1\nBR F\nX .FILL #0\nF ADD R0, R0, #0",
                   {1: 0})
        self.assertEqual(c.R[3], 1)

    def test_ldr_desplazamiento_negativo(self):
        c = correr("LEA R1, B\nLDR R2, R1, #-1\nBR F\nA .FILL x0042\nB .FILL #0\nF ADD R0, R0, #0")
        self.assertEqual(c.R[2], 0x42)

    def test_little_endian(self):
        c = correr("LEA R1, X\nLDB R2, R1, #0\nLDB R3, R1, #1\nBR F\nX .FILL x80AB\nF ADD R0, R0, #0")
        self.assertEqual(c.R[2], 0xFFAB)              # byte bajo en la direccion par
        self.assertEqual(c.R[3], 0xFF80)

    def test_ldb_extension_de_signo(self):
        c = correr("LEA R1, X\nLDB R2, R1, #0\nLDB R3, R1, #1\nBR F\nX .FILL x7F81\nF ADD R0, R0, #0")
        self.assertEqual((c.R[2], c.R[3]), (0xFF81, 0x007F))

    def test_ldbh_conserva_parte_baja(self):
        c = correr("LEA R1, X\nLDBH R2, R1, #1\nBR F\nX .FILL xAB00\nF ADD R0, R0, #0", {2: 0x1234})
        self.assertEqual(c.R[2], 0xAB34)

    def test_stb_stbh(self):
        c = correr("LEA R1, X\nSTB R2, R1, #0\nSTBH R2, R1, #1\nLDR R3, R1, #0\nBR F\nX .FILL #0\nF ADD R0, R0, #0",
                   {2: 0xC3A5})
        self.assertEqual(c.R[3], 0xC3A5)

    def test_stb_solo_escribe_un_byte(self):
        c = correr("LEA R1, X\nSTB R2, R1, #1\nLDR R3, R1, #0\nBR F\nX .FILL x1111\nF ADD R0, R0, #0",
                   {2: 0x00EE})
        self.assertEqual(c.R[3], 0xEE11)

    def test_acceso_byte_en_direccion_impar_permitido(self):
        c = correr("LEA R1, X\nADD R1, R1, #1\nLDB R2, R1, #0\nBR F\nX .FILL x0500\nF ADD R0, R0, #0")
        self.assertEqual(c.R[2], 5)

    def test_palabra_en_direccion_impar_es_excepcion(self):
        with self.assertRaises(S.Excepcion):
            correr("LEA R1, X\nADD R1, R1, #1\nLDR R2, R1, #0\nBR F\nX .FILL #0\nF ADD R0, R0, #0")

    def test_escritura_impar_es_excepcion(self):
        with self.assertRaises(S.Excepcion):
            correr("LEA R1, X\nADD R1, R1, #1\nSTR R2, R1, #0\nBR F\nX .FILL #0\nF ADD R0, R0, #0")


# ====================================================== control de flujo ====
class Saltos(unittest.TestCase):
    def _br(self, cond, valor):
        c = correr(f"AND R1, R1, #0\nADD R0, R0, #0\nBR{cond} SI\nBR F\nSI ADD R1, R1, #1\nF ADD R2, R2, #0",
                   {0: valor})
        return c.R[1]

    def test_br_condiciones(self):
        casos = {"n": (1, 0, 0), "z": (0, 1, 0), "p": (0, 0, 1), "nz": (1, 1, 0),
                 "np": (1, 0, 1), "zp": (0, 1, 1), "nzp": (1, 1, 1)}
        for cond, esperado in casos.items():
            got = tuple(self._br(cond, v) for v in (0xFFFF, 0, 5))
            self.assertEqual(got, esperado, cond)

    def test_brr_prueba_registro_sin_tocar_banderas(self):
        # BRRz salta segun R2 aunque las banderas digan otra cosa (N por R1)
        c = correr("ADD R1, R1, #-1\nBRRz R2, SI\nBR F\nSI ADD R3, R3, #1\nF NOT R4, R4",
                   {1: 0, 2: 0})
        self.assertEqual(c.R[3], 1)

    def test_brr_no_salta(self):
        c = correr("BRRn R2, SI\nBR F\nSI ADD R3, R3, #1\nF ADD R0, R0, #0", {2: 7})
        self.assertEqual(c.R[3], 0)

    def test_dbp_cuenta_vueltas(self):
        c = correr("L ADD R2, R2, #1\nDBP R1, L", {1: 10})
        self.assertEqual((c.R[1], c.R[2]), (0, 10))
        self.assertEqual(c.z, 1)

    def test_dbp_con_cero_inicial(self):
        # con R1 = 0 el lazo da una vuelta y R1 queda en -1 (igual que ADD #-1 + BRp)
        c = correr("L ADD R2, R2, #1\nDBP R1, L", {1: 0})
        self.assertEqual((c.R[1], c.R[2]), (0xFFFF, 1))

    def test_brx_acarreo_y_desborde(self):
        src = "AND R5, R5, #0\nADD R1, R1, #1\nBRC A\nBR B\nA ADD R5, R5, #1\nB ADD R2, R2, #1\nBRV C\nBR F\nC ADD R5, R5, #2\nF ADD R0, R0, #0"
        c = correr(src, {1: 0xFFFF, 2: 0x7FFF})
        self.assertEqual(c.R[5], 3)                  # 1: xFFFF+1 da C ; 2: x7FFF+1 da V

    def test_brx_hi_ls(self):
        # comparacion sin signo: 9 - 4 -> HI ; 4 - 4 -> LS
        src = "SUB R3, R1, R2\nBRHI A\nBR B\nA ADD R5, R5, #1\nB SUB R3, R2, R2\nBRLS C\nBR F\nC ADD R5, R5, #2\nF ADD R0, R0, #0"
        c = correr(src, {1: 9, 2: 4, 5: 0})
        self.assertEqual(c.R[5], 3)

    def test_jsr_guarda_pc_mas_2_y_ret(self):
        c = correr("JSR SUB\nVUELTA ADD R2, R2, #1\nBR F\nSUB ADD R1, R7, #0\nRET\nF ADD R0, R0, #0")
        vuelta = c.prog.entry.base + c.prog.entry.labels["VUELTA"]
        self.assertEqual(c.R[1], vuelta)
        self.assertEqual(c.R[2], 1)

    def test_jsrr_y_jmp(self):
        c = correr("LEA R4, SUB\nJSRR R4\nLEA R5, F\nJMP R5\nADD R3, R3, #1\nSUB ADD R2, R2, #1\nRET\nF ADD R0, R0, #0")
        self.assertEqual((c.R[2], c.R[3]), (1, 0))

    def test_jsrr_r7(self):
        # JSRR R7: el destino se lee antes de guardar la direccion de retorno
        c = correr("LEA R7, SUB\nJSRR R7\nBR F\nSUB ADD R2, R2, #1\nRET\nF ADD R0, R0, #0")
        self.assertEqual(c.R[2], 1)

    def test_salto_a_direccion_impar_es_excepcion(self):
        with self.assertRaises(S.Excepcion):
            correr("LEA R1, X\nADD R1, R1, #1\nJMP R1\nX ADD R0, R0, #0")


class Pila(unittest.TestCase):
    def test_push_pop_varios(self):
        c = correr("PUSH R1, R2, R7\nAND R1, R1, #0\nAND R2, R2, #0\nAND R7, R7, #0\nPOP R1, R2, R7",
                   {1: 11, 2: 22, 7: 77})
        self.assertEqual((c.R[1], c.R[2], c.R[7]), (11, 22, 77))
        self.assertEqual(c.R[6], 0xFDFE)              # R6 vuelve a su valor

    def test_push_orden_en_memoria(self):
        c = correr("PUSH R1, R2", {1: 0x1111, 2: 0x2222})
        sp = c.R[6]
        self.assertEqual(sp, 0xFDFE - 4)
        self.assertEqual((c.rw(sp), c.rw(sp + 2)), (0x1111, 0x2222))   # R1 en el tope

    def test_push_r6_es_error_de_ensamblado(self):
        with self.assertRaises(A.AsmError):
            ensamblar("PUSH R6")


class TrapYSO(unittest.TestCase):
    def test_out_y_puts(self):
        c = correr("LD R0, LETRA\nOUT\nLEA R0, MSJ\nPUTS\nBR F\nLETRA .FILL x41\nMSJ .STRINGZ \"hola\"\nF ADD R0, R0, #0")
        self.assertTrue("".join(c.out).startswith("Ahola"))

    def test_stringp_codificacion(self):
        prog, base = ensamblar("A .STRINGP \"abc\"\nB .STRINGP \"de\"\nC .FILL x7777")
        img = S.cargar_imagen(base + ".hex")[1]
        # "abc": 61 62 63 00 + palabra 0; "de": 64 65 + palabra 0
        self.assertEqual(list(img[:12]), [0x61, 0x62, 0x63, 0, 0, 0, 0x64, 0x65, 0, 0, 0x77, 0x77])

    def test_puts_imprime_los_dos_formatos(self):
        c = correr("LEA R0, P1\nPUTS\nLEA R0, Z\nPUTS\nLEA R0, P2\nPUTS\nBR F\n"
                   "P1 .STRINGP \"impar\"\nZ .STRINGZ \"-\"\nP2 .STRINGP \"par!\"\nF ADD R0, R0, #0")
        self.assertTrue("".join(c.out).startswith("impar-par!"))

    def test_empaquetar_con_lista(self):
        path = os.path.join(TMP, "emp.asm")
        with open(path, "w") as fh:
            fh.write(".ORIG x3000\nLEA R0, T1\nPUTS\nHALT\nT1 .STRINGZ \"hola\"\nT2 .STRINGZ \"chau\"\n.END\n")
        normal = A.Program(path)
        emp = A.Program(path, empaquetar=[("entrada", "T1")])
        self.assertEqual(emp.empaquetadas, (1, 10 - 6))      # 10 bytes -> 6 bytes
        self.assertEqual(normal.end - emp.end, 4)

    def test_getc(self):
        c = correr("GETC\nADD R1, R0, #0\nGETC", teclado="xy")
        self.assertEqual((c.R[1], c.R[0]), (ord("x"), ord("y")))

    def test_trap_conserva_banderas_y_registros(self):
        c = correr("ADD R1, R1, #-1\nLD R0, L\nADD R2, R2, #-1\nOUT\nBRn SI\nBR F\nSI ADD R3, R3, #1\nF ADD R4, R4, #0\nBR G\nL .FILL x41\nG ADD R5, R5, #0",
                   {1: 0, 2: 0})
        self.assertEqual(c.R[3], 1)                   # N sobrevivio al TRAP (RTI restaura el PSR)
        self.assertEqual(c.R[6], 0xFDFE)              # la pila de usuario no se toca

    def test_halt_conserva_registros_del_usuario(self):
        # se ejecuta el HALT de verdad (sin punto de parada)
        prog, base = ensamblar("HALT")
        cpu = S.CPU(S.cargar_imagen(base + ".hex"), SO, "", 100000)
        for r in (0, 1, 2, 3, 4, 5, 7):
            cpu.R[r] = 0x1110 + r
        cpu.run()
        self.assertTrue(cpu.halted)
        self.assertEqual([cpu.R[r] for r in (0, 1, 2, 3, 4, 5, 7)],
                         [0x1110 + r for r in (0, 1, 2, 3, 4, 5, 7)])
        self.assertEqual(cpu.usp, 0xFDFE)             # pila del usuario intacta
        self.assertIn("HALT", "".join(cpu.out))

    def test_trap_cuenta_una_instruccion(self):
        c = correr("LD R0, L\nOUT\nBR F\nL .FILL x41\nF ADD R0, R0, #0")
        self.assertEqual(c.count, 4)                  # LD, OUT, BR, ADD (se para antes del HALT)
        self.assertGreater(c.count_so, 0)             # el SO se cuenta aparte


# ============================================================ codificacion ====
class Codificacion(unittest.TestCase):
    CASOS = {
        "ADD R1, R2, #3": 0x1143,          # 00010 001 010 00011
        "ADD R1, R2, R3": 0x194C,          # 00011 001 010 011 00
        "SUB R1, R2, R3": 0x194D,
        "ADC R1, R2, R3": 0x194E,
        "ADDX R1, R2, R3": 0x194F,
        "AND R1, R2, #-1": 0x515F,         # 01010 001 010 11111
        "OR R1, R2, R3": 0x594D,
        "NOT R1, R2": 0x5943,
        "LSL R1, R2, #4": 0x8943,          # 10001 001 010 0 0011
        "LSR R1, R2, #16": 0x895F,
        "ASR R1, R2, #1": 0x9140,
        "RLC R1, R2, #1": 0x9150,
        "LDB R1, R2, #-1": 0x995F,
        "LDBH R1, R2, #1": 0xA141,
        "STB R1, R2, #0": 0xA940,
        "STBH R1, R2, #2": 0xB142,
        "RET": 0xC0E0,
        "JMP R3": 0xC060,
        "JSRR R3": 0xC460,
        "RTI": 0x8000,
        "TRAP x25": 0xF825,
        "HALT": 0xF825,
        "PUSH R1, R7": 0xD082,
        "MUL R1, R2, R3": 0xD94C,          # 11011 001 010 011 00
        "MULH R1, R2, R3": 0xD94D,
        "MULHU R1, R2, R3": 0xD94E,
        "DIV R1, R2, R3": 0xF14C,          # 11110 001 010 011 00
        "REM R1, R2, R3": 0xF14D,
        "DIVU R1, R2, R3": 0xF14E,
        "REMU R1, R2, R3": 0xF14F,
        "POP R0": 0xD401,
        "NOP": 0x0000,
    }

    def test_codificaciones(self):
        for src, esperado in self.CASOS.items():
            self.assertEqual(palabra(None, src), esperado, f"{src}: x{palabra(None, src):04X}")

    def test_opcode_en_bits_15_a_11(self):
        # el campo de opcode de 5 bits identifica la instruccion
        self.assertEqual(palabra(None, "LSL R0, R0, #1") >> 11, 0b10001)
        self.assertEqual(palabra(None, "TRAP x21") >> 11, 0b11111)

    def test_desplazamientos_pc_en_palabras(self):
        # BR a la instruccion siguiente de la siguiente: offset +1 palabra
        w = palabra(None, "BRnzp L\nADD R0, R0, #0\nL ADD R0, R0, #0")
        self.assertEqual(w, 0x0E01)
        w = palabra(None, "L BR L")
        self.assertEqual(w & 0x1FF, 0x1FF)            # -1: salta a si misma


# =========================================================== desensamblador ====
class Desensamblador(unittest.TestCase):
    def _ensamblar_texto(self, txt):
        """Codifica una linea de assembly sin archivo (desplazamientos numericos)."""
        import isa
        toks = A.tokenize(txt)
        op, args = toks[0].upper(), toks[1:]
        p = object.__new__(A.Program)

        class M:
            labels, externals = {}, []
        return p.encode(M, 0x3000, op, args)

    def test_ida_y_vuelta_en_las_65536_palabras(self):
        import isa
        malas = []
        for w in range(0x10000):
            t = isa.desensamblar(w)
            if t.startswith(".FILL"):                # codigos reservados (MUL, DIV) y BRX 110/111
                self.assertTrue((w >> 11 == 0b11011 and w & 3 == 3)          # MUL f = 11
                                or (w >> 11 == 0b11001 and (w >> 8) & 7 > 5)
                                or (w >> 11 == 0b11010 and w & 0x40)
                                or (w >> 11 == 0b01000 and (w >> 5) & 7 == 0), hex(w))
                continue
            w2 = self._ensamblar_texto(t)
            if isa.desensamblar(w2) != t:
                malas.append((hex(w), t))
        self.assertEqual(malas[:5], [])

    def test_palabras_canonicas_exactas(self):
        import isa
        for src, w in Codificacion.CASOS.items():
            if src in ("HALT", "TRAP x25"):
                self.assertEqual(isa.desensamblar(w), "HALT")
                continue
            self.assertEqual(self._ensamblar_texto(isa.desensamblar(w)), w, src)

    def test_destinos_con_etiquetas(self):
        import isa
        self.assertEqual(isa.desensamblar(0x0E01, 0x3000, {0x3004: "FIN"}), "BRnzp FIN")
        self.assertEqual(isa.desensamblar(0x0E01, 0x3000), "BRnzp x3004")


# ============================================================== ensamblador ====
class Ensamblador(unittest.TestCase):
    def test_alineacion_despues_de_bytes(self):
        prog, _ = ensamblar("BR F\nB .BYTE x01 x02 x03\nF ADD R0, R0, #0")
        f = prog.entry.labels["F"]
        self.assertEqual(f % 2, 0)                    # se inserto un byte de relleno
        self.assertEqual(f, 6)

    def test_stringb_empaqueta_bytes(self):
        prog, _ = ensamblar("S .STRINGB \"ab\"")
        self.assertEqual(bytes(prog.image[:3]), b"ab\x00")

    def test_stringz_un_caracter_por_palabra(self):
        prog, _ = ensamblar("S .STRINGZ \"ab\"")
        self.assertEqual(bytes(prog.image[:6]), b"a\x00b\x00\x00\x00")

    def test_blkw_en_palabras(self):
        prog, _ = ensamblar("A .BLKW #3\nB .FILL #1")
        self.assertEqual(prog.entry.labels["B"], 6)

    def test_formato_hex_origen_en_los_dos_primeros_bytes(self):
        _, base = ensamblar("ADD R1, R2, #3")
        txt = open(base + ".hex").read().split()
        self.assertEqual(txt[:4], ["30", "00", "43", "11"])
        self.assertEqual(open(base + ".bin", "rb").read()[:4], bytes([0x30, 0x00, 0x43, 0x11]))

    def test_bin_y_hex_equivalentes(self):
        _, base = ensamblar("ADD R1, R2, #3\nLSL R1, R1, #2")
        self.assertEqual(S.cargar_imagen(base + ".hex"), S.cargar_imagen(base + ".bin"))

    def test_inmediato_fuera_de_rango(self):
        with self.assertRaises(A.AsmError):
            ensamblar("ADD R1, R1, #16")

    def test_brr_fuera_de_alcance(self):
        with self.assertRaises(A.AsmError):
            ensamblar("BRRz R1, L\n.BLKW #40\nL ADD R0, R0, #0")

    def test_etiqueta_con_nombre_de_mnemonico_nuevo(self):
        prog, _ = ensamblar("JSR ASR\nBR F\nASR\nRET\nF ADD R0, R0, #0")
        self.assertIn("ASR", prog.entry.labels)

    def test_eliminacion_de_codigo_muerto(self):
        src = """    LEA R3, TABLA
    LDR R1, R3, #1          ; T2 solo se accede con desplazamiento
    LD R2, USADO
    JSR VIVA
FINP HALT
TABLA   .FILL #10
T2      .FILL #20
VIVA ADD R2, R2, #1
    RET
MUERTA LD R0, SIN_USO
    LEA R0, CADENA
    RET
USADO   .FILL #5
SIN_USO .FILL #7
CADENA  .STRINGZ "hola"
"""
        path = os.path.join(TMP, "muerto.asm")
        with open(path, "w") as fh:
            fh.write(".ORIG x3000\n" + src + "\n.END\n")
        completo, opt = A.Program(path), A.Program(path, sin_muerto=True)
        quitadas = {l for q in opt.quitados for l in q[4]}
        # SIN_USO y CADENA solo se nombran desde codigo muerto; T2 se conserva
        # porque su racha tiene la direccion tomada (LEA TABLA)
        self.assertEqual(quitadas, {"MUERTA", "SIN_USO", "CADENA"})
        self.assertEqual(completo.end - opt.end, 2 * 3 + 2 + 10)
        base = os.path.join(TMP, "muerto")
        opt.write(base)
        cpu = S.CPU(S.cargar_imagen(base + ".hex"), SO, "", 1000)
        cpu.parada.add(opt.entry.base + opt.entry.labels["FINP"])
        cpu.run()
        self.assertEqual((cpu.R[1], cpu.R[2]), (20, 6))

    def test_origen_impar_rechazado(self):
        with self.assertRaises(A.AsmError):
            path = os.path.join(TMP, "impar.asm")
            with open(path, "w") as fh:
                fh.write(".ORIG x3001\nADD R0, R0, #0\n.END\n")
            A.Program(path)


if __name__ == "__main__":
    unittest.main(verbosity=1)
