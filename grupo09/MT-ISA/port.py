"""Generate the reproducible byte-addressed benchmark sources.

Each pointer change refers to a particular statement in the group's upload.
Numeric operands that aren't addresses retain their original values.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path


# These statements refer to word-addressed storage in the original source.
# Each old assembler offset is translated to the byte-addressed equivalent.
POINTER_IMMEDIATES = {
    "g19_cordic_multiplicacion": (257, 349),
    "g27_fromdec": (43, 48, 65, 107, 142),
    "g27_fromhex": (80, 85),
    "g27_getcfiltered": (44,),
    "g27_getline": (36,),
    "g27_main_menu_PROGRESO": (65, 105, 460),
    "g27_todec": (45, 67, 73, 102, 107, 121, 134, 142, 157, 241, 256, 267),
    "g6_EXP": (196, 310, 346),
}

STACK_MODULES = {
    "g18_booth",
    "g22_Tabla_SIN_y_COS",
    "g23_modulo_sqrt_nr",
    "g5_Mul_Sucesiva_POW",
}

# The scratch register is dead at the site or is the index itself when that
# index is no longer needed. The second ADD sets the same branch conditions
# that the original indexed address computation would set.
INDEX_SCRATCH = {
    "g11_CORDICLog": {54: "R0", 71: "R0", 86: "R0"},
    "g12_subrutina_grupo_12": {99: "R0"},
    "g14_log_borchardt_q8_7": {219: "R2"},
    "g22_Tabla_SIN_y_COS": {287: "R4"},
    "g27_main_menu_PROGRESO": {
        81: "R0", 109: "R0", 259: "R1", 275: "R1",
        299: "R1", 393: "R1", 409: "R1", 437: "R1",
    },
}

ADD_IMMEDIATE = re.compile(
    r"^(?P<prefix>\s*(?:\w+:?\s+)?ADD\s+(?P<dest>R[0-7])[ ,]+R[0-7][ ,]+)#(?P<offset>-?\d+)(?P<tail>\s*(?:;.*)?)$",
    re.IGNORECASE,
)
ADD_INDEX = re.compile(
    r"^(?P<indent>\s*)ADD\s+(?P<dest>R[0-7])[ ,]+(?P<base>R[0-7])[ ,]+(?P<index>R[0-7])(?P<tail>\s*(?:;.*)?)$",
    re.IGNORECASE,
)
STACK_ADD = re.compile(r"^\s*(?:\w+:?\s+)?ADD\s+R6[ ,]+R6[ ,]+#", re.IGNORECASE)


def replace_immediate(line: str, value: int | None = None) -> str:
    match = ADD_IMMEDIATE.fullmatch(line)
    if not match:
        raise ValueError(f"Se esperaba ADD con inmediato en {line!r}")
    offset = 2 * int(match["offset"]) if value is None else value
    prefix, tail = match["prefix"], match["tail"]
    if offset > 15:
        # ADD inmediato tiene rango -16..15. Se conserva el CC final.
        dest = match["dest"]
        return f"{prefix}#15\n        ADD {dest}, {dest}, #{offset - 15}{tail}"
    return f"{prefix}#{offset}{tail}"


def scale_index(line: str, scratch: str) -> str:
    match = ADD_INDEX.fullmatch(line)
    if not match:
        raise ValueError(f"Se esperaba ADD de índice en {line!r}")
    indent, dest, base, index, tail = map(
        match.__getitem__, ("indent", "dest", "base", "index", "tail"),
    )
    return (
        f"{indent}ADD {scratch}, {index}, {index}\n"
        f"{indent}ADD {dest}, {base}, {scratch}{tail}"
    )


def fix_exp_offsets(line: str) -> str:
    match = re.fullmatch(
        r"(\s*)(LDR|STR) (R[37]), R5, #(16|17)(\s*)", line,
    )
    if match:
        indent, mnemonic, register, offset, tail = match.groups()
        label = "RED_GUARDADO_R7" if offset == "16" else "RED_CURSOR"
        return f"{indent}{mnemonic[:2]} {register}, {label}{tail}"
    if line == "TRABAJO .BLKW #18":
        return ("TRABAJO .BLKW #16\n"
                "RED_GUARDADO_R7 .BLKW #1\n"
                "RED_CURSOR .BLKW #1")
    return line


def transform(module: str, source: str) -> str:
    lines = []
    for number, line in enumerate(source.splitlines(), 1):
        if module == "g6_EXP":
            line = fix_exp_offsets(line)
        if number in POINTER_IMMEDIATES.get(module, ()) or (
            module in STACK_MODULES and STACK_ADD.match(line)
        ):
            line = replace_immediate(line)
        if scratch := INDEX_SCRATCH.get(module, {}).get(number):
            line = scale_index(line, scratch)
        if module == "g27_getline" and number == 23:
            # NOT end + 3 == -(end - 2), reservando la palabra NUL.
            line = replace_immediate(line, 3)
        if module == "g6_EXP" and number == 261:
            # Siguiente fila: 17 entradas de dos palabras, 68 bytes.
            line = ("        ADD R0, R0, #15\n"
                    "        ADD R0, R0, #15\n" + line)
        if module == "g6_EXP" and number == 263:
            line = replace_immediate(line)
        lines.append(line)
    return "\n".join(lines) + "\n"


def optimize_menu(source: str) -> str:
    """Pack the display-only strings and resolve subroutine pointers in place."""
    pointer_pattern = re.compile(r"^(main_menu_sub_\w+)\s+\.FILL\s+(\S+)\s*$")
    pointers = {
        match[1]: match[2]
        for line in source.splitlines()
        if (match := pointer_pattern.fullmatch(line))
    }
    lines = []
    for line in source.splitlines():
        if pointer_pattern.fullmatch(line):
            continue
        destination = re.fullmatch(r"(\s*\.FILL\s+)(main_menu_sub_\w+)\s*", line)
        if destination:
            line = destination[1] + pointers[destination[2]]
        if re.match(r"\s*LDR R2 R2 #0\s*;", line):
            continue
        if re.match(r"\s*PUTS\b", line):
            line = line.replace("PUTS", "TRAP x26", 1)
        if re.match(r"\w+_text\s+\.STRINGZ\b", line):
            line = line.replace(".STRINGZ", ".ASCIZ", 1)
        lines.append(line)
    return "\n".join(lines) + "\n"


def generate(directory: Path) -> None:
    """Prepare the byte-addressed assembly and optimized menu overlay."""
    for name in ("ported", "optimized"):
        (directory / name).mkdir(exist_ok=True)
    for path in sorted((directory / "original").glob("*.asm")):
        source = path.read_text(encoding="utf-8")
        ported = transform(path.stem, source)
        (directory / "ported" / path.name).write_text(ported, encoding="utf-8")
        if path.name == "g27_main_menu_PROGRESO.asm":
            optimized = optimize_menu(ported)
            (directory / "optimized" / path.name).write_text(optimized, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generar los fuentes Lab 3c a partir de los módulos LC-3.")
    parser.add_argument("--directorio", type=Path, default=Path(__file__).resolve().parent)
    generate(parser.parse_args().directorio)
