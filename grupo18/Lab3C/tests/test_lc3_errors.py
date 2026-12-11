"""Pruebas de lc3/errors.py (ejecutar desde la carpeta raíz Lab3C)."""

import unittest

from lc3.errors import DeviceAccessError, IllegalOpcodeError, LC3Error, LC3ExecutionError


class TestHierarchy(unittest.TestCase):

    def test_execution_errors_are_lc3_errors(self):
        for cls in (IllegalOpcodeError, DeviceAccessError):
            with self.subTest(cls=cls.__name__):
                self.assertTrue(issubclass(cls, LC3ExecutionError))
                self.assertTrue(issubclass(cls, LC3Error))

    def test_usage_errors_are_not_lc3_errors(self):
        self.assertFalse(issubclass(TypeError, LC3Error))
        self.assertFalse(issubclass(LC3Error, (TypeError, ValueError)))


class TestMessages(unittest.TestCase):

    def test_execution_error_keeps_message_and_address(self):
        error = LC3ExecutionError("algo falló", 0x3000)
        self.assertEqual(error.message, "algo falló")
        self.assertEqual(error.address, 0x3000)
        self.assertEqual(str(error), "algo falló")
        self.assertIsNone(LC3ExecutionError("x").address)

    def test_illegal_opcode_without_address(self):
        error = IllegalOpcodeError(0xD123)
        self.assertEqual(error.word, 0xD123)
        self.assertIsNone(error.address)
        self.assertEqual(str(error), "opcode ilegal 1101 en la instrucción xD123")

    def test_illegal_opcode_with_address(self):
        error = IllegalOpcodeError(0xD000, 0x3004)
        self.assertEqual(error.address, 0x3004)
        self.assertIn("en x3004", str(error))

    def test_device_access(self):
        error = DeviceAccessError(0xFFF9, "escritura")
        self.assertEqual(error.address, 0xFFF9)
        self.assertEqual(error.access, "escritura")
        self.assertIn("escritura en xFFF9", str(error))
        self.assertIn("xFE00-xFFFF", str(error))


if __name__ == "__main__":
    unittest.main()
