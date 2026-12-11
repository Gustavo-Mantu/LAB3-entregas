"""
test_isa.py - Suite de pruebas unitarias para isa.py y assembler.py
====================================================================================
Valida codificación/decodificación bit a bit de los 32 opcodes, desensamblador,
ensamblador de dos pasadas, alineación, expansión de inmediatos y round-trip assembler -> sim.
"""

import os
import tempfile
import unittest

from isa import *
from assembler import Assembler, AssemblerError, write_hex_file, write_bin_file
from core import CPU
from sim import load_image
from typing import Tuple

def assemble_code(src: str) -> Tuple[int, bytes, Assembler]:
    asm = Assembler()
    with tempfile.NamedTemporaryFile("w", suffix=".asm", delete=False, encoding="utf-8") as f:
        f.write(src)
        path = f.name
    try:
        origin, blob = asm.assemble([path])
        return origin, blob, asm
    finally:
        if os.path.exists(path):
            os.remove(path)


class TestISA(unittest.TestCase):
    """Pruebas de codificación, decodificación y desensamblado de los 32 opcodes."""

    def test_constants_and_ret_nop(self):
        self.assertEqual(NOP_INSTR, 0x0000)
        self.assertEqual(RET_INSTR, 0x60E0)
        self.assertEqual(enc_nop(), 0x0000)
        self.assertEqual(enc_ret(), 0x60E0)
        self.assertEqual(disassemble(0x0000), "NOP")
        self.assertEqual(disassemble(0x60E0), "RET")

    def test_numeric_utils(self):
        self.assertEqual(sign_extend(0b1111, 4), -1)
        self.assertEqual(sign_extend(0b0111, 4), 7)
        self.assertEqual(sign_extend(0b1000, 4), -8)
        self.assertEqual(to_int16(0xFFFF), -1)
        self.assertEqual(to_int16(0x7FFF), 32767)
        self.assertEqual(to_int16(0x8000), -32768)
        self.assertEqual(to_uint16(-1), 0xFFFF)
        self.assertEqual(to_int8(0x80), -128)
        self.assertEqual(to_uint8(-1), 0xFF)
        self.assertEqual(get_cc_name(FL_N), "N")
        self.assertEqual(get_cc_name(FL_Z), "Z")
        self.assertEqual(get_cc_name(FL_P), "P")

    def test_all_32_opcodes_enc_dec(self):
        """Verifica que cada uno de los 32 códigos de operación codifique en [15:11]."""
        for op in range(32):
            self.assertIn(op, OPCODE_NAMES)

        # Bloque A (0 a 15)
        self.assertEqual(f_opcode(enc_br(7, 0)), OP_BR)
        self.assertEqual(f_opcode(enc_add_reg(1, 2, 3)), OP_ADD)
        self.assertEqual(f_opcode(enc_add_imm(1, 2, 3)), OP_ADD)
        self.assertEqual(f_opcode(enc_ld(1, 10)), OP_LD)
        self.assertEqual(f_opcode(enc_st(1, 10)), OP_ST)
        self.assertEqual(f_opcode(enc_jsr(10)), OP_JSR)
        self.assertEqual(f_opcode(enc_jsrr(3)), OP_JSR)
        self.assertEqual(f_opcode(enc_and_reg(1, 2, 3)), OP_AND)
        self.assertEqual(f_opcode(enc_ldr(1, 2, 3)), OP_LDR)
        self.assertEqual(f_opcode(enc_str(1, 2, 3)), OP_STR)
        self.assertEqual(f_opcode(enc_ldb(1, 2, 3)), OP_LDB)
        self.assertEqual(f_opcode(enc_not(1, 2)), OP_NOT)
        self.assertEqual(f_opcode(enc_ldh(1, 2, 3)), OP_LDH)
        self.assertEqual(f_opcode(enc_sth(1, 2, 3)), OP_STH)
        self.assertEqual(f_opcode(enc_jmp(4)), OP_JMP)
        self.assertEqual(f_opcode(enc_stb(1, 2, 3)), OP_STB)
        self.assertEqual(f_opcode(enc_lea(1, 10)), OP_LEA)
        self.assertEqual(f_opcode(enc_trap(TRAP_HALT)), OP_TRAP)

        # Bloque B (16 a 31)
        self.assertEqual(f_opcode(enc_sub_reg(1, 2, 3)), OP_SUB)
        self.assertEqual(f_opcode(enc_or_reg(1, 2, 3)), OP_OR)
        self.assertEqual(f_opcode(enc_xor_reg(1, 2, 3)), OP_XOR)
        self.assertEqual(f_opcode(enc_cmp_reg(1, 2)), OP_CMP)
        self.assertEqual(f_opcode(enc_addi(1, 10)), OP_ADDI)
        self.assertEqual(f_opcode(enc_movi(1, 10)), OP_ADDI)
        self.assertEqual(f_opcode(enc_shl_reg(1, 2, 3)), OP_SHL)
        self.assertEqual(f_opcode(enc_asr_reg(1, 2, 3)), OP_ASR)
        self.assertEqual(f_opcode(enc_lsr_reg(1, 2, 3)), OP_LSR)
        self.assertEqual(f_opcode(enc_mull(1, 2, 3)), OP_MULL)
        self.assertEqual(f_opcode(enc_mulh(1, 2, 3)), OP_MULL)
        self.assertEqual(f_opcode(enc_div(1, 2, 3)), OP_DIV)
        self.assertEqual(f_opcode(enc_rem(1, 2, 3)), OP_DIV)
        self.assertEqual(f_opcode(enc_mulq(1, 2, 14)), OP_MULQ)
        self.assertEqual(f_opcode(enc_divq(1, 2, 14)), OP_DIVQ)
        self.assertEqual(f_opcode(enc_pushm(0x07)), OP_PUSHM)
        self.assertEqual(f_opcode(enc_popm(0x07)), OP_PUSHM)
        self.assertEqual(f_opcode(enc_neg(1, 2)), OP_NEG)
        self.assertEqual(f_opcode(enc_abs(1, 2)), OP_ABS)
        self.assertEqual(f_opcode(enc_ldbu(1, 2, 3)), OP_LDBU)

    def test_bit_fields_exact(self):
        c = enc_add_imm(1, 2, 3)
        self.assertEqual(f_opcode(c), 1)
        self.assertEqual(f_dr(c), 1)
        self.assertEqual(f_sr1(c), 2)
        self.assertEqual(f_bit4(c), 1)
        self.assertEqual(f_imm4(c), 3)

        mull = enc_mull(1, 2, 3)
        mulh = enc_mulh(1, 2, 3)
        self.assertEqual(f_bit3(mull), 0)
        self.assertEqual(f_bit3(mulh), 1)

        div = enc_div(1, 2, 3)
        rem = enc_rem(1, 2, 3)
        self.assertEqual(f_bit3(div), 0)
        self.assertEqual(f_bit3(rem), 1)

        addi = enc_addi(3, -15)
        movi = enc_movi(3, -15)
        self.assertEqual(f_bit7(addi), 0)
        self.assertEqual(f_bit7(movi), 1)
        self.assertEqual(f_imm7(addi), -15)
        self.assertEqual(f_imm7(movi), -15)

        pushm = enc_pushm(0x3F)
        popm = enc_popm(0x3F)
        self.assertEqual(f_bit10(pushm), 0)
        self.assertEqual(f_bit10(popm), 1)
        self.assertEqual(f_mask8(pushm), 0x3F)

    def test_disassembler(self):
        self.assertEqual(disassemble(enc_add_reg(1, 2, 3)), "ADD   R1, R2, R3")
        self.assertEqual(disassemble(enc_add_imm(1, 2, -3)), "ADD   R1, R2, #-3")
        self.assertEqual(disassemble(enc_cmp_reg(1, 2)), "CMP   R1, R2")
        self.assertEqual(disassemble(enc_cmp_imm(1, 4)), "CMP   R1, #4")
        self.assertEqual(disassemble(enc_mull(1, 2, 3)), "MULL  R1, R2, R3")
        self.assertEqual(disassemble(enc_mulh(1, 2, 3)), "MULH  R1, R2, R3")
        self.assertEqual(disassemble(enc_div(1, 2, 3)), "DIV   R1, R2, R3")
        self.assertEqual(disassemble(enc_rem(1, 2, 3)), "REM   R1, R2, R3")
        self.assertEqual(disassemble(enc_mulq(1, 2, 14)), "MULQ  R1, R2, #14")
        self.assertEqual(disassemble(enc_divq(1, 2, 14)), "DIVQ  R1, R2, #14")
        self.assertEqual(disassemble(enc_ldb(1, 2, 5)), "LDB   R1, R2, #5")
        self.assertEqual(disassemble(enc_ldbu(1, 2, 5)), "LDBU  R1, R2, #5")
        self.assertEqual(disassemble(enc_trap(TRAP_HALT)), "HALT")


class TestAssembler(unittest.TestCase):
    """Pruebas del ensamblador independiente de dos pasadas."""

    def test_immediate_expansion_same_reg(self):
        src = """.ORIG x3000
        ADD R0, R0, #20
        .END
        """
        origin, blob, _ = assemble_code(src)
        self.assertEqual(len(blob), 2)
        instr = blob[0] | (blob[1] << 8)
        self.assertEqual(f_opcode(instr), OP_ADDI)
        self.assertEqual(f_bit7(instr), 0)  # ADDI
        self.assertEqual(f_imm7(instr), 20)

    def test_immediate_expansion_diff_reg(self):
        src = """.ORIG x3000
        ADD R2, R1, #20
        .END
        """
        origin, blob, _ = assemble_code(src)
        self.assertEqual(len(blob), 4)
        i1 = blob[0] | (blob[1] << 8)
        i2 = blob[2] | (blob[3] << 8)
        # i1: MOVI R2, #20
        self.assertEqual(f_opcode(i1), OP_ADDI)
        self.assertEqual(f_bit7(i1), 1)  # MOVI
        self.assertEqual(f_dr(i1), 2)
        self.assertEqual(f_imm7(i1), 20)
        # i2: ADD R2, R2, R1
        self.assertEqual(f_opcode(i2), OP_ADD)
        self.assertEqual(f_dr(i2), 2)
        self.assertEqual(f_sr1(i2), 2)
        self.assertEqual(f_sr2(i2), 1)

    def test_sub_immediate_expansion(self):
        src1 = """.ORIG x3000
        SUB R0, R0, #20
        .END
        """
        _, blob1, _ = assemble_code(src1)
        self.assertEqual(len(blob1), 2)
        i = blob1[0] | (blob1[1] << 8)
        self.assertEqual(f_imm7(i), -20)

        src2 = """.ORIG x3000
        SUB R2, R1, #20
        .END
        """
        _, blob2, _ = assemble_code(src2)
        self.assertEqual(len(blob2), 4)
        i1 = blob2[0] | (blob2[1] << 8)
        self.assertEqual(f_imm7(i1), -20)

    def test_alignment_with_byte(self):
        src = """.ORIG x3000
        .BYTE x80
LABEL:
        ADD R0, R0, #1
        .END
        """
        origin, blob, asm = assemble_code(src)
        self.assertEqual(origin, 0x3000)
        self.assertEqual(blob[0], 0x80)
        self.assertEqual(blob[1], 0x00)  # Relleno de paridad
        self.assertEqual(asm.symbols["LABEL"], 0x3002)

    def test_reject_divq_n_greater_16(self):
        src = """.ORIG x3000
        DIVQ R0, R1, #17
        .END
        """
        with self.assertRaises(AssemblerError) as ctx:
            assemble_code(src)
        self.assertIn("DIVQ", ctx.exception.message)
        self.assertIn("17", ctx.exception.message)

    def test_reject_duplicate_label(self):
        src = """.ORIG x3000
FOO:    ADD R0, R0, #1
FOO:    ADD R1, R1, #1
        .END
        """
        with self.assertRaises(AssemblerError) as ctx:
            assemble_code(src)
        self.assertIn("etiqueta duplicada", ctx.exception.message)

    def test_reject_undefined_label(self):
        src = """.ORIG x3000
        BR NO_EXISTE
        .END
        """
        with self.assertRaises(AssemblerError) as ctx:
            assemble_code(src)
        self.assertIn("etiqueta indefinida", ctx.exception.message)

    def test_reject_out_of_range_branch(self):
        src = """.ORIG x3000
        BR DESTINO
        .BLKW #200
DESTINO:
        HALT
        .END
        """
        with self.assertRaises(AssemblerError) as ctx:
            assemble_code(src)
        self.assertIn("offset fuera de rango", ctx.exception.message)

    def test_multi_file_and_external(self):
        src1 = """.ORIG x3000
        .EXTERNAL SUB_CALC
        JSR SUB_CALC
        HALT
        .END
        """
        src2 = """
SUB_CALC:
        ADD R0, R0, #5
        RET
        .END
        """
        with tempfile.NamedTemporaryFile("w", suffix="1.asm", delete=False, encoding="utf-8") as f1:
            f1.write(src1)
            p1 = f1.name
        with tempfile.NamedTemporaryFile("w", suffix="2.asm", delete=False, encoding="utf-8") as f2:
            f2.write(src2)
            p2 = f2.name
        try:
            asm = Assembler()
            origin, blob = asm.assemble([p1, p2])
            self.assertEqual(origin, 0x3000)
            self.assertIn("SUB_CALC", asm.symbols)
        finally:
            if os.path.exists(p1): os.remove(p1)
            if os.path.exists(p2): os.remove(p2)


class TestRoundTrip(unittest.TestCase):
    """Round-trip completo: assembly -> .hex / .bin -> sim -> verificación de salida y estado."""

    def test_full_roundtrip_program(self):
        src = """.ORIG x3000
        ; Programa de prueba integral
        LEA R0, MSG
        PUTS

        ; Expansión de inmediato largo: DR == SR1 (ADDI)
        MOVI R1, #0
        ADD R1, R1, #25

        ; Expansión de inmediato largo: DR != SR1 (MOVI + ADD)
        ADD R2, R1, #15     ; R2 = 25 + 15 = 40

        ; Llamada a subrutina con JSR y PUSHM/POPM
        JSR CALC_SUB
        ; R0 debe contener (40 * 2) = 80
        PUTI
        HALT

MSG:    .STRINGZ "R="       ; 3 bytes ('R', '=', '\0') -> deja LC en impar!
        .BYTE x42           ; 1 byte extra -> .BYTE en LC impar
        .BYTE x55           ; Otro .BYTE que deja LC en impar!

CALC_SUB:                   ; Requiere alineación par obligatoria insertando 0x00
        PUSHM {R1, R2, R7}
        ADD R0, R2, R2      ; R0 = 40 + 40 = 80
        POPM {R1, R2, R7}
        RET
        .END
        """
        asm = Assembler()
        with tempfile.NamedTemporaryFile("w", suffix=".asm", delete=False, encoding="utf-8") as f:
            f.write(src)
            asm_path = f.name
        hex_path = asm_path.replace(".asm", ".hex")
        bin_path = asm_path.replace(".asm", ".bin")

        try:
            origin, blob = asm.assemble([asm_path])
            write_hex_file(hex_path, origin, blob)
            write_bin_file(bin_path, origin, blob)

            # Validar que los 2 primeros bytes de .hex y .bin sean .ORIG (0x3000) en Little-Endian: 00 30
            with open(bin_path, "rb") as bf:
                header = bf.read(2)
                self.assertEqual(header, bytes([0x00, 0x30]))

            # Carga mediante sim.load_image
            orig_hex, blob_hex = load_image(hex_path)
            orig_bin, blob_bin = load_image(bin_path)
            self.assertEqual(orig_hex, 0x3000)
            self.assertEqual(orig_bin, 0x3000)
            self.assertEqual(blob_hex, blob_bin)

            # Ejecución en CPU
            out = []
            cpu = CPU(output_fn=out.append)
            cpu.load_program(orig_hex, blob_hex)
            cpu.run(1000)

            # Salida esperada: "R=80"
            self.assertEqual("".join(out), "R=80")
            self.assertEqual(cpu.regs[0], 80)
            self.assertEqual(cpu.regs[1], 25)
            self.assertEqual(cpu.regs[2], 40)
            self.assertEqual(cpu.regs[SP_REG], 0xFE00)  # SP intacto tras PUSHM/POPM
        finally:
            for p in (asm_path, hex_path, bin_path):
                if os.path.exists(p):
                    os.remove(p)

    def test_chained_trampoline_branch(self):
        """Salto largo mediante isla de salto (trampolín BR incondicional) sin modificar R0..R7."""
        src = """.ORIG x3000
        MOVI R0, #10
        MOVI R1, #20
        MOVI R2, #30
        ADD R0, R0, #0      ; P=1
        BRP TRAMPOLIN
        HALT

        ; Relleno intermedio
        .BLKW #70

TRAMPOLIN:
        BRnzp DESTINO_FINAL

        .BLKW #70

DESTINO_FINAL:
        MOVI R3, #42
        HALT
        .END
        """
        origin, blob, _ = assemble_code(src)
        cpu = CPU()
        cpu.load_program(origin, blob)
        cpu.run(1000)

        # Destino final alcanzado, registros preservados
        self.assertEqual(cpu.regs[0], 10)
        self.assertEqual(cpu.regs[1], 20)
        self.assertEqual(cpu.regs[2], 30)
        self.assertEqual(cpu.regs[3], 42)


if __name__ == "__main__":
    unittest.main()
