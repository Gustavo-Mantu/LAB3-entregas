"""
Fase 6: validación integral del benchmark LC-3 de la cátedra.

Usa los 38 archivos originales desde LC3_BENCHMARK_DIR o
/home/gregor/Escritorio/benchmark_actual (solo lectura); si la carpeta no existe, las
pruebas que los necesitan se omiten. No usan red ni el entorno web de la cátedra.

Qué fija cada grupo:
  - TestHarnessUnits: piezas de benchmark_lc3 que no necesitan el benchmark.
  - TestBenchmarkValidation: la matriz 38 x N1-N5, el enlace, C5, C6, g19/g21 y el
    menú interactivo, con los valores que documenta docs/LC3_BENCHMARK.md. Si un
    cambio en lc3/ altera un resultado, falla acá.
  - TestG3Defect: la diferencia de g3 es del programa original (modelo en Python del
    mismo algoritmo), no del simulador.
  - TestRunnerCli: run_benchmark escribe el informe y devuelve el código correcto.
"""

import copy
import io
import json
import os
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from benchmark_lc3 import run_benchmark
from benchmark_lc3.casos_c5 import CASES, product32
from benchmark_lc3.casos_c6 import CONTRATOS
from benchmark_lc3.escenarios import run_case_c5
from benchmark_lc3.harness import (
    NO_APLICA,
    OK,
    Benchmark,
    build_driver_source,
    execute,
    link_driver,
)
from benchmark_lc3.informe import markdown
from benchmark_lc3.validacion import (
    compare_with_reference,
    load_manifest,
    real_failures,
    root_label,
    roots_summary,
    validate,
)
from tests._lc3_support import BENCHMARK_DIR

HAVE_BENCHMARK = os.path.isdir(BENCHMARK_DIR)
SKIP_REASON = f"no se encontró el benchmark en {BENCHMARK_DIR}"

KNOWN_BLOCKED_N5 = {
    "main_grupo27", "g27_main_menu_PROGRESO", "g11_CORDICLog", "g12_subrutina_grupo_12",
    "g14_log_borchardt_q8_7", "g21_senotaylor_subrutina", "g22_Tabla_SIN_y_COS",
    "g30_seno_cheb_pade", "g9_sqrt_nr_dq16", "g9_sqrt_nr_q8",
}
C6_CONTRACT_OK = {6, 7, 8, 10, 11, 12, 15, 16, 18, 21, 22, 23}
C6_CONTRACT_ERROR = {14}


# ======================================================================
# Piezas sin benchmark
# ======================================================================
class TestHarnessUnits(unittest.TestCase):

    def test_driver_rejects_an_input_in_the_call_register(self):
        with self.assertRaises(ValueError):
            build_driver_source("d", "m", "F", registers={5: 1}, call_register=5)

    def test_driver_loads_inputs_and_sentinels_and_calls_through_the_call_register(self):
        driver = build_driver_source("d", "g7_mcd", "MCD", registers={0: 48, 1: ("@", "X")},
                                     data=(("X", "ab"),), call_register=4)
        self.assertIn(".EXTERNAL g7_mcd-MCD", driver.source)
        self.assertIn("LEA R1 X", driver.source)
        self.assertIn("JSRR R4", driver.source)
        self.assertNotIn("DRV_R4", driver.source)
        self.assertEqual(driver.entry_registers[2], 0x2C2C)            # centinela

    def test_reference_missing_equal_and_different(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(compare_with_reference("X", "hola", directory)["estado"], "BLOQUEADO")
            with open(os.path.join(directory, "X.txt"), "w", encoding="utf-8") as handle:
                handle.write("hola\nHALT\n")          # leyenda del simulador de la cátedra
            self.assertEqual(compare_with_reference("X", "hola", directory)["estado"], OK)
            self.assertEqual(compare_with_reference("X", "hola!", directory)["estado"], "ERROR")

    def test_manifest_declares_38_modules_with_the_audited_classification(self):
        manifest = load_manifest()
        modules = manifest["modulos"]
        self.assertEqual(len(modules), 38)
        tiers = [m["clasificacion"] for m in modules]
        self.assertEqual(sum(t.startswith("T1") for t in tiers), 24)
        self.assertEqual(tiers.count("T2"), 3)
        self.assertEqual(tiers.count("T3"), 11)
        self.assertEqual(sorted(m["id"] for m in modules if m["raiz_independiente"]),
                         ["g19_cordic_multiplicacion", "g21_senotaylor_subrutina"])
        self.assertTrue(all(m["adaptacion"] is None for m in modules))
        self.assertTrue(all(len(m["sha256"]) == 64 for m in modules))

    def test_every_c6_contract_names_a_kind_and_a_source(self):
        self.assertEqual(sorted(CONTRATOS), list(range(1, 24)))
        for index, expectation in CONTRATOS.items():
            self.assertIn(expectation.kind, ("exacto", "texto", "tolerancia", "pendiente"), index)
            self.assertTrue(expectation.source.startswith("lib/"), index)
            if expectation.kind == "pendiente":
                self.assertTrue(expectation.missing, index)

    def test_roots_summary_separates_total_partial_and_error(self):
        roots = [{"id": "A", "estado": "OK", "alcance": "total"},
                 {"id": "B", "estado": "OK", "alcance": "parcial"},
                 {"id": "C", "estado": "OK", "alcance": "parcial"},
                 {"id": "D", "estado": "ERROR", "alcance": "total"},
                 {"id": "E", "estado": "ERROR", "alcance": "parcial"}]
        summary = roots_summary(roots)
        self.assertEqual((summary["total"], summary["parcial"], summary["error"]), (1, 2, 2))
        self.assertEqual(summary["casos"]["A"]["presentacion"], "OK — validación total")
        self.assertEqual(summary["casos"]["B"]["presentacion"], "OK — validación parcial")
        self.assertEqual(summary["casos"]["D"]["presentacion"], "ERROR")
        self.assertEqual(summary["casos"]["E"]["presentacion"], "ERROR")
        self.assertEqual(summary["casos"]["B"]["alcance"], "parcial")

    def test_partial_cases_never_count_as_complete_validation(self):
        partial_only = [{"id": f"P{i}", "estado": "OK", "alcance": "parcial"} for i in range(4)]
        self.assertEqual(roots_summary(partial_only)["total"], 0)
        self.assertEqual(root_label({"estado": "ERROR", "alcance": "parcial"}), "ERROR")

    def test_tolerance_only_where_a_contract_declares_it(self):
        with_tolerance = {(c.module, c.function) for c in CASES if c.tolerance}
        self.assertEqual(with_tolerance, {("g1_cordic_division", "CORDIC_DIV")})
        self.assertEqual([i for i, e in CONTRATOS.items() if e.kind == "tolerancia"], [18])


# ======================================================================
# Validación completa
# ======================================================================
@unittest.skipUnless(HAVE_BENCHMARK, SKIP_REASON)
class TestBenchmarkValidation(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.manifest = load_manifest()
        cls.report = validate(BENCHMARK_DIR, cls.manifest)
        cls.rows = {row["modulo"]: row for row in cls.report["matriz"]}

    # --- inventario ---------------------------------------------------------------
    def test_38_files_inventoried_and_unchanged(self):
        inventory = self.report["inventario"]
        self.assertEqual(inventory["archivos"], 38)
        self.assertEqual(inventory["faltan_en_benchmark"], [])
        self.assertEqual(inventory["no_declarados"], [])
        self.assertTrue(all(o["coincide_con_manifiesto"] for o in inventory["originales"]))

    def test_matrix_has_38_rows_and_five_levels(self):
        self.assertEqual(len(self.report["matriz"]), 38)
        for row in self.report["matriz"]:
            for level in ("N1", "N2", "N3", "N4", "N5"):
                self.assertIn(row[level]["estado"], ("OK", "ERROR", "BLOQUEADO", "NO APLICA"))

    # --- N1-N3 --------------------------------------------------------------------
    def test_n1_n2_n3_ok_for_every_file_individually(self):
        for name, row in self.rows.items():
            for level in ("N1", "N2", "N3"):
                self.assertEqual(row[level]["estado"], OK, f"{name} {level}: {row[level]}")

    def test_link_numbers_of_the_previous_audits(self):
        link = self.report["enlace"]
        self.assertEqual(link["modulos"], 38)
        self.assertEqual((link["origen"], link["fin_exclusivo"], link["palabras"]),
                         ("x3000", "x4ED8", 7896))
        self.assertEqual(link["relocalizaciones_locales"], 262)
        self.assertEqual(link["relocalizaciones_externas"], 48)
        self.assertEqual(link["relocalizaciones_totales"], 310)
        self.assertEqual(link["relocalizaciones_verificadas"], 310)
        self.assertEqual(link["relocalizaciones_incorrectas"], [])
        self.assertEqual(link["nombres_externos"], 43)
        self.assertEqual(link["destinos_externos"], 42)
        self.assertEqual(link["modulos_con_simbolos_publicos"], 37)
        self.assertEqual(link["ciclos"], [])
        self.assertEqual(len(link["advertencias"]), 2)          # .ORIG de g19 y g21

    # --- N4 / N5 ------------------------------------------------------------------
    def test_n4_every_file_with_code_runs_to_halt_in_some_scenario(self):
        for name, row in self.rows.items():
            expected = NO_APLICA if name == "g27_getval_buffer" else OK
            self.assertEqual(row["N4"]["estado"], expected, f"{name}: {row['N4']}")

    def test_n5_states(self):
        states = {name: row["N5"]["estado"] for name, row in self.rows.items()}
        self.assertEqual({n for n, s in states.items() if s == "ERROR"},
                         {"g3_MultiplicacionSHIFTandADD"})
        self.assertEqual({n for n, s in states.items() if s == "BLOQUEADO"}, KNOWN_BLOCKED_N5)
        self.assertEqual({n for n, s in states.items() if s == "NO APLICA"}, {"g27_getval_buffer"})
        self.assertEqual(sum(s == OK for s in states.values()), 26)

    def test_blocked_n5_always_says_what_is_missing(self):
        for name in KNOWN_BLOCKED_N5:
            self.assertTrue(self.rows[name]["N5"]["observacion"], name)

    def test_manifest_states_match_this_run(self):
        for module in self.manifest["modulos"]:
            row = self.rows[module["id"]]
            for level in ("N1", "N2", "N3", "N4", "N5"):
                self.assertEqual(module["estado"][level]["estado"], row[level]["estado"],
                                 f"{module['id']} {level}: correr run_benchmark "
                                 f"--actualizar-manifiesto")
            self.assertEqual(module["derivado"], row["derivado"], module["id"])

    def test_no_real_failures(self):
        self.assertEqual(real_failures(self.report, self.manifest), [])

    # --- main y C6 ------------------------------------------------------------------
    def test_main_runs_to_halt_and_does_not_read_nzp_set_before_a_trap(self):
        execution = self.report["main"]["ejecucion"]
        self.assertEqual(execution["terminacion"], "HALTED")
        self.assertEqual(execution["instrucciones"], 357505)
        self.assertEqual(execution["lecturas_nzp_tras_trap"], 0)
        self.assertEqual(self.report["main"]["referencia_catedra"]["estado"], "BLOQUEADO")

    def test_main_with_r6_zero_and_flat_memory_is_identical(self):
        variant = self.report["main"]["variante_r6_0"]
        self.assertEqual(variant["estado"], OK)
        self.assertTrue(variant["salida_igual"] and variant["bloque_igual"])

    def test_cathedra_references_make_n5_decidable_and_detect_differences(self):
        ops = {o["indice"]: o for o in self.report["c6"]["operaciones"]}
        with tempfile.TemporaryDirectory() as directory:
            def put(name, text):
                with open(os.path.join(directory, name), "w", encoding="utf-8",
                          newline="") as handle:
                    handle.write(text)
            put("MAIN.txt", self.report["main"]["ejecucion"]["salida"] + "\nHALT\n")
            put("C6-02.txt", ops[2]["ejecucion"]["salida"])
            put("C6-03.txt", ops[3]["ejecucion"]["salida"].replace("0.86", "0.87"))
            report = validate(BENCHMARK_DIR, self.manifest, references_dir=directory)
        rows = {row["modulo"]: row["N5"]["estado"] for row in report["matriz"]}
        self.assertEqual(rows["main_grupo27"], OK)
        self.assertEqual(rows["g27_main_menu_PROGRESO"], OK)
        self.assertEqual(rows["g21_senotaylor_subrutina"], OK)          # C6-02 ya es decidible
        self.assertEqual(rows["g22_Tabla_SIN_y_COS"], "ERROR")          # C6-03 difiere
        failures = real_failures(report, self.manifest)
        self.assertTrue(any(f.startswith("C6-03") for f in failures))

    def test_c6_has_the_23_operations_in_order_and_each_calls_its_contract_function(self):
        ops = self.report["c6"]["operaciones"]
        self.assertEqual([o["indice"] for o in ops], list(range(1, 24)))
        for op in ops:
            self.assertEqual(op["funcion"], CONTRATOS[op["indice"]].function)
            self.assertEqual(op["ejecucion"]["terminacion"], "HALTED")
            self.assertEqual(op["ejecucion_silenciosa"]["terminacion"], "HALTED")
            self.assertEqual([op["r0"], op["r1"]], op["en_main"])

    def test_c6_contract_results(self):
        ops = {o["indice"]: o["estado_contrato"] for o in self.report["c6"]["operaciones"]}
        self.assertEqual({i for i, s in ops.items() if s == OK}, C6_CONTRACT_OK)
        self.assertEqual({i for i, s in ops.items() if s == "ERROR"}, C6_CONTRACT_ERROR)
        self.assertEqual({i for i, s in ops.items() if s == "BLOQUEADO"},
                         set(range(1, 24)) - C6_CONTRACT_OK - C6_CONTRACT_ERROR)

    def test_c6_isolated_runs_reproduce_main_exactly(self):
        c6 = self.report["c6"]
        self.assertTrue(c6["salida_concatenada_igual_a_main"])
        self.assertEqual(c6["bloque_completo_silencioso"]["estado"], OK)
        self.assertTrue(c6["bloque_completo_silencioso"]["resultados_iguales_a_main"])
        self.assertEqual(c6["bloque_corto"]["estado"], OK)

    # --- C5, raíces, interactivo ---------------------------------------------------------
    def test_c5_all_cases_match_their_contract_except_the_g3_defect(self):
        failed = sorted(c["id"] for c in self.report["c5"] if c["estado"] != OK)
        self.assertEqual(failed, ["C5-g3-1", "C5-g3-2"])
        self.assertEqual(len(self.report["c5"]), len(CASES))

    def test_roots_g19_and_g21_run_at_their_own_orig(self):
        for root in self.report["raices"]:
            self.assertEqual(root["estado"], OK, root)
            self.assertEqual(root["origen"], "x3000")
            self.assertEqual(root["entrada_pc"], "x3000")
            self.assertEqual(len(root["modulos_enlazados"]), 1)
        g21 = next(r for r in self.report["raices"] if r["id"] == "R-g21-1")
        self.assertIn("iguales", g21["comparacion_con_menu"])

    def test_every_t3_site_marked_by_the_audit_is_executed(self):
        sites = self.report["sitios_auditados"]
        self.assertEqual(len(sites), 9)
        for site in sites:
            self.assertEqual(site["estado"], OK, site)

    def test_roots_summary_keeps_scope(self):
        roots = self.report["resumen"]["raices"]
        self.assertEqual((roots["total"], roots["parcial"], roots["error"]), (2, 4, 0))
        expected = {"R-g19-1": "total", "R-g19-2": "total", "R-g19-3": "parcial",
                    "R-g21-1": "parcial", "R-g21-2": "parcial", "R-g21-3": "parcial"}
        self.assertEqual({k: v["alcance"] for k, v in roots["casos"].items()}, expected)
        self.assertTrue(all(v["estado"] == OK for v in roots["casos"].values()))

    def test_markdown_makes_the_scope_visible(self):
        text = markdown(self.report, [])
        self.assertIn("2 con validación total, 4 con validación parcial, 0 con error", text)
        for case_id, scope in (("R-g19-1", "total"), ("R-g19-3", "parcial"),
                               ("R-g21-1", "parcial")):
            row = next(line for line in text.splitlines() if line.startswith(f"| {case_id} |"))
            self.assertIn(f"OK — validación {scope}", row)
        root_rows = [line for line in text.splitlines() if line.startswith("| R-g")]
        self.assertEqual(len(root_rows), 6)
        self.assertFalse(any("| OK |" in line or "| OK (" in line for line in root_rows))

    def test_markdown_shows_root_errors_as_error(self):
        report = copy.deepcopy(self.report)
        broken = report["raices"][3]
        broken["estado"] = "ERROR"
        report["resumen"]["raices"] = roots_summary(report["raices"])
        text = markdown(report, [])
        self.assertIn("2 con validación total, 3 con validación parcial, 1 con error", text)
        row = next(line for line in text.splitlines() if line.startswith(f"| {broken['id']} |"))
        self.assertIn("| ERROR |", row)

    def test_interactive_menu_sessions(self):
        self.assertEqual([r["estado"] for r in self.report["interactivo"]], [OK, OK, OK])

    # --- el criterio de fallos ---------------------------------------------------------------
    def test_unknown_error_is_a_real_failure(self):
        report = copy.deepcopy(self.report)
        report["c5"][0]["estado"] = "ERROR"
        report["c5"][0]["diferencias"] = ["inventado"]
        self.assertTrue(any(f.startswith(report["c5"][0]["id"])
                            for f in real_failures(report, self.manifest)))

    def test_known_difference_that_no_longer_fails_is_reported_as_stale(self):
        report = copy.deepcopy(self.report)
        for op in report["c6"]["operaciones"]:
            if op["id"] == "C6-14":
                op["estado"] = OK
        failures = real_failures(report, self.manifest)
        self.assertTrue(any("C6-14" in f and "ya no falla" in f for f in failures))


# ======================================================================
# g3: el defecto está en el programa
# ======================================================================
def g3_model(a, b, fixed=False):
    """El algoritmo de MULTIPLICARSHIFTANDADD transcrito rama por rama (y corregido)."""
    a, b = a & 0xFFFF, b & 0xFFFF
    sign = 0
    if a & 0x8000:
        a, sign = (-a) & 0xFFFF, sign + 1
    if b & 0x8000:
        b, sign = (-b) & 0xFFFF, sign + 1
    lo = hi = 0
    m_lo, m_hi, mask = a, 0, 1
    for _ in range(16):
        if b & mask:
            old = lo
            lo, hi = (lo + m_lo) & 0xFFFF, (hi + m_hi) & 0xFFFF
            old_neg, add_neg, res_neg = old & 0x8000, m_lo & 0x8000, lo & 0x8000
            if old_neg:
                carry = bool(add_neg) or not res_neg
            elif add_neg:
                carry = not res_neg
            else:
                carry = False if fixed else bool(res_neg)          # Q8_ACARREO de las líneas 70-71
            if carry:
                hi = (hi + 1) & 0xFFFF
        top = m_lo & 0x8000
        m_lo, m_hi = (m_lo << 1) & 0xFFFF, (m_hi << 1) & 0xFFFF
        if top:
            m_hi = (m_hi + 1) & 0xFFFF
        mask <<= 1
    if sign & 1:
        lo, hi = (~lo + 1) & 0xFFFF, ~hi & 0xFFFF
        if lo == 0:
            hi = (hi + 1) & 0xFFFF
    return hi, lo


@unittest.skipUnless(HAVE_BENCHMARK, SKIP_REASON)
class TestG3Defect(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.benchmark = Benchmark.load(BENCHMARK_DIR)

    def run_g3(self, a, b):
        driver = build_driver_source("drv_g3", "g3_MultiplicacionSHIFTandADD",
                                     "MULTIPLICARSHIFTANDADD", {0: a, 1: b})
        execution = execute(link_driver(self.benchmark, driver))
        self.assertTrue(execution.halted)
        return execution.register(0), execution.register(1)

    def test_minimal_case(self):
        self.assertEqual(self.run_g3(0x3000, 0x0003), (0x0001, 0x9000))
        self.assertEqual(product32(0x3000, 0x0003), (0x0000, 0x9000))

    def test_simulator_executes_the_algorithm_as_written(self):
        rng = random.Random(27)
        pairs = [(rng.randint(-32767, 32767), rng.randint(-32767, 32767)) for _ in range(60)]
        pairs += [(0x0DD4, 0xF8C3 - 0x10000), (0x3000, 3), (1, 1)]
        mismatches = 0
        for a, b in pairs:
            got = self.run_g3(a, b)
            self.assertEqual(got, g3_model(a, b), (a, b))          # el simulador hace lo escrito
            self.assertEqual(g3_model(a, b, fixed=True), product32(a, b), (a, b))
            mismatches += got != product32(a, b)
        self.assertGreater(mismatches, 0)                          # y lo escrito tiene el defecto

    def test_the_menu_operands_show_the_minus_one_error(self):
        hi, lo = self.run_g3(0x0DD4, 0xF8C3)
        self.assertEqual((hi, lo), (0xFF9A, 0xE87C))
        self.assertEqual(product32(0x0DD4, 0xF8C3), (0xFF9B, 0xE87C))

    def test_outval_prints_the_exact_product_correctly(self):
        case = next(c for c in CASES if c.id == "C5-outval-3")
        result, _ = run_case_c5(self.benchmark, case)
        self.assertEqual(result["estado"], OK)
        self.assertTrue(result["ejecucion"]["salida"].startswith("-100.09"))


# ======================================================================
# Línea de comandos
# ======================================================================
class TestRunnerCli(unittest.TestCase):

    def test_missing_benchmark_returns_2(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = run_benchmark.main(["--benchmark", "/no/existe", "--silencioso"])
        self.assertEqual(code, 2)
        self.assertIn("no existe", err.getvalue())

    @unittest.skipUnless(HAVE_BENCHMARK, SKIP_REASON)
    def test_full_run_writes_the_reports_and_returns_0(self):
        with tempfile.TemporaryDirectory() as directory:
            with redirect_stdout(io.StringIO()) as out:
                code = run_benchmark.main(["--benchmark", BENCHMARK_DIR, "--salida", directory,
                                           "--silencioso"])
            self.assertEqual(code, 0, out.getvalue())
            self.assertTrue(os.path.isfile(os.path.join(directory, "informe.md")))
            self.assertEqual(len(os.listdir(os.path.join(directory, "c6"))), 23)
            with open(os.path.join(directory, "informe.json"), encoding="utf-8") as handle:
                data = json.load(handle)
            self.assertEqual(data["fallos_reales"], [])
            with open(os.path.join(directory, "salida_main.txt"), encoding="utf-8",
                      newline="") as handle:
                self.assertEqual(handle.read(), data["main"]["ejecucion"]["salida"])


if __name__ == "__main__":
    unittest.main()
