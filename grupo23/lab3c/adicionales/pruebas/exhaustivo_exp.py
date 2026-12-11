#!/usr/bin/env python3
"""
Prueba exhaustiva de EXP_Q3_12 (Grupo 6) en la ISA G23 contra la LC-3 original.

Para cada una de las 65 536 entradas Q3.12 compara: el resultado R0 (Q7.8),
las variables de estado EST_EXP y NUM_ITER que la rutina deja en memoria, y
que R1-R5 y R7 vuelvan intactos.

Uso: python exhaustivo_exp.py [paso]   (paso=1: todas las entradas; por defecto 1)
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
ADIC = os.path.abspath(os.path.join(AQUI, ".."))      # carpeta adicionales/
LAB3C = os.path.dirname(ADIC)                           # carpeta lab3c/ de la entrega
SIM = os.path.join(LAB3C, "simulador")                  # simulador y ensamblador entregados
sys.path.insert(0, os.path.join(ADIC, "lc3_ref"))
sys.path.insert(0, SIM)
import lc3_ref as L3            # noqa: E402
import ensamblador as GA        # noqa: E402
import simulador as GS          # noqa: E402

TMP = os.path.join(AQUI, "_tmp")
STUB = """.ORIG x3000
.EXTERNAL G6_EXP-EXP_Q3_12
.EXTERNAL G6_EXP-EST_EXP
.EXTERNAL G6_EXP-NUM_ITER
STUB LD R7, PTR
     JSRR R7
FIN  HALT
PTR  .FILL G6_EXP-EXP_Q3_12
PEST .FILL G6_EXP-EST_EXP
PNUM .FILL G6_EXP-NUM_ITER
.END
"""
REGS = {1: 0x1111, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555}


def main():
    paso = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    os.makedirs(TMP, exist_ok=True)
    p = os.path.join(TMP, "stub_exp.asm")
    open(p, "w").write(STUB)
    # LC-3 original
    p3 = L3.Program(p, os.path.join(ADIC, "benchmark_lc3", "lib"))
    c3 = L3.CPU(p3, None, max_steps=10**13)
    m3 = p3.entry
    st3 = m3.base + m3.labels["STUB"]
    e3 = p3.symbol(m3, "G6_EXP-EST_EXP")
    n3 = p3.symbol(m3, "G6_EXP-NUM_ITER")
    # ISA G23 (version optimizada)
    pg = GA.Program(p, os.path.join(LAB3C, "benchmark", "lib"))
    base = os.path.join(TMP, "stub_exp_g23")
    pg.write(base)
    so = GS.cargar_imagen(os.path.join(SIM, "so_g23.hex"))
    cg = GS.CPU(GS.cargar_imagen(base + ".hex"), so, "", 10**13)
    mg = pg.entry
    stg, fin = mg.base + mg.labels["STUB"], mg.base + mg.labels["FIN"]
    eg = pg.symbol(mg, "G6_EXP-EST_EXP")
    ng = pg.symbol(mg, "G6_EXP-NUM_ITER")
    cg.parada.add(fin)
    malos = total = i3 = ig = 0
    for x in range(0, 65536, paso):
        # LC-3: corre hasta el HALT (TRAP emulado)
        c3.pc, c3.halted = st3, False
        c3.R[0] = x
        for r, v in REGS.items():
            c3.R[r] = v
        a = c3.count
        c3.run()
        i3 += c3.count - a
        r3 = (c3.R[0], c3.mem[e3], c3.mem[n3], [c3.R[r] for r in (1, 2, 3, 4, 5)], c3.R[7])
        # ISA G23: corre hasta el punto de parada en FIN
        cg.pc = stg
        cg.R[0] = x
        for r, v in REGS.items():
            cg.R[r] = v
        b = cg.count
        cg.run()
        ig += cg.count - b
        rg = (cg.R[0], cg.rw(eg), cg.rw(ng), [cg.R[r] for r in (1, 2, 3, 4, 5)], cg.R[7])
        total += 1
        # R7: en la LC-3 de referencia el HALT emulado pisa R7; en la ISA G23 se verifica
        # que EXP lo devuelva intacto (direccion de retorno del JSRR = FIN)
        if r3[:4] != rg[:4] or rg[4] != fin:
            malos += 1
            if malos <= 5:
                print(f"  DIFIERE x={x:04X}: LC-3 {r3}  G23 {rg}")
    print(f"EXP: {total} entradas, {malos} diferencias; instrucciones por llamada: "
          f"LC-3 {i3 / total:.0f}, G23 {ig / total:.0f}")
    print("RESULTADO:", "TODO COINCIDE" if malos == 0 else f"{malos} DIFERENCIAS")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
