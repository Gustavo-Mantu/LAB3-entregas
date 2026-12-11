#!/usr/bin/env python3
import argparse
import ast
import re
import shlex
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

OPCODES = {
    "ADD": 0, "SUB": 1, "AND": 2, "OR": 3, "XOR": 4, "NOT": 5,
    "CMP": 6, "MOV": 7, "SHL": 8, "SHR": 9, "ASR": 10, "SWAP": 11,
    "MUL": 12, "MULH": 13, "DIV": 14, "REM": 15,
    "LOADL": 16, "LOADH": 17, "LOAD": 18, "STOREL": 19, "STOREH": 20,
    "STORE": 21, "BR": 22, "JSR": 23, "JSRR": 23, "JMP": 24, "RET": 25,
    "TRAP": 26, "HALT": 26, "NOP": 27, "SIGN": 28, "SE": 29, "TEST": 30,
    "RESERVED": 31,
    "LI16": 31, "MOVU": 31, "LDABS": 31, "STABS": 31, "ZEXT8": 31,
    "SEXT8": 31, "SHLV": 31, "ADDI16": 31, "SUBI16": 31, "ANDI16": 31,
    "ORI16": 31, "XORI16": 31, "CMP16": 31, "BR16": 31,
    "LEA16": 31, "ADDC": 31,
}

EXT_OPCODES = {
    "LI16": 0x00, "MOVU": 0x00, "LDABS": 0x01, "STABS": 0x02,
    "ZEXT8": 0x03, "SEXT8": 0x04, "SHLV": 0x05, "ADDI16": 0x06,
    "SUBI16": 0x07, "ANDI16": 0x08, "ORI16": 0x09, "XORI16": 0x0A,
    "CMP16": 0x0B, "BR16": 0x0C, "LEA16": 0x0D, "ADDC": 0x0E,
}

EXT_IMMEDIATE = {
    "LI16", "MOVU", "LDABS", "STABS", "ADDI16", "SUBI16",
    "ANDI16", "ORI16", "XORI16", "CMP16", "BR16", "LEA16",
}

DEFAULT_ORIGIN = 0x3000


def decode_stringz(operand: str) -> str:
    """Decode a .STRINGZ operand, including C-style escape sequences."""
    text = operand.strip()
    if not text:
        raise AssemblyError(".STRINGZ requiere una cadena")
    try:
        value = ast.literal_eval(text)
    except (SyntaxError, ValueError):
        try:
            value = shlex.split(text)[0]
        except (ValueError, IndexError) as exc:
            raise AssemblyError(".STRINGZ invalida") from exc
    if not isinstance(value, str):
        raise AssemblyError(".STRINGZ requiere una cadena")
    return value

LEGACY_TRAPS = {"GETC": 0x20, "OUT": 0x21, "PUTS": 0x22}
LEGACY_MEMORY = {"LD", "ST", "LDR", "STR", "LEA"}
COMPAT_OPCODES = set(LEGACY_TRAPS) | LEGACY_MEMORY
SCRATCH_R6 = 0xFFF0
SCRATCH_VALUE = 0xFFF2

class AssemblyError(Exception):
    pass

@dataclass
class Line:
    address: int
    text: str
    source: str
    line_number: int


@lru_cache(maxsize=8192)
def strip_comment(text: str) -> str:
    if ';' not in text and '"' not in text and "'" not in text:
        return text.strip()
    in_string = False
    quote = ""
    escaped = False
    out = []
    for char in text:
        if escaped:
            out.append(char)
            escaped = False
            continue
        if char == "\\" and in_string:
            out.append(char)
            escaped = True
            continue
        if char in ('"', "'"):
            if not in_string:
                in_string = True
                quote = char
            elif quote == char:
                in_string = False
            out.append(char)
            continue
        if char == ";" and not in_string:
            break
        out.append(char)
    return " ".join("".join(out).strip().split())


@lru_cache(maxsize=4096)
def parse_int(value: str) -> int:
    value = value.strip()
    if re.fullmatch(r"[+-]?#?0x[0-9A-Fa-f]+", value):
        return int(value.replace("#", ""), 16)
    if re.fullmatch(r"[+-]?#?x[0-9A-Fa-f]+", value):
        sign = -1 if value.startswith("-") else 1
        return sign * int(value.lstrip("+-#xX").replace("#", ""), 16)
    if re.fullmatch(r"[+-]?#?-?[0-9]+", value):
        return int(value.replace("#", ""), 10)
    if len(value) >= 2 and value[0] == "'" and value[-1] == "'":
        return ord(value[1])
    raise AssemblyError("valor entero invalido: " + value)


@lru_cache(maxsize=64)
def register(value: str) -> int:
    match = re.fullmatch(r"R([0-7])", value.strip(), re.I)
    if not match:
        raise AssemblyError("registro invalido: " + value)
    return int(match.group(1))


def signed(value: int, bits: int) -> int:
    limit = 1 << (bits - 1)
    if value < -limit or value >= (1 << (bits - 1)):
        raise AssemblyError("inmediato fuera de rango: " + str(value))
    return value & ((1 << bits) - 1)


@lru_cache(maxsize=8192)
def split_operands(text: str):
    return tuple(item.strip() for item in text.split(',')) if ',' in text else tuple(text.split())


def _expression_tokens(value: str, symbols: dict):
    tokens = []
    position = 0
    symbol_names = sorted((name for name in symbols if isinstance(name, str)),
                          key=len, reverse=True)
    while position < len(value):
        char = value[position]
        if char.isspace():
            position += 1
            continue
        if char in "+-*/()":
            tokens.append(char)
            position += 1
            continue

        # Qualified external names use '-' (for example MODULE-SYMBOL). Prefer
        # the longest exact symbol already known before treating '-' as arithmetic.
        qualified = next((name for name in symbol_names
                          if value.startswith(name, position)
                          and (position + len(name) == len(value)
                               or value[position + len(name)].isspace()
                               or value[position + len(name)] in "+-*/()")), None)
        if qualified:
            tokens.append(("symbol", qualified))
            position += len(qualified)
            continue

        match = re.match(r"[+-]?#?0[xX][0-9A-Fa-f]+|[+-]?#?[xX][0-9A-Fa-f]+|[+-]?#?-?[0-9]+", value[position:])
        if match:
            tokens.append(("number", match.group()))
            position += len(match.group())
            continue
        match = re.match(r"[A-Za-z_][A-Za-z0-9_]*", value[position:])
        if not match:
            raise AssemblyError("simbolo o expresion no definida: " + value)
        name = match.group()
        tokens.append(("symbol", name))
        position += len(name)
    return tokens


def expression(value: str, symbols: dict, origin: int) -> int:
    tokens = _expression_tokens(value.strip(), symbols)
    position = 0

    def primary():
        nonlocal position
        if position >= len(tokens):
            raise AssemblyError("expresion incompleta: " + value)
        token = tokens[position]
        position += 1
        if token == "(":
            result = additive()
            if position >= len(tokens) or tokens[position] != ")":
                raise AssemblyError("parentesis sin cerrar: " + value)
            position += 1
            return result
        if token in ("+", "-"):
            operand = primary()
            return operand if token == "+" else -operand
        if isinstance(token, tuple):
            kind, text = token
            if kind == "number":
                return parse_int(text)
            if text not in symbols:
                raise AssemblyError("simbolo o expresion no definida: " + text)
            return symbols[text]
        raise AssemblyError("simbolo o expresion no definida: " + value)

    def multiplicative():
        nonlocal position
        result = primary()
        while position < len(tokens) and tokens[position] in ("*", "/"):
            operator = tokens[position]
            position += 1
            right = primary()
            if operator == "*":
                result *= right
            else:
                if right == 0:
                    raise AssemblyError("division por cero en expresion: " + value)
                result = int(result / right)
        return result

    def additive():
        nonlocal position
        result = multiplicative()
        while position < len(tokens) and tokens[position] in ("+", "-"):
            operator = tokens[position]
            position += 1
            right = multiplicative()
            result = result + right if operator == "+" else result - right
        return result

    result = additive()
    if position != len(tokens):
        raise AssemblyError("simbolo o expresion no definida: " + value)
    return result


class Assembler:
    def __init__(self, peephole=False, integrate=False):
        self.peephole = peephole
        self.integrate = integrate
        self.code_addresses = set()
        self.symbols = {}
        self.externals = set()
        self.globals = set()
        self.memory = {}
        self.paddings = []
        self.origins = []
        self.lines = []
        self.undefined = []
        self.module_symbols = {}
        self.module_origins = {}
        self.external_declarations = []
        self.qualified_symbols = {}
        self.long_jsr = set()
        self.pointer_words = set()
        self.current_path = None
        self.module_order = []

    @staticmethod
    def _is_mnemonic(head):
        return head.upper() in OPCODES or head.upper() in BR_MNEMONICS or head.upper() in COMPAT_OPCODES

    @staticmethod
    def _parse_external(declaration):
        declaration = strip_comment(declaration).strip()
        if "-" in declaration:
            module, symbol = declaration.rsplit("-", 1)
            return module.strip(), symbol.strip()
        return None, declaration

    @staticmethod
    def _module_key(name):
        key = re.sub(r"^g\d+_", "", name.strip(), flags=re.I).lower()
        return re.sub(r"[^a-z0-9_]", "", key)

    def _instruction_size(self, mnemonic, operands="", path=None, number=None):
        mn = mnemonic.upper()
        if mn in EXT_OPCODES or mn in ("LD", "ST", "LEA"):
            return 4
        if mn in LEGACY_TRAPS:
            return 2
        if mn in ("LDR", "STR"):
            args = split_operands(operands)
            if len(args) == 3:
                try:
                    offset = parse_int(args[2])
                except AssemblyError:
                    offset = 0
                if offset < -16 or offset > 15:
                    return 18
                if offset * 2 < -16 or offset * 2 > 15:
                    return 18
        if self.integrate and mn in BR_MNEMONICS:
            condition = {"BR": 7, "BRP": 1, "BRZ": 2, "BRNZ": 6,
                         "BRN": 4, "BRNP": 5, "BRNZP": 7, "BRZP": 3}[mn]
            return 4 if condition == 7 else 6
        if mn == "JSR" and self.integrate:
            return 6
        if mn in ('ADD','SUB','AND','OR','XOR','CMP','SHL','SHR','ASR'):
            args = split_operands(operands)
            if len(args) == 3 and re.fullmatch(r"R[0-7]", args[0], re.I) \
                    and re.fullmatch(r"R[0-7]", args[1], re.I) \
                    and args[0].upper() != args[1].upper() \
                    and not args[2].upper().startswith('R'):
                return 4
        return 2

    def assemble(self, paths, integrate=None):
        modules = []
        for path in paths:
            path = Path(path).resolve()
            modules.append((path, path.read_text(encoding="utf-8-sig")))
        if integrate is None:
            integrate = self.integrate
        if integrate:
            modules = self._resolve_modules(modules)
            self.module_origins = self._assign_origins(modules)
        else:
            self.module_origins = {}
        self.module_order = [path for path, _ in modules]
        self.module_symbols = {path: {} for path, _ in modules}
        self.external_declarations = self._scan_externals(modules)
        for module, symbol in self.external_declarations:
            if symbol:
                self.externals.add(symbol)
        self._first_pass(modules)
        self._build_global_symbols()
        defined_names = set()
        for symbols in self.module_symbols.values():
            defined_names.update(symbols)
        missing_globals = sorted(name for name in self.globals if name not in defined_names)
        if missing_globals and not self.integrate:
            raise AssemblyError("simbolos .GLOBAL no definidos: " + ", ".join(missing_globals))
        self._second_pass(modules)
        if self.peephole:
            self._apply_peephole()
        if self.undefined:
            raise AssemblyError(
                "simbolos externos no resueltos: " + ", ".join(sorted(set(self.undefined)))
                + " (use --integrate para enlazar los modulos de lib/)")
        return self.memory

    def _scan_externals(self, modules):
        declarations = []
        for path, text in modules:
            for raw in text.splitlines():
                line = strip_comment(raw)
                if not line:
                    continue
                parts = line.split(None, 1)
                if parts[0].upper() == ".EXTERNAL":
                    module, symbol = self._parse_external(parts[1] if len(parts) > 1 else "")
                    if symbol:
                        declarations.append((module, symbol))
        return declarations

    def _candidate_files(self):
        candidates = []
        for directory in (Path(__file__).resolve().parent / "lib",
                          Path(__file__).resolve().parent / "benchmark",
                          Path(__file__).resolve().parent):
            if directory.exists():
                candidates.extend(directory.glob("*.asm"))
        return candidates

    def _resolve_modules(self, modules):
        known = {path.resolve() for path, _ in modules}
        index = {}
        for candidate in self._candidate_files():
            index.setdefault(self._module_key(candidate.stem), []).append(candidate.resolve())
        pending = list(modules)
        while pending:
            path, text = pending.pop(0)
            for module_name, _symbol in self._scan_externals([(path, text)]):
                if not module_name:
                    continue
                candidates = index.get(self._module_key(module_name), [])
                if not candidates:
                    continue
                target = candidates[0]
                if target in known:
                    continue
                known.add(target)
                module = (target, target.read_text(encoding="utf-8-sig"))
                modules.append(module)
                pending.append(module)
        return modules

    def _sizing_pass(self, modules):
        sizes = {}
        for path, text in modules:
            lc = 0
            for raw in text.splitlines():
                line = strip_comment(raw)
                if not line:
                    continue
                head = line.split(None, 1)[0].upper()
                if head == ".END":
                    break
                if head in (".ORIG", ".GLOBAL", ".EXTERNAL"):
                    continue
                if head == ".ALIGN2":
                    if lc & 1:
                        lc += 1
                    continue
                _label, remaining = self._split_label(line, path, 0)
                if not remaining:
                    continue
                instruction = remaining.split(None, 1)
                mnemonic = instruction[0].upper()
                operand = instruction[1].strip() if len(instruction) > 1 else ""
                if mnemonic == ".FILL":
                    lc += 2
                elif mnemonic == ".BLKW":
                    count = 0
                    try:
                        count = parse_int(operand)
                    except AssemblyError:
                        pass
                    lc += 2 * count
                elif mnemonic == ".BYTE":
                    lc += 1
                    if lc & 1:
                        lc += 1
                elif mnemonic == ".STRINGZ":
                    try:
                        value = decode_stringz(operand)
                    except AssemblyError:
                        value = ""
                    lc += len(value.encode("utf-8")) + 1
                    if lc & 1:
                        lc += 1
                elif mnemonic.startswith("."):
                    continue
                else:
                    if lc & 1:
                        lc += 1
                    lc += self._instruction_size(mnemonic, operand, path, 0)
            sizes[path] = lc
        return sizes

    def _assign_origins(self, modules):
        sizes = self._sizing_pass(modules)
        origins = {}
        main = modules[0][0]
        origins[main] = DEFAULT_ORIGIN
        base = 0x4000
        for path, _text in modules[1:]:
            origins[path] = base
            base += sizes[path] + 32
            if base & 1:
                base += 1
            if base >= 0xF000:
                raise AssemblyError("memoria insuficiente para enlazar la calculadora integrada")
        return origins

    def _set_symbols(self, path):
        local = self.module_symbols.get(path, {})
        merged = dict(self.symbols)
        merged.update(local)
        for (module, symbol), address in self.qualified_symbols.items():
            merged[f"{module}-{symbol}"] = address
            merged[f"{module}::{symbol}"] = address
        self.symbols = merged

    def _split_label(self, line, path=None, number=None):
        parts = line.split(None, 1)
        head = parts[0]
        tail = parts[1].strip() if len(parts) > 1 else ""
        if head.startswith('.'):
            return None, line
        first = tail.split(None, 1)[0].upper() if tail else ""
        always_instruction = BR_MNEMONICS | {
            'JSR', 'JSRR', 'JMP', 'RET', 'TRAP', 'GETC', 'OUT', 'PUTS',
            'LD', 'ST', 'LDR', 'STR', 'LEA',
        }
        is_label = (not self._is_mnemonic(head)) or (
            first and self._is_mnemonic(first) and head.upper() not in always_instruction
        )
        if not is_label:
            return None, line
        label = head.rstrip(':')
        if not re.match(r"^[A-Za-z_][\w]*$", label):
            location = f"{path}:{number}: " if path else ""
            raise AssemblyError(location + "etiqueta invalida: " + head)
        return label, tail

    def _first_pass(self, modules):
        for path, text in modules:
            self.current_path = path
            self._set_symbols(path)
            lc = None
            module_origin = None
            for number, raw in enumerate(text.splitlines(), 1):
                line = strip_comment(raw)
                if not line:
                    continue
                parts = line.split(None, 1)
                head = parts[0]
                tail = parts[1].strip() if len(parts) > 1 else ""
                if head.upper() == ".ORIG":
                    lc = self.module_origins.get(path, parse_int(tail))
                    module_origin = lc
                    if lc & 1:
                        raise AssemblyError(f"{path}:{number}: .ORIG debe ser par")
                    if lc not in self.origins:
                        self.origins.append(lc)
                    continue
                if head.upper() == ".END":
                    break
                if lc is None:
                    lc = self.module_origins.get(path, DEFAULT_ORIGIN)
                    if lc not in self.origins:
                        self.origins.append(lc)

                if head.upper() == ".GLOBAL":
                    declaration = tail.strip()
                    if declaration:
                        for exported_name in (name.strip() for name in declaration.split(',')):
                            if exported_name:
                                self.globals.add(exported_name)
                    continue
                if head.upper() == ".EXTERNAL":
                    module, external_name = self._parse_external(tail)
                    if external_name:
                        self.externals.add(external_name)
                    continue

                label, remaining = self._split_label(line, path, number)

                if label:
                    if label in self.module_symbols[path]:
                        raise AssemblyError(f"{path}:{number}: simbolo duplicado: {label}")
                    self.module_symbols[path][label] = lc
                    self.symbols[label] = lc

                if not remaining:
                    continue
                instruction = remaining.split(None, 1)
                mnemonic = instruction[0].upper()
                operand_text = instruction[1].strip() if len(instruction) > 1 else ""
                if mnemonic == '.FILL':
                    if lc & 1:
                        raise AssemblyError(f"{path}:{number}: .FILL debe iniciar en direccion par")
                    lc += 2
                elif mnemonic == '.BLKW':
                    if lc & 1:
                        raise AssemblyError(f"{path}:{number}: .BLKW debe iniciar en direccion par")
                    count = expression(operand_text, self.symbols, lc)
                    if count < 0:
                        raise AssemblyError(f"{path}:{number}: .BLKW no admite cantidad negativa")
                    lc += 2 * count
                elif mnemonic == '.BYTE':
                    lc += 1
                    if lc & 1:
                        lc += 1
                elif mnemonic == '.STRINGZ':
                    try:
                        value = decode_stringz(operand_text)
                    except AssemblyError as exc:
                        raise AssemblyError(f"{path}:{number}: {exc}") from exc
                    lc += len(value.encode('utf-8')) + 1
                    if lc & 1:
                        lc += 1
                elif mnemonic == '.ALIGN2':
                    if lc & 1:
                        lc += 1
                elif mnemonic.startswith('.'):
                    continue
                else:
                    if lc & 1:
                        raise AssemblyError(f"{path}:{number}: instruccion en direccion impar")
                    lc += self._instruction_size(mnemonic, operand_text, path, number)

    def _find_module_path(self, module_name, symbol):
        key = self._module_key(module_name) if module_name else None
        candidates = [path for path in self.module_order
                      if key and self._module_key(path.stem) == key]
        if not candidates and symbol:
            candidates = [path for path in self.module_order
                          if symbol in self.module_symbols.get(path, {})]
        if not candidates and module_name:
            candidates = [path for path in self.module_order
                          if module_name in self.module_symbols.get(path, {})]
        if len(candidates) == 1:
            return candidates[0]
        if candidates and symbol:
            matching = [path for path in candidates if symbol in self.module_symbols.get(path, {})]
            if len(matching) == 1:
                return matching[0]
        return candidates[0] if candidates else None

    def _unresolved_name(self, operand):
        text = operand.strip()
        if text in self.externals and text not in self.symbols:
            return text
        for module, symbol in self.external_declarations:
            if text == f"{module}-{symbol}" and text not in self.symbols:
                return symbol
            if text == symbol and symbol not in self.symbols:
                return symbol
        return None

    def _build_global_symbols(self):
        for path in self.module_order:
            for name, address in self.module_symbols.get(path, {}).items():
                if name not in self.symbols:
                    self.symbols[name] = address
        for module, symbol in self.external_declarations:
            path = self._find_module_path(module, symbol)
            if path is None or symbol not in self.module_symbols.get(path, {}):
                continue
            address = self.module_symbols[path][symbol]
            self.globals.add(symbol)
            self.symbols[symbol] = address
            if module:
                self.qualified_symbols[(module, symbol)] = address
                self.qualified_symbols[(self._module_key(module), symbol)] = address
                self.qualified_symbols[(path.stem, symbol)] = address
        combined = {}
        for path in self.module_order:
            combined.update(self.module_symbols.get(path, {}))
        combined.update({name: address for name, address in self.symbols.items()
                         if isinstance(name, str) and name not in combined})
        self.symbols = combined

    def _second_pass(self, modules):
        for path, text in modules:
            self.current_path = path
            self._set_symbols(path)
            lc = None
            for number, raw in enumerate(text.splitlines(), 1):
                line = strip_comment(raw)
                if not line:
                    continue
                parts = line.split(None, 1)
                head = parts[0]
                tail = parts[1].strip() if len(parts) > 1 else ""
                if head.upper() == '.ORIG':
                    lc = self.module_origins.get(path, parse_int(tail))
                    continue
                if head.upper() == '.END':
                    break
                if lc is None:
                    lc = self.module_origins.get(path, DEFAULT_ORIGIN)
                    if lc not in self.origins:
                        self.origins.append(lc)
                if head.upper() == '.EXTERNAL':
                    continue
                if head.upper() == '.GLOBAL':
                    continue

                label, remaining = self._split_label(line, path, number)

                if not remaining:
                    continue
                instruction = remaining.split(None, 1)
                mnemonic = instruction[0].upper()
                operand_text = instruction[1].strip() if len(instruction) > 1 else ""

                if mnemonic == '.FILL':
                    try:
                        parse_int(operand_text)
                        symbolic = False
                    except AssemblyError:
                        symbolic = True
                    try:
                        value = expression(operand_text, self.symbols, lc)
                    except AssemblyError as exc:
                        unresolved = self._unresolved_name(operand_text)
                        if unresolved is None:
                            raise AssemblyError(f"{path}:{number}: {exc}") from exc
                        self.undefined.append(unresolved)
                        value = 0
                    self._store_word(lc, value & 0xffff)
                    if symbolic:
                        self.pointer_words.add(lc)
                    lc += 2
                elif mnemonic == '.BLKW':
                    count = expression(operand_text, self.symbols, lc)
                    for _ in range(count):
                        self._store_word(lc, 0)
                        lc += 2
                elif mnemonic == '.BYTE':
                    value = expression(operand_text, self.symbols, lc)
                    self._store_byte(lc, value & 0xff)
                    lc += 1
                    if lc & 1:
                        self.paddings.append((lc, path, number))
                        self._store_byte(lc, 0)
                        lc += 1
                elif mnemonic == '.STRINGZ':
                    try:
                        value = decode_stringz(operand_text)
                    except AssemblyError as exc:
                        raise AssemblyError(f"{path}:{number}: {exc}") from exc
                    data = value.encode('utf-8') + b'\0'
                    for byte in data:
                        self._store_byte(lc, byte)
                        lc += 1
                    if lc & 1:
                        self.paddings.append((lc, path, number))
                        self._store_byte(lc, 0)
                        lc += 1
                elif mnemonic == '.ALIGN2':
                    if lc & 1:
                        self.paddings.append((lc, path, number))
                        self._store_byte(lc, 0)
                        lc += 1
                elif mnemonic.startswith('.'):
                    continue
                else:
                    encoded = self._encode(mnemonic, operand_text, lc, path, number)
                    words = encoded if isinstance(encoded, (list, tuple)) else (encoded,)
                    for word in words:
                        self.code_addresses.add(lc)
                        self._store_word(lc, word)
                        lc += 2

    def _read_word(self, address):
        if address not in self.memory or address + 1 not in self.memory:
            return None
        return self.memory[address] | (self.memory[address + 1] << 8)

    def _replace_word(self, address, value):
        self.memory[address] = value & 0xff
        self.memory[address + 1] = (value >> 8) & 0xff

    def _apply_peephole(self):
        skip = set()
        for address in sorted(self.code_addresses):
            word = self._read_word(address)
            if word is not None and ((word >> 11) & 31) == OPCODES['RESERVED']:
                if (word & 0xff) in set(EXT_OPCODES.values()):
                    skip.add(address + 2)
        for address in sorted(self.code_addresses):
            if address in skip:
                continue
            first = self._read_word(address)
            if first is None or ((first >> 11) & 31) == OPCODES['RESERVED']:
                continue
            if address + 2 not in self.code_addresses:
                continue
            second = self._read_word(address + 2)
            if second is None:
                continue
            opcode = (first >> 11) & 31
            if opcode != OPCODES['MOV']:
                continue
            rd = (first >> 8) & 7
            if (second >> 11) & 31 != OPCODES['SHL'] or not second & 1:
                continue
            if (second >> 8) & 7 != rd:
                continue
            immediate = first & 0xff
            if immediate & 0x80:
                immediate -= 0x100
            shift = (second >> 1) & 0x7f
            if shift > 15:
                continue
            value = (immediate << shift) & 0xffff
            self._replace_word(address, (31 << 11) | (rd << 8) | EXT_OPCODES['LI16'])
            self._replace_word(address + 2, value)
            if address + 4 in self.code_addresses:
                third = self._read_word(address + 4)
                if third is not None:
                    not_opcode = (third >> 11) & 31
                    not_rd = (third >> 8) & 7
                    not_rs1 = (third >> 5) & 7
                    not_rs2 = (third >> 2) & 7
                    if (not_opcode == OPCODES['NOT'] and not third & 1
                            and not_rd == rd and not_rs1 == rd and not_rs2 == rd):
                        self._replace_word(address + 2, value ^ 0xffff)
                        self._replace_word(address + 4, OPCODES['NOP'] << 11)

    def _store_byte(self, address, value):
        if address < 0 or address > 0xffff:
            raise AssemblyError("direccion fuera de memoria: " + str(address))
        if address in self.memory:
            raise AssemblyError("solapamiento de modulo en direccion: 0x%04X" % address)
        self.memory[address] = value & 0xff

    def _store_word(self, address, value):
        if address & 1:
            raise AssemblyError("palabra almacenada en direccion impar: " + hex(address))
        if address > 0xfffe:
            raise AssemblyError("direccion fuera de memoria: " + hex(address))
        self._store_byte(address, value & 0xff)
        self._store_byte(address + 1, (value >> 8) & 0xff)

    @staticmethod
    def _ext_first(func, rd=0):
        return (OPCODES['RESERVED'] << 11) | (rd << 8) | func

    def _wide_memory_words(self, mnemonic, rt, rb, offset):
        if rt == 6 or rb == 6:
            raise AssemblyError("formato de memoria ancho no admite R6 como operando")
        memory_opcode = OPCODES['LOAD'] if mnemonic == 'LDR' else OPCODES['STORE']
        return (
            self._ext_first(EXT_OPCODES['STABS']), SCRATCH_R6,
            self._encode_alu_immediate(OPCODES['AND'], 6, 'AND', 0),
            (OPCODES['ADD'] << 11) | (6 << 8) | (6 << 5) | (rb << 2),
            self._ext_first(EXT_OPCODES['ADDI16'], 6), offset & 0xffff,
            (memory_opcode << 11) | (rt << 8) | (6 << 5),
            self._ext_first(EXT_OPCODES['LDABS']), SCRATCH_R6,
        )

    def _encode(self, mnemonic, operands, lc, path, number):
        mn = mnemonic.upper()
        args = split_operands(operands)
        if mn in BR_MNEMONICS:
            return self._encode_br(mn, operands, lc, path, number)
        if mn == 'HALT':
            if args:
                raise AssemblyError("HALT no acepta operandos")
            return (OPCODES['TRAP'] << 11)
        if mn in LEGACY_TRAPS:
            if args:
                raise AssemblyError(f"{path}:{number}: {mn} no acepta operandos")
            return (OPCODES['TRAP'] << 11) | LEGACY_TRAPS[mn]
        if mn in ("LD", "ST", "LEA"):
            if len(args) != 2:
                raise AssemblyError(f"{path}:{number}: {mn} requiere registro y etiqueta")
            rd = register(args[0])
            target = expression(args[1], self.symbols, lc) & 0xffff
            func = {'LD': 'LDABS', 'ST': 'STABS', 'LEA': 'LEA16'}[mn]
            return (self._ext_first(EXT_OPCODES[func], rd), target)
        if mn in ("LDR", "STR"):
            if len(args) != 3:
                raise AssemblyError(f"{path}:{number}: {mn} requiere tres operandos")
            rt = register(args[0])
            rb = register(args[1])
            try:
                offset = parse_int(args[2])
            except AssemblyError:
                offset = expression(args[2], self.symbols, lc)
            offset *= 2
            if offset < -16 or offset > 15:
                return self._wide_memory_words(mn, rt, rb, offset)
            opcode = OPCODES['LOAD'] if mn == 'LDR' else OPCODES['STORE']
            return (opcode << 11) | (rt << 8) | (rb << 5) | (signed(offset, 5) & 31)
        if mn not in OPCODES:
            raise AssemblyError(f"{path}:{number}: mnemónico desconocido: {mnemonic}")
        opcode = OPCODES[mn]
        args = split_operands(operands)

        if mn in EXT_OPCODES:
            return self._encode_ext(mn, args, lc, path, number)

        if mn in ('ADD','SUB','AND','OR','XOR','CMP','SHL','SHR','ASR','MUL','MULH','DIV','REM'):
            if len(args) == 3:
                rd = register(args[0])
                rs1 = register(args[1])
                if args[2].upper().startswith('R'):
                    rs2 = register(args[2])
                    mode = 1 << 1 if mn == 'CMP' else 0
                    return (opcode << 11) | (rd << 8) | (rs1 << 5) | (rs2 << 2) | mode
                if mn not in ('ADD','SUB','AND','OR','XOR','CMP','SHL','SHR','ASR'):
                    raise AssemblyError("inmediato no valido para " + mn)
                value = expression(args[2], self.symbols, lc)
                if rs1 != rd:
                    copy = (OPCODES['OR'] << 11) | (rd << 8) | (rs1 << 5) | (rs1 << 2)
                    return (copy, self._encode_alu_immediate(opcode, rd, mn, value))
                return self._encode_alu_immediate(opcode, rd, mn, value)
            if len(args) == 2 and mn in ('ADD','SUB','AND','OR','XOR','CMP','SHL','SHR','ASR'):
                rd = register(args[0])
                if args[1].upper().startswith('R') and mn == 'CMP':
                    return (opcode << 11) | (rd << 8) | (register(args[1]) << 5)
                if args[1].upper().startswith('R'):
                    raise AssemblyError("formato RI requiere un inmediato")
                value = expression(args[1], self.symbols, lc)
                return self._encode_alu_immediate(opcode, rd, mn, value)
        if mn == 'NOT':
            if len(args) != 2:
                raise AssemblyError("NOT requiere dos registros")
            rd, rs = args
            return (opcode << 11) | (register(rd) << 8) | (register(rs) << 5)
        if mn in ('MOV','SE'):
            if len(args) != 2:
                raise AssemblyError("formato de operandos invalido: " + mn)
            rd = register(args[0])
            if re.fullmatch(r"R[0-7]", args[1], re.I):
                raise AssemblyError(mn + " solo acepta inmediato; use OR Rd, Rs, R0 para copiar")
            value = expression(args[1], self.symbols, lc)
            return (opcode << 11) | (rd << 8) | signed(value, 8)
        if mn == 'SIGN':
            if len(args) != 2:
                raise AssemblyError("SIGN requiere dos registros")
            return (opcode << 11) | (register(args[0]) << 8) | (register(args[1]) << 5)
        if mn == 'TEST':
            if len(args) == 1:
                return (opcode << 11) | (register(args[0]) << 8)
            if len(args) == 2:
                rd = register(args[0])
                if args[1].upper().startswith('R'):
                    return (opcode << 11) | (rd << 8) | (1 << 1) | (register(args[1]) << 2)
                value = expression(args[1], self.symbols, lc)
                return (opcode << 11) | (rd << 8) | 1 | (signed(value, 7) << 1)
            raise AssemblyError("TEST requiere uno o dos operandos")
        if mn == 'SWAP':
            if len(args) == 1:
                return (opcode << 11) | (register(args[0]) << 8)
            if len(args) == 2:
                return (opcode << 11) | (register(args[0]) << 8) | 1 | (register(args[1]) << 1)
            raise AssemblyError("SWAP requiere uno o dos registros")
        if mn in ('LOADL','LOADH','LOAD','STOREL','STOREH','STORE'):
            match = re.fullmatch(r"([^,]+?)\s*(?:,\s*|\s+)([+-]?[^()]*)\((R[0-7])\)", operands)
            if not match:
                match = re.fullmatch(r"([^,\s]+)\s*,\s*([^()]+)\((R[0-7])\)", operands)
            if not match:
                raise AssemblyError("formato de memoria invalido: " + operands)
            rt = register(match.group(1).strip())
            imm = signed(expression(match.group(2).strip(), self.symbols, lc), 5)
            rb = register(match.group(3))
            return (opcode << 11) | (rt << 8) | (rb << 5) | (imm & 31)
        if mn == 'NOP':
            if args:
                raise AssemblyError("NOP no acepta operandos")
            return (opcode << 11)
        if mn == 'RESERVED':
            return (opcode << 11)
        if mn == 'RET':
            if len(args) == 1:
                rb = register(args[0])
            elif not args:
                rb = 7
            else:
                raise AssemblyError("RET admite solo Rn o ningun operando")
            return (opcode << 11) | (rb << 5)
        if mn == 'JMP':
            if len(args) != 1:
                raise AssemblyError("JMP requiere un registro")
            return (opcode << 11) | (register(args[0]) << 5)
        if mn == 'JSR':
            if len(args) != 1:
                raise AssemblyError("JSR requiere una etiqueta")
            if args[0] in self.externals and args[0] not in self.symbols:
                self.undefined.append(args[0])
                target = lc + 2
            else:
                target = expression(args[0], self.symbols, lc)
            if target & 1:
                raise AssemblyError("destino JSR impar")
            if self.integrate:
                return (self._ext_first(EXT_OPCODES['LI16'], 7), target & 0xffff,
                        (opcode << 11) | (1 << 10) | (7 << 5))
            offset = target - (lc + 2)
            if offset < -512 or offset > 511:
                raise AssemblyError("desplazamiento JSR fuera de rango")
            return (opcode << 11) | (offset & 0x3ff)
        if mn == 'JSRR':
            if len(args) != 1:
                raise AssemblyError("JSRR requiere un registro")
            rb = register(args[0])
            return (opcode << 11) | (1 << 10) | (rb << 5)
        if mn == 'TRAP':
            if len(args) != 1:
                raise AssemblyError("TRAP requiere vector")
            vector = expression(args[0], self.symbols, lc)
            if vector < 0 or vector > 0x7ff:
                raise AssemblyError("vector TRAP fuera de rango")
            return (opcode << 11) | vector
        raise AssemblyError("codificacion no implementada: " + mn)

    def _encode_ext(self, mnemonic, args, lc, path, number):
        func = EXT_OPCODES[mnemonic]
        first = (OPCODES[mnemonic] << 11) | func
        if mnemonic == 'BR16':
            expected = 1
        elif mnemonic == 'ADDC':
            expected = 3
        elif mnemonic in ('LI16', 'MOVU', 'LDABS', 'STABS', 'ADDI16', 'SUBI16',
                          'ANDI16', 'ORI16', 'XORI16', 'CMP16', 'LEA16', 'ZEXT8', 'SEXT8'):
            expected = 2
        elif mnemonic == 'SHLV':
            expected = 3
        else:
            raise AssemblyError("codificacion EXT no implementada: " + mnemonic)
        if len(args) != expected:
            raise AssemblyError(f"{path}:{number}: {mnemonic} requiere {expected} operando(s)")

        if mnemonic == 'ADDC':
            rd = register(args[0])
            rs1 = register(args[1])
            rs2 = register(args[2])
            return (first | (rd << 8), rs1 | (rs2 << 3))

        if mnemonic == 'BR16':
            target = expression(args[0], self.symbols, lc)
            if target & 1:
                raise AssemblyError(f"{path}:{number}: destino BR16 impar")
            return (first, target & 0xffff)

        rd = register(args[0])
        first |= rd << 8
        if mnemonic in EXT_IMMEDIATE:
            value = expression(args[1], self.symbols, lc)
            if value < -32768 or value > 65535:
                raise AssemblyError(f"{path}:{number}: valor EXT fuera de rango: {value}")
            return (first, value & 0xffff)
        if mnemonic in ('ZEXT8', 'SEXT8'):
            return (first, (register(args[1]) << 13) & 0xffff)
        return (first, ((register(args[1]) << 13) | (register(args[2]) << 10)) & 0xffff)

    def _encode_alu_immediate(self, opcode, rd, mnemonic, value):
        if mnemonic in ('SHL','SHR','ASR'):
            if value < 0 or value > 15:
                raise AssemblyError("desplazamiento fuera de rango: " + str(value))
            imm = value
        elif mnemonic in ('AND','OR','XOR') and 0 <= value <= 127:
            imm = value
        else:
            imm = signed(value, 7)
        return (opcode << 11) | (rd << 8) | 1 | (imm << 1)

    def _encode_br(self, mnemonic, operands, lc, path=None, number=None):
        condition_codes = {
            "BR": 7, "BRP": 1, "BRZ": 2, "BRNZ": 6, "BRN": 4,
            "BRNP": 5, "BRNZP": 7, "BRZP": 3,
        }
        cond = condition_codes[mnemonic]
        args = split_operands(operands)
        if len(args) != 1:
            raise AssemblyError("BR requiere una etiqueta")
        target = expression(args[0], self.symbols, lc)
        if target & 1:
            raise AssemblyError("destino BR impar")
        if self.integrate:
            br16 = self._ext_first(EXT_OPCODES['BR16'])
            if cond == 7:
                return (br16, target & 0xffff)
            skip = (OPCODES['BR'] << 11) | ((cond ^ 7) << 8) | 4
            return (skip, br16, target & 0xffff)
        offset = target - (lc + 2)
        if offset < -128 or offset > 127:
            raise AssemblyError(
                "%s:%s: desplazamiento BR fuera de rango: lc=0x%04X destino=0x%04X offset=%d"
                % (path, number, lc, target, offset))
        return (OPCODES['BR'] << 11) | (cond << 8) | (offset & 0xff)

BR_MNEMONICS = {'BR','BRP','BRZ','BRNZ','BRN','BRNP','BRNZP','BRZP'}


def write_output(path, memory, origin, fmt):
    if not memory:
        raise AssemblyError("imagen vacia")
    addresses = sorted(memory)
    minimum = min(addresses)
    maximum = max(addresses)
    if minimum != origin:
        raise AssemblyError("la imagen comienza en una direccion distinta de .ORIG")
    data = bytearray([origin & 0xff, (origin >> 8) & 0xff])
    for address in range(origin, maximum + 1):
        data.append(memory.get(address, 0))
    if fmt == 'bin':
        Path(path).write_bytes(bytes(data))
    elif fmt == 'dec':
        Path(path).write_text(' '.join(str(byte) for byte in data) + '\n', encoding='ascii')
    else:
        Path(path).write_text(' '.join(f'{byte:02X}' for byte in data) + '\n', encoding='ascii')


def main(argv=None):
    parser = argparse.ArgumentParser(description='Ensamblador y enlazador de la ISA de 16 bits')
    parser.add_argument('sources', nargs='+', help='archivos .asm')
    parser.add_argument('-o', '--output', default='program.hex', help='archivo de salida')
    parser.add_argument('--format', choices=('hex','bin','dec'), default='hex')
    parser.add_argument('--peephole', action='store_true', help='fusiona MOV+SHL en LI16')
    parser.add_argument('--integrate', action='store_true',
                        help='resuelve .EXTERNAL buscando modulos en lib/ y los enlaza automaticamente')
    args = parser.parse_args(argv)
    assembler = Assembler(peephole=args.peephole, integrate=args.integrate)
    try:
        memory = assembler.assemble(args.sources)
        if not assembler.origins:
            raise AssemblyError("no se encontro .ORIG")
        origin = assembler.origins[0]
        write_output(args.output, memory, origin, args.format)
        for address, path, number in assembler.paddings:
            print(f"Alineacion: padding 0x00 agregado en 0x{address:04X} ({path}:{number})")
        print(f"Ensamblado: {args.output} ({len(memory)} bytes)")
        print(f"Origen: 0x{origin:04X}")
        return 0
    except (AssemblyError, OSError) as exc:
        print("Error:", exc, file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
