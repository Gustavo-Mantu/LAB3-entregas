# -*- coding: utf-8 -*-
"""
isa_lc3.py - LC-3 original (modo "clasico" del ensamblador).

Se usa SOLO como referencia: permite ensamblar y simular el benchmark de la
catedra tal como esta escrito para la LC-3 (memoria de palabras) y comparar su
salida con la del port a la ISA-NZP (ver ref_lc3.py).
"""
MAGIC = b"LC3C"
OPC = {"BR": 0, "ADD": 1, "LD": 2, "ST": 3, "JSR": 4, "AND": 5, "LDR": 6,
       "STR": 7, "RTI": 8, "NOT": 9, "LDI": 10, "STI": 11, "JMP": 12,
       "LEA": 14, "TRAP": 15}
MNEMONICOS = {"ADD", "AND", "NOT", "BR", "JMP", "RET", "JSR", "JSRR", "LD",
              "LDI", "LDR", "LEA", "ST", "STI", "STR", "RTI", "TRAP", "NOP"}
TRAPS = {"GETC": 0x20, "OUT": 0x21, "PUTS": 0x22, "IN": 0x23,
         "PUTSP": 0x24, "HALT": 0x25}
TRAPS_INV = {v: k for k, v in TRAPS.items()}


def _r(n, v, lo, hi):
    if not lo <= v <= hi:
        raise ValueError(f"{n} = {v} fuera de rango ({lo}..{hi})")
    return v


def codificar(mn, dr=0, sr1=0, sr2=0, imm=None, off=0, nzp=0, vect=0, **_):
    mn = mn.upper()
    if mn == "RET":
        return (12 << 12) | (7 << 6)
    if mn == "JSRR":
        return (4 << 12) | (sr1 << 6)
    op = OPC[mn] << 12
    if mn in ("ADD", "AND"):
        w = op | (dr << 9) | (sr1 << 6)
        if imm is not None:
            return w | 0x20 | (_r("imm5", imm, -16, 15) & 0x1F)
        return w | sr2
    if mn == "NOT":
        return op | (dr << 9) | (sr1 << 6) | 0x3F
    if mn == "BR":
        return op | (nzp << 9) | (_r("PCoffset9", off, -256, 255) & 0x1FF)
    if mn == "JMP":
        return op | (sr1 << 6)
    if mn == "JSRR":
        return (4 << 12) | (sr1 << 6)
    if mn == "JSR":
        return op | 0x800 | (_r("PCoffset11", off, -1024, 1023) & 0x7FF)
    if mn in ("LD", "ST", "LDI", "STI", "LEA"):
        return op | (dr << 9) | (_r("PCoffset9", off, -256, 255) & 0x1FF)
    if mn in ("LDR", "STR"):
        return op | (dr << 9) | (sr1 << 6) | (_r("offset6", off, -32, 31) & 0x3F)
    if mn == "RTI":
        return op
    if mn == "TRAP":
        return op | _r("trapvect8", vect, 0, 255)
    raise ValueError(f"instruccion desconocida: {mn}")


def sext(v, b):
    v &= (1 << b) - 1
    return v - (1 << b) if v & (1 << (b - 1)) else v


def decodificar(w):
    """-> (mnemonico, dict de campos)"""
    op, dr, sr1 = w >> 12, (w >> 9) & 7, (w >> 6) & 7
    if op in (1, 5):
        mn = "ADD" if op == 1 else "AND"
        if w & 0x20:
            return mn, dict(dr=dr, sr1=sr1, imm=sext(w, 5))
        return mn, dict(dr=dr, sr1=sr1, sr2=w & 7)
    if op == 9:
        return "NOT", dict(dr=dr, sr1=sr1)
    if op == 0:
        return "BR", dict(nzp=dr, off=sext(w, 9))
    if op == 12:
        return "JMP", dict(sr1=sr1)
    if op == 4:
        if w & 0x800:
            return "JSR", dict(off=sext(w, 11))
        return "JSRR", dict(sr1=sr1)
    if op in (2, 3, 10, 11, 14):
        mn = {2: "LD", 3: "ST", 10: "LDI", 11: "STI", 14: "LEA"}[op]
        return mn, dict(dr=dr, off=sext(w, 9))
    if op in (6, 7):
        return ("LDR" if op == 6 else "STR"), dict(dr=dr, sr1=sr1, off=sext(w, 6))
    if op == 15:
        return "TRAP", dict(vect=w & 0xFF)
    if op == 8:
        return "RTI", {}
    return "???", {}


def desensamblar(w, pc=None):
    mn, c = decodificar(w & 0xFFFF)
    if mn in ("ADD", "AND"):
        return (f"{mn} R{c['dr']}, R{c['sr1']}, #{c['imm']}" if "imm" in c
                else f"{mn} R{c['dr']}, R{c['sr1']}, R{c['sr2']}")
    if mn == "NOT":
        return f"NOT R{c['dr']}, R{c['sr1']}"
    if mn == "BR":
        l = ("n" if c["nzp"] & 4 else "") + ("z" if c["nzp"] & 2 else "") + \
            ("p" if c["nzp"] & 1 else "")
        return f"BR{l} #{c['off']}"
    if mn == "JMP":
        return "RET" if c["sr1"] == 7 else f"JMP R{c['sr1']}"
    if mn == "JSRR":
        return f"JSRR R{c['sr1']}"
    if mn == "JSR":
        return f"JSR #{c['off']}"
    if mn in ("LD", "ST", "LDI", "STI", "LEA"):
        return f"{mn} R{c['dr']}, #{c['off']}"
    if mn in ("LDR", "STR"):
        return f"{mn} R{c['dr']}, R{c['sr1']}, #{c['off']}"
    if mn == "TRAP":
        return TRAPS_INV.get(c["vect"], f"TRAP x{c['vect']:02X}")
    return mn
