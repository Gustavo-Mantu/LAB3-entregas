#!/usr/bin/env python3
"""
Prueba exhaustiva de SENO_TABLA y COSENO_TABLA (Grupo 22, version V3 del benchmark
definitivo) en la ISA G23.

Para cada entrada Q3.12 llama a SENO_TABLA y despues a COSENO_TABLA y compara los dos
resultados (Q1.14) y que R1-R5 vuelvan intactos:

  A) Contra la LC-3 original, en los angulos validos (0 a 2*pi = 25736 en Q3.12).
  B) Contra la LC-3 original en las 65 536 entradas (tambien angulos fuera de rango).

La version G23 es la del benchmark optimizado (benchmark_g23/optimizado): hoy es el
porte de la rutina del grupo (no hay version reescrita), asi que la prueba verifica el
porte de sus punteros (pila R6 y acceso a la tabla con indice).

Uso: python exhaustivo_g22.py [paso]   (paso=1: todas las entradas; por defecto 1)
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
DOS_PI = 25736
STUB = """.ORIG x3000
.EXTERNAL G22_TABLA_SIN_Y_COS-SENO_TABLA
.EXTERNAL G22_TABLA_SIN_Y_COS-COSENO_TABLA
STUB ST R0, ANG
     LD R7, PSEN
     JSRR R7
     ST R0, RSEN
     LD R0, ANG
     LD R7, PCOS
     JSRR R7
     ST R0, RCOS
FIN  HALT
PSEN .FILL G22_TABLA_SIN_Y_COS-SENO_TABLA
PCOS .FILL G22_TABLA_SIN_Y_COS-COSENO_TABLA
ANG  .FILL #0
RSEN .FILL #0
RCOS .FILL #0
.END
"""
REGS = {1: 0x1111, 2: 0x2222, 3: 0x3333, 4: 0x4444, 5: 0x5555}


class G23:
    def __init__(self, lib, nombre):
        p = os.path.join(TMP, "stub_g22.asm")
        pg = GA.Program(p, lib)
        base = os.path.join(TMP, nombre)
        pg.write(base)
        so = GS.cargar_imagen(os.path.join(SIM, "so_g23.hex"))
        self.c = GS.CPU(GS.cargar_imagen(base + ".hex"), so, "", 10**13)
        m = pg.entry
        self.st, fin, self.s, self.k = (m.base + m.labels[k] for k in ("STUB", "FIN", "RSEN", "RCOS"))
        self.c.parada.add(fin)
        self.instr = 0

    def correr(self, x):
        """Devuelve (seno, coseno, R1-R5)."""
        c = self.c
        c.pc = self.st
        c.R[0] = x
        for r, v in REGS.items():
            c.R[r] = v
        a = c.count
        c.run()
        self.instr += c.count - a
        return (c.rw(self.s), c.rw(self.k), [c.R[r] for r in (1, 2, 3, 4, 5)])


def main():
    paso = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    os.makedirs(TMP, exist_ok=True)
    open(os.path.join(TMP, "stub_g22.asm"), "w").write(STUB)
    p3 = L3.Program(os.path.join(TMP, "stub_g22.asm"), os.path.join(ADIC, "benchmark_lc3", "lib"))
    c3 = L3.CPU(p3, None, max_steps=10**13)
    m3 = p3.entry
    st3, s3, k3 = (m3.base + m3.labels[k] for k in ("STUB", "RSEN", "RCOS"))
    g23 = G23(os.path.join(LAB3C, "benchmark", "lib"), "stub_g22_opt")
    malos_a = total_a = malos_b = total_b = i3 = 0
    for x in range(0, 65536, paso):
        rg = g23.correr(x)
        c3.pc, c3.halted = st3, False
        c3.R[0] = x
        for r, v in REGS.items():
            c3.R[r] = v
        a = c3.count
        c3.run()
        i3 += c3.count - a
        r3 = (c3.mem[s3], c3.mem[k3], [c3.R[r] for r in (1, 2, 3, 4, 5)])
        total_b += 1
        if x <= DOS_PI:
            total_a += 1
            if r3 != rg:
                malos_a += 1
                if malos_a <= 5:
                    print(f"  A) DIFIERE x={x:04X}: LC-3 {r3}  G23 {rg}")
        elif r3 != rg:
            malos_b += 1
            if malos_b <= 5:
                print(f"  B) DIFIERE x={x:04X}: LC-3 {r3}  G23 {rg}")
    print(f"A) SENO/COSENO TABLA (G22) vs LC-3: {total_a} angulos validos (0 a 2pi), {malos_a} diferencias")
    print(f"B) todas las entradas: {total_b}, {malos_a + malos_b} diferencias; instrucciones por entrada "
          f"(seno + coseno): LC-3 {i3 / total_b:.0f}, G23 {g23.instr / total_b:.0f}")
    malos = malos_a + malos_b
    print("RESULTADO:", "TODO COINCIDE" if malos == 0 else f"{malos} DIFERENCIAS")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
