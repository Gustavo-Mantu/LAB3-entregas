"""Pruebas de lc3/simulator/memory.py (ejecutar desde la carpeta raíz Lab3C)."""

import unittest

from lc3.errors import DeviceAccessError
from lc3.simulator.memory import DevicePolicy, LC3Memory


class TestSizeAndInitialization(unittest.TestCase):

    def setUp(self):
        self.mem = LC3Memory()

    def test_size_is_65536_words(self):
        self.assertEqual(self.mem.size, 65536)
        self.assertEqual(LC3Memory.SIZE, 65536)

    def test_initialized_with_zeros(self):
        for address in (0x0000, 0x3000, 0x8000, 0xFDFF):
            with self.subTest(address=hex(address)):
                self.assertEqual(self.mem.read(address), 0)

    def test_default_policy_is_error(self):
        self.assertIs(self.mem.device_policy, DevicePolicy.ERROR)

    def test_nothing_written_at_start(self):
        self.assertEqual(self.mem.words_written, 0)
        self.assertEqual(self.mem.written_addresses, frozenset())

    def test_invalid_policy(self):
        with self.assertRaises(TypeError):
            LC3Memory("flat")


class TestReadWrite(unittest.TestCase):

    def setUp(self):
        self.mem = LC3Memory()

    def test_each_address_holds_a_full_word(self):
        self.mem.write(0x3000, 0xABCD)
        self.mem.write(0x3001, 0x1234)
        self.assertEqual(self.mem.read(0x3000), 0xABCD)     # sin bytes ni endianness
        self.assertEqual(self.mem.read(0x3001), 0x1234)

    def test_addresses_above_x7fff_are_usable(self):
        self.mem.write(0x8000, 1)
        self.mem.write(0xFDFF, 2)                            # última palabra de usuario
        self.assertEqual((self.mem.read(0x8000), self.mem.read(0xFDFF)), (1, 2))

    def test_address_zero(self):
        self.mem.write(0x0000, 0x7FFF)
        self.assertEqual(self.mem.read(0x0000), 0x7FFF)

    def test_value_is_masked_to_16_bits(self):
        self.mem.write(0x3000, 0x1FFFF)
        self.assertEqual(self.mem.read(0x3000), 0xFFFF)
        self.mem.write(0x3001, -1)
        self.assertEqual(self.mem.read(0x3001), 0xFFFF)

    def test_written_addresses_are_tracked_once(self):
        self.mem.write(0x3000, 1)
        self.mem.write(0x3000, 2)
        self.mem.write(0x4000, 0)                            # escribir cero también cuenta
        self.assertEqual(self.mem.words_written, 2)
        self.assertEqual(self.mem.written_addresses, frozenset({0x3000, 0x4000}))

    def test_reads_do_not_count_as_writes(self):
        self.mem.read(0x3000)
        self.assertEqual(self.mem.words_written, 0)

    def test_written_addresses_is_a_copy(self):
        addresses = self.mem.written_addresses
        self.mem.write(0x3000, 1)
        self.assertEqual(addresses, frozenset())

    def test_out_of_range_addresses_are_usage_errors(self):
        for address in (-1, 0x10000):
            with self.subTest(address=address):
                with self.assertRaises(ValueError):
                    self.mem.read(address)
                with self.assertRaises(ValueError):
                    self.mem.write(address, 0)
        self.assertEqual(self.mem.words_written, 0)

    def test_wrong_types_are_rejected(self):
        for bad in (True, 1.0, "x3000", None):
            with self.subTest(bad=bad):
                with self.assertRaises(TypeError):
                    self.mem.read(bad)
                with self.assertRaises(TypeError):
                    self.mem.write(bad, 0)
                with self.assertRaises(TypeError):
                    self.mem.write(0x3000, bad)
        self.assertEqual(self.mem.words_written, 0)


class TestDeviceRegion(unittest.TestCase):

    def test_error_policy_rejects_reads_and_writes(self):
        mem = LC3Memory(DevicePolicy.ERROR)
        for address in (0xFE00, 0xFFF9, 0xFFFE, 0xFFFF):
            with self.subTest(address=hex(address)):
                with self.assertRaises(DeviceAccessError) as caught:
                    mem.read(address)
                self.assertEqual(caught.exception.access, "lectura")
                with self.assertRaises(DeviceAccessError) as caught:
                    mem.write(address, 1)
                self.assertEqual(caught.exception.address, address)
                self.assertEqual(caught.exception.access, "escritura")
        self.assertEqual(mem.words_written, 0)

    def test_error_policy_allows_the_word_before_the_region(self):
        mem = LC3Memory(DevicePolicy.ERROR)
        mem.write(0xFDFF, 5)
        self.assertEqual(mem.read(0xFDFF), 5)

    def test_flat_policy_is_ordinary_memory(self):
        mem = LC3Memory(DevicePolicy.FLAT)
        mem.write(0xFFFF, 0x1234)
        mem.write(0xFE00, 0x8000)
        self.assertEqual((mem.read(0xFFFF), mem.read(0xFE00)), (0x1234, 0x8000))
        self.assertEqual(mem.words_written, 2)


class TestLoad(unittest.TestCase):

    def setUp(self):
        self.mem = LC3Memory()

    def test_load_copies_words_and_counts_them(self):
        self.mem.load(0x3000, [0x1234, 0xF025, 0x0000])
        self.assertEqual([self.mem.read(a) for a in range(0x3000, 0x3003)],
                         [0x1234, 0xF025, 0x0000])
        self.assertEqual(self.mem.written_addresses, frozenset({0x3000, 0x3001, 0x3002}))

    def test_load_accepts_any_iterable(self):
        self.mem.load(0x3000, (w for w in (1, 2)))
        self.assertEqual(self.mem.read(0x3001), 2)

    def test_empty_segment(self):
        self.mem.load(0x3000, [])
        self.assertEqual(self.mem.words_written, 0)

    def test_segment_ending_at_the_last_user_word(self):
        self.mem.load(0xFDFE, [7, 8])
        self.assertEqual(self.mem.read(0xFDFF), 8)

    def test_segment_into_the_device_region_is_rejected_before_writing(self):
        with self.assertRaises(ValueError):
            self.mem.load(0xFDFF, [1, 2])
        self.assertEqual(self.mem.words_written, 0)
        self.assertEqual(self.mem.read(0xFDFF), 0)

    def test_flat_policy_allows_loading_up_to_xffff(self):
        mem = LC3Memory(DevicePolicy.FLAT)
        mem.load(0xFFFE, [1, 2])
        self.assertEqual(mem.read(0xFFFF), 2)

    def test_segment_past_the_end_is_rejected_before_writing(self):
        mem = LC3Memory(DevicePolicy.FLAT)
        with self.assertRaises(ValueError):
            mem.load(0xFFFF, [1, 2])
        self.assertEqual(mem.words_written, 0)

    def test_values_outside_16_bits_are_not_masked(self):
        for bad in (0x10000, -1):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.mem.load(0x3000, [1, bad])
        self.assertEqual(self.mem.words_written, 0)

    def test_wrong_types(self):
        with self.assertRaises(TypeError):
            self.mem.load(0x3000, [1, True])
        with self.assertRaises(TypeError):
            self.mem.load("x3000", [1])
        with self.assertRaises(ValueError):
            self.mem.load(0x10000, [])
        self.assertEqual(self.mem.words_written, 0)


if __name__ == "__main__":
    unittest.main()
