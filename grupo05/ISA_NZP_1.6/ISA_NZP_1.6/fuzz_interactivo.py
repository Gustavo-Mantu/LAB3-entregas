#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fuzz_interactivo.py - Prueba diferencial del menu interactivo: le da la MISMA
entrada de teclado aleatoria a la LC-3 de referencia (original_lc3/) y al port
NZP (nzp/) y compara toda la salida.

    python fuzz_interactivo.py [N_casos] [semilla]
"""
import os
import random
import sys

import ensamblador
import ref_lc3
from simulador import SimuladorLC3Exp

AQUI = os.path.dirname(os.path.abspath(__file__))
TECLAS = "0123456789abcdABCD"
NUMS = ["0", "1", "5", "-3", "+7", "13.828125", "-7.23828125", "0.5", "2.0", "4.35698",
        "100", "1342", "-1078", "3.14159", "99999", "12.", ".5", "abc", "1.2.3", "--1",
        "1.0000000001", "32767", "-32768", "6.3671875", "0.25", "300",
        "0.001", "255", "1000", "-5", "0.9", "7.5", "1.9999", "3.5", "-0.5", "127.99", "-128", "8", "64", "48", "18",
        "16", "38", "0.75", "1.5708", "6.2832", "-1.5", "90", "180", "-45", "2.718", "10", "20000", "-20000", "65535", "0.0001"]


def generar(rnd):
    s = []
    for _ in range(rnd.randint(2, 7)):
        s.append(rnd.choice(TECLAS))                 # opcion de menu
        for _ in range(rnd.randint(0, 3)):           # operandos / submenu
            r = rnd.random()
            if r < 0.55:
                s.append(rnd.choice(NUMS) + "\n")
            elif r < 0.8:
                s.append(rnd.choice(TECLAS))
            else:
                s.append(rnd.choice(["\n", " ", "x", "q"]))
        s.append(rnd.choice([" ", "\n", "k"]))       # PAUSE
    return "".join(s)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    rnd = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    asm_r, mem0, org_r = ref_lc3.cargar(os.path.join(AQUI, "original_lc3", "main_interactivo.asm"))
    a = ensamblador.Ensamblador("nuevo")
    binario = a.ensamblar_archivos([os.path.join(AQUI, "nzp", "main_interactivo.asm")])
    malos = 0
    ops = 0
    for k in range(n):
        ent = generar(rnd)
        r = ref_lc3.simular(list(mem0), org_r, ent, 3_000_000)
        sim = SimuladorLC3Exp(entrada=ent, eco=False, max_instrucciones=3_000_000)
        sim.cargar_bytes(binario)
        sim.run()
        so = "".join(sim.salida)
        fin_ent = "entrada" in (sim.error or "")
        ref_fin_ent = "sin entrada" in r["motivo"]
        ok = (so == r["salida"]) and (fin_ent == ref_fin_ent)
        if not ok:
            malos += 1
            print(f"--- CASO {k} DIFIERE  entrada={ent!r}")
            print(f"    ref : {r['motivo']}  nzp: {sim.motivo} {sim.error}")
            ls, ln = r["salida"].splitlines(), so.splitlines()
            for i in range(max(len(ls), len(ln))):
                x = ls[i] if i < len(ls) else "<fin>"
                y = ln[i] if i < len(ln) else "<fin>"
                if x != y:
                    print(f"    linea {i}: ref={x!r}\n             nzp={y!r}")
                    break
            if malos >= 6:
                break
        else:
            ops += 1
    print(f"\n{ops}/{n if malos < 6 else k + 1} casos identicos" + ("  OK" if malos == 0 else ""))
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
