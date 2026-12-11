#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
prueba_g21.py - Prueba EXHAUSTIVA de la subrutina de seno (g21) de una variante.

  1. Modelo en Python del calculo ORIGINAL (aritmetica entera exacta: los mismos
     truncamientos que hacen los bucles de suma/resta repetida de la LC-3).
  2. El modelo se contrasta con el modulo g21 ORIGINAL (verificacion/port_fiel/lib) corriendo
     en el simulador, para una muestra de angulos.
  3. El modulo g21 de la variante se prueba con TODOS los angulos 0..3600 y con
     angulos fuera de rango (R0 = -1); ademas se comprueba que conserva
     R1..R5, R7 y R6, y se informa el rango de instrucciones por llamada.

    python verificacion/prueba_g21.py [carpeta]      (por defecto: benchmark/, la entrega definitiva)
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import os
import random
import sys
import tempfile

import ensamblador
from simulador import SimuladorLC3Exp

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)

DRIVER = """.ORIG x3000
.EXTERNAL g21_senotaylor_subrutina-CALCULAR_SENO
    LD R1, S1
    LD R2, S2
    LD R3, S3
    LD R4, S4
    LD R0, ANG
    LD R5, PTR
    JSRR R5
    HALT
ANG .FILL #0
S1  .FILL x1111
S2  .FILL x2222
S3  .FILL x3333
S4  .FILL x4444
PTR .FILL g21_senotaylor_subrutina-CALCULAR_SENO
.END
"""


def modelo(a):
    """Seno de Taylor original: entero exacto. Devuelve la palabra de 16 bits."""
    if a < 0 or a > 3600:
        return 0xFFFF
    if a <= 900:
        r, neg = a, False
    elif a <= 1800:
        r, neg = 1800 - a, False
    elif a <= 2700:
        r, neg = a - 1800, True
    else:
        r, neg = 3600 - a, True
    x = r * 12868 // 1800
    x2 = x * x // 4096
    x3 = x * x2 // 4096
    t2 = -(x3 // 6)
    x5 = x3 * x2 // 4096
    assert x5 < 65536
    t3 = x5 // 120
    t4 = (t3 * x2 // 4096) // 42
    s = x + t2 + t3 - t4
    if neg:
        s = -s
    return s & 0xFFFF


class Banco:
    def __init__(self, carpeta_modulo):
        d = tempfile.mkdtemp(prefix="g21_")
        ruta = os.path.join(d, "driver.asm")
        with open(ruta, "w") as f:
            f.write(DRIVER)
        asm = ensamblador.Ensamblador("nuevo", [carpeta_modulo])
        self.bin = asm.ensamblar_archivos([ruta])
        sim = {n: a for n, a in asm.todos_simbolos}
        self.ang = sim["ANG"]
        self.ptr = sim["PTR"]
        self.words = (len(self.bin) - 2) // 2
        self.entry = sim.get("CALCULAR_SENO")
        self.simbolos = sim

    def correr(self, angulo):
        s = SimuladorLC3Exp(entrada="", eco=False, max_instrucciones=5_000_000)
        s.cargar_bytes(self.bin)
        w = angulo & 0xFFFF
        s.memoria[self.ang] = w >> 8
        s.memoria[self.ang + 1] = w & 0xFF
        while s.corriendo:
            s.step()
        if s.motivo != "HALT":
            raise RuntimeError(f"angulo {angulo}: {s.motivo} {s.error}")
        return s


def entrada_ptr(b, s):
    return (s.memoria[b.ptr] << 8) | s.memoria[b.ptr + 1]


def main():
    var = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(RAIZ, "benchmark")
    orig_lib = os.path.join(AQUI, "port_fiel", "lib")
    var_lib = os.path.join(var, "lib")
    print(f"carpeta probada: {var}")

    # ---- 1/2: modelo vs modulo original
    bo = Banco(orig_lib)
    random.seed(7)
    muestra = [0, 1, 2, 7, 449, 450, 451, 899, 900, 901, 1799, 1800, 1801,
               2699, 2700, 2701, 3599, 3600, 3601, -1, -5, 4000, 32767, -32768]
    muestra += random.sample(range(0, 3601), 12)
    mal = 0
    for a in sorted(set(muestra)):
        s = bo.correr(a)
        r0 = s.registros[0]
        if r0 != modelo(a):
            mal += 1
            print(f"  MODELO != ORIGINAL  a={a}: asm={r0} modelo={modelo(a)}")
    print(f"[1] modelo vs g21 original: {len(set(muestra))} angulos, "
          f"{'TODO IGUAL' if not mal else str(mal) + ' DIFERENCIAS'}")
    if mal:
        return 1

    # ---- 3: variante, exhaustivo
    bv = Banco(var_lib)
    print(f"    palabras de la imagen (driver + modulo): port fiel {bo.words}, probada {bv.words}")
    malos = 0
    mn, mx, tot = 10 ** 9, 0, 0
    angulos = list(range(0, 3601)) + [3601, 3602, 4000, 5000, 32767, -1, -2,
                                      -900, -3600, -32768]
    ret = bv.correr(0).registros[7]
    for a in angulos:
        s = bv.correr(a)
        R = s.registros
        esperado = modelo(a)
        fallo = []
        if R[0] != esperado:
            fallo.append(f"R0={R[0]} esperado={esperado}")
        if (R[1], R[2], R[3], R[4]) != (0x1111, 0x2222, 0x3333, 0x4444):
            fallo.append(f"R1..R4 alterados {R[1:5]}")
        if R[5] != entrada_ptr(bv, s):
            fallo.append(f"R5 alterado {R[5]}")
        if R[7] != ret:
            fallo.append(f"R7 alterado {R[7]:04X}")
        if R[6] != 0xFE00:
            fallo.append(f"R6 alterado {R[6]:04X}")
        if fallo:
            malos += 1
            if malos <= 10:
                print(f"  a={a}: " + "; ".join(fallo))
        n = s.instrucciones - 8          # menos el driver (6 LD + JSRR + HALT)
        mn, mx, tot = min(mn, n), max(mx, n), tot + n
    print(f"[3] variante: {len(angulos)} angulos (0..3600 completos + fuera de rango) -> "
          f"{'TODOS IGUALES AL ORIGINAL' if not malos else str(malos) + ' FALLAS'}")
    print(f"    instrucciones por llamada: min {mn}, max {mx}, promedio {tot / len(angulos):.1f}")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
