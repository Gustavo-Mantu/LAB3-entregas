#!/usr/bin/env python3
"""
Prueba diferencial: compara una subrutina del benchmark en la LC-3 original
(simulador de referencia) con su version en la ISA G23, para muchas entradas
aleatorias y casos borde. Cada caso llama a la subrutina con los registros de
entrada y guarda los registros de salida (o el buffer de texto) en memoria;
despues se comparan las dos memorias.

Uso: python diferencial.py [N casos por rutina]  (por defecto 300)
"""
import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
ADIC = os.path.abspath(os.path.join(AQUI, ".."))      # carpeta adicionales/
LAB3C = os.path.dirname(ADIC)                           # carpeta lab3c/ de la entrega
SIM = os.path.join(LAB3C, "simulador")                  # simulador y ensamblador entregados
sys.path.insert(0, os.path.join(ADIC, "lc3_ref"))
sys.path.insert(0, SIM)
import lc3_ref as L3                       # noqa: E402
import ensamblador as GA                   # noqa: E402
import simulador as GS                     # noqa: E402

LIB_LC3 = os.path.join(ADIC, "benchmark_lc3", "lib")
LIB_G23 = os.path.join(LAB3C, "benchmark", "lib")
TMP = os.path.join(AQUI, "_tmp")

RUTINAS = {
    # nombre: (externa, registros de entrada, registros de salida comparados, usa buffer)
    "SUMOVER": ("G27_SUMOVER-SUMOVER", ["R0", "R1", "R2"], ["R0", "R1", "R2"], False),
    "CIRCLSH": ("G27_CIRCLSH-CIRCLSH", ["R0", "R1", "R2"], ["R0", "R1", "R2"], False),
    "TODEC":   ("G27_TODEC-TODEC", ["R0", "R1", "R3"], ["R0", "R1", "R3"], True),
    "FROM_QM_N": ("G27_FROM_QM_N-FROM_QM_N", ["R0", "R1"], ["R0", "R1", "R2", "R3"], False),
    "SQRT_NR": ("G23_MODULO_SQRT_NR-SQRT_NR", ["R0", "R1", "R4"], ["R0", "R1", "R2", "R3", "R4", "R5"], False),
    "BOOTH":   ("G18_BOOTH-MULT_BOOTH", ["R0", "R1", "R3"], ["R0", "R1", "R2", "R3", "R4", "R5"], False),
    "SQ9_MULQ": ("G9_SQRT_NR_Q8-SQ9_MULQ", ["R0", "R1"], ["R0"], False),
    "G30_MULS15": ("G30_SENO_CHEB_PADE-MULS15", ["R0", "R1"], ["R0"], False),
    "G30_MULQ14": ("G30_SENO_CHEB_PADE-MULU_Q14", ["R0", "R1"], ["R0"], False),
    "G14_SR1": ("G14_LOG_BORCHARDT_Q8_7-SHIFT_RIGHT_1", ["R0", "R1", "R2"], ["R0", "R1", "R2"], False),
    "G14_MULU": ("G14_LOG_BORCHARDT_Q8_7-MULT_UNSIGNED", ["R0", "R1", "R2"], ["R0", "R1", "R2", "R3", "R4"], False),
    "G14_DIVU": ("G14_LOG_BORCHARDT_Q8_7-DIV_UNSIGNED", ["R0", "R1", "R2"], ["R0", "R1", "R2", "R3", "R4", "R5"], False),
    "DIV_NEWTON": ("G12_SUBRUTINA_GRUPO_12-DIV_NEWTON", ["R0", "R1"], ["R0", "R1", "R2", "R3", "R4", "R5"], False),
    "SQRT_Q8": ("G9_SQRT_NR_Q8-SQRT_NR_Q8", ["R0", "R1", "R2"], ["R0", "R1", "R2", "R3", "R4", "R5"], False),
    "G11_ASR": ("G11_CORDICLOG-ASR", ["R0", "R5", "R2"], ["R0", "R1", "R2", "R3", "R5"], False),
    "G21_SENO": ("G21_SENOTAYLOR_SUBRUTINA-CALCULAR_SENO", ["R0", "R4", "R5"],
                 ["R0", "R1", "R2", "R3", "R4", "R5"], False),
    "G19_CORDIC": ("G19_CORDIC_MULTIPLICACION-CORDIC_MUL", ["R0", "R1", "R2"],
                   ["R0", "R1", "R2", "R3", "R4", "R5"], False),
}


def casos(nombre, n, rnd):
    bordes16 = [0, 1, 2, 0x7FFF, 0x8000, 0x8001, 0xFFFF, 0xFFFE, 0x00FF, 0xFF00, 0x5555, 0xAAAA]
    out = []
    if nombre == "SUMOVER":
        for a in bordes16:
            for b in bordes16:
                out.append((a, b, rnd.randint(0, 1)))
        out += [(rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF), rnd.randint(0, 1)) for _ in range(n)]
    elif nombre == "CIRCLSH":
        for s in range(-1, 34):
            out.append((rnd.choice(bordes16), rnd.choice(bordes16), s & 0xFFFF))
        out += [(rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF), rnd.randint(0, 40)) for _ in range(n)]
        # n grandes: la version G23 rota n mod 32 de una sola vez
        out += [(rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF), rnd.randint(41, 5000)) for _ in range(25)]
    elif nombre == "FROM_QM_N":
        for s in range(0, 41):
            for v in bordes16:
                out.append((v, s))
        out += [(rnd.randint(0, 0xFFFF), rnd.randint(0, 17)) for _ in range(n)]
    elif nombre == "TODEC":
        for a in bordes16:
            for b in bordes16:
                out.append((a, b, rnd.randint(0, 7)))
        out += [(rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF), rnd.randint(0, 7)) for _ in range(n)]
    elif nombre == "SQRT_NR":
        # todas las entradas positivas cada 37, mas bordes y negativos (R1, R4 deben conservarse)
        xs = list(range(0, 0x8000, 37)) + [0x7FFF, 1, 2, 3, 4, 0x8000, 0xFFFF, 0xFB00]
        out += [(x, rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF)) for x in xs]
    elif nombre == "BOOTH":
        for a in bordes16:
            for b in bordes16:
                out.append((a, b, rnd.randint(0, 0xFFFF)))
        out += [(rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF)) for _ in range(n)]
    elif nombre == "SQRT_Q8":
        # entradas validas (1024..4096 en Q7.8: 4.0 a 16.0) de a 3 desde DIF_OFF (0, 1 o 2: las
        # tres pasadas cubren todas) y bordes invalidos
        out += [(x, rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF))
                for x in list(range(1024 + int(os.environ.get("DIF_OFF", "0")), 4097, 3))
                + [0, 1, 1023, 4097, 0x7FFF, 0x8000, 0xFFFF]]
    elif nombre == "DIV_NEWTON":
        for a in bordes16:
            for b in bordes16:
                out.append((a, b))
        out += [(rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF)) for _ in range(n)]
        out += [(rnd.randint(0, 0xFFFF), 1 << rnd.randint(0, 15)) for _ in range(60)]
    elif nombre in ("G14_SR1", "G14_MULU", "G14_DIVU"):
        for a in bordes16:
            for b in bordes16 + [0x3FFF, 0x4000, 7, 100]:
                out.append((a, b, rnd.randint(0, 0xFFFF)))
        out += [(rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF)) for _ in range(n)]
        out += [(rnd.randint(0, 0xFFFF), rnd.randint(1, 0x3FFF), 0) for _ in range(n)]
    elif nombre in ("G30_MULS15", "G30_MULQ14"):
        for a in bordes16 + [0x4000, 0x3FFF, 0x7FFE]:
            for b in bordes16 + [0x4000, 0x3FFF, 0x7FFE]:
                if a < 0x8000 and b < 0x8000:
                    out.append((a, b))
        out += [(rnd.randint(0, 0x7FFF), rnd.randint(0, 0x7FFF)) for _ in range(2 * n)]
    elif nombre == "SQ9_MULQ":
        # rango documentado: a >= 0, b en 0..128
        for a in (0, 1, 255, 256, 257, 0x7FFF, 0x4000, 0x00FF):
            for b in (0, 1, 2, 64, 127, 128):
                out.append((a, b))
        out += [(rnd.randint(0, 0x7FFF), rnd.randint(0, 128)) for _ in range(n)]
    elif nombre == "G21_SENO":
        # angulo x 10: uno de cada 9 entre 0 y 3600 (cubre los 4 cuadrantes), bordes de cuadrante y entradas invalidas
        bordes = [0, 1, 2, 899, 900, 901, 1799, 1800, 1801, 2699, 2700, 2701, 3599, 3600,
                  3601, 4000, 0x7FFF, 0x8000, 0xFFFF, 0xFFFB]
        out += [(a, rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF))
                for a in list(range(0, 3601, 9)) + bordes]
    elif nombre == "G19_CORDIC":
        # a y b en Q8.8: todos los bordes contra todos (incluye b = -32768, invalido) y pares al azar
        bq = bordes16 + [0x0100, 0xFF00 & 0xFFFF, 0x0080, 0x7F00, 0x8100, 0x0001, 0xFFFF]
        for a in bq:
            for b in bq:
                out.append((a, b, rnd.randint(0, 0xFFFF)))
        out += [(rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF), rnd.randint(0, 0xFFFF)) for _ in range(n)]
        # productos chicos (resultado valido, sin desborde)
        out += [(rnd.randint(0, 0x0FFF) * rnd.choice((1, -1)) & 0xFFFF,
                 rnd.randint(0, 0x07FF) * rnd.choice((1, -1)) & 0xFFFF, 0) for _ in range(n)]
    elif nombre == "G11_ASR":
        for x in bordes16:
            for k in range(0, 16):
                out.append((x, k, rnd.randint(0, 0xFFFF)))
        out += [(rnd.randint(0, 0xFFFF), rnd.randint(0, 15), rnd.randint(0, 0xFFFF)) for _ in range(n)]
    return out


def programa(nombre, lista):
    ext, ins, outs, buf = RUTINAS[nombre]
    L = [".ORIG x3000", f".EXTERNAL {ext}"]
    for i, vals in enumerate(lista):
        for r, v in zip(ins, vals):
            L.append(f"    LD {r} C{i}_{r}")
        if buf:
            L.append(f"    LEA R2 C{i}_BUF")
        L.append(f"    LD R7 PTR_RUT")
        L.append(f"    JSRR R7")
        for r in outs:
            L.append(f"    ST {r} C{i}_O{r}")
        L.append(f"    BR C{i}_FIN")
        for r, v in zip(ins, vals):
            L.append(f"C{i}_{r} .FILL x{v:04X}")
        for r in outs:
            L.append(f"C{i}_O{r} .FILL #0")
        if buf:
            L.append(f"C{i}_BUF .BLKW #20")
        L.append(f"C{i}_FIN")
        if i % 6 == 5:                      # mantener PTR_RUT al alcance de LD
            L.append(f"    BR C{i}_PTR")
            L.append(f"PTR_RUT{i} .FILL {ext}")
            L.append(f"C{i}_PTR")
    L += ["    HALT", f"PTR_RUT .FILL {ext}", ".END"]
    # cada bloque usa el PTR_RUT mas cercano
    txt, ultimo = [], "PTR_RUT"
    pend = []
    for line in L:
        pend.append(line)
    # reemplazo simple: el LD R5 usa el ultimo PTR_RUTk definido despues
    salida, k_next = [], None
    idx_ptr = [j for j, l in enumerate(pend) if l.startswith("PTR_RUT")]
    for j, l in enumerate(pend):
        if l.strip() == "LD R7 PTR_RUT":
            sig = next((p for p in idx_ptr if p > j), None)
            l = "    LD R7 " + pend[sig].split()[0]
        salida.append(l)
    return "\n".join(salida) + "\n"


def leer_lc3(prog, cpu, mod, lab, n):
    m = prog.by_key["entrada"]
    a = m.base + m.labels[lab.upper()]
    return [cpu.mem[a + k] for k in range(n)]


def correr(nombre, lista):
    os.makedirs(TMP, exist_ok=True)
    src = programa(nombre, lista)
    p = os.path.join(TMP, f"{nombre}.asm")
    with open(p, "w") as fh:
        fh.write(src)
    _, ins, outs, buf = RUTINAS[nombre]
    # LC-3
    p3 = L3.Program(p, LIB_LC3)
    c3 = L3.CPU(p3, None, max_steps=300_000_000)
    c3.run()
    # ISA G23
    pg = GA.Program(p, LIB_G23)
    pg.write(os.path.join(TMP, nombre))
    so = GS.cargar_imagen(os.path.join(SIM, "so_g23.hex"))
    cg = GS.CPU(GS.cargar_imagen(os.path.join(TMP, nombre + ".hex")), so)
    cg.run()
    em = pg.by_key["entrada"]
    fallas = 0
    for i, vals in enumerate(lista):
        for r in outs:
            a3 = p3.by_key["entrada"]
            v3 = c3.mem[a3.base + a3.labels[f"C{i}_O{r}"]]
            vg = cg.rw(em.base + em.labels[f"C{i}_O{r}"])
            if v3 != vg:
                fallas += 1
                if fallas <= 5:
                    print(f"  FALLA {nombre} caso {i} entrada={[hex(v) for v in vals]} {r}: LC-3 x{v3:04X} G23 x{vg:04X}")
        if buf:
            a3 = p3.by_key["entrada"]
            b3 = [c3.mem[a3.base + a3.labels[f"C{i}_BUF"] + k] for k in range(20)]
            bg = [cg.rw(em.base + em.labels[f"C{i}_BUF"] + 2 * k) for k in range(20)]
            if b3 != bg:
                fallas += 1
                if fallas <= 5:
                    s3 = "".join(chr(c) for c in b3 if c)
                    sg = "".join(chr(c) for c in bg if c)
                    print(f"  FALLA {nombre} caso {i} entrada={[hex(v) for v in vals]}: LC-3 '{s3}' G23 '{sg}'")
    return fallas, c3.count, cg.count


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    rnd = random.Random(23)
    total = 0
    for nombre in [r for r in RUTINAS if os.environ.get("DIF_SOLO", r) == r]:
        lista = casos(nombre, n, rnd)
        f, i3, ig = correr(nombre, lista)
        total += f
        print(f"{nombre:8s} {len(lista):4d} casos  fallas: {f}   instrucciones LC-3 {i3:7d}  G23 {ig:7d}")
    print("RESULTADO:", "TODO COINCIDE" if total == 0 else f"{total} DIFERENCIAS")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
