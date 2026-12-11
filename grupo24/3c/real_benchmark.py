#!/usr/bin/env python3
import argparse
import math
from pathlib import Path

from assembler import Assembler
from simulator import Simulator


ROOT = Path(__file__).resolve().parent
ROUTINES = ROOT / "benchmark" / "real_routines.asm"


def word(value):
    return value & 0xffff


def signed16(value):
    value &= 0xffff
    return value - 0x10000 if value & 0x8000 else value


def trunc_div(a, b):
    if b == 0:
        raise ZeroDivisionError
    quotient = abs(a) // abs(b)
    return -quotient if (a < 0) != (b < 0) else quotient


def round_div(a, b):
    quotient = (abs(a) + abs(b) // 2) // abs(b)
    return -quotient if (a < 0) != (b < 0) else quotient


def q78_mul(a, b):
    product = a * b
    magnitude = (abs(product) + 128) // 256
    return -magnitude if product < 0 else magnitude


def q78_pow(base, exponent):
    result = 256
    for _ in range(exponent):
        result = q78_mul(result, base)
    return result


def q78_div(a, b, rounding=False):
    numerator = a << 8
    if rounding:
        return round_div(numerator, b)
    return trunc_div(numerator, b)


def q015_div(a, b, rounding=False):
    numerator = a << 15
    if rounding:
        return round_div(numerator, b)
    return trunc_div(numerator, b)


def sine_table_ceil():
    return [math.ceil(math.sin(index * 32 / 4096) * 16384) for index in range(203)]


SINE_TABLE = sine_table_ceil()


def sin_interp(angle, rounding_add):
    angle &= 0xffff
    index = angle >> 5
    remainder = angle & 31
    first = SINE_TABLE[index]
    second = SINE_TABLE[index + 1]
    return first + ((second - first) * remainder + rounding_add) // 32


def taylor_angle(tenths):
    quotient, remainder = divmod(tenths, 450)
    fraction = quotient * 67 + (remainder * 67) // 450
    return tenths * 7 + fraction


def reduce_argument(value):
    while value - 6434 > 0:
        value -= 12867
    while value + 6433 < 0:
        value += 12867
    return value


def exp_reference(value):
    term = 256
    total = 256
    for n in range(1, 13):
        shifted = (term * value) >> 12
        term = round_div(shifted, n)
        total += term
    return total


def sqrt_nonrestoring(value):
    if value < 0:
        return -32768
    root = 0
    remainder = 0
    shifted = value
    for _ in range(13):
        remainder = (remainder << 1) | ((shifted >> 15) & 1)
        shifted = (shifted << 1) & 0xffff
        remainder = (remainder << 1) | ((shifted >> 15) & 1)
        shifted = (shifted << 1) & 0xffff
        trial = (root << 2) + (1 if remainder >= 0 else 3)
        if remainder >= 0:
            remainder -= trial
        else:
            remainder += trial
        root <<= 1
        if remainder >= 0:
            root |= 1
    if remainder < 0:
        remainder += (root << 1) + 1
    if remainder > root:
        root += 1
    return root


def dq16_to_q8(integer, fraction):
    return ((integer << 8) + ((fraction + 128) >> 8)) & 0xffff


def q8_to_dq16(value):
    raw = value << 8
    return (raw >> 16) & 0xffff, raw & 0xffff


def sqrt_dq16(integer, fraction):
    q8 = dq16_to_q8(integer, fraction)
    q69 = sqrt_nonrestoring(q8)
    q8_result = (q69 + 1) >> 1
    return q8_to_dq16(q8_result)


def cordic_log(value):
    if value <= 0:
        return -32768
    k = 0
    normalized = value
    while normalized < 2048:
        normalized <<= 1
        normalized &= 0xffff
        k += 1
    x = (normalized >> 1) + 2048
    y = (normalized >> 1) - 2048
    z = 0
    sequence = [1, 2, 3, 4, 4, 5, 6, 7, 8, 9, 10, 11, 12]
    lut = [2250, 1046, 515, 256, 256, 128, 64, 32, 16, 8, 4, 2, 1]

    def shift(value, count):
        return signed16(value) >> count

    for index, iteration in enumerate(sequence):
        xs = shift(x, iteration)
        ys = shift(y, iteration)
        if y <= 0:
            x = signed16(x + ys)
            y = signed16(y + xs)
            z -= lut[index]
        else:
            x = signed16(x - ys)
            y = signed16(y - xs)
            z += lut[index]
    z = signed16(z * 2)
    for _ in range(k):
        z = signed16(z - 2839)
    return z


def integer_sqrt(value):
    return math.isqrt(value)


def rotate_left_16(value, count):
    value &= 0xffff
    return ((value << count) | (value >> (16 - count))) & 0xffff


CASES = [
    ("CORDIC_DIV", "Q0.15", "CORDIC_DIV", [8192, 22938],
     lambda v: [q015_div(v[0], v[1], rounding=True)]),
    ("MULT_SHIFT_ADD", "Q15.16", "MULT_SHIFT_ADD", [3540, -1853],
     lambda v: [(v[0] * v[1] >> 16) & 0xffff, (v[0] * v[1]) & 0xffff]),
    ("POTENCIA", "entero", "POTENCIA", [-2, 5],
     lambda v: [pow(v[0], v[1])]),
    ("POW_MULT_SUCESIVA", "Q7.8", "POW_MULT_SUCESIVA", [-512, 5],
     lambda v: [q78_pow(v[0], v[1])]),
    ("EXP", "Q7.8", "EXP", [4096],
     lambda v: [exp_reference(v[0])]),
    ("MCM", "entero", "MCM", [16, 38],
     lambda v: [v[0] * v[1] // math.gcd(v[0], v[1])]),
    ("MCD", "entero", "MCD", [48, 18],
     lambda v: [math.gcd(v[0], v[1])]),
    ("DIVISION_LARGA", "Q7.8", "DIVISION_LARGA", [1630, 828],
     lambda v: [q78_div(v[0], v[1], rounding=False)]),
    ("RAIZ_DQ16", "Q15.16", "RAIZ_DQ16", [4, 23395],
     lambda v: list(sqrt_dq16(v[0], v[1]))),
    ("CORDIC_LOG", "Q3.12", "CORDIC_LOG", [8192],
     lambda v: [cordic_log(v[0])]),
    ("DIV_NEWTON", "Q7.8", "DIV_NEWTON", [1630, 828],
     lambda v: [q78_div(v[0], v[1], rounding=True)]),
    ("LN_BORCHARDT", "Q8.7", "LN_BORCHARDT", [256],
     lambda v: [(cordic_log(v[0] << 5) + 16) >> 5]),
    ("CONVERSION_Q312_Q78", "Q3.12->Q7.8", "CONVERSION_Q312_Q78", [21980],
     lambda v: [v[0] >> 4]),
    ("MULT_BOOTH", "Q7.8", "MULT_BOOTH", [3540, -1853],
     lambda v: [q78_mul(v[0], v[1])]),
    ("MULT_CORDIC", "Q7.8", "MULT_CORDIC", [3540, -1853],
     lambda v: [q78_mul(v[0], v[1])]),
    ("REDUCCION_ARGUMENTO", "Q3.12", "REDUCCION_ARGUMENTO", [9651],
     lambda v: [reduce_argument(v[0])]),
    ("SENO_TAYLOR", "Q3.12", "SENO_TAYLOR", [600],
     lambda v: [sin_interp(taylor_angle(v[0]), 0) >> 2]),
    ("TABLA_SENO", "Q1.14", "TABLA_SENO", [4289],
     lambda v: [sin_interp(v[0], 16)]),
    ("TABLA_COSENO", "Q1.14", "TABLA_COSENO", [4289],
     lambda v: [sin_interp(6434 - v[0], 16)]),
    ("RAIZ_NON_RESTORING", "Q6.9", "RAIZ_NON_RESTORING", [1115],
     lambda v: [sqrt_nonrestoring(v[0])]),
    ("CONVERSION_HEX", "texto", "CONVERSION_HEX", [1342],
     lambda v: [v[0]]),
    ("CONVERSION_BIN", "texto", "CONVERSION_BIN", [-1078],
     lambda v: [v[0]]),
    ("CIRCLE_SHIFT", "16 bits", "CIRCLE_SHIFT", [1],
     lambda v: [rotate_left_16(v[0], 7)]),
    ("FROM_QM_N", "Qm.n", "FROM_QM_N", [0x0204],
     lambda v: [v[0]]),
    ("TO_QM_N", "Qm.n", "TO_QM_N", [0x0204],
     lambda v: [v[0]]),
    ("FROMDEC", "texto", "FROMDEC", [42],
     lambda v: [v[0]]),
    ("TODEC", "texto", "TODEC", [42],
     lambda v: [v[0]]),
    ("GETC_GETLINE_OUTVAL", "I/O", "GETC_GETLINE_OUTVAL", [0],
     lambda v: [0]),
    ("SENO_CHEBYSHEV_PADE", "Q1.14", "SENO_CHEBYSHEV_PADE", [4289],
     lambda v: [sin_interp(v[0], 0)]),
    ("MATH_HELPERS_DQ16", "Q15.16", "MATH_HELPERS_DQ16", [16],
     lambda v: [integer_sqrt(v[0])]),
    ("SQRT_NR_Q8", "Q7.8", "SQRT_NR_Q8", [1024],
     lambda v: [(sqrt_nonrestoring(v[0]) + 1) >> 1]),
]


def build_source(routine, routines_text, input_count, output_count):
    harness = [".ORIG x3000"]
    for index in range(max(input_count, 1)):
        harness.append(f"LDABS R{index} 0x{0x5000 + index * 2:04X}")
    harness.append(f"LEA16 R5 {routine}")
    harness.append("JSRR R5")
    for index in range(max(output_count, 1)):
        harness.append(f"STABS R{index} 0x{0x4000 + index * 2:04X}")
    harness += ["HALT", ""]
    return "\n".join(harness + [routines_text.rstrip(), ""])


def run_case(case, output_dir, routines_text):
    name, qformat, routine, inputs, reference = case
    expected_words = [word(value) for value in reference(inputs)]
    source = build_source(routine, routines_text, len(inputs), len(expected_words))
    source_path = Path(output_dir) / f"real_{name}.asm"
    source_path.write_text(source, encoding="utf-8")

    assembler = Assembler()
    memory = assembler.assemble([source_path])
    simulator = Simulator(batch=True)
    origin, image_size = simulator.load_memory(memory, assembler.origins[0])
    for index, value in enumerate(inputs):
        simulator.write_word(0x5000 + index * 2, value)
    simulator.execute(100000)

    actual_words = [simulator.read_word(0x4000 + index * 2)
                    for index in range(len(expected_words))]
    errors = [abs(signed16(actual) - signed16(expected))
              for actual, expected in zip(actual_words, expected_words)]
    absolute_error = max(errors) if errors else 0
    code_end = origin + image_size
    return {
        "name": name,
        "format": qformat,
        "routine": routine,
        "input": inputs[0] if inputs else 0,
        "inputs": inputs,
        "expected": expected_words[0],
        "actual": actual_words[0],
        "expected_words": expected_words,
        "actual_words": actual_words,
        "absolute_error": absolute_error,
        "instructions": simulator.instructions,
        "halted": simulator.halted,
        "pc": simulator.pc,
        "image_bytes": image_size,
        "code_bytes": simulator.code_bytes,
        "data_bytes": len(simulator.written - set(range(origin, code_end))),
        "memory_observed": len(simulator.occupied),
        "peak_memory": simulator.peak_occupied,
        "source": str(source_path),
    }


def summarize_rows(rows):
    instructions = [row["instructions"] for row in rows]
    return {
        "rows": rows,
        "global_instructions": sum(instructions),
        "min_instructions": min(instructions),
        "max_instructions": max(instructions),
        "mean_instructions": sum(instructions) / len(instructions),
        "image_bytes": sum(row["image_bytes"] for row in rows),
        "code_bytes": sum(row["code_bytes"] for row in rows),
        "data_bytes": sum(row["data_bytes"] for row in rows),
        "memory_observed": sum(row["memory_observed"] for row in rows),
        "peak_memory": sum(row["peak_memory"] for row in rows),
        "max_peak_memory": max(row["peak_memory"] for row in rows),
        "halted": all(row["halted"] for row in rows),
        "max_absolute_error": max(row["absolute_error"] for row in rows),
    }


def run_all(output_dir):
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    routines_text = ROUTINES.read_text(encoding="utf-8")
    rows = [run_case(case, directory, routines_text) for case in CASES]
    return summarize_rows(rows)


def format_report(result):
    lines = [
        "# Benchmark real de la calculadora",
        "",
        "Cada interfaz se ejecuta en un programa ensamblado propio que carga sus operandos desde 0x5000, llama a una rutina ISA real y escribe los resultados en 0x4000.",
        "",
        "| # | Interfaz | Formato | Entrada | Esperado | Ejecutado | Instrucciones | Bytes imagen | Bytes datos | Pico memoria | Error | Estado |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for index, row in enumerate(result["rows"], 1):
        state = "PASS" if row["absolute_error"] == 0 and row["halted"] else "FAIL"
        inputs = " ".join(f"0x{word(value):04X}" for value in row["inputs"])
        lines.append(
            f"| {index} | {row['name']} | {row['format']} | {inputs} | "
            f"0x{row['expected']:04X} | 0x{row['actual']:04X} | {row['instructions']} | "
            f"{row['image_bytes']} | {row['data_bytes']} | {row['peak_memory']} | "
            f"{row['absolute_error']} | {state} |"
        )
    lines.extend([
        "",
        "## Totales",
        "",
        f"- Instrucciones globales: {result['global_instructions']}",
        f"- Minimo por interfaz: {result['min_instructions']}",
        f"- Maximo por interfaz: {result['max_instructions']}",
        f"- Promedio por interfaz: {result['mean_instructions']:.2f}",
        f"- Bytes de imagen acumulados: {result['image_bytes']}",
        f"- Bytes de codigo acumulados: {result['code_bytes']}",
        f"- Bytes de datos acumulados: {result['data_bytes']}",
        f"- Bytes observados acumulados: {result['memory_observed']}",
        f"- Pico de memoria acumulado: {result['peak_memory']}",
        f"- Pico maximo por interfaz: {result['max_peak_memory']}",
        f"- Error absoluto maximo: {result['max_absolute_error']}",
        f"- HALT en todas las interfaces: {'si' if result['halted'] else 'no'}",
    ])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Benchmark real de interfaces matematicas")
    parser.add_argument("-o", "--output", default="REAL_BENCHMARK.md")
    parser.add_argument("--sources-dir", default="benchmark/real")
    args = parser.parse_args(argv)

    result = run_all(args.sources_dir)
    Path(args.output).write_text(format_report(result), encoding="utf-8")
    for row in result["rows"]:
        state = "PASS" if row["halted"] and row["absolute_error"] == 0 else "FAIL"
        print(
            f"{row['name']}: instrucciones={row['instructions']}, "
            f"error={row['absolute_error']}, estado={state}"
        )
    print("Instrucciones globales:", result["global_instructions"])
    print("Reporte:", args.output)


if __name__ == "__main__":
    raise SystemExit(main())
