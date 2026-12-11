#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fuzz_interactivo.py - Prueba diferencial del menu interactivo: le da la MISMA
entrada de teclado aleatoria a la LC-3 de referencia (original_lc3/) y al port
NZP definitivo (benchmark/) y compara toda la salida.

    python fuzz_interactivo.py [N_casos] [semilla]

Con un tercer argumento (carpeta de otro port NZP con su main_interactivo.asm):

    python fuzz_interactivo.py 200 1 verificacion/port_fiel
    python fuzz_interactivo.py 200 1 variantes/B_seno_muldiv_sumover

compara, con la misma entrada aleatoria, esa carpeta contra benchmark/ (la
entrega definitiva): la salida tiene que ser IDENTICA en todos los casos.
Sin tercer argumento, benchmark/ se compara contra la LC-3 de referencia; ahi
solo difieren los angulos fuera de dominio de g22 (ver README, seccion 5).
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))  # raíz: ensamblador, simulador, isa
import os
import random
import sys

import ensamblador
import ref_lc3
from simulador import SimuladorLC3Exp

AQUI = os.path.dirname(os.path.abspath(__file__))      # carpeta verificacion/
RAIZ = os.path.dirname(AQUI)                            # raíz de la entrega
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
    binario = a.ensamblar_archivos([os.path.join(RAIZ, "benchmark", "main_interactivo.asm")])
    variante = None
    if len(sys.argv) > 3:
        av = ensamblador.Ensamblador("nuevo")
        ruta_v = os.path.join(os.path.abspath(sys.argv[3]), "main_interactivo.asm")
        variante = av.ensamblar_archivos([ruta_v])
    malos = 0
    ops = 0
    for k in range(n):
        ent = generar(rnd)
        r = ref_lc3.simular(list(mem0), org_r, ent, 3_000_000)
        sim = SimuladorLC3Exp(entrada=ent, eco=False, max_instrucciones=3_000_000)
        sim.cargar_bytes(binario)
        sim.run()
        so = "".join(sim.salida)
        if variante is not None:
            sv = SimuladorLC3Exp(entrada=ent, eco=False, max_instrucciones=3_000_000)
            sv.cargar_bytes(variante)
            sv.run()
            if "".join(sv.salida) != so or sv.motivo != sim.motivo:
                malos += 1
                print(f"--- CASO {k}: benchmark/ difiere de {os.path.basename(os.path.abspath(sys.argv[3]))}  entrada={ent!r}")
                print(f"    benchmark/: {sim.motivo} {sim.error}   otro: {sv.motivo} {sv.error}")
                if malos >= 6:
                    break
            else:
                ops += 1
            continue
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
    quien = "benchmark/ == " + os.path.basename(os.path.abspath(sys.argv[3])) if variante is not None else "benchmark/ == LC-3"
    print(f"\n{ops}/{n if malos < 6 else k + 1} casos identicos ({quien})" + ("  OK" if malos == 0 else ""))
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
