#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
prueba_modulo.py - Prueba diferencial de UNA subrutina: la misma entrada en la
LC-3 de referencia (original_lc3/lib) y en el port NZP (benchmark/lib); compara los
registros de salida.

    python prueba_modulo.py g22_Tabla_SIN_y_COS SENO_TABLA --r0 -32768:32767 [--r1 a:b:paso] [--cmp 0,1]
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))  # raíz: ensamblador, simulador, isa
import argparse
import os
import sys
import tempfile

import ensamblador
import ref_lc3
from simulador import SimuladorLC3Exp

AQUI = os.path.dirname(os.path.abspath(__file__))      # carpeta verificacion/
RAIZ = os.path.dirname(AQUI)                            # raíz de la entrega


def rango(txt):
    if txt is None:
        return [0]
    out = []
    for parte in txt.split(","):
        p = parte.split(":")
        if len(p) == 1:
            out.append(int(p[0], 0))
        else:
            a, b = int(p[0], 0), int(p[1], 0)
            st = int(p[2], 0) if len(p) > 2 else 1
            out.extend(range(a, b + 1, st))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archivo", help="nombre del modulo sin .asm, p.ej. g22_Tabla_SIN_y_COS")
    ap.add_argument("etiqueta")
    for r in ("r0", "r1", "r2", "r3"):
        ap.add_argument("--" + r)
    ap.add_argument("--cmp", default="0", help="registros a comparar, p.ej. 0,1")
    ap.add_argument("--max-mostrar", type=int, default=8)
    ap.add_argument("--completa", action="store_true", help="cargar TODA la imagen del benchmark (memoria vecina real)")
    a = ap.parse_args()
    cmp_regs = [int(x) for x in a.cmp.split(",")]
    ent = {k: rango(getattr(a, k)) for k in ("r0", "r1", "r2", "r3")}

    fuente = (f".ORIG x3000\nBR main\n.EXTERNAL {a.archivo}-{a.etiqueta}\n"
              f"ptr .FILL {a.archivo}-{a.etiqueta}\n"
              + (".EXTERNAL g27_MAIN_MENU_PROGRESO-MAIN_MENU\nptr2 .FILL g27_MAIN_MENU_PROGRESO-MAIN_MENU\n" if a.completa else "")
              + "main HALT\nSENT HALT\n.END\n")
    with tempfile.TemporaryDirectory() as td:
        drv = os.path.join(td, "driver.asm")
        open(drv, "w").write(fuente)
        ar = ensamblador.Ensamblador("clasico", [os.path.join(AQUI, "original_lc3", "lib")])
        ar.ensamblar_archivos([drv])
        an = ensamblador.Ensamblador("nuevo", [os.path.join(RAIZ, "benchmark", "lib")])
        bn = an.ensamblar_archivos([drv])
        datos = ar.a_binario()[4:]
        org = (datos[0] << 8) | datos[1]
        mem = [0] * 65536
        cu = datos[2:]
        for i in range(0, len(cu) - 1, 2):
            mem[org + i // 2] = (cu[i] << 8) | cu[i + 1]
    ent_r = ar.tabla_simbolos[a.etiqueta]
    sen_r = ar.tabla_simbolos["SENT"]
    ent_n = an.tabla_simbolos[a.etiqueta]
    sen_n = an.tabla_simbolos["SENT"]
    sim = SimuladorLC3Exp(entrada="", eco=False, max_instrucciones=10**12)
    sim.cargar_bytes(bn)

    malos, total, instr_r, instr_n = [], 0, 0, 0
    for v0 in ent["r0"]:
        for v1 in ent["r1"]:
            for v2 in ent["r2"]:
                for v3 in ent["r3"]:
                    total += 1
                    regs = {0: v0, 1: v1, 2: v2, 3: v3, 7: sen_r}
                    # referencia: arranca en la rutina con R7 = centinela
                    r = ref_lc3.simular(mem, ent_r, "", 2_000_000, None, regs, sen_r)
                    # NZP
                    sim.registros[:] = [v0 & 0xFFFF, v1 & 0xFFFF, v2 & 0xFFFF, v3 & 0xFFFF, 0, 0, 0xFE00, sen_n]
                    sim.pc = ent_n
                    sim.corriendo = True
                    sim.error = None
                    sim.salida.clear()
                    n0 = sim.instrucciones
                    err = None
                    try:
                        while sim.pc != sen_n and sim.corriendo:
                            if sim.instrucciones - n0 > 2_000_000:
                                raise RuntimeError("bucle")
                            sim.step()
                    except Exception as e:
                        err = str(e)
                    instr_r += r["instrucciones"]
                    instr_n += sim.instrucciones - n0
                    sr = [r["R"][k] for k in cmp_regs]
                    sn = [sim.registros[k] for k in cmp_regs]
                    if err or r["motivo"] != "RETORNO" or sr != sn or "".join(sim.salida) != r["salida"]:
                        malos.append(((v0, v1, v2, v3), sr, sn, err or r["motivo"]))
    print(f"{a.archivo}-{a.etiqueta}: {total} casos, {len(malos)} difieren   "
          f"(instr. LC-3={instr_r}, NZP={instr_n})")
    for (e, sr, sn, m) in malos[:a.max_mostrar]:
        print(f"   entrada R0..R3={e}  ref={[hex(x) for x in sr]}  nzp={[hex(x) for x in sn]}  {m if m != 'RETORNO' else ''}")
    if malos:
        xs = sorted(m[0][0] for m in malos)
        print(f"   R0 que difieren: {xs[0]} .. {xs[-1]}  (signed16: {xs[0] - 65536 if xs[0] > 32767 else xs[0]} .. )")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
