"""
Pruebas del linker LC-3 (lc3/linker) con módulos pequeños y controlados.

Los módulos se generan con el ensamblador LC-3 real (assemble_source). Las
direcciones esperadas se calculan a mano en cada prueba.
"""

import unittest
from unittest import mock

from lc3.assembler.assembler import assemble_source
from lc3.linker import LinkDiagnosticKind, LinkError, Linker
from lc3.linker.layout import Placement, check_layout
from lc3.linker.resolver import ModuleResolver, strip_group_prefix
from lc3.object_module import ObjectModule, Relocation, RelocationKind, SourceLocation

K = LinkDiagnosticKind


def asm(name, source):
    return assemble_source(source + "\n.END", name, f"{name}.asm")


def link(*modules, root="main", **options):
    return Linker(**options).link(modules, root=root)


def link_error(*modules, root="main", **options):
    """Enlaza esperando LinkError y lo devuelve."""
    try:
        link(*modules, root=root, **options)
    except LinkError as error:
        return error
    raise AssertionError("se esperaba LinkError")


MAIN = ".ORIG x3000\nHALT"                         # 1 palabra en x3000


# ======================================================================
# A. Distribución
# ======================================================================
class TestLayout(unittest.TestCase):

    def test_single_module(self):
        image = link(asm("main", ".ORIG x3000\nAND R0, R0, #0\nHALT"))
        self.assertEqual((image.origin, image.end, image.size), (0x3000, 0x3002, 2))
        self.assertEqual(image.words, (0x5020, 0xF025))
        self.assertEqual(image.root, "main")
        self.assertEqual(image.entry, 0x3000)
        self.assertEqual(image.warnings, ())

    def test_two_modules_are_consecutive(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL lib-F\nP .FILL lib-F\nHALT\nHALT")
        lib = asm("lib", "F RET\nRET")
        image = link(main, lib)
        self.assertEqual([(m.name, m.base, m.end) for m in image.modules],
                         [("main", 0x3000, 0x3003), ("lib", 0x3003, 0x3005)])
        self.assertEqual(image.words, (0x3003, 0xF025, 0xF025, 0xC1C0, 0xC1C0))

    def test_root_orig_is_respected(self):
        self.assertEqual(link(asm("main", ".ORIG x4000\nHALT")).origin, 0x4000)

    def test_default_origin_for_a_relocatable_root(self):
        self.assertEqual(link(asm("main", "HALT")).origin, 0x3000)
        self.assertEqual(link(asm("main", "HALT"), default_origin=0x5000).origin, 0x5000)
        self.assertEqual(link(asm("main", ".ORIG x4000\nHALT"), default_origin=0x5000).origin,
                         0x4000)

    def test_dependents_with_the_same_orig_are_relocated_with_warnings(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL a-A\n.EXTERNAL b-B\n.FILL a-A\n.FILL b-B")
        a = asm("a", ".ORIG x3000\nA HALT\nHALT")
        b = asm("b", ".ORIG x3000\nB HALT")
        image = link(main, a, b)
        self.assertEqual([(m.name, m.base) for m in image.modules],
                         [("main", 0x3000), ("a", 0x3002), ("b", 0x3004)])
        self.assertEqual(image.words[:2], (0x3002, 0x3004))
        self.assertEqual([(w.kind, w.module) for w in image.warnings],
                         [(K.ORIG_IGNORED, "a"), (K.ORIG_IGNORED, "b")])
        self.assertTrue(image.module_map["a"].orig_ignored)

    def test_orig_equal_to_the_final_base_is_not_a_warning(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL lib-F\n.FILL lib-F")
        lib = asm("lib", ".ORIG x3001\nF HALT")
        image = link(main, lib)
        self.assertEqual(image.warnings, ())
        self.assertFalse(image.module_map["lib"].orig_ignored)

    def test_dependents_are_ordered_by_canonical_name(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL zeta-Z\n.EXTERNAL beta-B\n.EXTERNAL Alpha-A\n"
                           ".FILL zeta-Z\n.FILL beta-B\n.FILL Alpha-A")
        libs = [asm("zeta", "Z HALT"), asm("beta", "B HALT"), asm("Alpha", "A HALT")]
        expected = ["main", "Alpha", "beta", "zeta"]
        for order in (libs, libs[::-1], [libs[1], libs[0], libs[2]]):
            with self.subTest(order=[m.name for m in order]):
                image = link(main, *order)
                self.assertEqual([m.name for m in image.modules], expected)
                self.assertEqual(image.words, (0x3005, 0x3004, 0x3003, 0xF025, 0xF025, 0xF025))

    def test_overlap_is_detected(self):
        diagnostics = check_layout((Placement("a", 0x3000, 10), Placement("b", 0x3005, 4)))
        self.assertEqual([d.kind for d in diagnostics], [K.OVERLAP])
        self.assertEqual(diagnostics[0].module, "b")

    def test_adjacent_and_empty_modules_do_not_overlap(self):
        self.assertEqual(check_layout((Placement("a", 0x3000, 5), Placement("b", 0x3005, 1),
                                       Placement("c", 0x3006, 0), Placement("d", 0x3006, 2))),
                         ())

    def test_image_ending_exactly_at_x10000_is_valid(self):
        image = link(asm("main", ".BLKW #16\nHALT"), default_origin=0xFFEF)
        self.assertEqual((image.origin, image.end), (0xFFEF, 0x10000))
        self.assertEqual([w.kind for w in image.warnings], [K.DEVICE_REGION])

    def test_overflow(self):
        error = link_error(asm("main", ".BLKW #16\nHALT"), default_origin=0xFFF0)
        self.assertEqual(error.kinds, (K.MEMORY_OVERFLOW,))
        main = asm("main", ".ORIG xFFF0\n.EXTERNAL lib-F\n.FILL lib-F\n.BLKW #7")
        error = link_error(main, asm("lib", "F .BLKW #9"))
        self.assertEqual(error.kinds, (K.MEMORY_OVERFLOW,))
        self.assertEqual(error.errors[0].module, "lib")

    def test_overflow_and_bad_base_in_check_layout(self):
        kinds = [d.kind for d in check_layout((Placement("a", 0xFFFF, 2),
                                               Placement("b", -1, 1)))]
        self.assertEqual(sorted(k.name for k in kinds), ["ADDRESS_OUT_OF_RANGE", "MEMORY_OVERFLOW"])


# ======================================================================
# B. Relocalización local
# ======================================================================
class TestLocalRelocations(unittest.TestCase):

    def test_fill_to_a_label_of_the_same_module(self):
        image = link(asm("main", ".ORIG x3000\nP .FILL X\nHALT\nX .FILL #7"))
        self.assertEqual(image.words, (0x3002, 0xF025, 0x0007))
        (reloc,) = image.relocations
        self.assertEqual((reloc.kind, reloc.address, reloc.before, reloc.after),
                         (RelocationKind.LOCAL_ABSOLUTE, 0x3000, 0x3002, 0x3002))
        self.assertEqual((reloc.target_module, reloc.target_label), ("main", "X"))

    def test_module_moved_from_its_original_origin(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL lib-INI\n.FILL lib-INI")
        lib = asm("lib", ".ORIG x5000\nINI LD R0, PTR\nPTR .FILL DATO\nDATO .FILL #1")
        image = link(main, lib)                                 # lib queda en x3001
        self.assertEqual(lib.words[1], 0x5002)                  # ensamblado con base x5000
        self.assertEqual(image.word_at(0x3002), 0x3003)         # x5002 + (x3001 - x5000)
        local = image.local_relocations[0]
        self.assertEqual((local.before, local.after, local.address), (0x5002, 0x3003, 0x3002))

    def test_relocatable_module_moved_from_base_zero(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL lib-INI\n.FILL lib-INI")
        lib = asm("lib", "INI .FILL INI\n.FILL FIN\nFIN HALT")
        image = link(main, lib)
        self.assertEqual(image.words[1:], (0x3001, 0x3003, 0xF025))

    def test_several_local_relocations(self):
        image = link(asm("main", ".ORIG x3000\nT .FILL A\n.FILL B\n.FILL A\nA HALT\nB HALT"))
        self.assertEqual(image.words[:3], (0x3003, 0x3004, 0x3003))
        self.assertEqual(len(image.local_relocations), 3)
        for reloc in image.relocations:
            self.assertEqual(image.word_at(reloc.address),
                             image.address_of(reloc.target_module, reloc.target_label))

    def test_label_at_the_end_of_memory_is_an_invalid_address(self):
        error = link_error(asm("main", "P .FILL FIN\nFIN"), default_origin=0xFFFF)
        self.assertEqual(error.kinds, (K.ADDRESS_OUT_OF_RANGE,))
        self.assertEqual(error.errors[0].location, SourceLocation("main.asm", 1))
        self.assertIn("main.asm:1", str(error))


# ======================================================================
# C. Resolución externa
# ======================================================================
class TestExternalReferences(unittest.TestCase):

    def test_simple_reference(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL lib-F\nLD R1, P\nJSRR R1\nHALT\nP .FILL lib-F")
        lib = asm("lib", "AND R0, R0, #0\nF RET")
        image = link(main, lib)
        self.assertEqual(image.word_at(0x3003), 0x3005)         # lib en x3004, F en +1
        self.assertEqual(image.resolved_references["lib-F"], ("lib", "F", 0x3005))

    def test_reference_through_an_alias(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL CIRCLSH-CIRCLSH\n.FILL CIRCLSH-CIRCLSH")
        lib = asm("g27_circlsh", "CIRCLSH RET")
        image = link(main, lib)
        self.assertEqual(image.word_at(0x3000), 0x3001)
        self.assertEqual(image.dependencies["main"], ("g27_circlsh",))

    def test_module_name_ignores_case(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL G27_MAIN_MENU_PROGRESO-MAIN_MENU\n"
                           ".FILL G27_MAIN_MENU_PROGRESO-MAIN_MENU")
        image = link(main, asm("g27_main_menu_PROGRESO", "MAIN_MENU RET"))
        self.assertEqual(image.word_at(0x3000), 0x3001)

    def test_reference_to_a_relocated_module(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL lib-F\nHALT\n.FILL lib-F")
        lib = asm("lib", ".ORIG x3000\nHALT\nF RET")
        image = link(main, lib)
        self.assertEqual(image.word_at(0x3001), 0x3003)         # lib en x3002, F en +1

    def test_several_references_to_the_same_label(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL lib-F\n.EXTERNAL LIB-F\n.EXTERNAL a-A\n"
                           ".FILL lib-F\n.FILL LIB-F\n.FILL a-A")
        a = asm("a", ".EXTERNAL lib-F\nA .FILL lib-F")
        lib = asm("lib", "F RET")
        image = link(main, a, lib)                              # a x3003, lib x3004
        self.assertEqual(image.words, (0x3004, 0x3004, 0x3003, 0x3004, 0xC1C0))
        self.assertEqual(len(image.external_relocations), 4)
        self.assertEqual(len(image.resolved_references), 3)     # lib-F, LIB-F, a-A

    def test_missing_module(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL nada-F\nHALT\n.FILL nada-F")
        error = link_error(main)
        self.assertEqual(error.kinds, (K.MODULE_NOT_FOUND,))
        self.assertEqual((error.errors[0].module, error.errors[0].location.line), ("main", 4))

    def test_missing_label(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL lib-G\n.FILL lib-G")
        error = link_error(main, asm("lib", "F RET"))
        self.assertEqual(error.kinds, (K.LABEL_NOT_FOUND,))
        self.assertIn("'G'", error.errors[0].message)

    def test_labels_are_case_sensitive(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL lib-f\n.FILL lib-f")
        self.assertEqual(link_error(main, asm("lib", "F RET")).kinds, (K.LABEL_NOT_FOUND,))

    def test_ambiguous_alias(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL UTIL-X\n.FILL UTIL-X")
        error = link_error(main, asm("g1_util", "X RET"), asm("g2_util", "X RET"))
        self.assertEqual(error.kinds, (K.AMBIGUOUS_MODULE,))
        self.assertIn("g1_util, g2_util", error.errors[0].message)

    def test_full_name_wins_over_the_alias(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL UTIL-X\n.FILL UTIL-X")
        image = link(main, asm("g1_util", "X RET"), asm("util", "X RET"))
        self.assertEqual(image.resolved_references["UTIL-X"][0], "util")
        self.assertEqual(image.unreachable, ("g1_util",))

    def test_same_label_in_different_modules(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL lib-FIN\nP .FILL lib-FIN\n.FILL FIN\nFIN HALT")
        lib = asm("lib", "HALT\nFIN RET")
        image = link(main, lib)                                 # main x3000..x3002, lib x3003
        self.assertEqual(image.words[:2], (0x3004, 0x3002))
        self.assertEqual((image.address_of("main", "FIN"), image.address_of("lib", "FIN")),
                         (0x3002, 0x3004))

    def test_all_resolution_errors_are_reported_together(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL a-X\n.EXTERNAL b-Y\n.FILL a-X\n.FILL b-Y")
        error = link_error(main, asm("a", "Z RET"))
        self.assertEqual(error.kinds, (K.LABEL_NOT_FOUND, K.MODULE_NOT_FOUND))
        self.assertEqual([d.location.line for d in error.errors], [4, 5])


class TestResolver(unittest.TestCase):

    def test_strip_group_prefix(self):
        self.assertEqual(strip_group_prefix("g27_circlsh"), "circlsh")
        self.assertEqual(strip_group_prefix("G9_sq9_math_helpers"), "sq9_math_helpers")
        self.assertEqual(strip_group_prefix("main_grupo27"), "main_grupo27")
        self.assertEqual(strip_group_prefix("g_x"), "g_x")
        self.assertEqual(strip_group_prefix("g27_"), "g27_")

    def test_real_benchmark_aliases(self):
        resolver = ModuleResolver(["g27_circlsh", "g27_fromdec", "g27_getval",
                                   "g27_getval_buffer", "g9_sq9_math_helpers",
                                   "g27_main_menu_PROGRESO"])
        cases = {"CIRCLSH": "g27_circlsh", "FROMDEC": "g27_fromdec", "GETVAL": "g27_getval",
                 "GETVAL_BUFFER": "g27_getval_buffer",
                 "SQ9_MATH_HELPERS": "g9_sq9_math_helpers",
                 "G27_MAIN_MENU_PROGRESO": "g27_main_menu_PROGRESO"}
        for reference, expected in cases.items():
            with self.subTest(reference=reference):
                self.assertEqual(resolver.find(reference), expected)

    def test_duplicate_canonical_names_are_rejected(self):
        with self.assertRaises(ValueError):
            ModuleResolver(["Lib", "lib"])


# ======================================================================
# D. Grafo
# ======================================================================
def lib(name, *targets):
    lines = [f".EXTERNAL {t}" for t in targets] + [f".FILL {t}" for t in targets]
    return asm(name, "\n".join(lines + [f"{name.upper()} RET"]))


class TestGraph(unittest.TestCase):

    def test_direct_dependency(self):
        image = link(asm("main", ".ORIG x3000\n.EXTERNAL a-A\n.FILL a-A"), lib("a"))
        self.assertEqual(dict(image.dependencies), {"main": ("a",), "a": ()})

    def test_transitive_dependency(self):
        image = link(asm("main", ".ORIG x3000\n.EXTERNAL a-A\n.FILL a-A"),
                     lib("a", "b-B"), lib("b"))
        self.assertEqual(dict(image.dependencies), {"main": ("a",), "a": ("b",), "b": ()})
        self.assertEqual([m.name for m in image.modules], ["main", "a", "b"])

    def test_shared_dependency_is_linked_once(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL a-A\n.EXTERNAL b-B\n.FILL a-A\n.FILL b-B")
        image = link(main, lib("a", "c-C"), lib("b", "c-C"), lib("c"))
        self.assertEqual([m.name for m in image.modules], ["main", "a", "b", "c"])
        self.assertEqual(image.dependencies["a"], ("c",))
        self.assertEqual(image.dependencies["b"], ("c",))
        c_address = image.address_of("c", "C")
        self.assertEqual(image.word_at(image.module_map["a"].base), c_address)
        self.assertEqual(image.word_at(image.module_map["b"].base), c_address)

    def test_cycle(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL a-A\nMAIN .FILL a-A\nHALT")
        a = asm("a", ".EXTERNAL main-MAIN\nA .FILL main-MAIN")
        image = link(main, a)
        self.assertEqual(image.words, (0x3002, 0xF025, 0x3000))
        self.assertEqual(dict(image.dependencies), {"main": ("a",), "a": ("main",)})

    def test_self_reference(self):
        image = link(asm("main", ".ORIG x3000\n.EXTERNAL main-X\nX .FILL main-X"))
        self.assertEqual(image.words, (0x3000,))

    def test_unreachable_module(self):
        image = link(asm("main", MAIN), lib("suelto"))
        self.assertEqual([m.name for m in image.modules], ["main"])
        self.assertEqual(image.unreachable, ("suelto",))
        self.assertEqual([(w.kind, w.module) for w in image.warnings],
                         [(K.UNREACHABLE_MODULE, "suelto")])
        with self.assertRaises(KeyError):
            image.address_of("suelto", "SUELTO")

    def test_unused_external_declaration_is_not_a_dependency(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL nada-X\nHALT")      # advertencia del ensamblador
        image = link(main)
        self.assertEqual(dict(image.dependencies), {"main": ()})


# ======================================================================
# Errores de entrada y de contrato
# ======================================================================
class TestInputErrors(unittest.TestCase):

    def test_missing_root(self):
        self.assertEqual(link_error(asm("lib", "HALT")).kinds, (K.ROOT_NOT_FOUND,))

    def test_root_name_ignores_case(self):
        self.assertEqual(link(asm("Main", MAIN), root="MAIN").root, "Main")

    def test_duplicate_module(self):
        for other in ("main", "MAIN"):
            with self.subTest(other=other):
                error = link_error(asm("main", MAIN), asm(other, MAIN))
                self.assertEqual(error.kinds, (K.DUPLICATE_MODULE,))

    def test_relocation_applied_only_once(self):
        good = asm("main", ".ORIG x3000\nP .FILL X\nX HALT")
        reloc = good.relocations[0]
        doubled = ObjectModule(name="main", source="main.asm", origin=0x3000, words=good.words,
                               symbols=good.symbols, externals=(),
                               relocations=(reloc, reloc), line_map=good.line_map)
        self.assertEqual(link_error(doubled).kinds, (K.INVALID_RELOCATION,))

    def test_inconsistent_module(self):
        module = asm("main", ".ORIG x3000\nP .FILL X\nX HALT")
        object.__setattr__(module, "words", (0x1234, 0xF025))      # objeto alterado a mano
        self.assertEqual(link_error(module).kinds, (K.INVALID_MODULE,))

    def test_pending_references_never_produce_an_image(self):
        import lc3.linker.linker as linker_module
        real = linker_module.walk_dependencies

        def losing_references(*args):
            visited, edges, references, diagnostics = real(*args)
            return visited, edges, references[1:], diagnostics

        main = asm("main", ".ORIG x3000\n.EXTERNAL a-A\n.FILL a-A\n.FILL a-A")
        with mock.patch.object(linker_module, "walk_dependencies", losing_references):
            error = link_error(main, lib("a"))
        self.assertEqual(error.kinds, (K.UNRESOLVED_REFERENCES,))

    def test_usage_errors(self):
        with self.assertRaises(TypeError):
            Linker().link([object()], root="main")
        with self.assertRaises(TypeError):
            Linker().link([asm("main", MAIN)], root=None)
        with self.assertRaises(ValueError):
            Linker(default_origin=0x10000)
        with self.assertRaises(TypeError):
            Linker(default_origin="x3000")

    def test_link_error_needs_an_error(self):
        with self.assertRaises(ValueError):
            LinkError([])


# ======================================================================
# E. Imagen resultante
# ======================================================================
class TestImage(unittest.TestCase):

    def setUp(self):
        main = asm("main", ".ORIG x3000\n.EXTERNAL lib-F\nLD R1, P\nJSRR R1\nHALT\nP .FILL lib-F")
        self.image = link(main, asm("lib", "F RET"))

    def test_queries(self):
        image = self.image
        self.assertEqual(image.word_at(0x3004), 0xC1C0)
        self.assertEqual(image.module_at(0x3004).name, "lib")
        self.assertIsNone(image.module_at(0x2FFF))
        self.assertEqual(image.source_location(0x3001), SourceLocation("main.asm", 4))
        self.assertEqual(image.source_location(0x3004), SourceLocation("lib.asm", 1))
        self.assertEqual(image.address_of("main", "P"), 0x3003)
        with self.assertRaises(IndexError):
            image.word_at(0x3005)

    def test_symbol_table_uses_module_label_pairs(self):
        self.assertEqual(dict(self.image.symbols), {("main", "P"): 0x3003, ("lib", "F"): 0x3004})

    def test_image_is_immutable(self):
        with self.assertRaises(AttributeError):
            self.image.origin = 0
        with self.assertRaises(TypeError):
            self.image.symbols[("x", "y")] = 1
        self.assertIsInstance(self.image.words, tuple)

    def test_linked_words_decode_like_the_source(self):
        from lc3.simulator.decoder import decode
        self.assertEqual([decode(w).mnemonic for w in self.image.words[:3]],
                         ["LD", "JSRR", "TRAP"])


if __name__ == "__main__":
    unittest.main()
