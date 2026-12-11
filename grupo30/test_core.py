"""
test_core.py - Suite de pruebas de ejecución para core.py
===========================================================================
Valida la ejecución del procesador, casos límite de la Tabla A.5 y las 32 instrucciones.
"""

import unittest
from core import CPU, OddPCException, InvalidOpcodeException, MemoryAccessException, TrapException
from isa import *


def prog(words):
    return b"".join(w.to_bytes(2, "little") for w in words)

def run(words, setup=None, max_steps=10000):
    out = []
    cpu = CPU(output_fn=out.append)
    cpu.load_program(0x3000, prog(words + [enc_trap(TRAP_HALT)]))
    if setup:
        setup(cpu)
    cpu.run(max_steps)
    return cpu, "".join(out)


class TestCoreTableA5(unittest.TestCase):
    """Casos obligatorios de la Tabla A.5 de la ISA de 16 bits."""

    # 1. DIV con divisor cero (7/0 -> 0x7FFF, -7/0 -> 0x8000, 0/0 -> 0)
    def test_case1_div_by_zero(self):
        # R1 = 7, R2 = 0 -> DIV R0, R1, R2 => 0x7FFF
        def s1(c):
            c.regs[1] = 7
            c.regs[2] = 0
        cpu, _ = run([enc_div(0, 1, 2)], s1)
        self.assertEqual(cpu.regs[0], 0x7FFF)
        self.assertTrue(cpu.p and not cpu.z and not cpu.n)

        # R1 = -7, R2 = 0 -> DIV R0, R1, R2 => 0x8000 (-32768)
        def s2(c):
            c.regs[1] = to_uint16(-7)
            c.regs[2] = 0
        cpu, _ = run([enc_div(0, 1, 2)], s2)
        self.assertEqual(cpu.regs[0], 0x8000)
        self.assertTrue(cpu.n and not cpu.z and not cpu.p)

        # R1 = 0, R2 = 0 -> DIV R0, R1, R2 => 0
        def s3(c):
            c.regs[1] = 0
            c.regs[2] = 0
        cpu, _ = run([enc_div(0, 1, 2)], s3)
        self.assertEqual(cpu.regs[0], 0)
        self.assertTrue(cpu.z and not cpu.n and not cpu.p)

    # 2. REM con divisor cero (7 % 0 -> 7, -7 % 0 -> -7, 0 % 0 -> 0)
    def test_case2_rem_by_zero(self):
        def s1(c):
            c.regs[1] = 7
            c.regs[2] = 0
        cpu, _ = run([enc_rem(0, 1, 2)], s1)
        self.assertEqual(to_int16(cpu.regs[0]), 7)

        def s2(c):
            c.regs[1] = to_uint16(-7)
            c.regs[2] = 0
        cpu, _ = run([enc_rem(0, 1, 2)], s2)
        self.assertEqual(to_int16(cpu.regs[0]), -7)

    # 3. DIV / REM de -32768 entre -1 (0x7FFF y 0)
    def test_case3_div_rem_min_int(self):
        def s(c):
            c.regs[1] = 0x8000          # -32768
            c.regs[2] = to_uint16(-1)   # 0xFFFF
        # DIV
        cpu_div, _ = run([enc_div(0, 1, 2)], s)
        self.assertEqual(cpu_div.regs[0], 0x7FFF)   # +32767
        self.assertTrue(cpu_div.p)

        # REM
        cpu_rem, _ = run([enc_rem(3, 1, 2)], s)
        self.assertEqual(cpu_rem.regs[3], 0)
        self.assertTrue(cpu_rem.z)

    # 4. ABS y NEG de -32768 -> 0x7FFF (+32767 saturado)
    def test_case4_abs_neg_min_int(self):
        def s(c):
            c.regs[1] = 0x8000          # -32768
        cpu, _ = run([enc_abs(0, 1), enc_neg(2, 1)], s)
        self.assertEqual(cpu.regs[0], 0x7FFF)
        self.assertEqual(cpu.regs[2], 0x7FFF)

    # 5. MULQ con n = 0 y desborde (-32768 * -32768 -> 0x7FFF) y MULQ en Q1.14 (16384 * 16384, #14 -> 16384)
    def test_case5_mulq(self):
        # Desborde con n=0: -32768 * -32768 satura a 0x7FFF
        def s1(c):
            c.regs[0] = 0x8000
            c.regs[1] = 0x8000
        cpu, _ = run([enc_mulq(0, 1, 0)], s1)
        self.assertEqual(cpu.regs[0], 0x7FFF)

        # Q1.14: 1.0 * 1.0 = 1.0 (16384 * 16384, n=14 -> 16384)
        def s2(c):
            c.regs[0] = 16384
            c.regs[1] = 16384
        cpu, _ = run([enc_mulq(0, 1, 14)], s2)
        self.assertEqual(cpu.regs[0], 16384)

    # 6. DIVQ en Q1.14, divisor cero y redondeo simétrico
    def test_case6_divq(self):
        # Q1.14: 0.5 / 1.0 = 0.5 (8192 / 16384, n=14 -> 8192)
        def s1(c):
            c.regs[0] = 8192
            c.regs[1] = 16384
        cpu, _ = run([enc_divq(0, 1, 14)], s1)
        self.assertEqual(cpu.regs[0], 8192)

        # Divisor cero con Rd negativo: -5 / 0 -> 0x8000
        def s2(c):
            c.regs[0] = to_uint16(-5)
            c.regs[1] = 0
        cpu, _ = run([enc_divq(0, 1, 14)], s2)
        self.assertEqual(cpu.regs[0], 0x8000)

        # Redondeo simétrico: 1 / 3 en Q1.14 -> 5461 (round(16384 / 3))
        def s3(c):
            c.regs[0] = 1
            c.regs[1] = 3
        cpu, _ = run([enc_divq(0, 1, 14)], s3)
        self.assertEqual(cpu.regs[0], 5461)

        # Empate alejándose de cero: Rd = -1, Rs = 2, n = 0 -> -1
        def s4(c):
            c.regs[0] = to_uint16(-1)
            c.regs[1] = 2
        cpu, _ = run([enc_divq(0, 1, 0)], s4)
        self.assertEqual(to_int16(cpu.regs[0]), -1)

    # 7. LDB frente a LDBU sobre byte 0x80 (0xFF80 vs 0x0080) y LDH/STH preservando DR[7:0]
    def test_case7_byte_loads_and_ldh(self):
        def s(c):
            c.regs[1] = 0x4000
            c.mem.write8(0x4000, 0x80)
            c.regs[4] = 0x1234  # Valor previo en R4
        # LDB R2, R1, #0; LDBU R3, R1, #0; LDH R4, R1, #0; STH R4, R1, #1
        words = [
            enc_ldb(2, 1, 0),
            enc_ldbu(3, 1, 0),
            enc_ldh(4, 1, 0),
            enc_sth(4, 1, 1),
        ]
        cpu, _ = run(words, s)
        self.assertEqual(cpu.regs[2], 0xFF80)          # Sign-extended (-128)
        self.assertEqual(cpu.regs[3], 0x0080)          # Zero-extended (+128)
        self.assertEqual(cpu.regs[4], 0x8034)          # DR[15:8]=0x80, DR[7:0]=0x34
        self.assertEqual(cpu.mem.peek16(0x4000), 0x8080)  # [4000]=0x80, [4001]=0x80

    # 8. LDR con BaseR impar (0x3001, off5=1 -> lee dirección 0x3002 con bit 0 forzado a 0)
    def test_case8_ldr_odd_base(self):
        def s(c):
            c.regs[1] = 0x4001
            # Escribir palabra 0xABCD en 0x4002
            c.mem.write16(0x4002, 0xABCD)
        # LDR R0, R1, #1 -> EA = (0x4001 + 2*1) & ~1 = 0x4003 & ~1 = 0x4002
        cpu, _ = run([enc_ldr(0, 1, 1)], s)
        self.assertEqual(cpu.regs[0], 0xABCD)

    # 9. RET (0x60E0), LEA no modifica NZP, PUSHM/POPM ignorando bit 6, CMP 17b y OddPCException
    def test_case9_ret_lea_pushm_popm_cmp_oddpc(self):
        # RET (0x60E0)
        self.assertEqual(enc_ret(), 0x60E0)

        # LEA no modifica NZP
        cpu = CPU()
        cpu.load_program(0x3000, prog([enc_lea(0, 2), enc_trap(TRAP_HALT)]))
        cpu.n, cpu.z, cpu.p = True, False, False
        cpu.step()
        self.assertEqual(cpu.regs[0], 0x3006)  # PC+2 + 2*2 = 0x3002 + 4 = 0x3006
        self.assertTrue(cpu.n and not cpu.z and not cpu.p)  # NZP intacto

        # PUSHM / POPM ignorando bit 6
        def s_stack(c):
            c.regs[1] = 0x1111
            c.regs[2] = 0x2222
            c.regs[6] = 0xFE00
        # PUSHM {R1, R2, R6} (bit 6 encendido en máscara) -> R6 no se apila
        mask = (1 << 1) | (1 << 2) | (1 << 6)
        words = [
            enc_pushm(mask),
            enc_popm(mask),
        ]
        cpu, _ = run(words, s_stack)
        # R6 debe haber vuelto a 0xFE00 después de apilar 2 registros (R2, R1) y desapilarlos
        self.assertEqual(cpu.regs[SP_REG], 0xFE00)
        self.assertEqual(cpu.regs[1], 0x1111)
        self.assertEqual(cpu.regs[2], 0x2222)

        # CMP en 17 bits exactos sin desborde
        def s_cmp(c):
            c.regs[0] = 0x7FFF          # +32767
            c.regs[1] = to_uint16(-100) # -100
            c.regs[2] = 0x8000          # -32768
            c.regs[3] = 100             # +100
        # CMP R0, R1 -> 32767 - (-100) = +32867 > 0 (P=1, no desborda a negativo)
        cpu, _ = run([enc_cmp_reg(0, 1)], s_cmp)
        self.assertTrue(cpu.p and not cpu.n and not cpu.z)

        # CMP R2, R3 -> -32768 - 100 = -32868 < 0 (N=1, no desborda a positivo)
        cpu, _ = run([enc_cmp_reg(2, 3)], s_cmp)
        self.assertTrue(cpu.n and not cpu.p and not cpu.z)

        # OddPCException
        cpu = CPU()
        cpu.pc = 0x3001
        with self.assertRaises(OddPCException):
            cpu.step()


class TestCoreAllInstructions(unittest.TestCase):
    """Pruebas adicionales de cobertura para cada una de las 32 instrucciones."""

    def test_sp_initialization(self):
        cpu = CPU()
        self.assertEqual(cpu.regs[SP_REG], 0xFE00)

    def test_branch_conditions(self):
        # BRP salta sobre el primer ADDI si P=1
        def s(c):
            c.p = True; c.n = False; c.z = False
        # 3000: BRP +1 -> target 3002 + 2 = 3004 (ADDI R1, 20)
        # 3002: ADDI R1, 10
        # 3004: ADDI R1, 20
        # 3006: HALT
        cpu, _ = run([enc_br(FL_P, 1), enc_addi(1, 10), enc_addi(1, 20)], s)
        self.assertEqual(cpu.regs[1], 20)

    def test_jsr_and_jsrr(self):
        # JSR guarda PC+2 en R7
        cpu = CPU()
        cpu.load_program(0x3000, prog([enc_jsr(1), enc_trap(TRAP_HALT), enc_ret()]))
        cpu.step()
        self.assertEqual(cpu.regs[LINK_REG], 0x3002)
        self.assertEqual(cpu.pc, 0x3004)

        # JSRR guarda PC+2 en R7 y salta a la dirección del registro base
        cpu2 = CPU()
        cpu2.load_program(0x3000, prog([enc_jsrr(1), enc_trap(TRAP_HALT)]))
        cpu2.regs[1] = 0x4000
        cpu2.step()
        self.assertEqual(cpu2.regs[LINK_REG], 0x3002)
        self.assertEqual(cpu2.pc, 0x4000)

    def test_shifts(self):
        # SHL, ASR, LSR
        def s(c):
            c.regs[1] = 0xF004
            c.regs[2] = 2
        words = [
            enc_shl_reg(3, 1, 2),       # 0xF004 << 2 = 0xC010
            enc_asr_reg(4, 1, 2),       # 0xF004 >> 2 con signo = 0xFC01
            enc_lsr_reg(5, 1, 2),       # 0xF004 >> 2 lógico = 0x3C01
            enc_shl_imm(6, 1, 4),       # inmediato
        ]
        cpu, _ = run(words, s)
        self.assertEqual(cpu.regs[3], 0xC010)
        self.assertEqual(cpu.regs[4], 0xFC01)
        self.assertEqual(cpu.regs[5], 0x3C01)
        self.assertEqual(cpu.regs[6], 0x0040)

    def test_mull_mulh(self):
        def s(c):
            c.regs[1] = 1000
            c.regs[2] = 2000
        # 1000 * 2000 = 2,000,000 = 0x001E8480
        words = [enc_mull(3, 1, 2), enc_mulh(4, 1, 2)]
        cpu, _ = run(words, s)
        self.assertEqual(cpu.regs[3], 0x8480)
        self.assertEqual(cpu.regs[4], 0x001E)

    def test_sub_or_xor_not(self):
        def s(c):
            c.regs[1] = 0x00FF
            c.regs[2] = 0x000F
        words = [
            enc_sub_reg(3, 1, 2),
            enc_or_reg(4, 1, 2),
            enc_xor_reg(5, 1, 2),
            enc_not(6, 1),
        ]
        cpu, _ = run(words, s)
        self.assertEqual(cpu.regs[3], 0x00F0)
        self.assertEqual(cpu.regs[4], 0x00FF)
        self.assertEqual(cpu.regs[5], 0x00F0)
        self.assertEqual(cpu.regs[6], 0xFF00)

    def test_trap_puts_puti_out(self):
        def s(c):
            c.regs[0] = 0x4000
            c.mem.load_bytes(0x4000, b"Hola\0")
        cpu, out = run([enc_trap(TRAP_PUTS)], s)
        self.assertEqual(out, "Hola")

        def s2(c): c.regs[0] = to_uint16(-1234)
        cpu, out = run([enc_trap(TRAP_PUTI)], s2)
        self.assertEqual(out, "-1234")

    def test_memory_stats(self):
        cpu, _ = run([enc_addi(0, 5), enc_addi(1, 10)])
        st = cpu.stats()
        self.assertEqual(st["instrucciones"], 3)  # 2 ADDI + 1 HALT
        self.assertEqual(st["palabras_buscadas"], 3)


if __name__ == "__main__":
    unittest.main()
