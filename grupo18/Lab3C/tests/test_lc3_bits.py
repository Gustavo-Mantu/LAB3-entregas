"""Pruebas de lc3/bits.py (ejecutar desde la carpeta raíz Lab3C)."""

import unittest

from lc3.bits import BitField, get_bits, sign_extend, signed_range, unsigned_range


class TestBitField(unittest.TestCase):

    def test_width(self):
        self.assertEqual(BitField("opcode", 15, 12).width, 4)
        self.assertEqual(BitField("bit", 5, 5).width, 1)
        self.assertEqual(BitField("all", 15, 0).width, 16)

    def test_invalid_limits(self):
        for high, low in ((16, 0), (3, 4), (5, -1)):
            with self.subTest(high=high, low=low):
                with self.assertRaises(ValueError):
                    BitField("x", high, low)

    def test_invalid_types(self):
        with self.assertRaises(TypeError):
            BitField("", 3, 0)
        with self.assertRaises(TypeError):
            BitField("x", True, 0)
        with self.assertRaises(TypeError):
            BitField("x", 3, 0.0)

    def test_immutable(self):
        with self.assertRaises(AttributeError):
            BitField("x", 3, 0).high = 4


class TestFunctions(unittest.TestCase):

    def test_get_bits(self):
        self.assertEqual(get_bits(0x12BF, 15, 12), 0b0001)
        self.assertEqual(get_bits(0x12BF, 4, 0), 0b11111)
        self.assertEqual(get_bits(0xFFFF, 15, 0), 0xFFFF)

    def test_sign_extend(self):
        self.assertEqual(sign_extend(0b01111, 5), 15)
        self.assertEqual(sign_extend(0b10000, 5), -16)
        self.assertEqual(sign_extend(0b11111, 5), -1)
        self.assertEqual(sign_extend(0x1FF, 9), -1)
        self.assertEqual(sign_extend(0x0FF, 9), 255)
        self.assertEqual(sign_extend(0xFFFF, 16), -1)
        self.assertEqual(sign_extend(0x123F, 6), -1)        # ignora los bits superiores

    def test_ranges(self):
        self.assertEqual(signed_range(5), (-16, 15))
        self.assertEqual(signed_range(6), (-32, 31))
        self.assertEqual(signed_range(9), (-256, 255))
        self.assertEqual(signed_range(11), (-1024, 1023))
        self.assertEqual(unsigned_range(8), (0, 255))


if __name__ == "__main__":
    unittest.main()
