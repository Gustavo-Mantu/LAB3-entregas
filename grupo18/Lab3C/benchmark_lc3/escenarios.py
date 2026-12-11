"""
escenarios.py - Ejecución de los escenarios de la fase 6 y comparación con lo esperado.

Cada función devuelve un dict serializable (va tal cual al informe JSON) con:
    id, estado (OK / ERROR), diferencias, evidencia y la ejecución resumida.
La Execution completa se devuelve aparte para que validacion.py sume la cobertura.
"""

import re

from lc3.isa import TRAP_NAMES

from benchmark_lc3.harness import (
    ERROR,
    OK,
    build_driver_source,
    execute,
    execution_problems,
    fmt_word,
    link_driver,
    resolve_entry_value,
    stack_summary,
)


def summarize(execution):
    return {
        "terminacion": execution.stop,
        "error": execution.error,
        "instrucciones": execution.steps,
        "traps": {TRAP_NAMES.get(v, f"x{v:02X}") if isinstance(v, int) else str(v): n
                  for v, n in sorted(execution.trap_counts.items(), key=lambda kv: str(kv[0]))},
        "salida": execution.output,
        "pila": stack_summary(execution),
        "lecturas_nzp_tras_trap": len(execution.trap_cc_reads),
        "cobertura": dict(sorted(execution.coverage.items())),
    }


# ======================================================================
# C5
# ======================================================================
def run_case_c5(benchmark, case):
    """Ejecuta un CaseC5 con su driver y compara contra el contrato."""
    driver_name = "drv_" + re.sub(r"\W", "_", case.id.lower())
    driver = build_driver_source(driver_name, case.module, case.function, case.registers,
                                 case.data, case.call_register)
    image = link_driver(benchmark, driver)
    execution = execute(image, input_text=case.input_text, max_steps=case.max_steps)
    differences, notes = [], []
    tolerance_used = False

    problems = execution_problems(execution)
    differences += problems

    if execution.halted:
        entry = {r: resolve_entry_value(image, driver_name, v)
                 for r, v in driver.entry_registers.items()}
        entry[case.call_register] = image.address_of(case.module, case.function)
        for register, expected in sorted(case.expect.items()):
            got = execution.register(register)
            if got == expected & 0xFFFF:
                continue
            lsb = (case.tolerance or {}).get(register)
            delta = abs(((got - expected + 0x8000) & 0xFFFF) - 0x8000)
            if lsb is not None and delta <= lsb:
                tolerance_used = True
                notes.append(f"R{register} = {fmt_word(got)}, esperado {fmt_word(expected)}: "
                             f"diferencia de {delta} LSB, aceptada por el umbral operativo del "
                             f"runner ({lsb} LSB); la fuente lo describe como error típico, no "
                             f"como cota máxima "
                             f"({case.tolerance_source})")
            else:
                differences.append(f"R{register} = {fmt_word(got)}, esperado {fmt_word(expected)}")
        for register in case.preserve:
            got, before = execution.register(register), entry[register]
            if got != before:
                differences.append(f"R{register} no se preservó: entró {fmt_word(before)}, "
                                   f"salió {fmt_word(got)}")
        if case.preserve_r6 and execution.register(6) != execution.initial_stack:
            differences.append(f"R6 no volvió a x{execution.initial_stack:04X}")
        for (module, label), expected in case.expect_symbols.items():
            got = execution.read_symbol(module, label)
            if got != expected & 0xFFFF:
                differences.append(f"{module}:{label} = {fmt_word(got)}, esperado {fmt_word(expected)}")
        for (label, offset), expected in case.expect_memory.items():
            got = execution.read_symbol(driver_name, label, offset)
            if got != expected & 0xFFFF:
                differences.append(f"{label}+{offset} = {fmt_word(got)}, esperado {fmt_word(expected)}")
        for label, expected in case.expect_string.items():
            got = execution.read_string(image.address_of(driver_name, label))
            if got != expected:
                differences.append(f"cadena en {label} = {got!r}, esperada {expected!r}")
        if case.expect_output is not None and not re.fullmatch(case.expect_output,
                                                                execution.output, re.S):
            differences.append(f"salida {execution.output!r} no coincide con "
                               f"/{case.expect_output}/")

    return {
        "id": case.id, "modulo": case.module, "funcion": case.function, "titulo": case.title,
        "contrato": case.contract, "fuente": case.source, "alcance": case.scope,
        "estado": ERROR if differences else OK,
        "por_tolerancia": tolerance_used and not differences,
        "diferencias": differences, "notas": notes,
        "registros_finales": {f"R{i}": fmt_word(execution.register(i)) for i in range(7)},
        "ejecucion": summarize(execution),
    }, execution


# ======================================================================
# C6: el menú con un bloque de operaciones armado por el driver
# ======================================================================
MENU_REF = "G27_MAIN_MENU_PROGRESO-MAIN_MENU"     # el mismo nombre que usa main_grupo27


def menu_driver_source(name, operations, verbose):
    """Driver que llama a MAIN_MENU con un bloque [verbosidad, (índice, a, b, 0, 0)..., 0].

    Reproduce lo que hace main_grupo27 (LEA R0 bloque; LD R1 puntero; JSRR R1; HALT)
    con otro bloque: es un archivo nuevo, main_grupo27.asm no se toca.
    """
    lines = [f"; driver C6 generado por benchmark_lc3 ({name})",
             ".ORIG x3000",
             f".EXTERNAL {MENU_REF}",
             "        LEA R0 BLOQUE",
             "        LD R1 MENU",
             "        JSRR R1",
             "        HALT",
             f"MENU .FILL {MENU_REF}",
             f"BLOQUE .FILL #{1 if verbose else 0}"]
    for index, a, b in operations:
        lines += [f"        .FILL #{index}", f"        .FILL x{a & 0xFFFF:04X}",
                  f"        .FILL x{b & 0xFFFF:04X}", "        .FILL #0", "        .FILL #0"]
    lines += ["        .FILL #0", ".END"]
    return "\n".join(lines) + "\n"


def run_menu_block(benchmark, name, operations, verbose, max_steps=1_000_000):
    """Ejecuta el menú con el bloque dado. Devuelve (Execution, [(r0, r1) por operación])."""
    from lc3.assembler.assembler import assemble_source
    obj = assemble_source(menu_driver_source(name, operations, verbose), name, f"<{name}>")
    image = benchmark.link(name, extra=(obj,))
    execution = execute(image, max_steps=max_steps)
    base = image.address_of(name, "BLOQUE")
    results = []
    if execution.halted:
        for k in range(len(operations)):
            slot = base + 1 + 5 * k
            results.append((execution.read(slot + 3), execution.read(slot + 4)))
    return execution, results


def evaluate_contract(op, r0, r1, output):
    """Compara (r0, r1) / la salida de una operación con su expectativa.

    Devuelve (estado, detalle, dato_informativo). Estado: OK / ERROR / BLOQUEADO.
    """
    from benchmark_lc3.casos_c6 import CONTRATOS, expected_text
    from benchmark_lc3.harness import BLOQUEADO
    expectation = CONTRATOS[op.index]
    info = None
    if expectation.ideal is not None:
        try:
            ideal = expectation.ideal(op.a, op.b)
            got = (to_signed_word(r0) if expectation.scale != 65536
                   else to_signed_word(r0) * 65536 + r1) / expectation.scale
            info = {"ideal": ideal, "obtenido": got,
                    "diferencia_lsb": round((got - ideal) * expectation.scale, 3)}
        except (ValueError, ZeroDivisionError) as error:
            info = {"ideal": None, "nota": str(error)}
    if expectation.function != op.function:
        return ERROR, (f"el menú llama a {op.function}, el contrato corresponde a "
                       f"{expectation.function}"), info
    if expectation.kind == "texto":
        text = expected_text(expectation.text, op.a)
        if re.search(re.escape(text) + r"\n", output):
            return OK, f"la salida contiene {text!r}", info
        return ERROR, f"la salida no contiene {text!r}", info
    if expectation.kind == "tolerancia":
        if abs(info["diferencia_lsb"]) <= expectation.lsb:
            return OK, (f"{info['diferencia_lsb']} LSB del valor exacto: dentro del umbral "
                        f"operativo del runner ({expectation.lsb} LSB), tomado de un «error "
                        f"típico» de la fuente, no de una cota máxima"), info
        return ERROR, (f"{info['diferencia_lsb']} LSB del valor exacto: fuera del umbral operativo "
                       f"del runner ({expectation.lsb} LSB)"), info
    if expectation.kind == "exacto":
        exact = expectation.exact(op.a, op.b)
        if exact is None:
            return BLOQUEADO, "el contrato no fija el resultado para estos operandos", info
        e0, e1 = exact
        wrong = []
        if r0 != e0 & 0xFFFF:
            wrong.append(f"R0 = {fmt_word(r0)}, esperado {fmt_word(e0)}")
        if e1 is not None and r1 != e1 & 0xFFFF:
            wrong.append(f"R1 = {fmt_word(r1)}, esperado {fmt_word(e1)}")
        if wrong:
            return ERROR, "; ".join(wrong), info
        shown = fmt_word(e0) + (f" : {fmt_word(e1)}" if e1 is not None else "")
        return OK, f"resultado exacto {shown}", info
    return BLOQUEADO, f"sin referencia: falta {expectation.missing}", info


def to_signed_word(value):
    value &= 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


# ======================================================================
# Raíces independientes (g19, g21)
# ======================================================================
def run_root_case(benchmark, case, references_dir=None):
    image = benchmark.link(case.root)
    execution = execute(image, input_text=case.input_text)
    differences = list(execution_problems(execution))
    placed = image.modules[0]
    if image.origin != 0x3000 or placed.orig_ignored:
        differences.append(f"la raíz no quedó en su .ORIG (x{image.origin:04X})")
    values = {}
    if execution.halted:
        for label, expected in case.expect_symbols.items():
            got = execution.read_symbol(case.root, label)
            values[label] = fmt_word(got)
            if got != expected & 0xFFFF:
                differences.append(f"{label} = {fmt_word(got)}, esperado {fmt_word(expected)}")
        for label in case.informative:
            values[label] = fmt_word(execution.read_symbol(case.root, label))
        if case.expect_output and not re.search(case.expect_output, execution.output):
            differences.append(f"la salida no contiene /{case.expect_output}/")
    reference = None
    if references_dir is not None:
        from benchmark_lc3.validacion import compare_with_reference
        reference = compare_with_reference(case.id, execution.output, references_dir)
        if reference["estado"] == ERROR:
            differences.append("referencia de la cátedra: " + reference["detalle"])
    return {
        "id": case.id, "raiz": case.root, "titulo": case.title, "fuente": case.source,
        "entrada": case.input_text, "alcance": case.scope, "nota": case.note,
        "origen": f"x{image.origin:04X}", "entrada_pc": f"x{image.entry:04X}",
        "modulos_enlazados": [p.name for p in image.modules],
        "estado": ERROR if differences else OK, "diferencias": differences,
        "valores": values, "referencia_catedra": reference, "ejecucion": summarize(execution),
    }, execution
