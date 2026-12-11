"""
informe.py - Escribe el informe de la validación (JSON, Markdown y uno por operación C6).
"""

import json
import os

from benchmark_lc3.validacion import root_label

LEVELS = ("N1", "N2", "N3", "N4", "N5")


def write_reports(report, failures, directory):
    os.makedirs(os.path.join(directory, "c6"), exist_ok=True)
    os.makedirs(os.path.join(directory, "drivers"), exist_ok=True)
    with open(os.path.join(directory, "informe.json"), "w", encoding="utf-8") as handle:
        json.dump(dict(report, fallos_reales=failures), handle, ensure_ascii=False, indent=2)
    with open(os.path.join(directory, "informe.md"), "w", encoding="utf-8") as handle:
        handle.write(markdown(report, failures))
    with open(os.path.join(directory, "salida_main.txt"), "w", encoding="utf-8", newline="") as h:
        h.write(report["main"]["ejecucion"]["salida"])
    for op in report["c6"]["operaciones"]:
        name = f"op{op['indice']:02d}_{op['funcion']}.md"
        with open(os.path.join(directory, "c6", name), "w", encoding="utf-8") as handle:
            handle.write(operation_markdown(op))
        with open(os.path.join(directory, "drivers", f"{op['id']}.asm"), "w",
                  encoding="utf-8") as handle:
            handle.write(op["driver"])


def _cell(check):
    return check["estado"]


def markdown(report, failures):
    s = report["resumen"]
    link = report["enlace"]
    out = ["# Validación del benchmark LC-3 (fase 6)", "",
           f"Python {report['entorno']['python']} · {report['entorno']['plataforma']}  ",
           f"Benchmark: `{report['entorno']['benchmark']}`", "",
           "## Resumen", "",
           "| Nivel | OK | ERROR | BLOQUEADO | NO APLICA |", "|---|---|---|---|---|"]
    for level in LEVELS:
        c = s["niveles"][level]
        out.append(f"| {level} | {c['OK']} | {c['ERROR']} | {c['BLOQUEADO']} | {c['NO APLICA']} |")
    out += ["",
            f"- C5: {s['c5']['ok']}/{s['c5']['casos']} casos correctos "
            f"({s['c5']['por_tolerancia']} aceptados por el umbral operativo del runner, tomado de "
            f"un «error típico» de la fuente, que no es una cota máxima), {s['c5']['error']} con "
            f"error, {s['c5']['funciones_con_caso']} funciones con al menos un caso.",
            f"- C6: {s['c6']['terminan_en_halt']}/{s['c6']['operaciones']} operaciones terminan en "
            f"HALT; contrato OK {s['c6']['contrato_ok']}, ERROR {s['c6']['contrato_error']}, "
            f"BLOQUEADO {s['c6']['contrato_bloqueado']}.",
            f"- Raíces independientes: {s['raices']['total']} con validación total, "
            f"{s['raices']['parcial']} con validación parcial, {s['raices']['error']} con error "
            f"(" + ", ".join(f"{k} {v['presentacion']}" for k, v in s["raices"]["casos"].items())
            + ")",
            f"- Menú interactivo: " + ", ".join(f"{k} {v}" for k, v in s["interactivo"].items()),
            f"- Enlace: {link['modulos']} módulos, {link['palabras']} palabras "
            f"(desde {link['origen']}, fin exclusivo {link['fin_exclusivo']}), "
            f"{link['relocalizaciones_locales']} "
            f"relocalizaciones locales + {link['relocalizaciones_externas']} externas = "
            f"{link['relocalizaciones_totales']} ({link['relocalizaciones_verificadas']} "
            f"verificadas), {link['nombres_externos']} nombres externos hacia "
            f"{link['destinos_externos']} destinos, ciclos: {len(link['ciclos'])}.",
            "", "### Fallos del proceso (deciden el código de salida)", ""]
    out += [f"- {f}" for f in failures] or [
        "- ninguno: el proceso termina con código 0. Eso no significa que todos los resultados "
        "cumplan su contrato (ver los errores funcionales y los BLOQUEADOS)."]
    known = [row for row in report["matriz"] if row["N5"]["estado"] == "ERROR"]
    if known:
        out += ["", "Errores funcionales del programa original (N5 = ERROR), reproducidos y "
                    "registrados en `manifest.json` → `diferencias_conocidas`. No son fallos del "
                    "proceso y no cambian el código de salida:", ""]
        out += [f"- `{row['modulo']}`: {row['N5']['error']}" for row in known]

    out += ["", "## Matriz 38 × N1-N5", "",
            "| Archivo | Clase | N1 | N2 | N3 | N4 | N5 |", "|---|---|---|---|---|---|---|"]
    for row in report["matriz"]:
        out.append(f"| `{row['archivo']}` | {row['clasificacion']} | " +
                   " | ".join(_cell(row[level]) for level in LEVELS) + " |")
    out += ["", "### Detalle por archivo", ""]
    for row in report["matriz"]:
        out.append(f"#### `{row['archivo']}`")
        for level in LEVELS:
            c = row[level]
            line = f"- **{level} {c['estado']}**"
            if c["evidencia"]:
                line += f": {c['evidencia']}"
            if c["error"]:
                line += f" — error: {c['error']}"
            if c["observacion"]:
                line += f" — {c['observacion']}"
            out.append(line)
        out.append("")

    out += ["## Sitios T3 señalados por la auditoría", "",
            "| Archivo | Líneas | Qué es | Estado | Ejecutado en |", "|---|---|---|---|---|"]
    for site in report["sitios_auditados"]:
        out.append(f"| `{site['modulo']}` | {site['lineas']} | {site['descripcion']} | "
                   f"{site['estado']} | {', '.join(site['escenarios'])} |")
    out += [""]
    out += ["## C5: drivers por función pública", "",
            "| Caso | Función | Alcance | Estado | Detalle |", "|---|---|---|---|---|"]
    for c in report["c5"]:
        detail = "; ".join(c["diferencias"] or c["notas"]) or c["titulo"]
        state = c["estado"] + (" (umbral del runner)" if c["por_tolerancia"] else "")
        out.append(f"| {c['id']} | `{c['modulo']}:{c['funcion']}` | {c['alcance']} | {state} | "
                   f"{detail.replace('|', '/')} |")

    out += ["", "## C6: las 23 operaciones del bloque automático", "",
            "Cada operación tiene su informe en `c6/`.", "",
            "| # | Operación | Función | Resultado | Ejecución | Contrato |",
            "|---|---|---|---|---|---|"]
    for op in report["c6"]["operaciones"]:
        result = str(op["r0"]) + (f" : {op['r1']}" if op["expectativa"] == "exacto" and
                                  op["funcion"] == "MULTIPLICARSHIFTANDADD" else "")
        execution = f"{op['ejecucion']['terminacion']}, {op['ejecucion']['instrucciones']} instr."
        out.append(f"| {op['indice']} | {op['titulo']} | `{op['funcion']}` | {result} | "
                   f"{execution} | {op['estado_contrato']}: {op['detalle_contrato']} |")
    c6 = report["c6"]
    out += ["",
            f"- Salida concatenada de las 23 operaciones aisladas idéntica a la de main_grupo27: "
            f"{c6['salida_concatenada_igual_a_main']}",
            f"- Bloque completo en modo silencioso: {c6['bloque_completo_silencioso']['estado']} "
            f"(resultados iguales a main: {c6['bloque_completo_silencioso']['resultados_iguales_a_main']})",
            f"- Bloque corto `programa_del_menu`: {c6['bloque_corto']['estado']} "
            f"({len(c6['bloque_corto']['operaciones'])} operaciones)", ""]

    out += ["## Raíces independientes (g19, g21)", "",
            f"Validación total: {s['raices']['total']} · validación parcial: "
            f"{s['raices']['parcial']} · errores: {s['raices']['error']}. Un caso parcial solo "
            f"comprueba lo que su fuente documenta (terminación, estado): no valida el "
            f"resultado funcional.", "",
            "| Caso | Raíz | Entrada | Resultado | Valores | Salida |", "|---|---|---|---|---|---|"]
    for r in report["raices"]:
        values = ", ".join(f"{k}={v}" for k, v in r["valores"].items())
        out.append(f"| {r['id']} | `{r['raiz']}` en {r['origen']} | `{r['entrada']!r}` | "
                   f"{root_label(r)} | {values} | `{r['ejecucion']['salida']!r}` |")
    out += ["", "## Menú interactivo", ""]
    out += [f"- {r['id']} {r['estado']}: {r['titulo']} (entrada `{r['entrada']!r}`, "
            f"{r['ejecucion']['instrucciones']} instrucciones)" for r in report["interactivo"]]
    m = report["main"]
    out += ["", "## main_grupo27", "",
            f"- {m['estado']}: {m['ejecucion']['terminacion']} tras "
            f"{m['ejecucion']['instrucciones']} instrucciones; {m['ejecucion']['pila']}; "
            f"lecturas de N/Z/P tras un TRAP: {m['ejecucion']['lecturas_nzp_tras_trap']}.",
            f"- Con R6 = 0 y memoria plana (condiciones de LC-3-FIO): "
            f"{m['variante_r6_0']['estado']} (salida igual: {m['variante_r6_0']['salida_igual']}, "
            f"bloque igual: {m['variante_r6_0']['bloque_igual']}, "
            f"{m['variante_r6_0']['instrucciones']} instrucciones)",
            f"- Referencia de la cátedra: {m['referencia_catedra']['estado']} — "
            f"{m['referencia_catedra']['detalle']}", ""]
    return "\n".join(out) + "\n"


def operation_markdown(op):
    e = op["ejecucion"]
    lines = [f"# C6 operación {op['indice']}: {op['titulo']}", "",
             f"- Función llamada por el menú: `{op['modulo']}:{op['funcion']}` "
             f"(controlador `{op['controlador']}`)",
             f"- Operandos (del bloque `programa_del_menu_completo`): a = {op['a']}, b = {op['b']}",
             f"- Resultado guardado por el menú: R0 = {op['r0']}, R1 = {op['r1']}",
             f"- Mismo resultado dentro de main_grupo27: {op['en_main']}",
             f"- Terminación: {e['terminacion']} tras {e['instrucciones']} instrucciones "
             f"(TRAP: {e['traps']}); {e['pila']}",
             f"- Modo silencioso: {op['ejecucion_silenciosa']['terminacion']}, salida "
             f"{op['ejecucion_silenciosa']['salida']!r}",
             f"- Estado: **{op['estado']}**", "",
             "## Contrato", "",
             f"- Tipo de expectativa: {op['expectativa']}",
             f"- Contrato: {op['contrato']} (`{op['fuente']}`)",
             f"- Resultado: **{op['estado_contrato']}** — {op['detalle_contrato']}"]
    if op["falta"]:
        lines.append(f"- Falta: {op['falta']}")
    if op["informativo"]:
        info = op["informativo"]
        lines.append(f"- Dato informativo (NO es un criterio de aprobación): valor matemático "
                     f"ideal {info.get('ideal')}, obtenido {info.get('obtenido')}, diferencia "
                     f"{info.get('diferencia_lsb')} LSB")
    ref = op.get("referencia_catedra") or {}
    lines.append(f"- Referencia de la cátedra: {ref.get('estado')} — {ref.get('detalle')} "
                 f"(driver para generarla: `drivers/{op['id']}.asm`)")
    if op["diferencias"]:
        lines += ["", "## Diferencias", ""] + [f"- {d}" for d in op["diferencias"]]
    lines += ["", "## Salida (modo verboso)", "", "```", e["salida"].rstrip("\n"), "```", ""]
    return "\n".join(lines)
