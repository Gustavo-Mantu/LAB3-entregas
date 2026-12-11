"""
Integración del linker LC-3 con el benchmark real (38 archivos originales).

Los archivos se leen SIN modificarlos desde LC3_BENCHMARK_DIR o, si no está
definida, desde /home/gregor/Escritorio/benchmark_actual. Si la carpeta no existe,
estas pruebas se omiten.
"""

import glob
import os
import unittest

from lc3.assembler.assembler import assemble_file
from lc3.linker import LinkDiagnosticKind, Linker
from lc3.object_module import RelocationKind
from lc3.simulator.decoder import decode

BENCHMARK_DIR = os.environ.get("LC3_BENCHMARK_DIR", "/home/gregor/Escritorio/benchmark_actual")


@unittest.skipUnless(os.path.isdir(BENCHMARK_DIR), f"no se encontró el benchmark en {BENCHMARK_DIR}")
class TestBenchmarkLink(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        paths = ([os.path.join(BENCHMARK_DIR, "main_grupo27.asm")]
                 + sorted(glob.glob(os.path.join(BENCHMARK_DIR, "lib", "*.asm"))))
        cls.modules = [assemble_file(path) for path in paths]
        cls.image = Linker().link(cls.modules, root="main_grupo27")

    def test_38_modules_assembled_and_linked(self):
        self.assertEqual(len(self.modules), 38)
        self.assertEqual(len(self.image.modules), 38)
        self.assertEqual(self.image.unreachable, ())

    def test_image_bounds(self):
        image = self.image
        self.assertEqual((image.origin, image.end, image.size), (0x3000, 0x4ED8, 7896))
        self.assertEqual(image.module_map["main_grupo27"].base, 0x3000)
        self.assertEqual(image.modules[0].name, "main_grupo27")

    def test_modules_are_contiguous_and_ordered_by_name(self):
        names = [m.name for m in self.image.modules[1:]]
        self.assertEqual(names, sorted(names, key=str.lower))
        cursor = 0x3000
        for placed in self.image.modules:
            self.assertEqual(placed.base, cursor)
            cursor = placed.end
        self.assertEqual(cursor, 0x4ED8)

    def test_relocation_counts(self):
        self.assertEqual(len(self.image.external_relocations), 48)
        self.assertEqual(len(self.image.local_relocations), 262)
        self.assertEqual(len(self.image.relocations), 310)

    def test_external_references(self):
        resolved = self.image.resolved_references
        self.assertEqual(len(resolved), 43)                       # nombres como se escriben
        targets = {(module, label) for module, label, _ in resolved.values()}
        self.assertEqual(len(targets), 42)                        # FROM_QM_N y from_qm_n coinciden
        self.assertEqual(resolved["G27_MAIN_MENU_PROGRESO-MAIN_MENU"][:2],
                         ("g27_main_menu_PROGRESO", "MAIN_MENU"))
        self.assertEqual(resolved["CIRCLSH-CIRCLSH"][:2], ("g27_circlsh", "CIRCLSH"))
        self.assertEqual(resolved["SQ9_MATH_HELPERS-SQ9_ROTL32"][:2],
                         ("g9_sq9_math_helpers", "SQ9_ROTL32"))

    def test_every_relocated_word_is_the_address_of_its_symbol(self):
        image = self.image
        for reloc in image.relocations:
            with self.subTest(module=reloc.module, offset=reloc.offset):
                expected = image.address_of(reloc.target_module, reloc.target_label)
                self.assertEqual(reloc.after, expected)
                self.assertEqual(image.word_at(reloc.address), expected)
                placed = image.module_map[reloc.module]
                self.assertEqual(reloc.address, placed.base + reloc.offset)

    def test_unrelocated_words_are_copied_unchanged(self):
        relocated = {r.address for r in self.image.relocations}
        for placed in self.image.modules:
            for offset, word in enumerate(placed.module.words):
                address = placed.base + offset
                if address not in relocated:
                    self.assertEqual(self.image.word_at(address), word)

    def test_no_pending_references_left(self):
        pending = sum(len(m.pending_references) for m in self.modules)
        applied = len(self.image.external_relocations)
        self.assertEqual((pending, applied), (48, 48))
        self.assertTrue(all(r.kind in RelocationKind for r in self.image.relocations))

    def test_only_expected_warnings(self):
        warnings = [(w.kind, w.module) for w in self.image.warnings]
        self.assertEqual(sorted(warnings, key=lambda w: w[1]), [
            (LinkDiagnosticKind.ORIG_IGNORED, "g19_cordic_multiplicacion"),
            (LinkDiagnosticKind.ORIG_IGNORED, "g21_senotaylor_subrutina"),
        ])

    def test_dependency_graph(self):
        deps = self.image.dependencies
        self.assertEqual(len(deps), 38)
        self.assertEqual(deps["main_grupo27"], ("g27_main_menu_PROGRESO",))
        reached = {target for targets in deps.values() for target in targets}
        self.assertEqual(reached | {"main_grupo27"}, set(self.image.module_map))
        self.assertEqual(deps["g27_from_qm_n"], ("g27_circlsh",))

    def test_global_symbols(self):
        self.assertEqual(len(self.image.symbols), 1303)
        self.assertNotEqual(self.image.address_of("g11_CORDICLog", "FIN"),
                            self.image.address_of("g19_cordic_multiplicacion", "FIN"))

    def test_entry_point_is_the_first_instruction_of_main(self):
        self.assertEqual(self.image.entry, 0x3000)
        self.assertEqual(decode(self.image.word_at(0x3000)).mnemonic, "BR")


if __name__ == "__main__":
    unittest.main()
