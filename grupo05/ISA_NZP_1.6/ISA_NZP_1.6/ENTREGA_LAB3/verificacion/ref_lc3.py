#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ref_lc3.py - Simulador de REFERENCIA de la LC-3 original (memoria de palabras).

Ensambla el benchmark de la catedra con el modo "clasico" del ensamblador y lo
ejecuta. Sirve para obtener la salida esperada y comparar contra la del port a
la ISA-NZP.

    python ref_lc3.py principal.asm [--entrada "texto"] [--max N]
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))  # raíz: ensamblador, simulador, isa
import argparse
import os
import sys
from collections import Counter, deque

import ensamblador
import isa_lc3


def cargar(ruta_asm):
    a = ensamblador.Ensamblador("clasico")
    a.ensamblar_archivos([ruta_asm])
    datos = a.a_binario()[4:]
    origen = (datos[0] << 8) | datos[1]
    mem = [0] * 65536
    cuerpo = datos[2:]
    for i in range(0, len(cuerpo) - 1, 2):
        mem[origen + i // 2] = (cuerpo[i] << 8) | cuerpo[i + 1]
    return a, mem, origen


def taint_inicial(asm):
    """Palabras con direcciones (.FILL con simbolos) y palabras de cadenas."""
    tm, cad = set(), set()
    for it in asm.items:
        l = it.linea
        if it.tipo == ".FILL":
            try:
                _, usa = asm._evaluar(l.resto)
            except Exception:
                usa = False
            if usa:
                tm.add(it.addr // 2)
        elif it.tipo == ".STRINGZ":
            for k in range(it.size // 2):
                cad.add(it.addr // 2 + k)
    return {"tm": tm, "cad": cad, "sitios": {}}


def _rep(t, pc, tipo):
    t["sitios"].setdefault((pc & 0xFFFF, tipo), 0)
    t["sitios"][(pc & 0xFFFF, tipo)] += 1


def _taint(t, tr, mem, R, pc, mn, c):
    """Propaga 'este valor es una direccion' y registra donde se mezcla con enteros
    (esos sitios cambian al pasar de palabras a bytes). Se llama ANTES de ejecutar."""
    tm, cad = t["tm"], t["cad"]
    if mn in ("ADD", "AND"):
        a = tr[c["sr1"]]
        b = (not "imm" in c) and tr[c["sr2"]]
        if mn == "ADD" and c.get("imm") == 0:
            tr[c["dr"]] = a                         # MOV: no cambia nada
        elif mn == "ADD":
            if a and b:
                _rep(t, pc, "ADD ptr+ptr (diferencia/suma de direcciones)")
                tr[c["dr"]] = False
            elif a or b:
                _rep(t, pc, "ADD ptr+entero (desplazamiento)")
                tr[c["dr"]] = True
            else:
                tr[c["dr"]] = False
        else:
            if (a or b) and c.get("imm") != 0:
                _rep(t, pc, "AND sobre direccion")
            tr[c["dr"]] = False
    elif mn == "NOT":
        if tr[c["sr1"]]:
            _rep(t, pc, "NOT sobre direccion (comparacion de punteros?)")
        tr[c["dr"]] = tr[c["sr1"]]
    elif mn == "LEA":
        tr[c["dr"]] = True
    elif mn in ("LD", "LDR", "LDI"):
        if mn == "LD":
            ad = (pc + 1 + c["off"]) & 0xFFFF
        elif mn == "LDR":
            ad = (R[c["sr1"]] + c["off"]) & 0xFFFF
            if not tr[c["sr1"]]:
                _rep(t, pc, "LDR con base que NO es direccion conocida")
        else:
            ad = mem[(pc + 1 + c["off"]) & 0xFFFF]
        if ad in cad:
            _rep(t, pc, "LECTURA DE CADENA COMO PALABRA (.STRINGZ)")
        tr[c["dr"]] = ad in tm
    elif mn in ("ST", "STR", "STI"):
        if mn == "ST":
            ad = (pc + 1 + c["off"]) & 0xFFFF
        elif mn == "STR":
            ad = (R[c["sr1"]] + c["off"]) & 0xFFFF
            if not tr[c["sr1"]]:
                _rep(t, pc, "STR con base que NO es direccion conocida")
        else:
            ad = mem[(pc + 1 + c["off"]) & 0xFFFF]
        if tr[c["dr"]]:
            tm.add(ad)
        else:
            tm.discard(ad)
        cad.discard(ad)
    elif mn == "TRAP":
        pass


def simular(mem, origen, entrada="", maximo=50_000_000, taint=None, regs=None, retorno=None):
    """taint: None o un dict {'tm': set(palabras con direcciones),
    'cad': set(palabras de cadenas), 'sitios': {}} para el analisis de punteros."""
    R = [0] * 8
    tr = [False] * 8
    tr[6] = True                     # la pila es una direccion
    R[6] = 0xFE00
    pc = origen
    if regs:
        for k, v in regs.items():
            R[k] = v & 0xFFFF
    n = z = p = 0
    z = 1
    out, cnt, hist = [], 0, Counter()
    ent = deque(entrada)
    sext = isa_lc3.sext

    def cc(v):
        nonlocal n, z, p
        v &= 0xFFFF
        n, z, p = int(bool(v & 0x8000)), int(v == 0), int(v != 0 and not v & 0x8000)

    motivo = "limite"
    while cnt < maximo:
        if retorno is not None and pc == retorno:
            motivo = "RETORNO"
            break
        w = mem[pc]
        pc = (pc + 1) & 0xFFFF
        cnt += 1
        mn, c = isa_lc3.decodificar(w)
        hist[mn] += 1
        if taint is not None:
            _taint(taint, tr, mem, R, pc - 1, mn, c)
        if mn in ("ADD", "AND"):
            b = (c["imm"] & 0xFFFF) if "imm" in c else R[c["sr2"]]
            R[c["dr"]] = ((R[c["sr1"]] + b) if mn == "ADD" else (R[c["sr1"]] & b)) & 0xFFFF
            cc(R[c["dr"]])
        elif mn == "NOT":
            R[c["dr"]] = ~R[c["sr1"]] & 0xFFFF
            cc(R[c["dr"]])
        elif mn == "BR":
            if (c["nzp"] & 4 and n) or (c["nzp"] & 2 and z) or (c["nzp"] & 1 and p):
                pc = (pc + c["off"]) & 0xFFFF
        elif mn == "JMP":
            pc = R[c["sr1"]]
        elif mn == "JSR":
            R[7] = pc
            pc = (pc + c["off"]) & 0xFFFF
        elif mn == "JSRR":
            t = R[c["sr1"]]
            R[7] = pc
            pc = t
        elif mn == "LD":
            R[c["dr"]] = mem[(pc + c["off"]) & 0xFFFF]
            cc(R[c["dr"]])
        elif mn == "LDI":
            R[c["dr"]] = mem[mem[(pc + c["off"]) & 0xFFFF]]
            cc(R[c["dr"]])
        elif mn == "LDR":
            R[c["dr"]] = mem[(R[c["sr1"]] + c["off"]) & 0xFFFF]
            cc(R[c["dr"]])
        elif mn == "LEA":
            R[c["dr"]] = (pc + c["off"]) & 0xFFFF
        elif mn == "ST":
            mem[(pc + c["off"]) & 0xFFFF] = R[c["dr"]]
        elif mn == "STI":
            mem[mem[(pc + c["off"]) & 0xFFFF]] = R[c["dr"]]
        elif mn == "STR":
            mem[(R[c["sr1"]] + c["off"]) & 0xFFFF] = R[c["dr"]]
        elif mn == "TRAP":
            v = c["vect"]
            R[7] = pc
            if v == 0x25:
                motivo = "HALT"
                break
            elif v == 0x21:
                out.append(chr(R[0] & 0xFF))
            elif v == 0x22:
                a = R[0]
                while mem[a]:
                    out.append(chr(mem[a] & 0xFF))
                    a += 1
            elif v == 0x20:
                if not ent:
                    motivo = "sin entrada (GETC)"
                    break
                R[0] = ord(ent.popleft()) & 0xFF
            elif v == 0x23:
                out.append("Input a character> ")
                if not ent:
                    motivo = "sin entrada (IN)"
                    break
                ch = ent.popleft()
                R[0] = ord(ch) & 0xFF
                out.append(ch)
            else:
                motivo = f"TRAP x{v:02X} no soportado"
                break
        else:
            motivo = f"instruccion invalida {w:04X} en x{(pc-1) & 0xFFFF:04X}"
            break
    return dict(salida="".join(out), instrucciones=cnt, motivo=motivo,
                hist=hist, R=R)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("asm")
    ap.add_argument("--entrada", default="")
    ap.add_argument("--max", type=int, default=50_000_000)
    ap.add_argument("--solo-salida", action="store_true")
    ap.add_argument("--taint", metavar="ARCHIVO",
                    help="escribe el analisis de punteros en ARCHIVO")
    a = ap.parse_args(argv)
    asm, mem, origen = cargar(a.asm)
    t = taint_inicial(asm) if a.taint else None
    r = simular(mem, origen, a.entrada.encode().decode("unicode_escape"), a.max, t)
    if t is not None:
        por_lin = {it.addr // 2: it for it in asm.items}
        filas = []
        for (pc, tipo), n in t["sitios"].items():
            it = por_lin.get(pc)
            ref = f"{os.path.basename(it.linea.archivo)}:{it.linea.nro}" if it else f"x{pc:04X}"
            txt = it.linea.crudo.strip() if it else ""
            filas.append((ref, tipo, n, txt))
        filas.sort(key=lambda f: (f[0].split(":")[0], int(f[0].split(":")[1]) if ":" in f[0] else 0))
        with open(a.taint, "w", encoding="utf-8") as f:
            for ref, tipo, n, txt in filas:
                f.write(f"{ref:44s} x{n:<7d} {tipo:55s} | {txt}\n")
    sys.stdout.write(r["salida"])
    if not a.solo_salida:
        print(f"\n[ref LC-3] motivo={r['motivo']}  instrucciones={r['instrucciones']}"
              f"  palabras={len(asm.codigo)//2}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
