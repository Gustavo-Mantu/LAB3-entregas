"""Pruebas de lc3/simulator/registers.py (ejecutar desde la carpeta raíz Lab3C)."""

import unittest

from lc3.simulator.registers import Condition, LC3Registers, to_signed


class TestInitialState(unittest.TestCase):

    def test_all_zero_pc_zero_condition_z(self):
        registers = LC3Registers()
        self.assertEqual(registers.values(), (0,) * 8)
        self.assertEqual(registers.pc, 0)
        self.assertIs(registers.condition, Condition.Z)
        self.assertEqual(registers.nzp, 0b010)


class TestGeneralRegisters(unittest.TestCase):

    def setUp(self):
        self.registers = LC3Registers()

    def test_read_write_each_register(self):
        for index in range(8):
            self.registers.write(index, 0x1000 + index)
        self.assertEqual(self.registers.values(), tuple(0x1000 + i for i in range(8)))

    def test_values_are_kept_to_16_bits(self):
        self.registers.write(0, 0x1FFFF)
        self.registers.write(1, -1)
        self.registers.write(2, 0x10000)
        self.assertEqual(self.registers.values()[:3], (0xFFFF, 0xFFFF, 0x0000))

    def test_write_does_not_touch_the_condition(self):
        self.registers.write(0, 0x8000)
        self.assertIs(self.registers.condition, Condition.Z)

    def test_invalid_index_or_type(self):
        for bad in (-1, 8):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.registers.read(bad)
        for bad in (True, "R1", 1.0):
            with self.subTest(bad=bad):
                with self.assertRaises(TypeError):
                    self.registers.write(bad, 0)
        with self.assertRaises(TypeError):
            self.registers.write(0, 1.5)

    def test_values_is_a_copy(self):
        values = self.registers.values()
        self.registers.write(0, 5)
        self.assertEqual(values[0], 0)


class TestPc(unittest.TestCase):

    def test_pc_is_masked_to_16_bits(self):
        registers = LC3Registers()
        registers.pc = 0xFFFF + 1
        self.assertEqual(registers.pc, 0x0000)
        registers.pc = 0x3000
        self.assertEqual(registers.pc, 0x3000)
        with self.assertRaises(TypeError):
            registers.pc = "x3000"


class TestConditions(unittest.TestCase):

    def test_set_condition_from_result(self):
        registers = LC3Registers()
        cases = [(0x0000, Condition.Z), (0x0001, Condition.P), (0x7FFF, Condition.P),
                 (0x8000, Condition.N), (0xFFFF, Condition.N), (0x10000, Condition.Z),
                 (-1, Condition.N)]
        for value, expected in cases:
            with self.subTest(value=value):
                registers.set_condition_from(value)
                self.assertIs(registers.condition, expected)

    def test_exactly_one_condition_and_br_masks(self):
        self.assertEqual({c.name: c.value for c in Condition}, {"N": 4, "Z": 2, "P": 1})

    def test_condition_setter_requires_a_condition(self):
        registers = LC3Registers()
        registers.condition = Condition.N
        self.assertEqual(registers.nzp, 0b100)
        with self.assertRaises(TypeError):
            registers.condition = "N"


class TestToSigned(unittest.TestCase):

    def test_twos_complement(self):
        self.assertEqual([to_signed(v) for v in (0, 1, 0x7FFF, 0x8000, 0xFFFF)],
                         [0, 1, 32767, -32768, -1])


if __name__ == "__main__":
    unittest.main()
