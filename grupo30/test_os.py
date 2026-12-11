"""
test_os.py - Suite de pruebas unitarias e integración para el modo contar_os
============================================================================
Valida:
  - No-regresión con contar_os=False por defecto (1 TRAP = 1 instrucción, sin cargar OS).
  - Ensamblado y mapa de memoria sin colisiones de os_rutinas.asm.
  - Ejecución real de las 6 rutinas OS (GETC, OUT, PUTS, IN, HALT, PUTI) con MMIO,
    preservación de registros, preservación de banderas NZP y desglose usuario vs. OS.
  - Integración con Debugger, sim.py CLI y los benchmarks completos (base y opt).
"""

import io
import os
import re
import unittest
from contextlib import redirect_stdout

from core import CPU, MemoryAccessException, TrapException, load_os_image
from debugger import Debugger
from isa import *
import sim


REPO_DIR = os.path.dirname(os.path.abspath(__file__))


def prog(words):
    return b"".join(w.to_bytes(2, "little") for w in words)


class TestOSDefaultDisabled(unittest.TestCase):
    """Verifica que contar_os=False sea el valor por defecto y no altere el comportamiento base."""

    def test_default_flag_is_false_and_no_os_loaded(self):
        cpu = CPU()
        self.assertFalse(cpu.contar_os)
        self.assertIsNone(cpu.mem.mmio_read16)
        self.assertIsNone(cpu.mem.mmio_write16)
        # TVT y zona OS permanecen en cero cuando contar_os=False
        self.assertEqual(cpu.mem.peek16(OS_TVT_BASE + TRAP_OUT * 2), 0)
        self.assertEqual(cpu.mem.peek16(OS_CODE_ORIG), 0)

    def test_one_trap_equals_one_instruction_when_disabled(self):
        out = []
        cpu = CPU(output_fn=out.append)
        cpu.load_program(0x3000, prog([
            enc_movi(0, ord("5")),
            enc_trap(TRAP_OUT),
            enc_trap(TRAP_HALT),
        ]))
        cpu.run(100)
        st = cpu.stats()
        self.assertEqual("".join(out), "5")
        self.assertEqual(st["instrucciones"], 3)
        self.assertEqual(st["instrucciones_usuario"], 3)
        self.assertEqual(st["instrucciones_os"], 0)
        self.assertEqual(st["palabras_buscadas"], 3)


class TestOSRoutinesEnabled(unittest.TestCase):
    """Pruebas exhaustivas de las rutinas de OS en os_rutinas.asm con contar_os=True."""

    def test_os_image_memory_map_and_collision_guard(self):
        origin, blob, syms = load_os_image()
        self.assertEqual(origin, 0x0000)
        # Debe entrar holgadamente antes de 0x3000 y de la pila en 0xFE00
        self.assertLess(origin + len(blob), 0x1000)
        for name in ("OS_TRAP_GETC", "OS_TRAP_OUT", "OS_TRAP_PUTS",
                     "OS_TRAP_IN", "OS_TRAP_HALT", "OS_TRAP_PUTI"):
            self.assertIn(name, syms.values())

        cpu = CPU(contar_os=True)
        with self.assertRaises(MemoryAccessException):
            cpu.load_program(0x0400, b"\x00\x00")

    def test_trap_out_and_nzp_reg_preservation(self):
        out = []
        cpu = CPU(output_fn=out.append, contar_os=True)
        # Setea R0='+' (43), R1=0x1234, R2=0x5678 y NZP=N (MOVI R3, #-1) antes de OUT
        cpu.load_program(0x3000, prog([
            enc_movi(0, ord("+")),
            enc_movi(3, -1),          # deja N=1, Z=0, P=0
            enc_trap(TRAP_OUT),       # PC+2 = 0x3006 -> R7=0x3006, NZP debe seguir N=1
            enc_br(FL_N, 1),          # debe saltar si NZP fue preservado
            enc_movi(4, 17),          # NO debe ejecutarse
            enc_movi(5, 42),          # SI debe ejecutarse
            enc_trap(TRAP_HALT),
        ]))
        cpu.regs[1] = 0x1234
        cpu.regs[2] = 0x5678
        cpu.run(5000)

        self.assertEqual("".join(out), "+\nHALT\n")
        self.assertEqual(cpu.regs[0], ord("+"))
        self.assertEqual(cpu.regs[1], 0x1234)
        self.assertEqual(cpu.regs[2], 0x5678)
        self.assertEqual(cpu.regs[4], 0)
        self.assertEqual(cpu.regs[5], 42)
        self.assertEqual(cpu.regs[SP_REG], SP_INIT)
        self.assertEqual(cpu.regs[LINK_REG], 0x300E)
        self.assertEqual(cpu.pc, 0x300E)
        self.assertEqual(cpu.user_instr_count, 6)
        # OUT (9) + HALT (64) = 73 instrucciones de OS
        self.assertEqual(cpu.os_instr_count, 73)
        self.assertEqual(cpu.instr_count, 79)

    def test_trap_puts_empty_and_packed_string(self):
        out = []
        cpu = CPU(output_fn=out.append, contar_os=True)
        cpu.load_program(0x3000, prog([
            enc_trap(TRAP_PUTS),
            enc_trap(TRAP_HALT),
        ]))
        # Cadena "Hola!" en memoria de usuario (empaquetada 1 byte/char + '\0')
        cpu.mem.load_bytes(0x4000, b"Hola!\0")
        cpu.regs[0] = 0x4000
        cpu.regs[1] = 0xABCD
        cpu.n, cpu.z, cpu.p = False, False, True
        cpu.run(5000)

        self.assertEqual("".join(out), "Hola!\nHALT\n")
        self.assertEqual(cpu.regs[0], 0x4000)
        self.assertEqual(cpu.regs[1], 0xABCD)
        self.assertEqual(cpu.regs[LINK_REG], 0x3004)
        self.assertEqual(cpu.pc, 0x3004)
        self.assertTrue(cpu.p and not cpu.n and not cpu.z)
        # PUTS("Hola!") = 12 + 5*6 = 42; HALT = 64 -> 106 OS instr
        self.assertEqual(cpu.user_instr_count, 2)
        self.assertEqual(cpu.os_instr_count, 106)

        # Cadena vacía ""
        out2 = []
        cpu2 = CPU(output_fn=out2.append, contar_os=True)
        cpu2.load_program(0x3000, prog([enc_trap(TRAP_PUTS), enc_trap(TRAP_HALT)]))
        cpu2.mem.load_bytes(0x4000, b"\0")
        cpu2.regs[0] = 0x4000
        cpu2.run(5000)
        self.assertEqual("".join(out2), "\nHALT\n")
        # PUTS("") = 12; HALT = 64 -> 76 OS instr
        self.assertEqual(cpu2.os_instr_count, 76)

    def test_trap_puti_zero_positive_negative_and_min_int16(self):
        cases = [0, 1, 7, 10, 42, 100, 1234, 32767, -1, -9, -10, -100, -1234, -32767, -32768]
        for val in cases:
            with self.subTest(val=val):
                out = []
                cpu = CPU(output_fn=out.append, contar_os=True)
                cpu.load_program(0x3000, prog([
                    enc_trap(TRAP_PUTI),
                    enc_trap(TRAP_HALT),
                ]))
                uval = to_uint16(val)
                cpu.regs[0] = uval
                cpu.regs[1] = 0x1111
                cpu.regs[2] = 0x2222
                cpu.regs[3] = 0x3333
                cpu.regs[4] = 0x4444
                cpu.regs[5] = 0x5555
                cpu.n, cpu.z, cpu.p = True, False, False
                cpu.run(5000)

                self.assertEqual("".join(out), f"{val}\nHALT\n")
                self.assertEqual(cpu.regs[0], uval)
                self.assertEqual(cpu.regs[1], 0x1111)
                self.assertEqual(cpu.regs[2], 0x2222)
                self.assertEqual(cpu.regs[3], 0x3333)
                self.assertEqual(cpu.regs[4], 0x4444)
                self.assertEqual(cpu.regs[5], 0x5555)
                self.assertEqual(cpu.regs[SP_REG], SP_INIT)
                self.assertEqual(cpu.regs[LINK_REG], 0x3004)
                self.assertEqual(cpu.pc, 0x3004)
                self.assertTrue(cpu.n and not cpu.z and not cpu.p)
                self.assertEqual(cpu.user_instr_count, 2)
                self.assertGreater(cpu.os_instr_count, 64)

    def test_trap_getc_and_in(self):
        # GETC sin eco
        out = []
        chars = iter([ord("K")])
        cpu = CPU(output_fn=out.append, input_fn=lambda: next(chars), contar_os=True)
        cpu.load_program(0x3000, prog([enc_trap(TRAP_GETC), enc_trap(TRAP_HALT)]))
        cpu.regs[1] = 0xBEEF
        cpu.run(5000)
        self.assertEqual(cpu.regs[0], ord("K"))
        self.assertEqual(cpu.regs[1], 0xBEEF)
        self.assertEqual("".join(out), "\nHALT\n")
        # GETC (7) + HALT (64) = 71 OS instr
        self.assertEqual(cpu.os_instr_count, 71)

        # IN con prompt y eco
        out2 = []
        chars2 = iter([ord("Q")])
        cpu2 = CPU(output_fn=out2.append, input_fn=lambda: next(chars2), contar_os=True)
        cpu2.load_program(0x3000, prog([enc_trap(TRAP_IN), enc_trap(TRAP_HALT)]))
        cpu2.regs[1] = 0xCAFE
        cpu2.run(5000)
        self.assertEqual(cpu2.regs[0], ord("Q"))
        self.assertEqual(cpu2.regs[1], 0xCAFE)
        self.assertEqual("".join(out2), "Input a character: Q\nHALT\n")

    def test_unimplemented_trap_raises_in_both_modes(self):
        for flag in (False, True):
            with self.subTest(contar_os=flag):
                cpu = CPU(contar_os=flag)
                cpu.load_program(0x3000, prog([enc_trap(0x24), enc_trap(TRAP_HALT)]))
                with self.assertRaises(TrapException):
                    cpu.step()

    def test_os_source_clarity_and_explicit_mcr_and_digit_counter(self):
        with open(os.path.join(REPO_DIR, "os_rutinas.asm"), "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("OS_MCR_ADDR", src)
        self.assertIn("OS_MCR_MASK", src)
        self.assertNotIn("STR  R7, R7, #-1", src)
        self.assertNotIn("CMP  R4, R5", src)


class TestOSIntegration(unittest.TestCase):
    """Integración de contar_os en Debugger, sim.py y benchmarks completos."""

    def test_debugger_toggle_and_symbols(self):
        dbg = Debugger()
        self.assertFalse(dbg.cpu.contar_os)
        blob = prog([enc_movi(0, ord("7")), enc_trap(TRAP_OUT), enc_trap(TRAP_HALT)])
        dbg.load_program(0x3000, blob)
        dbg.run_until_break()
        self.assertEqual("".join(dbg.output_buffer), "7")
        self.assertEqual(dbg.cpu.instr_count, 3)
        self.assertEqual(dbg.cpu.os_instr_count, 0)

        dbg.set_contar_os(True)
        self.assertTrue(dbg.cpu.contar_os)
        self.assertIn("OS_TRAP_OUT", dbg.cpu.symbols.values())
        dbg.run_until_break()
        self.assertEqual("".join(dbg.output_buffer), "7\nHALT\n")
        self.assertEqual(dbg.cpu.user_instr_count, 3)
        self.assertEqual(dbg.cpu.os_instr_count, 73)

    def test_sim_cli_default_and_contar_os(self):
        demo_hex = os.path.join(REPO_DIR, "examples", "benchmark_demo.hex")

        buf_off = io.StringIO()
        with redirect_stdout(buf_off):
            rc_off = sim.main([demo_hex])
        self.assertEqual(rc_off, 0)
        txt_off = buf_off.getvalue()
        self.assertIn("Test Q1.14: 8192", txt_off)
        self.assertIn("  instrucciones: 16", txt_off)
        self.assertIn("  memoria_programa_bytes: 52", txt_off)
        self.assertIn("  memoria_pila_datos_bytes: 4", txt_off)
        self.assertIn("  memoria_usuario_bytes: 56", txt_off)
        self.assertNotIn("instrucciones_os", txt_off)

        buf_on = io.StringIO()
        with redirect_stdout(buf_on):
            rc_on = sim.main([demo_hex, "--contar-os"])
        self.assertEqual(rc_on, 0)
        txt_on = buf_on.getvalue()
        self.assertIn("Test Q1.14: 8192\n\nHALT\n", txt_on)
        self.assertIn("  instrucciones: 289", txt_on)
        self.assertIn("  instrucciones_usuario: 16", txt_on)
        self.assertIn("  instrucciones_os: 273", txt_on)
        self.assertIn("  memoria_programa_bytes: 52", txt_on)
        self.assertIn("  memoria_pila_datos_bytes: 4", txt_on)
        self.assertIn("  memoria_usuario_bytes: 56", txt_on)

    def test_benchmarks_base_and_opt_both_modes(self):
        expected = [
            ("benchmark_base/benchmark.hex", 356815, 11590, 368405, 13290, 13332),
            ("benchmark_opt/benchmark.hex", 16485, 11590, 28075, 9202, 9246),
        ]
        for rel_path, exp_user, exp_os, exp_total, exp_prog_b, exp_user_mem in expected:
            full_path = os.path.join(REPO_DIR, rel_path)
            if rel_path.startswith("benchmark_base/") and not os.path.exists(full_path):
                continue
            with self.subTest(benchmark=rel_path):
                origin, blob = sim.load_image(full_path)

                out_f = []
                cpu_f = CPU(output_fn=out_f.append, contar_os=False)
                cpu_f.load_program(origin, blob)
                cpu_f.run()

                out_t = []
                cpu_t = CPU(output_fn=out_t.append, contar_os=True)
                cpu_t.load_program(origin, blob)
                cpu_t.run()

                st_f = cpu_f.stats()
                st_t = cpu_t.stats()
                self.assertEqual(cpu_f.instr_count, exp_user)
                self.assertEqual(cpu_f.os_instr_count, 0)
                self.assertEqual(cpu_t.user_instr_count, exp_user)
                self.assertEqual(cpu_t.os_instr_count, exp_os)
                self.assertEqual(cpu_t.instr_count, exp_total)
                self.assertEqual(st_f["memoria_programa_bytes"], exp_prog_b)
                self.assertEqual(st_t["memoria_programa_bytes"], exp_prog_b)
                self.assertEqual(st_f["memoria_pila_datos_bytes"], exp_user_mem - exp_prog_b)
                self.assertEqual(st_t["memoria_pila_datos_bytes"], exp_user_mem - exp_prog_b)
                self.assertEqual(st_f["memoria_usuario_bytes"], exp_user_mem)
                self.assertEqual(st_t["memoria_usuario_bytes"], exp_user_mem)
                self.assertEqual("".join(out_t), "".join(out_f) + "\nHALT\n")
                self.assertEqual(cpu_t.regs, cpu_f.regs)
                self.assertEqual(cpu_t.pc, cpu_f.pc)
                self.assertEqual((cpu_t.n, cpu_t.z, cpu_t.p), (cpu_f.n, cpu_f.z, cpu_f.p))

    def test_debugger_symbol_resolution_and_memory_slice(self):
        dbg = Debugger()
        blob = prog([enc_movi(0, 1), enc_movi(1, 2), enc_trap(TRAP_HALT)])
        syms = {
            "G18_BOOTH-MULT_BOOTH": 0x3002,
            "MULT_BOOTH": 0x3002,
            "MAIN": 0x3000,
        }
        dbg.load_program(0x3000, blob, syms)
        self.assertEqual(dbg.get_addr_label(0x3002), "G18_BOOTH-MULT_BOOTH")
        self.assertEqual(dbg.resolve_target("x3002"), 0x3002)
        self.assertEqual(dbg.resolve_target("0x3002"), 0x3002)
        self.assertEqual(dbg.resolve_target("3002"), 0x3002)
        self.assertEqual(dbg.resolve_target("x3002 | G18_BOOTH-MULT_BOOTH"), 0x3002)
        self.assertEqual(dbg.resolve_target("booth"), 0x3002)
        self.assertEqual(dbg.resolve_target("MAIN"), 0x3000)

        rows = dbg.get_memory_slice(0xFFF8, 16)
        self.assertEqual([r[0] for r in rows], [0xFFF8, 0xFFFA, 0xFFFC, 0xFFFE])

        # Dirección interior de una subrutina muestra la subrutina propietaria + offset
        self.assertEqual(dbg.get_addr_label(0x3004), "↳ G18_BOOTH-MULT_BOOTH +2")

        # En modo OS también anota TVT y MMIO
        dbg.set_contar_os(True)
        self.assertIn("TVT: PUTS", dbg.get_addr_label(0x0044))
        self.assertEqual(dbg.get_addr_label(MMIO_MCR), "MMIO: MCR")

    def test_embedded_hex_symbols_roundtrip(self):
        opt_hex = os.path.join(REPO_DIR, "benchmark_opt", "benchmark.hex")
        syms = sim.load_hex_symbols(opt_hex)
        self.assertIn("G1_CORDIC_DIVISION-CORDIC_DIV", syms)
        self.assertIn("G18_BOOTH-MULT_BOOTH", syms)
        self.assertIn("MULT_BOOTH", syms)
        self.assertEqual(syms["G18_BOOTH-MULT_BOOTH"], syms["MULT_BOOTH"])

    def test_no_external_group_reference_in_repository(self):
        pat = re.compile(r"grupo\s*" + "8" + r"|grupo\s*" + "ocho", re.IGNORECASE)
        matches = []
        for root, dirs, files in os.walk(REPO_DIR):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
            for name in files:
                if name.endswith((".py", ".md", ".txt", ".asm")):
                    fpath = os.path.join(root, name)
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                        if pat.search(f.read()):
                            matches.append(os.path.relpath(fpath, REPO_DIR))
        self.assertEqual(matches, [])


if __name__ == "__main__":
    unittest.main()
