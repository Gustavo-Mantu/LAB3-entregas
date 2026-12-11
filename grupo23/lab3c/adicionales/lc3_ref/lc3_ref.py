#!/usr/bin/env python3
"""
LC-3 de referencia para el Lab 3c (Grupo 23).

Ensamblador de dos pasadas + enlazador con .EXTERNAL (mismas reglas que el
simulador web lc3.lgrum.xyz del Grupo 8) + simulador funcional con contador
de instrucciones y perfilado por modulo, por subrutina y por opcode.

Sirve para medir la LINEA BASE del benchmark en la LC-3 original, antes de
disenar la ISA nueva.

Uso:
    python lc3_ref.py run    <entrada.asm> <carpeta_lib> [--perfil salida.json]
    python lc3_ref.py mapa   <entrada.asm> <carpeta_lib>

Reglas de enlazado (las del simulador web):
  * .EXTERNAL MODULO-ETIQUETA importa ETIQUETA del archivo MODULO.
  * Los nombres de modulo no distinguen mayusculas. Dentro de un grupo se
    puede omitir el prefijo gN_ (TODEC-TODEC desde g27_x busca g27_todec).
  * El .ORIG de los modulos se ignora: cada modulo se ubica a continuacion
    del anterior, despues del programa de entrada.
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

# --------------------------------------------------------------------------
# Lexico
# --------------------------------------------------------------------------
OPCODES = {
    "ADD", "AND", "NOT", "JMP", "RET", "JSR", "JSRR", "LD", "LDI", "LDR",
    "LEA", "ST", "STI", "STR", "TRAP", "RTI",
    "GETC", "OUT", "PUTS", "IN", "PUTSP", "HALT",
}
TRAP_ALIAS = {"GETC": 0x20, "OUT": 0x21, "PUTS": 0x22, "IN": 0x23,
              "PUTSP": 0x24, "HALT": 0x25}
DIRECTIVES = {".ORIG", ".FILL", ".BLKW", ".STRINGZ", ".END", ".EXTERNAL"}
BR_RE = re.compile(r"^BR(N?Z?P?)$")
REG_RE = re.compile(r"^R([0-7])$")


class AsmError(Exception):
    pass


def is_opcode(tok):
    t = tok.upper()
    return t in OPCODES or t in DIRECTIVES or BR_RE.match(t) is not None


def strip_comment(line):
    """Quita el comentario (;) respetando las comillas de .STRINGZ."""
    out, in_str, esc = [], False, False
    for ch in line:
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == ";":
                break
            if ch == '"':
                in_str = True
            out.append(ch)
    return "".join(out)


def tokenize(line):
    """Separa por espacios y comas, dejando la cadena de .STRINGZ entera."""
    toks, i, n = [], 0, len(line)
    while i < n:
        ch = line[i]
        if ch in " \t,\r\n":
            i += 1
        elif ch == '"':
            j, esc = i + 1, False
            while j < n:
                if esc:
                    esc = False
                elif line[j] == "\\":
                    esc = True
                elif line[j] == '"':
                    break
                j += 1
            toks.append(line[i:j + 1])
            i = j + 1
        else:
            j = i
            while j < n and line[j] not in " \t,\r\n":
                j += 1
            toks.append(line[i:j])
            i = j
    return toks


def parse_number(tok):
    t = tok.strip()
    if t.startswith("#"):
        return int(t[1:], 10)
    if t[:1] in "xX" and len(t) > 1:
        body = t[1:]
        neg = body.startswith("-")
        v = int(body.lstrip("-"), 16)
        return -v if neg else v
    if t[:2].lower() == "0x":
        return int(t[2:], 16)
    if t[:1] in "bB" and len(t) > 1 and set(t[1:]) <= {"0", "1"}:
        return int(t[1:], 2)
    if re.fullmatch(r"-?\d+", t):
        return int(t, 10)
    raise ValueError(tok)


def unescape(s):
    body = s[1:-1]
    res, i = [], 0
    while i < len(body):
        c = body[i]
        if c == "\\" and i + 1 < len(body):
            nxt = body[i + 1]
            res.append({"n": "\n", "t": "\t", "r": "\r", "0": "\0",
                        '"': '"', "\\": "\\"}.get(nxt, nxt))
            i += 2
        else:
            res.append(c)
            i += 1
    return "".join(res)


# --------------------------------------------------------------------------
# Modulo (un archivo .asm)
# --------------------------------------------------------------------------
class Module:
    def __init__(self, key, path, is_entry=False):
        self.key = key              # nombre canonico en minusculas (g27_todec)
        self.path = path
        self.is_entry = is_entry
        self.group = None
        m = re.match(r"g(\d+)_", key)
        if m:
            self.group = int(m.group(1))
        self.items = []             # (lineno, label, op, args)
        self.labels = {}            # LABEL -> offset
        self.externals = []         # "MOD-LABEL" en mayusculas, tal cual
        self.size = 0
        self.orig = None
        self.base = None
        self.words = []
        self.src_line = []          # offset -> lineno
        self._parse()

    def _parse(self):
        with open(self.path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
        offset = 0
        pending = []
        for ln, raw in enumerate(lines, 1):
            toks = tokenize(strip_comment(raw))
            if not toks:
                continue
            label = None
            if not is_opcode(toks[0].rstrip(":")) or toks[0].endswith(":"):
                label = toks[0].rstrip(":").upper()
                toks = toks[1:]
            if label:
                pending.append(label)
            if not toks:
                continue
            op = toks[0].upper()
            args = toks[1:]
            if not is_opcode(op):
                raise AsmError(f"{self.path}:{ln}: instruccion desconocida '{toks[0]}'")
            if op == ".END":
                break
            if op == ".EXTERNAL":
                for a in args:
                    self.externals.append(a.upper())
                pending = []
                continue
            if op == ".ORIG":
                if self.orig is None:
                    self.orig = parse_number(args[0])
                for p in pending:
                    self.labels[p] = offset
                pending = []
                continue
            for p in pending:
                if p in self.labels:
                    raise AsmError(f"{self.path}:{ln}: etiqueta duplicada {p}")
                self.labels[p] = offset
            pending = []
            size = self._size_of(op, args, ln)
            self.items.append((ln, label, op, args, offset))
            offset += size
        for p in pending:
            self.labels[p] = offset
        self.size = offset

    def _size_of(self, op, args, ln):
        if op == ".BLKW":
            return parse_number(args[0])
        if op == ".STRINGZ":
            return sum(len(unescape(a)) + 1 for a in args)
        return 1

    def ext_target(self, name):
        """Separa MOD-LABEL."""
        mod, _, lab = name.partition("-")
        return mod.lower(), lab.upper()


# --------------------------------------------------------------------------
# Enlazador
# --------------------------------------------------------------------------
class Program:
    def __init__(self, entry_path, lib_dir, own_group=23):
        self.lib = {}
        for fn in sorted(os.listdir(lib_dir)) if lib_dir else []:
            if fn.lower().endswith(".asm"):
                key = fn[:-4].lower()
                if not re.match(r"g\d+_", key):
                    key = f"g{own_group}_{key}"   # modulo propio sin prefijo
                self.lib[key] = os.path.join(lib_dir, fn)
        self.entry = Module("entrada", entry_path, is_entry=True)
        self.modules = [self.entry]
        self.by_key = {"entrada": self.entry}
        self._collect(self.entry)
        self._place()
        self._assemble()

    def resolve_key(self, mod, ref):
        cands = [ref]
        if mod.group is not None and not re.match(r"g\d+_", ref):
            cands.append(f"g{mod.group}_{ref}")
        for c in cands:
            if c in self.lib or c in self.by_key:
                return c
        raise AsmError(f"{mod.path}: no se encuentra el modulo '{ref}'")

    def _collect(self, mod):
        for ext in mod.externals:
            ref, _ = mod.ext_target(ext)
            key = self.resolve_key(mod, ref)
            if key not in self.by_key:
                m = Module(key, self.lib[key])
                self.by_key[key] = m
                self.modules.append(m)
                self._collect(m)

    def _place(self):
        addr = self.entry.orig if self.entry.orig is not None else 0x3000
        for m in self.modules:
            m.base = addr
            addr += m.size
        self.end = addr

    def symbol(self, mod, name):
        u = name.upper()
        if u in mod.labels:
            return mod.base + mod.labels[u]
        if "-" in u and u in mod.externals:
            ref, lab = mod.ext_target(u)
            tgt = self.by_key[self.resolve_key(mod, ref)]
            if lab not in tgt.labels:
                raise AsmError(f"{mod.path}: '{lab}' no existe en {tgt.key}")
            return tgt.base + tgt.labels[lab]
        raise AsmError(f"{mod.path}: etiqueta no definida '{name}'")

    def value(self, mod, tok):
        u = tok.upper()
        if u in mod.labels or u in mod.externals:
            return self.symbol(mod, tok)
        try:
            return parse_number(tok)
        except ValueError:
            return self.symbol(mod, tok)

    def _assemble(self):
        self.memory = {}
        self.owner = {}        # addr -> (modulo, linea)
        for m in self.modules:
            for (ln, label, op, args, off) in m.items:
                addr = m.base + off
                try:
                    words = self._encode(m, addr, op, args)
                except (ValueError, IndexError) as e:
                    raise AsmError(f"{m.path}:{ln}: {op} {' '.join(args)} -> {e}")
                for k, w in enumerate(words):
                    self.memory[addr + k] = w & 0xFFFF
                    self.owner[addr + k] = (m.key, ln)

    # ---- codificacion LC-3 ----
    def _reg(self, t):
        m = REG_RE.match(t.upper())
        if not m:
            raise ValueError(f"registro invalido {t}")
        return int(m.group(1))

    def _imm(self, v, bits):
        lo, hi = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
        if not lo <= v <= hi:
            raise ValueError(f"inmediato {v} fuera de rango ({bits} bits)")
        return v & ((1 << bits) - 1)

    def _off(self, m, addr, tok, bits):
        u = tok.upper()
        if u not in m.labels and u not in m.externals:
            try:
                return self._imm(parse_number(tok), bits)   # desplazamiento literal
            except ValueError:
                pass
        return self._imm(self.symbol(m, tok) - (addr + 1), bits)

    def _encode(self, m, addr, op, a):
        if op == ".FILL":
            return [self.value(m, a[0])]
        if op == ".BLKW":
            n = parse_number(a[0])
            fill = self.value(m, a[1]) if len(a) > 1 else 0
            return [fill] * n
        if op == ".STRINGZ":
            out = []
            for s in a:
                out += [ord(c) for c in unescape(s)] + [0]
            return out
        if op in ("ADD", "AND"):
            base = 0x1000 if op == "ADD" else 0x5000
            dr, sr1 = self._reg(a[0]), self._reg(a[1])
            if REG_RE.match(a[2].upper()):
                return [base | dr << 9 | sr1 << 6 | self._reg(a[2])]
            return [base | dr << 9 | sr1 << 6 | 0x20 | self._imm(parse_number(a[2]), 5)]
        if op == "NOT":
            return [0x903F | self._reg(a[0]) << 9 | self._reg(a[1]) << 6]
        mbr = BR_RE.match(op)
        if mbr:
            f = mbr.group(1) or "NZP"
            nzp = (4 if "N" in f else 0) | (2 if "Z" in f else 0) | (1 if "P" in f else 0)
            return [nzp << 9 | self._off(m, addr, a[0], 9)]
        if op == "JMP":
            return [0xC000 | self._reg(a[0]) << 6]
        if op == "RET":
            return [0xC1C0]
        if op == "JSR":
            return [0x4800 | self._off(m, addr, a[0], 11)]
        if op == "JSRR":
            return [0x4000 | self._reg(a[0]) << 6]
        if op in ("LD", "LDI", "LEA", "ST", "STI"):
            code = {"LD": 0x2000, "LDI": 0xA000, "LEA": 0xE000,
                    "ST": 0x3000, "STI": 0xB000}[op]
            return [code | self._reg(a[0]) << 9 | self._off(m, addr, a[1], 9)]
        if op in ("LDR", "STR"):
            code = 0x6000 if op == "LDR" else 0x7000
            return [code | self._reg(a[0]) << 9 | self._reg(a[1]) << 6
                    | self._imm(parse_number(a[2]), 6)]
        if op == "TRAP":
            return [0xF000 | (parse_number(a[0]) & 0xFF)]
        if op in TRAP_ALIAS:
            return [0xF000 | TRAP_ALIAS[op]]
        if op == "RTI":
            return [0x8000]
        raise ValueError(f"opcode no soportado {op}")

    # ---- mapa de etiquetas para el perfil ----
    def label_map(self):
        """addr -> (modulo, etiqueta mas cercana anterior)."""
        marks = []
        for m in self.modules:
            for lab, off in m.labels.items():
                marks.append((m.base + off, m.key, lab))
        marks.sort()
        return marks


# --------------------------------------------------------------------------
# Simulador
# --------------------------------------------------------------------------
OPNAME = {0x1: "ADD", 0x5: "AND", 0x9: "NOT", 0x0: "BR", 0xC: "JMP/RET",
          0x4: "JSR/JSRR", 0x2: "LD", 0xA: "LDI", 0x6: "LDR", 0xE: "LEA",
          0x3: "ST", 0xB: "STI", 0x7: "STR", 0xF: "TRAP", 0x8: "RTI"}


def sext(v, bits):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v & (1 << (bits - 1)) else v


class CPU:
    """LC-3 (3.a edicion). Si se pasa el SO (os_prog), los TRAP ejecutan el
    codigo real del SO en modo supervisor, como el simulador web, y esas
    instrucciones tambien se cuentan. Sin SO, los TRAP se emulan (1 instr.)."""
    KBSR, KBDR, DSR, DDR, MCR = 0xFE00, 0xFE02, 0xFE04, 0xFE06, 0xFFFE

    def __init__(self, prog, os_prog=None, entrada_teclado="", max_steps=50_000_000):
        self.prog = prog
        self.mem = [0] * 0x10000
        if os_prog is not None:
            for a, w in os_prog.memory.items():
                self.mem[a] = w
        for a, w in prog.memory.items():
            self.mem[a] = w
        self.use_os = os_prog is not None
        self.R = [0] * 8
        self.R[6] = 0xFDFF                 # pila de usuario del simulador web
        self.saved_ssp = 0x3000            # pila del supervisor
        self.saved_usp = 0
        self.priv = 1                      # 1 = usuario, 0 = supervisor
        self.pc = prog.entry.orig if prog.entry.orig is not None else 0x3000
        self.cc = 2                        # Z
        self.out = []
        self.kbd = list(entrada_teclado)
        self.max_steps = max_steps
        self.count = 0
        self.count_os = 0
        self.hits = Counter()
        self.op_count = Counter()
        self.trap_count = Counter()
        self.halted = False

    # ---- memoria con dispositivos mapeados ----
    def rd(self, a):
        if a >= 0xFE00:
            if a == self.KBSR:
                if not self.kbd and getattr(self, "fin_sin_teclado", False):
                    self.halted = True          # guion de teclado terminado
                return 0x8000 if self.kbd else 0
            if a == self.KBDR:
                return ord(self.kbd.pop(0)) if self.kbd else 0
            if a == self.DSR:
                return 0x8000
            if a == self.MCR:
                return 0x0000 if self.halted else 0x8000
        return self.mem[a]

    def wr(self, a, v):
        if a >= 0xFE00:
            if a == self.DDR:
                self.out.append(chr(v & 0xFF))
                return
            if a == self.MCR:
                if not v & 0x8000:
                    self.halted = True
                return
        self.mem[a] = v & 0xFFFF

    def setcc(self, v):
        self.cc = 4 if v & 0x8000 else (2 if v == 0 else 1)

    def psr(self):
        return (self.priv << 15) | self.cc

    def run(self):
        mem, R = self.mem, self.R
        while not self.halted:
            if self.count >= self.max_steps:
                raise RuntimeError("limite de pasos alcanzado (posible lazo infinito)")
            pc = self.pc
            ir = mem[pc]
            self.hits[pc] += 1
            self.count += 1
            if not self.priv:
                self.count_os += 1
            self.pc = (pc + 1) & 0xFFFF
            op = ir >> 12
            self.op_count[OPNAME.get(op, "?")] += 1
            if op == 0x1 or op == 0x5:
                dr, sr1 = (ir >> 9) & 7, (ir >> 6) & 7
                b = sext(ir, 5) if ir & 0x20 else R[ir & 7]
                v = (R[sr1] + b) if op == 0x1 else (R[sr1] & (b & 0xFFFF))
                R[dr] = v & 0xFFFF
                self.setcc(R[dr])
            elif op == 0x9:
                dr = (ir >> 9) & 7
                R[dr] = (~R[(ir >> 6) & 7]) & 0xFFFF
                self.setcc(R[dr])
            elif op == 0x0:
                if (ir >> 9) & self.cc:
                    self.pc = (self.pc + sext(ir, 9)) & 0xFFFF
            elif op == 0xC:
                self.pc = R[(ir >> 6) & 7]
            elif op == 0x4:
                tmp = self.pc
                self.pc = (self.pc + sext(ir, 11)) & 0xFFFF if ir & 0x800 else R[(ir >> 6) & 7]
                R[7] = tmp
            elif op == 0x2:
                dr = (ir >> 9) & 7
                R[dr] = self.rd((self.pc + sext(ir, 9)) & 0xFFFF)
                self.setcc(R[dr])
            elif op == 0xA:
                dr = (ir >> 9) & 7
                R[dr] = self.rd(self.rd((self.pc + sext(ir, 9)) & 0xFFFF))
                self.setcc(R[dr])
            elif op == 0x6:
                dr = (ir >> 9) & 7
                R[dr] = self.rd((R[(ir >> 6) & 7] + sext(ir, 6)) & 0xFFFF)
                self.setcc(R[dr])
            elif op == 0xE:                       # LEA no toca CC (3.a ed.)
                R[(ir >> 9) & 7] = (self.pc + sext(ir, 9)) & 0xFFFF
            elif op == 0x3:
                self.wr((self.pc + sext(ir, 9)) & 0xFFFF, R[(ir >> 9) & 7])
            elif op == 0xB:
                self.wr(self.rd((self.pc + sext(ir, 9)) & 0xFFFF), R[(ir >> 9) & 7])
            elif op == 0x7:
                self.wr((R[(ir >> 6) & 7] + sext(ir, 6)) & 0xFFFF, R[(ir >> 9) & 7])
            elif op == 0xF:
                vec = ir & 0xFF
                self.trap_count[vec] += 1
                if self.use_os:
                    self.enter_supervisor(mem[vec])
                else:
                    self.trap_emulado(vec)
            elif op == 0x8:
                if self.priv:
                    raise RuntimeError(f"RTI en modo usuario en x{pc:04X}")
                self.pc = mem[R[6]]
                p = mem[(R[6] + 1) & 0xFFFF]
                R[6] = (R[6] + 2) & 0xFFFF
                self.priv, self.cc = p >> 15, p & 7
                if self.priv:
                    self.saved_ssp = R[6]
                    R[6] = self.saved_usp
            else:
                raise RuntimeError(f"instruccion no soportada x{ir:04X} en x{pc:04X}")

    def enter_supervisor(self, target):
        R = self.R
        old = self.psr()
        if self.priv:
            self.saved_usp = R[6]
            R[6] = self.saved_ssp
        self.priv = 0
        R[6] = (R[6] - 1) & 0xFFFF
        self.mem[R[6]] = old
        R[6] = (R[6] - 1) & 0xFFFF
        self.mem[R[6]] = self.pc
        self.pc = target

    def trap_emulado(self, vec):
        R = self.R
        R[7] = self.pc
        if vec == 0x20:
            R[0] = ord(self.kbd.pop(0)) if self.kbd else 0
        elif vec == 0x21:
            self.out.append(chr(R[0] & 0xFF))
        elif vec == 0x22:
            a = R[0]
            while self.mem[a]:
                self.out.append(chr(self.mem[a] & 0xFF))
                a += 1
        elif vec == 0x23:
            R[0] = ord(self.kbd.pop(0)) if self.kbd else 0
            self.out.append(chr(R[0]))
        elif vec == 0x24:
            a = R[0]
            while self.mem[a]:
                w = self.mem[a]
                self.out.append(chr(w & 0xFF))
                if w >> 8:
                    self.out.append(chr(w >> 8))
                a += 1
        elif vec == 0x25:
            self.out.append("\nHALT\n")
            self.halted = True
        else:
            raise RuntimeError(f"TRAP x{vec:02X} no soportado")


# --------------------------------------------------------------------------
# Perfil
# --------------------------------------------------------------------------
def profile(prog, cpu):
    marks = prog.label_map()
    import bisect
    keys = [m[0] for m in marks]
    by_module, by_label = Counter(), Counter()
    for addr, n in cpu.hits.items():
        i = bisect.bisect_right(keys, addr) - 1
        mod, lab = (marks[i][1], marks[i][2]) if i >= 0 else ("?", "?")
        owner = prog.owner.get(addr, ("?", 0))[0]
        by_module[owner] += n
        by_label[f"{owner}:{lab}"] += n
    return by_module, by_label


def main(argv):
    if len(argv) < 4 or argv[1] not in ("run", "mapa"):
        print(__doc__)
        return 2
    prog = Program(argv[2], argv[3])
    words = prog.end - prog.entry.base
    if argv[1] == "mapa":
        for m in prog.modules:
            print(f"x{m.base:04X}-x{m.base + m.size - 1:04X} {m.size:5d}  {m.key}")
        print(f"TOTAL {words} palabras  x{prog.entry.base:04X}-x{prog.end - 1:04X}")
        return 0
    os_prog = None
    if "--sin-so" not in argv:
        os_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lc3os.asm")
        os_prog = Program(os_path, None)
    cpu = CPU(prog, os_prog)
    cpu.run()
    print("".join(cpu.out))
    print("=" * 60)
    print(f"Instrucciones ejecutadas: {cpu.count}  (programa {cpu.count - cpu.count_os}, SO {cpu.count_os})")
    print(f"Memoria: {words} palabras  x{prog.entry.base:04X}-x{prog.end - 1:04X}")
    print("TRAPs:", {f"x{k:02X}": v for k, v in sorted(cpu.trap_count.items())})
    by_mod, by_lab = profile(prog, cpu)
    print("\nPor opcode:")
    for k, v in cpu.op_count.most_common():
        print(f"  {k:9s} {v:9d} {100 * v / cpu.count:6.2f} %")
    print("\nPor modulo:")
    for k, v in by_mod.most_common():
        print(f"  {k:40s} {v:9d} {100 * v / cpu.count:6.2f} %")
    if "--perfil" in argv:
        out = argv[argv.index("--perfil") + 1]
        with open(out, "w", encoding="utf-8") as fh:
            json.dump({
                "instrucciones": cpu.count,
                "instrucciones_so": cpu.count_os,
                "palabras": words,
                "por_opcode": dict(cpu.op_count),
                "por_modulo": dict(by_mod),
                "por_etiqueta": dict(by_lab.most_common()),
                "hits": {f"x{a:04X}": n for a, n in sorted(cpu.hits.items())},
                "salida": "".join(cpu.out),
            }, fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
