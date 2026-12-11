#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
prueba_sumover.py - Prueba la subrutina SUMOVER (suma de 16 bits con carry de
entrada y salida) de una variante contra la aritmetica exacta:

    R0 = (A + B + cin) & 0xFFFF      R2 = (A + B + cin) >> 16     (0 o 1)

y comprueba que conserva R1, R3, R4, R5, R6 y R7 (R3 se toma del driver).
Casos: todas las combinaciones de valores de borde (0, 1, 0x7FFF, 0x8000,
0xFFFF, ...) con cin 0/1, mas 60.000 casos al azar.

    python verificacion/prueba_sumover.py [carpeta ...]   (por defecto: benchmark/ y variantes/B_seno_muldiv_sumover)
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import itertools
import os
import random
import sys
import tempfile

import ensamblador
from simulador import SimuladorLC3Exp

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)

DRIVER = """.ORIG x3000
.EXTERNAL SUMOVER-SUMOVER
    LD R3, PTR
    JSRR R3
    HALT
PTR .FILL SUMOVER-SUMOVER
.END
"""


def probar(carpeta):
    d = tempfile.mkdtemp(prefix="sumover_")
    ruta = os.path.join(d, "driver.asm")
    open(ruta, "w").write(DRIVER)
    asm = ensamblador.Ensamblador("nuevo", [os.path.join(carpeta, "lib")])
    binario = asm.ensamblar_archivos([ruta])
    ptr = dict(asm.todos_simbolos)["PTR"]

    bordes = [0, 1, 2, 0x7FFE, 0x7FFF, 0x8000, 0x8001, 0xFFFE, 0xFFFF, 0x1234, 0xABCD]
    casos = [(a, b, c) for a in bordes for b in bordes for c in (0, 1)]
    rnd = random.Random(2024)
    casos += [(rnd.randrange(65536), rnd.randrange(65536), rnd.randrange(2))
              for _ in range(60000)]
    malos, n_min, n_max = 0, 10 ** 9, 0
    for a, b, c in casos:
        s = SimuladorLC3Exp(entrada="", eco=False, max_instrucciones=10_000)
        s.cargar_bytes(binario)
        s.registros[0], s.registros[1], s.registros[2] = a, b, c
        s.registros[4], s.registros[5] = 0x4444, 0x5555
        while s.corriendo:
            s.step()
        R = s.registros
        tot = a + b + c
        ok = (R[0] == tot & 0xFFFF and R[2] == tot >> 16 and R[1] == b
              and R[3] == (s.memoria[ptr] << 8 | s.memoria[ptr + 1])
              and R[4] == 0x4444 and R[5] == 0x5555 and R[6] == 0xFE00
              and R[7] == 0x3004)
        if not ok:
            malos += 1
            if malos <= 10:
                print(f"  A={a:04X} B={b:04X} cin={c}: R0={R[0]:04X} R2={R[2]} "
                      f"(esperado {tot & 0xFFFF:04X}, {tot >> 16}) R1={R[1]:04X} R7={R[7]:04X}")
        n = s.instrucciones - 3            # menos LD, JSRR, HALT
        n_min, n_max = min(n_min, n), max(n_max, n)
    print(f"{carpeta}: {len(casos)} casos -> "
          f"{'TODOS CORRECTOS' if not malos else str(malos) + ' FALLAS'}; "
          f"instrucciones por llamada: {n_min}..{n_max}")
    return malos


if __name__ == "__main__":
    carpetas = sys.argv[1:] or [os.path.join(RAIZ, "benchmark"),
                                os.path.join(RAIZ, "variantes", "B_seno_muldiv_sumover")]
    sys.exit(1 if any(probar(os.path.abspath(c)) for c in carpetas) else 0)
