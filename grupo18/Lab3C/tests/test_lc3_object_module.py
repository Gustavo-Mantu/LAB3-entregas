"""Pruebas de lc3/object_module.py: el contrato con el linker (ejecutar desde Lab3C)."""

import unittest

from lc3.object_module import (
    ExternalDeclaration,
    ExternalName,
    ObjectModule,
    Relocation,
    RelocationKind,
    SourceLocation,
)

LOC = SourceLocation("m.asm", 1)
EXT = ExternalName("MOD", "ETQ")


def module(**changes):
    fields = dict(name="m", source="m.asm", origin=0x3000,
                  words=(0xF025, 0x3000, 0x0000),
                  symbols={"INICIO": 0},
                  externals=(ExternalDeclaration(EXT, LOC),),
                  relocations=(Relocation(1, RelocationKind.LOCAL_ABSOLUTE, "INICIO", LOC),
                               Relocation(2, RelocationKind.EXTERNAL_ABSOLUTE, "MOD-ETQ", LOC,
                                          EXT)),
                  line_map={0: 1, 1: 2, 2: 3})
    fields.update(changes)
    return ObjectModule(**fields)


class TestValidModule(unittest.TestCase):

    def test_properties(self):
        m = module()
        self.assertEqual((m.size, m.assembled_base, m.is_relocatable), (3, 0x3000, False))
        self.assertEqual([r.offset for r in m.pending_references], [2])
        self.assertEqual([r.offset for r in m.local_relocations], [1])

    def test_relocatable_module_uses_base_zero(self):
        m = module(origin=None, words=(0xF025, 0x0000, 0x0000))
        self.assertTrue(m.is_relocatable)
        self.assertEqual(m.assembled_base, 0)

    def test_external_name(self):
        self.assertEqual((EXT.name, str(EXT)), ("MOD-ETQ", "MOD-ETQ"))

    def test_is_immutable(self):
        m = module()
        with self.assertRaises(AttributeError):
            m.origin = 0
        with self.assertRaises(TypeError):
            m.symbols["X"] = 1
        self.assertIsInstance(m.words, tuple)

    def test_label_at_the_end_is_allowed(self):
        module(symbols={"INICIO": 0, "FIN": 3})


class TestInvalidModule(unittest.TestCase):

    def test_rejections(self):
        cases = {
            "nombre vacío": dict(name=""),
            "palabra > 16 bits": dict(words=(0x10000, 0x3000, 0)),
            "palabra bool": dict(words=(True, 0x3000, 0)),
            "no entra en memoria": dict(origin=0xFFFE),
            "origen fuera de rango": dict(origin=0x10000),
            "símbolo fuera": dict(symbols={"INICIO": 0, "X": 4}),
            "local inconsistente": dict(words=(0xF025, 0x3001, 0)),
            "externa no cero": dict(words=(0xF025, 0x3000, 5)),
            "externa sin declarar": dict(externals=()),
            "externos repetidos": dict(externals=(ExternalDeclaration(EXT, LOC),) * 2),
            "relocalización fuera": dict(relocations=(
                Relocation(3, RelocationKind.LOCAL_ABSOLUTE, "INICIO", LOC),)),
            "local con símbolo inexistente": dict(relocations=(
                Relocation(1, RelocationKind.LOCAL_ABSOLUTE, "NADA", LOC),)),
        }
        for label, changes in cases.items():
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    module(**changes)


if __name__ == "__main__":
    unittest.main()
