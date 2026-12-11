#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probar.py - Ensambla el benchmark en ISA-NZP, lo simula y compara su salida con
la de la LC-3 de referencia (referencia/salida_esperada_lc3.txt).

    python probar.py [benchmark/main_grupo27.asm] [--traza] [--perfil]
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))  # raíz: ensamblador, simulador, isa
import argparse
import difflib
import os
import sys

import ensamblador
import isa
from simulador import SimuladorLC3Exp

AQUI = os.path.dirname(os.path.abspath(__file__))      # carpeta verificacion/
RAIZ = os.path.dirname(AQUI)                            # raíz de la entrega


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("asm", nargs="?", default=os.path.join(RAIZ, "benchmark", "main_grupo27.asm"))
    ap.add_argument("--esperada", default=os.path.join(AQUI, "referencia", "salida_esperada_lc3.txt"))
    ap.add_argument("--entrada", default="")
    ap.add_argument("--max", type=int, default=20_000_000)
    ap.add_argument("--perfil", action="store_true")
    ap.add_argument("--salida", action="store_true", help="mostrar la salida completa")
    ap.add_argument("--bin", help="guardar el binario ensamblado")
    a = ap.parse_args(argv)

    asm = ensamblador.Ensamblador("nuevo")
    try:
        binario = asm.ensamblar_archivos([a.asm])
    except ensamblador.ErrorEnsamblador as e:
        print("\n".join(e.errores[:40]))
        print(f"\nERROR DE ENSAMBLADO ({len(e.errores)})")
        return 2
    if a.bin:
        open(a.bin, "wb").write(binario)
    sim = SimuladorLC3Exp(entrada=a.entrada.encode().decode("unicode_escape"),
                          eco=False, max_instrucciones=a.max)
    sim.cargar_bytes(binario)
    if a.perfil:
        sim.perfilar = True
        sim.simbolos = sorted((ad, n) for n, ad in asm.todos_simbolos)
    from collections import deque
    ultimos = deque(maxlen=14)
    por_addr = {it.addr: it for it in asm.items}
    try:
        while sim.corriendo:
            if sim.instrucciones >= sim.max_instrucciones:
                sim.motivo = "EXCEPCION"
                sim.error = f"limite de {sim.max_instrucciones} instrucciones"
                break
            ultimos.append((sim.pc, tuple(sim.registros)))
            sim.step()
    except Exception as e:                      # ErrorSimulador
        sim.error = f"{e}  [PC=x{sim.pc:04X}]"
        sim.corriendo = False
        sim.motivo = "EXCEPCION"
    if sim.motivo == "EXCEPCION":
        print("--- ultimas instrucciones antes del error ---")
        for pc, R in ultimos:
            it = por_addr.get(pc)
            donde = f"{os.path.basename(it.linea.archivo)}:{it.linea.nro}" if it else "?"
            txt = it.linea.crudo.strip()[:60] if it else ""
            print(f"x{pc:04X} {donde:34s} {txt:60s} R0-7=" + " ".join(f"{v:04X}" for v in R))
    salida = "".join(sim.salida)
    if a.salida:
        print(salida)
    esperada = open(a.esperada, encoding="utf-8").read()
    ok = salida.strip() == esperada.strip()
    print(sim.reporte(perfil=a.perfil))
    print(f"\nPalabras de la imagen: {len(asm.codigo) // 2}")
    if ok:
        print("\n>>> SALIDA IDENTICA A LA REFERENCIA LC-3 <<<")
        return 0
    print("\n>>> LA SALIDA DIFIERE DE LA REFERENCIA <<<")
    d = difflib.unified_diff(esperada.splitlines(), salida.splitlines(),
                             "esperada(LC-3)", "obtenida(NZP)", lineterm="", n=1)
    for i, l in enumerate(d):
        if i > 60:
            print("...")
            break
        print(l)
    return 1


if __name__ == "__main__":
    sys.exit(main())
