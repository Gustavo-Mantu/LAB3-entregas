"""Pruebas de lc3/isa.py (ejecutar desde la carpeta raíz Lab3C)."""

import unittest

from lc3 import isa
from lc3.isa import (
    FORMATS,
    INSTRUCTIONS,
    INSTRUCTIONS_BY_MNEMONIC,
    INSTRUCTIONS_BY_OPCODE,
    PSEUDO_INSTRUCTIONS,
    RESERVED_OPCODE,
    SIGNED_FIELDS,
    LC3_PROFILE,
    ConditionEffect,
    InstructionFormat,
    format_of,
    sets_condition_codes,
)


class TestConstants(unittest.TestCase):

    def test_word_and_memory(self):
        self.assertEqual(isa.WORD_BITS, 16)
        self.assertEqual(isa.WORD_MASK, 0xFFFF)
        self.assertEqual(isa.MEMORY_WORDS, 65536)
        self.assertEqual(isa.PC_INCREMENT, 1)
        self.assertEqual(isa.OPCODE_BITS, 4)

    def test_registers(self):
        self.assertEqual(isa.REGISTER_COUNT, 8)
        self.assertEqual(isa.STACK_REGISTER, 6)
        self.assertEqual(isa.LINK_REGISTER, 7)

    def test_memory_map(self):
        self.assertEqual(isa.USER_SPACE_START, 0x3000)
        self.assertEqual(isa.USER_SPACE_END, 0xFDFF)
        self.assertEqual(isa.DEVICE_REGION_START, isa.USER_SPACE_END + 1)
        self.assertEqual(isa.DEVICE_REGION_END, 0xFFFF)

    def test_nzp_masks_are_bits_11_to_9(self):
        self.assertEqual((isa.NZP_N, isa.NZP_Z, isa.NZP_P), (0b100, 0b010, 0b001))

    def test_trap_vectors(self):
        self.assertEqual(dict(isa.TRAP_NAMES), {
            0x20: "GETC", 0x21: "OUT", 0x22: "PUTS", 0x23: "IN", 0x24: "PUTSP", 0x25: "HALT"})


class TestProfile(unittest.TestCase):
    """Perfil único: LC-3 de 2.ª edición (sin selector de ediciones)."""

    def test_second_edition_rules(self):
        self.assertTrue(LC3_PROFILE.lea_sets_cc)
        self.assertTrue(LC3_PROFILE.trap_writes_r7)
        self.assertIn("2.ª edición", LC3_PROFILE.name)

    def test_profile_is_immutable(self):
        with self.assertRaises(AttributeError):
            LC3_PROFILE.lea_sets_cc = False

    def test_there_is_no_edition_selector(self):
        for name in ("Edition", "EDITION_RULES", "DEFAULT_EDITION"):
            with self.subTest(name=name):
                self.assertFalse(hasattr(isa, name))


class TestFormats(unittest.TestCase):

    def test_every_format_is_described(self):
        self.assertEqual(set(FORMATS), set(InstructionFormat))

    def test_every_format_covers_16_bits_without_gaps(self):
        for fmt, spec in FORMATS.items():
            with self.subTest(fmt=fmt.name):
                covered = []
                for field in spec.fields:
                    covered.extend(range(field.low, field.high + 1))
                self.assertEqual(sorted(covered), list(range(16)))
                self.assertEqual(spec.fields[0], isa.OPCODE_FIELD)

    def test_field_positions(self):
        cases = [
            (InstructionFormat.OPERATE_IMM, "imm5", 4, 0),
            (InstructionFormat.OPERATE_REG, "sr2", 2, 0),
            (InstructionFormat.BRANCH, "nzp", 11, 9),
            (InstructionFormat.PC_RELATIVE, "pcoffset9", 8, 0),
            (InstructionFormat.BASE_OFFSET, "offset6", 5, 0),
            (InstructionFormat.BASE_OFFSET, "base", 8, 6),
            (InstructionFormat.JSR, "pcoffset11", 10, 0),
            (InstructionFormat.JSR, "mode", 11, 11),
            (InstructionFormat.TRAP, "trapvect8", 7, 0),
        ]
        for fmt, name, high, low in cases:
            with self.subTest(fmt=fmt.name, field=name):
                field = FORMATS[fmt].field(name)
                self.assertEqual((field.high, field.low), (high, low))

    def test_missing_field_is_a_key_error(self):
        with self.assertRaises(KeyError):
            FORMATS[InstructionFormat.TRAP].field("dr")

    def test_canonical_fixed_values(self):
        self.assertEqual(FORMATS[InstructionFormat.NOT].fixed["unused"], 0b111111)
        self.assertEqual(FORMATS[InstructionFormat.OPERATE_IMM].fixed["mode"], 1)
        self.assertEqual(FORMATS[InstructionFormat.OPERATE_REG].fixed["mode"], 0)
        self.assertEqual(FORMATS[InstructionFormat.JSR].fixed["mode"], 1)
        self.assertEqual(FORMATS[InstructionFormat.JSRR].fixed["mode"], 0)

    def test_every_mode_and_unused_field_has_a_fixed_value(self):
        for fmt, spec in FORMATS.items():
            for field in spec.fields:
                if field.name == "mode" or field.name.startswith(isa.UNUSED_PREFIX):
                    with self.subTest(fmt=fmt.name, field=field.name):
                        self.assertIn(field.name, spec.fixed)

    def test_operand_fields_exclude_opcode_mode_and_unused(self):
        names = [f.name for f in FORMATS[InstructionFormat.JSRR].operand_fields]
        self.assertEqual(names, ["base"])
        names = [f.name for f in FORMATS[InstructionFormat.OPERATE_REG].operand_fields]
        self.assertEqual(names, ["dr", "sr1", "sr2"])
        self.assertEqual(FORMATS[InstructionFormat.RTI].operand_fields, ())

    def test_signed_fields(self):
        self.assertEqual(SIGNED_FIELDS, {"imm5", "offset6", "pcoffset9", "pcoffset11"})

    def test_layout_validation_rejects_bad_tables(self):
        good = {fmt: (tuple((f.name, f.high, f.low) for f in spec.fields), dict(spec.fixed))
                for fmt, spec in FORMATS.items()}
        gap = dict(good)
        gap[InstructionFormat.RTI] = ((("opcode", 15, 12), ("unused", 10, 0)), {"unused": 0})
        with self.assertRaises(ValueError):
            isa._build_formats(gap)
        too_wide = dict(good)
        too_wide[InstructionFormat.TRAP] = (good[InstructionFormat.TRAP][0], {"unused": 0b10000})
        with self.assertRaises(ValueError):
            isa._build_formats(too_wide)
        no_fixed = dict(good)
        no_fixed[InstructionFormat.RTI] = (good[InstructionFormat.RTI][0], {})
        with self.assertRaises(ValueError):
            isa._build_formats(no_fixed)
        missing = dict(good)
        del missing[InstructionFormat.RTI]
        with self.assertRaises(ValueError):
            isa._build_formats(missing)


class TestInstructionTable(unittest.TestCase):

    def test_the_fifteen_lc3_opcodes(self):
        expected = {
            "BR": 0b0000, "ADD": 0b0001, "LD": 0b0010, "ST": 0b0011, "JSR": 0b0100,
            "JSRR": 0b0100, "AND": 0b0101, "LDR": 0b0110, "STR": 0b0111, "RTI": 0b1000,
            "NOT": 0b1001, "LDI": 0b1010, "STI": 0b1011, "JMP": 0b1100, "LEA": 0b1110,
            "TRAP": 0b1111,
        }
        self.assertEqual({s.mnemonic: s.opcode for s in INSTRUCTIONS}, expected)

    def test_reserved_opcode_is_the_only_one_without_instruction(self):
        self.assertEqual(RESERVED_OPCODE, 0b1101)
        self.assertEqual(set(INSTRUCTIONS_BY_OPCODE) | {RESERVED_OPCODE}, set(range(16)))
        self.assertNotIn(RESERVED_OPCODE, INSTRUCTIONS_BY_OPCODE)

    def test_jsr_and_jsrr_share_an_opcode(self):
        group = INSTRUCTIONS_BY_OPCODE[0b0100]
        self.assertEqual([s.mnemonic for s in group], ["JSR", "JSRR"])

    def test_condition_effects(self):
        result = {s.mnemonic for s in INSTRUCTIONS if s.condition is ConditionEffect.RESULT}
        self.assertEqual(result, {"ADD", "AND", "NOT", "LD", "LDI", "LDR"})
        self.assertIs(INSTRUCTIONS_BY_MNEMONIC["LEA"].condition, ConditionEffect.PROFILE)

    def test_indexes_are_read_only(self):
        with self.assertRaises(TypeError):
            INSTRUCTIONS_BY_MNEMONIC["NOP"] = None
        with self.assertRaises(TypeError):
            INSTRUCTIONS_BY_OPCODE[RESERVED_OPCODE] = ()

    def test_invalid_opcode_in_spec(self):
        with self.assertRaises(ValueError):
            isa.InstructionSpec("X", 16, (InstructionFormat.RTI,), ConditionEffect.NONE)
        with self.assertRaises(ValueError):
            isa.InstructionSpec("X", 1, (), ConditionEffect.NONE)

    def test_table_validation(self):
        dup = INSTRUCTIONS + (INSTRUCTIONS[0],)
        with self.assertRaises(ValueError):
            isa._index_by_mnemonic(dup)
        reserved = INSTRUCTIONS + (isa.InstructionSpec(
            "X", RESERVED_OPCODE, (InstructionFormat.RTI,), ConditionEffect.NONE),)
        with self.assertRaises(ValueError):
            isa._index_by_opcode(reserved)
        with self.assertRaises(ValueError):                  # falta un opcode
            isa._index_by_opcode(tuple(s for s in INSTRUCTIONS if s.mnemonic != "RTI"))
        clash = INSTRUCTIONS + (isa.InstructionSpec(          # comparte opcode sin modo
            "Y", 0b1000, (InstructionFormat.RTI,), ConditionEffect.NONE),)
        with self.assertRaises(ValueError):
            isa._index_by_opcode(clash)


class TestSetsConditionCodes(unittest.TestCase):

    def test_result_instructions(self):
        for mnemonic in ("ADD", "AND", "NOT", "LD", "LDI", "LDR"):
            with self.subTest(mnemonic=mnemonic):
                self.assertTrue(sets_condition_codes(mnemonic))

    def test_lea_follows_the_profile(self):
        self.assertIs(INSTRUCTIONS_BY_MNEMONIC["LEA"].condition, ConditionEffect.PROFILE)
        self.assertEqual(sets_condition_codes("LEA"), LC3_PROFILE.lea_sets_cc)

    def test_stores_branches_and_traps_do_not_set_cc(self):
        for mnemonic in ("ST", "STI", "STR", "BR", "JMP", "JSR", "JSRR", "TRAP", "RTI"):
            with self.subTest(mnemonic=mnemonic):
                self.assertFalse(sets_condition_codes(mnemonic))

    def test_aliases_are_not_instructions(self):
        with self.assertRaises(KeyError):
            sets_condition_codes("HALT")


class TestFormatOf(unittest.TestCase):

    def test_add_register_and_immediate(self):
        add = INSTRUCTIONS_BY_MNEMONIC["ADD"]
        self.assertIs(format_of(add, 0x1283), InstructionFormat.OPERATE_REG)
        self.assertIs(format_of(add, 0x12BF), InstructionFormat.OPERATE_IMM)

    def test_jsr_and_jsrr_reject_each_other(self):
        jsr, jsrr = INSTRUCTIONS_BY_MNEMONIC["JSR"], INSTRUCTIONS_BY_MNEMONIC["JSRR"]
        self.assertIs(format_of(jsr, 0x4800), InstructionFormat.JSR)
        self.assertIsNone(format_of(jsr, 0x4040))
        self.assertIs(format_of(jsrr, 0x4040), InstructionFormat.JSRR)
        self.assertIsNone(format_of(jsrr, 0x4800))

    def test_format_without_mode_always_matches(self):
        self.assertIs(format_of(INSTRUCTIONS_BY_MNEMONIC["LD"], 0x2FFF),
                      InstructionFormat.PC_RELATIVE)


class TestPseudoInstructions(unittest.TestCase):

    def test_ret_is_jmp_r7(self):
        mnemonic, fields = PSEUDO_INSTRUCTIONS["RET"]
        self.assertEqual(mnemonic, "JMP")
        self.assertEqual(dict(fields), {"base": 7})

    def test_trap_aliases(self):
        for vector, name in isa.TRAP_NAMES.items():
            with self.subTest(name=name):
                self.assertEqual(PSEUDO_INSTRUCTIONS[name][0], "TRAP")
                self.assertEqual(dict(PSEUDO_INSTRUCTIONS[name][1]), {"trapvect8": vector})

    def test_aliases_target_real_instructions(self):
        for name, (mnemonic, _fields) in PSEUDO_INSTRUCTIONS.items():
            with self.subTest(name=name):
                self.assertIn(mnemonic, INSTRUCTIONS_BY_MNEMONIC)
                self.assertNotIn(name, INSTRUCTIONS_BY_MNEMONIC)


if __name__ == "__main__":
    unittest.main()
