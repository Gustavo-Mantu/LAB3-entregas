#!/usr/bin/env python3
"""
Modelo en Python (con registros de 16 bits) del nuevo metodo de TODEC para
obtener los 9 digitos decimales de F (F < 10^9), antes de escribirlo en
assembly de la ISA G23:

  a = F // 10^6   estimado con MULHU(Fh, 4294) y corregido una vez
  R = F - a*10^6  (resta de 32 bits con SUB + ADC)
  b = R // 1000 y c = R % 1000, usando 65536 = 65*1000 + 536

Se compara contra la division exacta para todos los F que puede producir
TODEC (uno por cada fraccion de 16 bits) y para valores al azar < 10^9.
"""
import random

M = 0xFFFF


def F_de_fraccion(f):
    """F tal como lo arma TODEC: suma de floor(10^9 * 2^i / 2^16) por cada bit."""
    return sum((10**9 << i) >> 16 for i in range(16) if f >> i & 1)


def grupos(F):
    Fh, Fl = F >> 16, F & M
    a = (Fh * 4294) >> 16                         # MULHU R2, R1, K4294
    p = a * 16960                                 # 10^6 = 15*65536 + 16960
    Pl, Ph = p & M, ((p >> 16) + a * 15) & M      # MUL, MULHU, MUL + ADD
    Rl = (Fl - Pl) & M                            # SUB: C = 1 si no hubo prestamo
    c_ = int(Fl >= Pl)
    Rh = (Fh + (~Ph & M) + c_) & M                # ADC con NOT(Ph)
    # correccion: si R >= 10^6, R -= 10^6 y a += 1
    Tl = (Rl - 16960) & M
    c_ = int(Rl >= 16960)
    Th = (Rh + 0xFFF0 + c_) & M                   # Rh - 16 + C = Rh - 15 - prestamo
    if not Th & 0x8000:
        Rl, Rh, a = Tl, Th, a + 1
    assert Rh <= 15, (F, Rh)
    # b, c: R = Rh*65536 + Rl = 1000*(65*Rh) + (536*Rh + Rl)
    t = 536 * Rh + Rl
    if t > M:                                     # acarreo de la suma de 16 bits
        t = (t & M) + 536
        Rh += 1
    assert t <= M
    b = 65 * Rh + t // 1000
    c = t % 1000
    return a, b, c


def main():
    vistos = set()
    for f in range(1, 1 << 16):
        F = F_de_fraccion(f)
        vistos.add(F)
        a, b, c = grupos(F)
        assert (a, b, c) == (F // 10**6, F // 1000 % 1000, F % 1000), (f, F, a, b, c)
    rnd = random.Random(23)
    for _ in range(200000):
        F = rnd.randrange(10**9)
        assert grupos(F) == (F // 10**6, F // 1000 % 1000, F % 1000), F
    for F in (0, 1, 999, 1000, 999999, 10**6, 10**6 - 1, 10**9 - 1, 15258, 999999999):
        assert grupos(F) == (F // 10**6, F // 1000 % 1000, F % 1000), F
    print(f"OK: {len(vistos)} valores de TODEC (todas las fracciones) + 200000 al azar + bordes")


if __name__ == "__main__":
    main()
