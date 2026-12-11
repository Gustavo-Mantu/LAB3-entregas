"""
validacion.py - Arma la validación completa de la fase 6 y la matriz N1-N5.

    report = validate(benchmark_dir, manifest)      # dict serializable (informe JSON)
    failures = real_failures(report, manifest)      # fallos que deben dar código != 0

CRITERIOS POR ARCHIVO
---------------------
N1  lexer + parser sin errores.
N2  tabla de símbolos + codificación: módulo objeto generado.
N3  enlazado COMO RAÍZ con lo que necesita: externos resueltos, módulos contiguos, sin
    solapamientos, dentro del espacio de usuario.
N4  al menos un escenario ejecuta instrucciones del archivo y ese escenario termina en
    HALT, sin error, sin agotar el límite de pasos y con R6 igual al inicial. Un
    archivo sin instrucciones (solo datos) es NO APLICA.
N5  todas sus funciones públicas tienen al menos un caso de alcance "total" que coincide
    con el contrato escrito o con una referencia de la cátedra, y ningún caso falla.
    Si falla alguno: ERROR. Si falta referencia o contrato: BLOQUEADO (con qué falta).
"""

import hashlib
import json
import os
import platform
import sys
from collections import defaultdict

from benchmark_lc3.casos_c5 import CASES as C5_CASES, SIN_CONTRATO
from benchmark_lc3.casos_c6 import (
    CONTRATOS,
    INTERACTIVE_CASES,
    MAIN,
    MENU,
    operations_from_image,
)
from benchmark_lc3.casos_raices import ROOT_CASES
from benchmark_lc3.escenarios import (
    evaluate_contract,
    menu_driver_source,
    run_case_c5,
    run_menu_block,
    run_root_case,
    summarize,
)
from benchmark_lc3.harness import (
    BLOQUEADO,
    ERROR,
    MAIN_MODULE,
    NO_APLICA,
    OK,
    Benchmark,
    Check,
    check_link,
    dependency_cycles,
    execute,
    execution_problems,
    fmt_word,
    relevant_warnings,
    stack_summary,
)

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST_PATH = os.path.join(HERE, "manifest.json")
REFERENCES_DIR = os.path.join(HERE, "referencias", "catedra")
HALT_SUFFIX = "\nHALT\n"      # lo agrega el simulador de la cátedra (LC-3-FIO) al detenerse


def load_manifest(path=MANIFEST_PATH):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def sha256_file(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


# ======================================================================
# Referencias de la cátedra (opcionales)
# ======================================================================
def load_reference(scenario_id, directory=REFERENCES_DIR):
    """Salida de referencia de un escenario, o None si no está.

    Archivo: referencias/catedra/<id>.txt con la salida de consola completa del
    simulador de la cátedra. Si termina con la leyenda "\\nHALT\\n" de ese simulador, se
    quita (nuestro HALT no escribe nada); no se hace ninguna otra normalización.
    """
    path = os.path.join(directory, f"{scenario_id}.txt")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", newline="") as handle:
        text = handle.read()
    return text[:-len(HALT_SUFFIX)] if text.endswith(HALT_SUFFIX) else text


def compare_with_reference(scenario_id, output, directory=REFERENCES_DIR):
    reference = load_reference(scenario_id, directory)
    if reference is None:
        return {"estado": BLOQUEADO, "detalle": f"falta referencias/catedra/{scenario_id}.txt"}
    if reference == output:
        return {"estado": OK, "detalle": f"idéntica a referencias/catedra/{scenario_id}.txt "
                                         f"({len(output)} caracteres)"}
    common = next((i for i, (x, y) in enumerate(zip(reference, output)) if x != y),
                  min(len(reference), len(output)))
    return {"estado": ERROR,
            "detalle": (f"difiere de la referencia desde el carácter {common}: "
                        f"referencia {reference[common:common + 40]!r}, "
                        f"Lab3C {output[common:common + 40]!r}")}


# ======================================================================
# Validación completa
# ======================================================================
def validate(benchmark_dir, manifest, references_dir=REFERENCES_DIR, log=None):
    say = log or (lambda *_: None)
    report = {"entorno": {"python": sys.version.split()[0], "plataforma": platform.platform(),
                          "benchmark": os.path.abspath(benchmark_dir)}}
    benchmark = Benchmark.load(benchmark_dir)
    config = {m["id"]: m for m in manifest["modulos"]}

    # --- inventario y huellas de los originales ---------------------------------
    say("inventario y huellas")
    originals = []
    for name, entry in benchmark.entries.items():
        digest = sha256_file(entry.path)
        expected = config.get(name, {}).get("sha256")
        originals.append({"modulo": name, "archivo": entry.relative_path, "sha256": digest,
                          "coincide_con_manifiesto": expected == digest if expected else None})
    report["inventario"] = {
        "archivos": len(benchmark.entries),
        "en_manifiesto": len(config),
        "faltan_en_benchmark": sorted(set(config) - set(benchmark.entries)),
        "no_declarados": sorted(set(benchmark.entries) - set(config)),
        "originales": originals,
        "instrucciones": sum(e.instructions for e in benchmark.entries.values()),
    }

    # --- N1-N3 por archivo ----------------------------------------------------------
    say("N1-N3 por archivo")
    n3, images = {}, {}
    for name in benchmark.names:
        n3[name], images[name] = check_link(benchmark, name)

    # --- enlace completo y grafo ---------------------------------------------------
    say("enlace del programa principal")
    main_image = benchmark.link(MAIN_MODULE)
    report["enlace"] = link_summary(benchmark, main_image)
    exports = defaultdict(set)
    for module, label, _ in main_image.resolved_references.values():
        exports[module].add(label)

    # --- escenarios ------------------------------------------------------------------
    scenarios = []          # (id, Execution) para la cobertura
    say("main_grupo27 completo")
    main_exec = execute(main_image)
    report["main"] = main_scenario(main_image, main_exec, references_dir)
    scenarios.append(("MAIN", main_exec))
    report["main"]["variante_r6_0"] = stack_variant(main_image, main_exec)

    say("C6: 23 operaciones")
    report["c6"], c6_runs = c6_scenarios(benchmark, main_image, main_exec, references_dir)
    scenarios += c6_runs

    say("menú interactivo")
    report["interactivo"], runs = interactive_scenarios(benchmark)
    scenarios += runs

    say("C5: drivers")
    report["c5"] = []
    for case in C5_CASES:
        result, execution = run_case_c5(benchmark, case)
        report["c5"].append(result)
        scenarios.append((case.id, execution))

    say("raíces independientes g19 y g21")
    report["raices"] = []
    for case in ROOT_CASES:
        result, execution = run_root_case(benchmark, case, references_dir)
        report["raices"].append(result)
        scenarios.append((case.id, execution))
    cross_check_g21(report)

    # --- sitios de portado señalados por la auditoría ---------------------------------
    report["sitios_auditados"] = audited_sites(manifest, scenarios, benchmark)

    # --- matriz ----------------------------------------------------------------------
    say("matriz N1-N5")
    coverage = coverage_by_module(scenarios)
    matrix = []
    for name, entry in benchmark.entries.items():
        cfg = config.get(name, {})
        n4 = n4_check(name, entry, coverage)
        n5 = n5_check(name, entry, exports.get(name, set()), report, cfg)
        matrix.append({
            "modulo": name, "archivo": entry.relative_path,
            "clasificacion": cfg.get("clasificacion"),
            "raiz_independiente": cfg.get("raiz_independiente", False),
            "adaptacion": cfg.get("adaptacion"),
            "N1": entry.n1.as_dict(), "N2": entry.n2.as_dict(), "N3": n3[name].as_dict(),
            "N4": n4.as_dict(), "N5": n5.as_dict(),
            "derivado": derived_fields(name, main_image, images.get(name), exports, entry),
        })
    report["matriz"] = matrix
    report["resumen"] = summary(report)
    return report


def link_summary(benchmark, image):
    verified, wrong = 0, []
    for r in image.relocations:
        target = image.address_of(r.target_module, r.target_label)
        if image.word_at(r.address) == r.after == r.target_address == target:
            verified += 1
        else:
            wrong.append(f"{r.module}+{r.offset}: {r.symbol}")
    targets = sorted({(m, l) for m, l, _ in image.resolved_references.values()})
    edges = sum(len(v) for v in image.dependencies.values())
    return {
        "modulos": len(image.modules), "origen": f"x{image.origin:04X}",
        "fin_exclusivo": f"x{image.end:04X}", "palabras": image.size,
        "relocalizaciones_locales": len(image.local_relocations),
        "relocalizaciones_externas": len(image.external_relocations),
        "relocalizaciones_totales": len(image.relocations),
        "relocalizaciones_verificadas": verified, "relocalizaciones_incorrectas": wrong,
        "nombres_externos": len(image.resolved_references),
        "destinos_externos": len(targets),
        "modulos_con_simbolos_publicos": len({m for m, _ in targets}),
        "aristas_del_grafo": edges,
        "ciclos": dependency_cycles(image.dependencies),
        "no_alcanzables": list(image.unreachable),
        "advertencias": [str(w) for w in relevant_warnings(image)],
        "ubicacion": [{"modulo": p.name, "base": f"x{p.base:04X}", "fin": f"x{p.end:04X}",
                       "palabras": p.size, "orig_ignorado": p.orig_ignored}
                      for p in image.modules],
    }


def main_scenario(image, execution, references_dir):
    block = image.address_of(MAIN, "programa_del_menu_completo")
    problems = execution_problems(execution)
    return {
        "id": "MAIN", "descripcion": "main_grupo27.asm tal cual (bloque "
                                     "programa_del_menu_completo, verbosidad 1, sin entrada)",
        "estado": ERROR if problems else OK, "diferencias": problems,
        "resultados_en_memoria": [fmt_word(execution.read(block + i)) for i in range(1 + 5 * 23 + 1)],
        "referencia_catedra": compare_with_reference("MAIN", execution.output, references_dir),
        "ejecucion": summarize(execution),
    }


def stack_variant(image, main_exec):
    """main_grupo27 con R6 = 0 y memoria plana, como el simulador de la cátedra (LC-3-FIO).

    Nuestro runner arranca con R6 = xFE00 y protege la región de dispositivos; el de
    la cátedra deja R6 en 0 y la pila de g5/g18/g22/g23 cae en xFFxx. Se comprueba que
    eso no cambia ni la salida ni el bloque de resultados.
    """
    from lc3.simulator.memory import DevicePolicy
    variant = execute(image, stack_pointer=0, device_policy=DevicePolicy.FLAT)
    block = image.address_of(MAIN, "programa_del_menu_completo")
    same_block = all(variant.read(block + i) == main_exec.read(block + i)
                     for i in range(1 + 5 * 23 + 1))
    same = variant.halted and variant.output == main_exec.output and same_block
    return {"estado": OK if same else ERROR, "terminacion": variant.stop,
            "instrucciones": variant.steps,
            "salida_igual": variant.output == main_exec.output,
            "bloque_igual": same_block,
            "detalle": "R6 inicial 0 y política de dispositivos FLAT"}


def c6_scenarios(benchmark, main_image, main_exec, references_dir=REFERENCES_DIR):
    operations = operations_from_image(main_image)
    block = main_image.address_of(MAIN, "programa_del_menu_completo")
    runs, results, outputs = [], [], []
    for op in operations:
        verbose, values = run_menu_block(benchmark, f"drv_c6_{op.index:02d}",
                                         [(op.index, op.a, op.b)], True)
        silent, silent_values = run_menu_block(benchmark, f"drv_c6s_{op.index:02d}",
                                               [(op.index, op.a, op.b)], False)
        runs += [(f"C6-{op.index:02d}", verbose), (f"C6-{op.index:02d}s", silent)]
        outputs.append(verbose.output)
        problems = execution_problems(verbose) + [f"silencioso: {p}"
                                                  for p in execution_problems(silent)]
        integrated = (main_exec.read(block + op.block_offset + 3),
                      main_exec.read(block + op.block_offset + 4))
        r0, r1 = values[0] if values else (None, None)
        if values and values[0] != integrated:
            problems.append("el resultado aislado difiere del obtenido dentro de main_grupo27")
        if values and silent_values != values:
            problems.append("el resultado en modo silencioso difiere del verboso")
        expectation = CONTRATOS[op.index]
        silent_expected_empty = expectation.kind != "texto"
        if silent_expected_empty and silent.output:
            problems.append(f"en modo silencioso imprimió {silent.output!r}")
        if values:
            contract_state, detail, info = evaluate_contract(op, r0, r1, verbose.output)
        else:
            contract_state, detail, info = BLOQUEADO, "la ejecución no terminó", None
        reference = compare_with_reference(f"C6-{op.index:02d}", verbose.output, references_dir)
        if reference["estado"] == ERROR:
            contract_state, detail = ERROR, "referencia de la cátedra: " + reference["detalle"]
        elif reference["estado"] == OK and contract_state != ERROR:
            contract_state = OK
            detail = f"salida {reference['detalle']}" + (
                f"; contrato: {detail}" if expectation.kind != "pendiente" else "")
        state = ERROR if problems or contract_state == ERROR else contract_state
        results.append({
            "id": f"C6-{op.index:02d}", "indice": op.index, "titulo": op.title,
            "modulo": op.module, "funcion": op.function, "controlador": op.controller,
            "a": fmt_word(op.a), "b": fmt_word(op.b),
            "r0": fmt_word(r0) if r0 is not None else None,
            "r1": fmt_word(r1) if r1 is not None else None,
            "en_main": [fmt_word(v) for v in integrated],
            "expectativa": expectation.kind, "contrato": expectation.contract,
            "fuente": expectation.source, "estado_contrato": contract_state,
            "detalle_contrato": detail, "informativo": info,
            "falta": expectation.missing or None, "referencia_catedra": reference,
            "driver": menu_driver_source(f"C6-{op.index:02d}", [(op.index, op.a, op.b)], True),
            "estado": state, "diferencias": problems,
            "ejecucion": summarize(verbose),
            "ejecucion_silenciosa": {"terminacion": silent.stop, "instrucciones": silent.steps,
                                     "salida": silent.output},
        })
    concatenated = "".join(outputs) == main_exec.output
    full_silent, silent_values = run_menu_block(
        benchmark, "drv_c6_bloque_silencioso", [(o.index, o.a, o.b) for o in operations], False,
        max_steps=2_000_000)
    runs.append(("C6-bloque-silencioso", full_silent))
    same_block = silent_values == [(main_exec.read(block + o.block_offset + 3),
                                    main_exec.read(block + o.block_offset + 4)) for o in operations]
    short_ops = operations_from_image(main_image, "programa_del_menu")
    short, short_values = run_menu_block(benchmark, "drv_c6_bloque_corto",
                                         [(o.index, o.a, o.b) for o in short_ops], True)
    runs.append(("C6-bloque-corto", short))
    return {
        "operaciones": results,
        "salida_concatenada_igual_a_main": concatenated,
        "bloque_completo_silencioso": {
            "estado": OK if full_silent.halted and same_block and not execution_problems(full_silent)
            else ERROR,
            "resultados_iguales_a_main": same_block,
            "ejecucion": summarize(full_silent)},
        "bloque_corto": {
            "descripcion": "programa_del_menu (la alternativa comentada en main_grupo27), "
                           "ejecutado con un driver",
            "operaciones": [{"indice": o.index, "funcion": o.function, "a": fmt_word(o.a),
                             "b": fmt_word(o.b), "r0": fmt_word(v[0]), "r1": fmt_word(v[1])}
                            for o, v in zip(short_ops, short_values)],
            "estado": OK if not execution_problems(short) else ERROR,
            "ejecucion": summarize(short)},
    }, runs


def interactive_scenarios(benchmark):
    import re
    from lc3.assembler.assembler import assemble_source
    source = (".EXTERNAL G27_MAIN_MENU_PROGRESO-MAIN_MENU\n        AND R0 R0 #0\n"
              "        LD R1 MENU\n        JSRR R1\n        HALT\n"
              "MENU .FILL G27_MAIN_MENU_PROGRESO-MAIN_MENU\n.END\n")
    image = benchmark.link("drv_interactivo",
                           extra=(assemble_source(source, "drv_interactivo", "<drv_interactivo>"),))
    results, runs = [], []
    for case in INTERACTIVE_CASES:
        execution = execute(image, input_text=case.input_text)
        problems = execution_problems(execution)
        if execution.halted and not re.search(case.expect_output, execution.output, re.S):
            problems.append(f"la salida no contiene /{case.expect_output}/")
        results.append({"id": case.id, "titulo": case.title, "entrada": case.input_text,
                        "contrato": case.contract, "fuente": case.source,
                        "estado": ERROR if problems else OK, "diferencias": problems,
                        "ejecucion": summarize(execution)})
        runs.append((case.id, execution))
    return results, runs


def cross_check_g21(report):
    """g21 como raíz con 60 grados debe dar lo mismo que la op. 2 del menú (entrada 600)."""
    root = next((r for r in report["raices"] if r["id"] == "R-g21-1"), None)
    op = next((o for o in report["c6"]["operaciones"] if o["indice"] == 2), None)
    if root is None or op is None:
        return
    same = root["valores"].get("RESULTADO") == op["r0"] and op["a"].startswith("x0258")
    root["comparacion_con_menu"] = (f"RESULTADO {root['valores'].get('RESULTADO')} vs op. 2 del "
                                    f"menú {op['r0']}: {'iguales' if same else 'DISTINTOS'}")
    if not same:
        root["estado"] = ERROR
        root["diferencias"].append(root["comparacion_con_menu"])


def audited_sites(manifest, scenarios, benchmark):
    """¿Se ejecutaron las líneas que la auditoría marcó como portado T3 (tablas, cursores)?

    Solo cuentan las líneas con instrucción (según el line_map del módulo objeto) y los
    escenarios que terminan bien.
    """
    good = [(sid, ex) for sid, ex in scenarios if not execution_problems(ex)]
    sites = []
    for module in manifest["modulos"]:
        entry = benchmark.entries.get(module["id"])
        if entry is None or entry.obj is None:
            continue
        executed = {}
        for scenario_id, execution in good:
            for offset in execution.executed_offsets(module["id"]):
                executed.setdefault(offset, scenario_id)
        for site in module.get("sitios_auditados", []):
            offsets = {line: [o for o, l in entry.obj.line_map.items() if l == line]
                       for line in site["lineas"]}
            lines = [line for line, found in offsets.items() if found]
            done = {line: next((executed[o] for o in offsets[line] if o in executed), None)
                    for line in lines}
            missing = [line for line in lines if done[line] is None]
            sites.append({
                "modulo": module["id"], "lineas": lines, "descripcion": site["descripcion"],
                "estado": OK if lines and not missing else ERROR if lines else BLOQUEADO,
                "no_ejecutadas": missing,
                "escenarios": sorted({s for s in done.values() if s})})
    return sites


def coverage_by_module(scenarios):
    coverage = defaultdict(list)
    for scenario_id, execution in scenarios:
        ok = not execution_problems(execution)
        for module, count in execution.coverage.items():
            coverage[module].append((scenario_id, count, ok))
    return coverage


def n4_check(name, entry, coverage):
    if entry.obj is None:
        return Check(BLOQUEADO, note="N2 falló")
    if entry.instructions == 0:
        return Check(NO_APLICA, evidence=f"solo datos ({entry.obj.size} palabras, sin "
                                         f"instrucciones)",
                     note="lo usan GETVAL/OUTVAL como buffer: ver N4 de g27_getval y g27_outval")
    runs = coverage.get(name, [])
    good = [(s, c) for s, c, ok in runs if ok]
    if good:
        total = sum(c for _, c in good)
        shown = ", ".join(f"{s} ({c})" for s, c in good[:4])
        more = f" y {len(good) - 4} más" if len(good) > 4 else ""
        return Check(OK, evidence=(f"ejecutado en {len(good)} escenarios que terminan en HALT "
                                   f"sin error: {shown}{more}; {total} instrucciones en el módulo"))
    if runs:
        return Check(ERROR, error="solo se ejecuta en escenarios que fallan: " +
                     ", ".join(s for s, _, _ in runs))
    return Check(BLOQUEADO, note="ningún escenario ejecuta este archivo")


def n5_check(name, entry, exports, report, cfg):
    if entry.obj is None:
        return Check(BLOQUEADO, note="N2 falló")
    if name == MAIN_MODULE or name == MENU:
        ref = report["main"]["referencia_catedra"]
        if ref["estado"] == OK:
            return Check(OK, evidence="salida de main_grupo27 " + ref["detalle"])
        if ref["estado"] == ERROR:
            return Check(ERROR, error=ref["detalle"])
        ops = report["c6"]["operaciones"]
        dispatched = sum(o["funcion"] == CONTRATOS[o["indice"]].function for o in ops)
        return Check(BLOQUEADO, evidence=(
            f"el bloque automático llama a la función correcta en {dispatched}/{len(ops)} "
            f"operaciones y guarda los resultados en el bloque; la salida concatenada de las "
            f"23 operaciones aisladas es idéntica a la de main: "
            f"{report['c6']['salida_concatenada_igual_a_main']}"),
            note=("falta la salida de la cátedra para main_grupo27 "
                  "(referencias/catedra/MAIN.txt): el formato del texto de la calculadora no "
                  "está especificado en ningún contrato"))
    functions = sorted(exports)
    data_only = entry.instructions == 0
    if data_only:
        return Check(NO_APLICA, evidence="módulo de datos (BUFFER/BUFFER_END): sin comportamiento")
    cases = [c for c in report["c5"] if c["modulo"] == name]
    cases += [{"funcion": o["funcion"], "estado": o["estado_contrato"],
               "alcance": "total" if o["estado_contrato"] == OK else "parcial",
               "id": o["id"], "por_tolerancia": o["expectativa"] == "tolerancia",
               "diferencias": [o["detalle_contrato"]] if o["estado_contrato"] == ERROR else []}
              for o in report["c6"]["operaciones"] if o["modulo"] == name]
    cases += [{"funcion": "(programa de prueba)", "estado": r["estado"], "alcance": r["alcance"],
               "id": r["id"], "por_tolerancia": False, "diferencias": r["diferencias"]}
              for r in report["raices"] if r["raiz"] == name]
    failed = [c for c in cases if c["estado"] == ERROR]
    if failed:
        detail = "; ".join(f"{c['id']}: {c['diferencias'][0] if c['diferencias'] else 'falla'}"
                           for c in failed[:3])
        return Check(ERROR, evidence=f"{len(failed)} de {len(cases)} casos fallan",
                     error=detail, note=cfg.get("diferencia_conocida"))
    covered = {c["funcion"] for c in cases if c["estado"] == OK and c["alcance"] == "total"}
    missing = [f for f in functions if f not in covered]
    tolerance = [c["id"] for c in cases if c.get("por_tolerancia") and c["estado"] == OK]
    passed = sum(c["estado"] == OK for c in cases)
    if not functions:
        return Check(BLOQUEADO, note="no exporta funciones")
    if missing:
        reasons = [f"{f}: {SIN_CONTRATO.get((name, f), 'sin caso de alcance total')}"
                   for f in missing]
        return Check(BLOQUEADO, evidence=f"{passed} casos de borde/preservación correctos",
                     note="falta referencia o contrato -> " + " | ".join(reasons))
    total_ok = sum(c["estado"] == OK and c["alcance"] == "total" for c in cases)
    partial_ok = sum(c["estado"] == OK and c["alcance"] == "parcial" for c in cases)
    blocked = sum(c["estado"] == BLOQUEADO for c in cases)
    evidence = (f"de {len(cases)} casos: {total_ok} de alcance total y {partial_ok} "
                f"parciales coinciden con el contrato escrito, {blocked} bloqueados por falta de "
                f"referencia ({', '.join(sorted(functions))})")
    if tolerance:
        evidence += (f"; aceptados por el umbral operativo del runner, tomado de un «error "
                     f"típico» de la fuente que no es una cota máxima, en {', '.join(tolerance)}")
    return Check(OK, evidence=evidence,
                 note="validado contra el contrato del módulo, no contra una salida de la cátedra")


def derived_fields(name, main_image, own_image, exports, entry):
    obj = entry.obj
    if name in main_image.dependencies:
        dependencies = sorted(main_image.dependencies[name])
    elif own_image is not None:
        dependencies = sorted(own_image.dependencies.get(name, ()))
    else:
        dependencies = []
    return {
        "dependencias": dependencies,
        "externos_requeridos": sorted(d.external.name for d in (obj.externals if obj else ())),
        "simbolos_publicos": sorted(exports.get(name, set())),
        "palabras": obj.size if obj else None,
        "orig": f"x{obj.origin:04X}" if obj and obj.origin is not None else None,
        "instrucciones": entry.instructions,
    }


def root_label(root):
    """Presentación inequívoca de un caso de raíz: el estado junto con su alcance."""
    if root["estado"] == ERROR:
        return "ERROR"
    if root["estado"] == OK:
        return f"OK — validación {root['alcance']}"
    return root["estado"]


def roots_summary(roots):
    """Resumen de las raíces sin mezclar estado y alcance.

    total    casos OK con alcance total (el contrato permite validar el resultado)
    parcial  casos OK con alcance parcial (solo terminación y lo poco documentado)
    error    casos en ERROR, cualquiera sea su alcance
    """
    return {
        "total": sum(r["estado"] == OK and r["alcance"] == "total" for r in roots),
        "parcial": sum(r["estado"] == OK and r["alcance"] == "parcial" for r in roots),
        "error": sum(r["estado"] == ERROR for r in roots),
        "casos": {r["id"]: {"estado": r["estado"], "alcance": r["alcance"],
                            "presentacion": root_label(r)} for r in roots},
    }


def summary(report):
    states = ("OK", "ERROR", "BLOQUEADO", "NO APLICA")
    levels = {lvl: {s: sum(row[lvl]["estado"] == s for row in report["matriz"]) for s in states}
              for lvl in ("N1", "N2", "N3", "N4", "N5")}
    c5 = report["c5"]
    c6 = report["c6"]["operaciones"]
    return {
        "niveles": levels,
        "c5": {"casos": len(c5), "ok": sum(c["estado"] == OK for c in c5),
               "error": sum(c["estado"] == ERROR for c in c5),
               "por_tolerancia": sum(c["por_tolerancia"] for c in c5),
               "funciones_con_caso": len({(c["modulo"], c["funcion"]) for c in c5})},
        "c6": {"operaciones": len(c6),
               "terminan_en_halt": sum(o["ejecucion"]["terminacion"] == "HALTED" for o in c6),
               "contrato_ok": sum(o["estado_contrato"] == OK for o in c6),
               "contrato_error": sum(o["estado_contrato"] == ERROR for o in c6),
               "contrato_bloqueado": sum(o["estado_contrato"] == BLOQUEADO for o in c6)},
        "raices": roots_summary(report["raices"]),
        "interactivo": {r["id"]: r["estado"] for r in report["interactivo"]},
    }


# ======================================================================
# Fallos reales (código de salida)
# ======================================================================
def real_failures(report, manifest):
    """Lista de fallos que hacen que run_benchmark termine con código 1.

    - cualquier ERROR en N1-N4, en los escenarios de integración o en las huellas;
    - un ERROR de contrato (C5, C6, raíces, N5) que NO esté en
      manifest["diferencias_conocidas"] (defecto del benchmark ya documentado);
    - una diferencia conocida que ya no se reproduce (el manifiesto quedó desactualizado).
    Las diferencias conocidas siguen apareciendo como ERROR en la matriz y el informe.
    """
    known = {d["id"] for d in manifest.get("diferencias_conocidas", [])}
    failures = []
    inventory = report["inventario"]
    if inventory["archivos"] != 38 or inventory["faltan_en_benchmark"] or inventory["no_declarados"]:
        failures.append(f"inventario: {inventory['archivos']} archivos, faltan "
                        f"{inventory['faltan_en_benchmark']}, no declarados {inventory['no_declarados']}")
    for original in inventory["originales"]:
        if original["coincide_con_manifiesto"] is False:
            failures.append(f"{original['archivo']} cambió (sha256 distinto del manifiesto)")
    link = report["enlace"]
    if link["relocalizaciones_incorrectas"] or link["ciclos"]:
        failures.append("enlace: relocalizaciones incorrectas o ciclos")
    for row in report["matriz"]:
        for level in ("N1", "N2", "N3", "N4"):
            if row[level]["estado"] == ERROR:
                failures.append(f"{row['modulo']} {level}: {row[level]['error']}")
    if report["main"]["estado"] == ERROR:
        failures.append("main_grupo27: " + "; ".join(report["main"]["diferencias"]))
    if report["main"]["variante_r6_0"]["estado"] == ERROR:
        failures.append("main_grupo27 con R6 = 0 y memoria plana da otro resultado")
    if report["main"]["referencia_catedra"]["estado"] == ERROR:
        failures.append("main_grupo27 difiere de la referencia de la cátedra")
    seen = set()
    groups = [report["c5"], report["c6"]["operaciones"], report["raices"], report["interactivo"]]
    for group in groups:
        for item in group:
            if item["estado"] == ERROR:
                seen.add(item["id"])
                if item["id"] not in known:
                    failures.append(f"{item['id']}: " + "; ".join(item["diferencias"])[:300])
    for key in ("bloque_completo_silencioso", "bloque_corto"):
        if report["c6"][key]["estado"] == ERROR:
            failures.append(f"C6 {key}")
    for site in report.get("sitios_auditados", []):
        if site["estado"] != OK:
            failures.append(f"sitio auditado de {site['modulo']} líneas {site['lineas']}: "
                            f"{site['estado']} (no ejecutadas: {site['no_ejecutadas']})")
    if not report["c6"]["salida_concatenada_igual_a_main"]:
        failures.append("C6: la salida de las operaciones aisladas no reproduce la de main")
    for stale in sorted(known - seen):
        failures.append(f"{stale}: figura como diferencia conocida pero ya no falla "
                        f"(actualizar manifest.json)")
    return failures
