"""Ensamblar y comparar la calculadora en LC-3, Lab 3c v1 y Lab 3c v2."""

import argparse
from collections import Counter
from contextlib import contextmanager
from difflib import unified_diff
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import math
import re
import sys

from assembler import assemble
from simulator import run


ROOT = Path(__file__).resolve().parent
ENTRY = "main_grupo27.asm"
MAIN = "MAIN_GRUPO27"
MENU = "G27_MAIN_MENU_PROGRESO"

# Los índices corresponden a main_menu_op_table. El nombre del símbolo permite
# medir cada llamada desde su entrada hasta el regreso al controlador.
OPERATIONS = (
    ("Reducción CORDIC", "G20_CORDIC_REDUCCION_DE_ARGUMENTO-REDUCCION_ARGUMENTO"),
    ("Seno Taylor", "G21_SENOTAYLOR_SUBRUTINA-CALCULAR_SENO"),
    ("Seno por tabla", "G22_TABLA_SIN_Y_COS-SENO_TABLA"),
    ("Seno Chebyshev–Padé", "G30_SENO_CHEB_PADE-SEN_CHEB_PADE"),
    ("Coseno por tabla", "G22_TABLA_SIN_Y_COS-COSENO_TABLA"),
    ("Base hexadecimal", "G24_CONVERSOR_LC3_MAX-SUB_BASE_HEX"),
    ("Base binaria", "G24_CONVERSOR_LC3_MAX-SUB_BASE_BIN"),
    ("Raíz non-restoring", "G23_MODULO_SQRT_NR-SQRT_NR"),
    ("Raíz Newton–Raphson", "G9_SQRT_NR_DQ16-SQRT_NR_DQ16"),
    ("Exponencial", "G6_EXP-EXP_Q3_12"),
    ("Potencia por multiplicaciones", "G5_MUL_SUCESIVA_POW-MUL_SUCESIVA_POW"),
    ("Potencia binaria", "G4_POTENCIA-EXP_RAPIDA"),
    ("Multiplicación CORDIC", "G19_CORDIC_MULTIPLICACION-CORDIC_MUL"),
    ("Multiplicación shift-and-add", "G3_MULTIPLICACIONSHIFTANDADD-MULTIPLICARSHIFTANDADD"),
    ("Multiplicación Booth", "G18_BOOTH-MULT_BOOTH"),
    ("División larga", "G10_DIVISION_LARGA-DIV_LONG"),
    ("División Newton–Raphson", "G12_SUBRUTINA_GRUPO_12-DIV_NEWTON"),
    ("División CORDIC", "G1_CORDIC_DIVISION-CORDIC_DIV"),
    ("Logaritmo Borchardt", "G14_LOG_BORCHARDT_Q8_7-LN_GENERAL_Q8_7"),
    ("Logaritmo CORDIC", "G11_CORDICLOG-CORDIC_LOG_BASE"),
    ("MCD", "G7_MCD-MCD"),
    ("MCM", "G7_MCM-MCM"),
    ("Conversión Q3.12 a Q7.8", "G15_G15_Q312_Q78-G15_Q312_Q78"),
)

VARIANTS = (
    ("lc3", "lc3", "original", ("original",)),
    ("base", "lab3c", "ported", ("ported",)),
    ("opt", "lab3c", "ported", ("optimized", "ported")),
    ("v2", "lab3c-v2", "ported", ("optimized_v2", "optimized", "ported")),
)
VARIANT_LABELS = {
    "lc3": "LC-3 original",
    "base": "Lab 3c v1 base",
    "opt": "Lab 3c v1 optimizada",
    "v2": "Lab 3c v2 optimizada",
}


@contextmanager
def benchmark_entry(source, short):
    if not short:
        yield source
        return

    pattern = r"^(\s*LEA\s+R0[ ,]+)programa_del_menu_completo\b"
    content, replaced = re.subn(
        pattern, r"\g<1>programa_del_menu", source.read_text(encoding="utf-8"),
        flags=re.MULTILINE | re.IGNORECASE,
    )
    if replaced != 1:
        raise ValueError("No se encontró la selección del bloque automático completo.")
    with TemporaryDirectory() as temp:
        entry = Path(temp) / ENTRY
        entry.write_text(content, encoding="utf-8")
        yield entry


def image_word(assembly, address, stride):
    """Leer una palabra de la imagen inicial sin instrumentar una carga."""
    offset = 2 + (address - assembly.origin) * (2 // stride)
    word = assembly.image[offset:offset + 2]
    if offset < 2 or len(word) != 2:
        raise ValueError(f"Dirección del benchmark fuera de la imagen: x{address:04X}")
    return int.from_bytes(word, "big")


def scheduled_cases(assembly, stride, short):
    table = "PROGRAMA_DEL_MENU" if short else "PROGRAMA_DEL_MENU_COMPLETO"
    cursor = assembly.symbols[f"{MAIN}-{table}"] + stride  # Saltar verbosidad.
    cases = []
    while op_id := image_word(assembly, cursor, stride):
        if not 1 <= op_id <= len(OPERATIONS):
            raise ValueError(f"Operación desconocida: {op_id}")
        cases.append({
            "id": op_id,
            "name": OPERATIONS[op_id - 1][0],
            "inputs": [
                image_word(assembly, cursor + stride, stride),
                image_word(assembly, cursor + 2 * stride, stride),
            ],
            "result_address": cursor + 3 * stride,
        })
        cursor += 5 * stride

    expected_count = 3 if short else len(OPERATIONS)
    if len(cases) != expected_count:
        raise ValueError(f"Se esperaban {expected_count} casos y se leyeron {len(cases)}.")
    return cases


class CaseTrace:
    """Medir cada bloque del controlador y sus llamadas invitadas."""

    def __init__(self, symbols, cases):
        self.cases = iter(cases)
        self.start = symbols[f"{MENU}-MAIN_MENU_CALL_OP"]
        self.end = symbols[f"{MENU}-MAIN_MENU_SWAP_NODE"]
        self.format_entry = symbols["G27_OUTVAL-OUTVAL"]
        self.kernel_entries = {
            case["id"]: symbols[OPERATIONS[case["id"] - 1][1]] for case in cases
        }
        self.active_case = None
        self.active_call = None
        self.case_start = 0
        self.metrics = {}
        self.finished = 0

    def __call__(self, machine, pc):
        steps = machine.steps
        if self.active_case is None:
            if pc == self.start:
                self.active_case = next(self.cases)
                self.case_start = steps
                self.metrics = Counter()
            return

        if self.active_call is not None:
            category, return_pc, first_step = self.active_call
            if pc == return_pc:
                self.metrics[category] += steps - first_step
                self.active_call = None
            return

        if pc == self.end:
            case_steps = steps - self.case_start
            kernel_steps = self.metrics["kernel_steps"]
            format_steps = self.metrics["format_steps"]
            if not kernel_steps:
                raise ValueError(f"No se observó la rutina para {self.active_case['name']}.")
            self.active_case.update(
                total_steps=case_steps, kernel_steps=kernel_steps, format_steps=format_steps,
                controller_steps=case_steps - kernel_steps - format_steps,
            )
            self.active_case = None
            self.finished += 1
        elif pc == self.kernel_entries[self.active_case["id"]]:
            self.active_call = ("kernel_steps", machine.registers[7], steps)
        elif pc == self.format_entry:
            self.active_call = ("format_steps", machine.registers[7], steps)


def signed(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def numeric_reference(case):
    """Comparar la salida con la función real de los operandos codificados."""
    a, b = case["inputs"]
    r0, r1 = case["result"]
    op = case["id"]
    a16, b16 = signed(a, 16), signed(b, 16)
    a32 = signed((a << 16) | b, 32)
    result = signed((r0 << 16) | r1, 32) if op in (9, 14) else signed(r0, 16)
    if op == 1:
        scale, reference = 4096, math.remainder(a16 / 4096, math.pi)
    elif op == 2:
        scale, reference = 4096, math.sin(math.radians(a16 / 10))
    elif op in (3, 4):
        scale, reference = 16384, math.sin(a16 / 4096)
    elif op == 5:
        scale, reference = 16384, math.cos(a16 / 4096)
    elif op == 8:
        scale, reference = 512, math.sqrt(a16 / 256)
    elif op == 9:
        scale, reference = 65536, math.sqrt(a32 / 65536)
    elif op == 10:
        scale, reference = 256, math.exp(a16 / 4096)
    elif op == 11:
        scale, reference = 256, (a16 / 256) ** b16
    elif op == 12:
        scale, reference = 1, a16 ** b16
    elif op in (13, 14, 15):
        scale = 65536 if op == 14 else 256
        reference = (a16 / 256) * (b16 / 256)
    elif op in (16, 17, 18):
        scale = 32768 if op == 18 else 256
        reference = a16 / b16
    elif op == 19:
        scale, reference = 128, math.log(a16 / 128)
    elif op == 20:
        scale, reference = 4096, math.log(a16 / 4096)
    elif op == 21:
        scale, reference = 1, math.gcd(a16, b16)
    elif op == 22:
        scale, reference = 1, math.lcm(a16, b16)
    elif op == 23:
        scale, reference = 256, a16 / 4096
    else:
        return None
    value = result / scale

    error = abs(value - reference)
    limit = 1 << (31 if op in (9, 14) else 15)
    return {
        "value": value,
        "reference": reference,
        "absolute_error": error,
        "error_in_lsb": error * scale,
        "reference_in_range": -limit <= reference * scale <= limit - 1,
    }


def run_variant(name, target, directory, modules, short, max_steps, out_dir):
    with benchmark_entry(ROOT / directory / ENTRY, short) as entry:
        assembly = assemble(entry, target=target, module_dirs=tuple(ROOT / path for path in modules))

    stride = 1 if target == "lc3" else 2
    cases = scheduled_cases(assembly, stride, short)
    trace = CaseTrace(assembly.symbols, cases)
    machine = run(assembly.image, target=target, max_steps=max_steps, on_step=trace)
    if trace.finished != len(cases):
        raise ValueError(f"{name}: se ejecutaron {trace.finished} casos de {len(cases)}.")

    metrics = machine.metrics()
    for case in cases:
        address = case.pop("result_address")
        case["result"] = [machine.read_word(address), machine.read_word(address + stride)]
        reference = numeric_reference(case)
        if reference is not None:
            case["numeric_reference"] = reference

    (out_dir / f"{name}.bin").write_bytes(assembly.image)
    (out_dir / f"{name}.stdout.txt").write_text(machine.output, encoding="utf-8")
    (out_dir / f"{name}.symbols.json").write_text(
        json.dumps(assembly.symbols, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    return machine.output, {
        "target": target,
        "instructions": machine.steps,
        "kernel_instructions": sum(case["kernel_steps"] for case in cases),
        "format_instructions": sum(case["format_steps"] for case in cases),
        "image_bytes": len(assembly.image) - 2,
        "data_bytes_read": metrics["read_unique_bytes"],
        "data_bytes_written": metrics["written_unique_bytes"],
        "data_bytes_accessed": metrics["data_unique_bytes"],
        "data_bytes_transferred": metrics["data_bytes_read"] + metrics["data_bytes_written"],
        "traps": metrics["traps"],
        "extension_counts": metrics.get("extension_counts", {}),
        "cases": cases,
    }


def compare_variants(outputs, results):
    errors = []
    for variant, output in outputs.items():
        if variant == "lc3":
            continue
        if output != outputs["lc3"]:
            errors.append(f"La salida de {variant} difiere de la salida LC-3.")
        for baseline, candidate in zip(results["lc3"]["cases"], results[variant]["cases"]):
            for key, description in (("id", "operación"), ("inputs", "entradas"), ("result", "resultado")):
                if baseline[key] != candidate[key]:
                    errors.append(
                        f"{variant} · {baseline['name']} · {description}: "
                        f"LC-3 {baseline[key]}, {variant} {candidate[key]}"
                    )
    return errors


def format_report(results, errors, short):
    base_steps = results["base"]["instructions"]
    opt_steps = results["opt"]["instructions"]
    v2_steps = results["v2"]["instructions"]
    v1_reduction = 100 * (base_steps - opt_steps) / base_steps
    v2_reduction = 100 * (opt_steps - v2_steps) / opt_steps
    mode = "corto" if short else "completo"
    lines = [
        "# Lab 3c · Grupo 9", "",
        "Evaluación con el benchmark original del Grupo 27.", "",
        f"Bloque automático {mode} en modo verboso.", "",
        f"La optimización en v1 reduce las instrucciones un **{v1_reduction:.2f} %** "
        f"(**{base_steps / opt_steps:.2f}×** frente al port base).", "",
        f"La variante v2 reduce las instrucciones otro **{v2_reduction:.2f} %** "
        f"(**{opt_steps / v2_steps:.2f}×** frente a v1 optimizada).", "",
        "| Variante | Instrucciones | Dentro de funciones | Dentro de OUTVAL | Imagen [bytes] "
        "| Datos leídos [bytes] | Datos escritos [bytes] | Datos accedidos [bytes] | Tráfico de datos [bytes] |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for variant, name in VARIANT_LABELS.items():
        data = results[variant]
        counts = [
            data["instructions"], data["kernel_instructions"], data["format_instructions"],
            data["image_bytes"], data["data_bytes_read"], data["data_bytes_written"], data["data_bytes_accessed"],
            data["data_bytes_transferred"],
        ]
        lines.append(f"| {name} | " + " | ".join(str(value) for value in counts) + " |")

    extensions = results["v2"]["extension_counts"]
    if extensions:
        usage = ", ".join(f"`{name}` {count} veces" for name, count in sorted(extensions.items()))
        lines.extend(["", f"Instrucciones nuevas ejecutadas en v2 · {usage}."])

    lines.extend([
        "",
        "La imagen excluye el encabezado de origen de dos bytes. Las métricas de datos cuentan direcciones "
        "de byte distintas y excluyen la búsqueda de instrucciones. El tráfico cuenta todas las transferencias, "
        "incluidas las repetidas. Las llamadas anidadas se incluyen en el costo de la función o de `OUTVAL`.",
        "",
        "## Instrucciones por función y resultados",
        "",
        "| Op. | Función | Entradas | Resultado | LC-3 | v1 base | v1 optimizada | v2 optimizada |",
        "|---:|---|---|---|---:|---:|---:|---:|",
    ])
    for cases in zip(*(results[name]["cases"] for name in VARIANT_LABELS)):
        case = cases[-1]
        inputs = " / ".join(f"`x{word:04X}`" for word in case["inputs"])
        result = " / ".join(f"`x{word:04X}`" for word in case["result"])
        counts = " | ".join(str(variant["kernel_steps"]) for variant in cases)
        lines.append(f"| {case['id']} | {case['name']} | {inputs} | {result} | {counts} |")

    lines.extend([
        "", "## Precisión de los resultados numéricos", "",
        "La referencia usa los operandos codificados en el bloque automático. El error se expresa "
        "en unidades del bit menos significativo (LSB) del formato de salida.", "",
    ])
    lines.extend([
        "| Función | Resultado numérico | Referencia | Error absoluto en LSB |",
        "|---|---:|---:|---:|",
    ])
    out_of_range = []
    for case in results["v2"]["cases"]:
        if reference := case.get("numeric_reference"):
            lines.append(
                f"| {case['name']} | {reference['value']:.9f} | {reference['reference']:.9f} | "
                f"{reference['error_in_lsb']:.4f} |"
            )
            if not reference["reference_in_range"]:
                out_of_range.append(case["name"])
    if out_of_range:
        names = ", ".join(out_of_range)
        lines.extend(["", f"Referencia fuera del rango del formato de salida en {names}."])

    lines.extend(["", "## Equivalencia", ""])
    if errors:
        lines.extend(f"- {error}" for error in errors)
    else:
        lines.append("Coinciden las entradas, ambas palabras de resultado de cada caso y la salida de consola completa.")
    return "\n".join(lines) + "\n"


def print_summary(results, errors, short, report_path):
    mode = "corto" if short else "completo"
    print(f"Lab 3c Grupo 9 · benchmark del Grupo 27 · bloque {mode}")
    if not errors:
        cases = len(results["lc3"]["cases"])
        print(f"Equivalencia confirmada en {cases} operaciones y en toda la salida de consola.")

    print(f"\n{'Variante':<22} {'Instrucciones':>14} {'Programa cargado (bytes)':>25}")
    for key, label in VARIANT_LABELS.items():
        data = results[key]
        print(f"{label:<22} {data['instructions']:>14} {data['image_bytes']:>25}")
    print("El tamaño cargado incluye código y datos. El encabezado de origen de 2 bytes queda fuera de memoria.")

    if not errors:
        base_steps = results["base"]["instructions"]
        opt_steps = results["opt"]["instructions"]
        v2_steps = results["v2"]["instructions"]
        v1_reduction = 100 * (base_steps - opt_steps) / base_steps
        v2_reduction = 100 * (opt_steps - v2_steps) / opt_steps
        print(f"\nLa optimización en v1 reduce las instrucciones un {v1_reduction:.2f} % frente al port base.")
        print(f"Lab 3c v2 reduce las instrucciones otro {v2_reduction:.2f} % frente a v1 optimizada.")
        extensions = results["v2"]["extension_counts"]
        if extensions:
            usage = " · ".join(f"{name} {count}" for name, count in sorted(extensions.items()))
            print(f"Instrucciones nuevas ejecutadas · {usage}")
        savings = []
        for base, v2 in zip(results["base"]["cases"], results["v2"]["cases"]):
            saved = base["kernel_steps"] - v2["kernel_steps"]
            if saved > 0:
                savings.append((saved, v2["name"], base["kernel_steps"], v2["kernel_steps"]))
        if savings:
            print("Rutinas con mayor ahorro de instrucciones:")
            for saved, name, before, after in sorted(savings, reverse=True)[:3]:
                print(f"  {name}: {before} → {after} ({saved} menos)")
    print(f"\nInforme detallado: {report_path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--short", action="store_true", help="Ejecutar el bloque automático de tres casos.")
    parser.add_argument("--out-dir", type=Path, help="Destino de binarios, salidas y mediciones.")
    parser.add_argument("--max-steps", type=int, default=5_000_000, help="Límite de instrucciones por variante.")
    args = parser.parse_args()
    out_dir = args.out_dir or ROOT / "build" / ("short" if args.short else "complete")
    out_dir.mkdir(parents=True, exist_ok=True)

    outputs = {}
    results = {}
    for name, target, directory, modules in VARIANTS:
        outputs[name], results[name] = run_variant(
            name, target, directory, modules, args.short, args.max_steps, out_dir
        )
    errors = compare_variants(outputs, results)
    for variant, output in outputs.items():
        if variant == "lc3":
            continue
        if output != outputs["lc3"]:
            diff = unified_diff(
                outputs["lc3"].splitlines(keepends=True), output.splitlines(keepends=True),
                fromfile="lc3.stdout.txt", tofile=f"{variant}.stdout.txt",
            )
            (out_dir / f"{variant}.diff").write_text("".join(diff), encoding="utf-8")

    (out_dir / "metrics.json").write_text(
        json.dumps({"variants": results, "errors": errors}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "REPORT.md").write_text(format_report(results, errors, args.short), encoding="utf-8")

    print_summary(results, errors, args.short, out_dir / "REPORT.md")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
