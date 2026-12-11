"""
Pruebas de lc3/simulator/cpu.py: instrucciones, PC, N/Z/P, memoria y control.

Casi todos los programas son Assembly LC-3 real que pasa por el ensamblador y el
linker (tests/_lc3_support.py). Los resultados esperados están calculados a mano.
"""

import unittest

from lc3.simulator.cpu import LC3CPU
from lc3.simulator.errors import CPUHaltedError
from lc3.simulator.memory import DevicePolicy, LC3Memory
from lc3.simulator.registers import Condition
from lc3.simulator.result import StopReason
from tests._lc3_support import cpu_for, run_asm

N, Z, P = Condition.N, Condition.Z, Condition.P


def regs(source, **options):
    result = run_asm(".ORIG x3000\n" + source + "\nHALT", **options)
    assert result.ok, result
    return result


# ======================================================================
# Operaciones
# ======================================================================
class TestOperate(unittest.TestCase):

    def test_add_register_and_immediate(self):
        r = regs("ADD R1, R1, #7\nADD R2, R2, #-3\nADD R3, R1, R2")
        self.assertEqual(r.registers[1:4], (7, 0xFFFD, 4))
        self.assertIs(r.condition, P)

    def test_add_immediate_limits_and_sign_extension(self):
        r = regs("ADD R1, R1, #15\nADD R2, R2, #-16")
        self.assertEqual(r.registers[1:3], (15, 0xFFF0))
        self.assertIs(r.condition, N)

    def test_add_modular_overflow(self):
        r = regs("LD R1, MAX\nADD R1, R1, #1\nLD R2, ALL\nADD R2, R2, #1\nHALT\n"
                 "MAX .FILL x7FFF\nALL .FILL xFFFF")
        self.assertEqual(r.registers[1:3], (0x8000, 0x0000))    # x7FFF+1 = x8000; xFFFF+1 = 0
        self.assertIs(r.condition, Z)

    def test_add_overflow_sets_n(self):
        r = regs("LD R1, MAX\nADD R1, R1, #1\nHALT\nMAX .FILL x7FFF")
        self.assertIs(r.condition, N)

    def test_and(self):
        r = regs("LD R1, V\nAND R2, R1, #-2\nAND R3, R1, R1\nAND R4, R1, #0\nHALT\nV .FILL x00FF")
        self.assertEqual(r.registers[2:5], (0x00FE, 0x00FF, 0))  # #-2 se extiende: xFFFE
        self.assertIs(r.condition, Z)

    def test_not(self):
        r = regs("NOT R1, R1\nLD R2, V\nNOT R3, R2\nHALT\nV .FILL x0F0F")
        self.assertEqual((r.registers[1], r.registers[3]), (0xFFFF, 0xF0F0))
        self.assertIs(r.condition, N)
        self.assertIs(regs("NOT R1, R1\nNOT R1, R1").condition, Z)

    def test_destination_can_be_a_source(self):
        self.assertEqual(regs("ADD R1, R1, #3\nADD R1, R1, R1").registers[1], 6)


class TestConditionCodes(unittest.TestCase):

    def test_the_three_cases(self):
        self.assertIs(regs("ADD R0, R0, #1").condition, P)
        self.assertIs(regs("ADD R0, R0, #0").condition, Z)
        self.assertIs(regs("ADD R0, R0, #-1").condition, N)

    def test_loads_set_cc(self):
        self.assertIs(regs("LD R0, V\nHALT\nV .FILL #-5").condition, N)
        self.assertIs(regs("ADD R1, R1, #1\nLD R0, V\nHALT\nV .FILL #0").condition, Z)
        self.assertIs(regs("LEA R0, V\nLDR R1, R0, #0\nHALT\nV .FILL #9").condition, P)
        self.assertIs(regs("LDI R0, PTR\nHALT\nPTR .FILL V\nV .FILL x8000").condition, N)

    def test_lea_sets_cc_in_the_second_edition_profile(self):
        self.assertIs(regs("ADD R1, R1, #-1\nLEA R0, V\nHALT\nV .FILL #0").condition, P)

    def test_instructions_that_keep_cc(self):
        programs = {
            "ST": "ADD R1, R1, #-1\nST R1, V\nHALT\nV .FILL #0",
            "STR": "ADD R1, R1, #-1\nLEA R2, V\nADD R1, R1, #0\nSTR R1, R2, #0\nHALT\nV .FILL #0",
            "STI": "ADD R1, R1, #-1\nSTI R1, P\nHALT\nP .FILL V\nV .FILL #0",
            "BR": "ADD R1, R1, #-1\nBRp X\nX HALT",
            "JSR": "ADD R1, R1, #-1\nJSR S\nHALT\nS RET",
            "JMP": "LEA R2, X\nADD R1, R1, #-1\nJMP R2\nX HALT",
            "TRAP": "ADD R1, R1, #-1\nOUT",
        }
        for name, program in programs.items():
            with self.subTest(instruction=name):
                self.assertIs(run_asm(".ORIG x3000\n" + program + "\nHALT").condition, N)


# ======================================================================
# Saltos y PC
# ======================================================================
class TestBranches(unittest.TestCase):

    def test_every_variant_taken_or_not_for_each_condition(self):
        setups = {N: "ADD R0, R0, #-1", Z: "AND R0, R0, #0", P: "ADD R0, R0, #1"}
        masks = {"BRn": 4, "BRz": 2, "BRp": 1, "BRnz": 6, "BRnp": 5, "BRzp": 3,
                 "BRnzp": 7, "BR": 7}
        for condition, setup in setups.items():
            for mnemonic, mask in masks.items():
                with self.subTest(condition=condition.name, branch=mnemonic):
                    # R5 = 1 si NO se tomó el salto (se ejecuta la instrucción intermedia)
                    r = regs(f"{setup}\n{mnemonic} SKIP\nADD R5, R5, #1\nSKIP HALT")
                    taken = bool(mask & condition.value)
                    self.assertEqual(r.registers[5], 0 if taken else 1)

    def test_br_with_nzp_000_never_branches(self):
        r = regs(".FILL x0000\nADD R5, R5, #1")           # x0000 = BR con nzp=000
        self.assertEqual(r.registers[5], 1)

    def test_backward_branch_loop(self):
        r = regs("ADD R1, R1, #5\nLOOP ADD R2, R2, #2\nADD R1, R1, #-1\nBRp LOOP")
        self.assertEqual(r.registers[1:3], (0, 10))

    def test_offsets_use_the_incremented_pc(self):
        # LD en x3000: PC incrementado = x3001; offset +1 -> x3002
        r = regs("LD R0, #1\nHALT\n.FILL x1234")
        self.assertEqual(r.registers[0], 0x1234)
        # BR #0 no salta "a sí mismo": sigue en la siguiente
        self.assertEqual(regs("BRnzp #0\nADD R5, R5, #1").registers[5], 1)
        # BR #-1 vuelve a la misma instrucción: ciclo infinito
        self.assertEqual(run_asm(".ORIG x3000\nBRnzp #-1", max_steps=50).pc, 0x3000)

    def test_jmp_and_ret(self):
        r = regs("LEA R3, X\nJMP R3\nADD R5, R5, #1\nX ADD R6, R6, #0")
        self.assertEqual(r.registers[5], 0)

    def test_jsr_saves_return_address_and_ret_comes_back(self):
        # x3000 JSR SUB; x3001 ADD R2; x3002 HALT; x3003 SUB
        result = run_asm(".ORIG x3000\nJSR SUB\nADD R2, R2, #1\nHALT\nSUB ADD R1, R1, #9\nRET")
        self.assertEqual(result.registers[1:3], (9, 1))
        self.assertEqual(result.registers[7], 0x3003)       # el HALT final pisa R7
        cpu = cpu_for(".ORIG x3000\nJSR SUB\nHALT\nSUB RET")
        cpu.step()
        self.assertEqual((cpu.registers.pc, cpu.registers.read(7)), (0x3002, 0x3001))

    def test_jsr_backwards(self):
        r = regs("BR MAIN\nSUB ADD R1, R1, #1\nRET\nMAIN JSR SUB\nJSR SUB")
        self.assertEqual(r.registers[1], 2)

    def test_jsrr_and_jsrr_r7(self):
        cpu = cpu_for(".ORIG x3000\nLEA R7, SUB\nJSRR R7\nHALT\nSUB RET")
        cpu.step()
        cpu.step()                                          # JSRR R7: destino leído antes
        self.assertEqual((cpu.registers.pc, cpu.registers.read(7)), (0x3003, 0x3002))

    def test_pc_wraps_around_xffff(self):
        memory = LC3Memory(DevicePolicy.FLAT)
        memory.write(0xFFFF, 0x1261)                        # ADD R1, R1, #1
        memory.write(0x0000, 0xF025)                        # HALT
        cpu = LC3CPU(memory, pc=0xFFFF)
        self.assertIs(cpu.run(10), StopReason.HALTED)
        self.assertEqual((cpu.registers.read(1), cpu.registers.pc), (1, 0x0001))


# ======================================================================
# Memoria
# ======================================================================
class TestMemoryInstructions(unittest.TestCase):

    def test_ld_st(self):
        cpu = cpu_for(".ORIG x3000\nLD R1, A\nADD R1, R1, #1\nST R1, B\nHALT\nA .FILL #41\nB .FILL #0")
        cpu.run(100)
        self.assertEqual(cpu.memory.read(0x3005), 42)

    def test_ldi_sti_indirect(self):
        cpu = cpu_for(".ORIG x3000\nLDI R1, PA\nADD R1, R1, R1\nSTI R1, PB\nHALT\n"
                      "PA .FILL A\nPB .FILL B\nA .FILL #21\nB .FILL #0")
        cpu.run(100)
        self.assertEqual(cpu.registers.read(1), 42)
        self.assertEqual(cpu.memory.read(0x3007), 42)

    def test_ldr_str_with_negative_offset(self):
        cpu = cpu_for(".ORIG x3000\nLEA R2, FIN\nLDR R1, R2, #-2\nSTR R1, R2, #-1\nHALT\n"
                      "A .FILL #7\nB .FILL #0\nFIN .FILL #0")
        cpu.run(100)
        self.assertEqual((cpu.registers.read(1), cpu.memory.read(0x3005)), (7, 7))

    def test_effective_addresses_wrap_modulo_2_16(self):
        cpu = cpu_for(".ORIG x3000\nADD R1, R1, #-1\nADD R2, R2, #9\nSTR R2, R1, #1\n"
                      "LDR R3, R1, #1\nHALT")
        cpu.run(100)                                        # xFFFF + 1 = x0000
        self.assertEqual((cpu.memory.read(0x0000), cpu.registers.read(3)), (9, 9))

    def test_lea_does_not_read_memory(self):
        r = regs("LEA R0, X\nHALT\nX .FILL #0")
        self.assertEqual(r.registers[0], 0x3002)

    def test_stack_push_and_pop_with_r6(self):
        result = run_asm(".ORIG x3000\nADD R0, R0, #5\nADD R6, R6, #-1\nSTR R0, R6, #0\n"
                         "AND R0, R0, #0\nLDR R1, R6, #0\nADD R6, R6, #1\nHALT")
        self.assertEqual((result.registers[1], result.registers[6]), (5, 0xFE00))

    def test_device_region_is_an_execution_error(self):
        result = run_asm(".ORIG x3000\nAND R6, R6, #0\nADD R6, R6, #-1\nSTR R0, R6, #0\nHALT")
        self.assertIs(result.stop_reason, StopReason.ERROR)
        self.assertEqual((result.error.type, result.error.address, result.error.pc),
                         ("DeviceAccessError", 0xFFFF, 0x3002))
        indirect = run_asm(".ORIG x3000\nLDI R0, P\nHALT\nP .FILL xFE00")
        self.assertEqual(indirect.error.type, "DeviceAccessError")

    def test_flat_policy_allows_the_device_region(self):
        result = run_asm(".ORIG x3000\nLDI R0, P\nHALT\nP .FILL xFE00",
                         device_policy=DevicePolicy.FLAT)
        self.assertTrue(result.ok)


# ======================================================================
# Errores del programa y excepciones precisas
# ======================================================================
class TestProgramErrors(unittest.TestCase):

    def test_illegal_opcode(self):
        result = run_asm(".ORIG x3000\nADD R1, R1, #1\n.FILL xD000\nHALT")
        self.assertIs(result.stop_reason, StopReason.ERROR)
        self.assertEqual((result.error.type, result.error.pc, result.pc),
                         ("IllegalOpcodeError", 0x3001, 0x3001))
        self.assertEqual(result.instruction_count, 1)

    def test_rti_in_user_mode(self):
        result = run_asm(".ORIG x3000\nRTI")
        self.assertEqual(result.error.type, "PrivilegeViolationError")

    def test_unknown_trap(self):
        result = run_asm(".ORIG x3000\nTRAP x26")
        self.assertEqual((result.error.type, result.registers[7]), ("UnknownTrapError", 0))

    def test_failing_instruction_leaves_no_partial_changes(self):
        cpu = cpu_for(".ORIG x3000\nADD R1, R1, #3\nLDI R1, P\nHALT\nP .FILL xFE00")
        cpu.run(100)
        state = cpu.state
        self.assertEqual((state.pc, state.registers[1], state.condition, state.instruction_count),
                         (0x3001, 3, P, 1))


# ======================================================================
# Control de ejecución
# ======================================================================
class TestControl(unittest.TestCase):

    PROGRAM = ".ORIG x3000\nADD R1, R1, #1\nADD R1, R1, #1\nHALT"

    def test_step_by_step_with_state(self):
        cpu = cpu_for(self.PROGRAM)
        decoded = cpu.step()
        self.assertEqual(decoded.mnemonic, "ADD")
        self.assertEqual((cpu.state.pc, cpu.state.registers[1], cpu.state.instruction_count),
                         (0x3001, 1, 1))
        cpu.step()
        cpu.step()
        self.assertTrue(cpu.state.halted)
        with self.assertRaises(CPUHaltedError):
            cpu.step()

    def test_run_n_instructions_then_continue(self):
        cpu = cpu_for(self.PROGRAM)
        self.assertIs(cpu.run(2), StopReason.STEP_LIMIT)
        self.assertEqual(cpu.instruction_count, 2)
        self.assertIs(cpu.run(10), StopReason.HALTED)
        self.assertEqual(cpu.instruction_count, 3)
        self.assertIs(cpu.run(10), StopReason.HALTED)       # ya detenida: no ejecuta nada

    def test_run_until_halt(self):
        result = run_asm(self.PROGRAM)
        self.assertTrue(result.ok)
        self.assertEqual((result.instruction_count, result.pc), (3, 0x3003))
        self.assertEqual(dict(result.instruction_counts), {"ADD": 2, "TRAP": 1})
        self.assertEqual(dict(result.trap_counts), {0x25: 1})
        self.assertEqual(result.os_instructions, 0)
        self.assertIsNone(result.error)

    def test_infinite_loop_stops_at_the_limit(self):
        result = run_asm(".ORIG x3000\nLOOP ADD R1, R1, #1\nBR LOOP", max_steps=1000)
        self.assertIs(result.stop_reason, StopReason.STEP_LIMIT)
        self.assertEqual((result.instruction_count, result.registers[1]), (1000, 500))
        self.assertFalse(result.ok)

    def test_invalid_max_steps(self):
        cpu = cpu_for(self.PROGRAM)
        for bad in (0, -1, True, 1.5):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    cpu.run(bad)

    def test_result_is_immutable(self):
        result = run_asm(self.PROGRAM)
        with self.assertRaises(AttributeError):
            result.stop_reason = StopReason.ERROR
        with self.assertRaises(TypeError):
            result.instruction_counts["ADD"] = 0

    def test_memory_argument_type(self):
        with self.assertRaises(TypeError):
            LC3CPU(memory=bytearray(10))


if __name__ == "__main__":
    unittest.main()
