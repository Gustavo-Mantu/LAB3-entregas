"""
Pruebas de carga de imágenes enlazadas e integración ensamblador + linker + CPU.
"""

import unittest

from lc3.simulator.memory import DevicePolicy, LC3Memory
from lc3.simulator.registers import Condition
from lc3.simulator.result import StopReason
from lc3.simulator.runner import (
    DEFAULT_STACK_POINTER,
    create_cpu,
    load_image,
    run_image,
)
from lc3.simulator.console import BufferedConsole
from tests._lc3_support import build_image, cpu_for, run_asm


class TestLoading(unittest.TestCase):

    def test_words_go_to_their_addresses(self):
        image = build_image(".ORIG x3000\nADD R1, R1, #1\nHALT\n.FILL xBEEF")
        memory = LC3Memory()
        load_image(memory, image)
        self.assertEqual([memory.read(a) for a in range(0x3000, 0x3003)],
                         [0x1261, 0xF025, 0xBEEF])
        self.assertEqual(memory.words_written, 3)

    def test_initial_state(self):
        cpu = cpu_for(".ORIG x4000\nHALT")
        state = cpu.state
        self.assertEqual(state.pc, 0x4000)                  # image.entry, no x3000 fijo
        self.assertEqual(state.registers, (0, 0, 0, 0, 0, 0, DEFAULT_STACK_POINTER, 0))
        self.assertEqual(DEFAULT_STACK_POINTER, 0xFE00)
        self.assertIs(state.condition, Condition.Z)
        self.assertEqual((state.halted, state.instruction_count), (False, 0))

    def test_entry_of_a_relocatable_root(self):
        image = build_image("HALT", origin=0x5000)
        self.assertEqual(create_cpu(image).registers.pc, 0x5000)

    def test_stack_pointer_is_configurable(self):
        self.assertEqual(cpu_for(".ORIG x3000\nHALT", stack_pointer=0x4000).registers.read(6),
                         0x4000)
        self.assertEqual(cpu_for(".ORIG x3000\nHALT", stack_pointer=None).registers.read(6), 0)

    def test_image_in_the_device_region(self):
        image = build_image(".BLKW #2\nHALT", origin=0xFDFE)       # 3 palabras: xFDFE..xFE00
        with self.assertRaises(ValueError):
            create_cpu(image)
        self.assertEqual(create_cpu(image, device_policy=DevicePolicy.FLAT).registers.pc, 0xFDFE)

    def test_usage_errors(self):
        image = build_image(".ORIG x3000\nHALT")
        with self.assertRaises(TypeError):
            load_image(bytearray(4), image)
        with self.assertRaises(TypeError):
            load_image(LC3Memory(), [0xF025])
        with self.assertRaises(ValueError):
            create_cpu(image, input_text="x", console=BufferedConsole())

    def test_each_run_is_independent(self):
        image = build_image(".ORIG x3000\nLD R0, V\nADD R0, R0, #1\nST R0, V\nHALT\nV .FILL #0")
        first, second = run_image(image), run_image(image)
        self.assertEqual((first.registers[0], second.registers[0]), (1, 1))


LIBRARY = ("mathlib", """
; SUMA(R1 = dirección del arreglo, R2 = cantidad) -> R0; preserva R1-R3 con la pila
SUMA    ADD R6, R6, #-3
        STR R1, R6, #0
        STR R2, R6, #1
        STR R3, R6, #2
        AND R0, R0, #0
LAZO    LDR R3, R1, #0
        ADD R0, R0, R3
        ADD R1, R1, #1
        ADD R2, R2, #-1
        BRp LAZO
        LDR R1, R6, #0
        LDR R2, R6, #1
        LDR R3, R6, #2
        ADD R6, R6, #3
        RET
""")

MAIN = """
        .ORIG x3000
        .EXTERNAL mathlib-SUMA
        LEA R1, DATOS
        AND R2, R2, #0
        ADD R2, R2, #4
        LD R4, P_SUMA
        JSRR R4
        ST R0, RES
        LEA R0, MSG
        PUTS
        HALT
P_SUMA  .FILL mathlib-SUMA
DATOS   .FILL #10
        .FILL #-3
        .FILL #20
        .FILL x7FFF
RES     .BLKW #1
MSG     .STRINGZ "listo\\n"
"""


class TestIntegration(unittest.TestCase):
    """Ensamblador + linker + CPU con un programa de dos módulos."""

    def setUp(self):
        self.image = build_image(MAIN, LIBRARY)
        self.cpu = create_cpu(self.image)
        self.reason = self.cpu.run(1000)

    def test_runs_to_halt(self):
        self.assertIs(self.reason, StopReason.HALTED)
        self.assertEqual(self.cpu.output, "listo\n")

    def test_final_registers(self):
        r = self.cpu.state.registers
        # 10 - 3 + 20 + x7FFF = x801A (desborde modular de 16 bits)
        self.assertEqual(self.cpu.memory.read(self.image.address_of("main", "RES")), 0x801A)
        self.assertEqual((r[1], r[2]), (self.image.address_of("main", "DATOS"), 4))
        self.assertEqual(r[6], 0xFE00)                       # la pila quedó equilibrada

    def test_stack_was_used_below_the_initial_r6(self):
        self.assertEqual(self.cpu.memory.read(0xFDFD), self.image.address_of("main", "DATOS"))
        self.assertEqual(self.cpu.memory.read(0xFDFE), 4)

    def test_external_call_returned_to_main(self):
        counts = self.cpu.result().instruction_counts
        self.assertEqual((counts["JSRR"], counts["JMP"]), (1, 1))   # RET = JMP R7
        self.assertEqual(self.cpu.result().trap_counts, {0x22: 1, 0x25: 1})

    def test_same_program_through_run_asm(self):
        result = run_asm(MAIN, LIBRARY)
        self.assertTrue(result.ok)
        self.assertEqual(result.output, "listo\n")


if __name__ == "__main__":
    unittest.main()
