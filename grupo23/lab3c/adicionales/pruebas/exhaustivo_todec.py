#!/usr/bin/env python3
"""
Prueba exhaustiva de TODEC (impresion decimal del Grupo 27) en la ISA G23.

  A) Modelo de referencia en Python del TODEC ORIGINAL (signo, formatos
     SHOW_PLUS / SHOW_LEADZ / SHOW_ENDZ, suma por bits que arma F y corte de
     ceros finales). Se valida contra la rutina original ejecutada en la LC-3
     (simulador de referencia) con casos al azar y bordes.
  B) La version de la ISA G23 se compara con el modelo para las 65 536
     fracciones posibles, rotando los 8 formatos y con partes enteras con signo.

Uso: python exhaustivo_todec.py [casos_A]   (por defecto 2000)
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
import lc3_ref as L3            # noqa: E402
import ensamblador as GA        # noqa: E402
import simulador as GS          # noqa: E402

TMP = os.path.join(AQUI, "_tmp")
STUB = """.ORIG x3000
.EXTERNAL G27_TODEC-TODEC
STUB LD R5, PTR
     JSRR R5
FIN  HALT
PTR  .FILL G27_TODEC-TODEC
BUF  .BLKW #24
.END
"""


def todec_ref(e, f, fmt):
    """Texto que produce el TODEC original para entero e, fraccion f y formato fmt."""
    e &= 0xFFFF
    f &= 0xFFFF
    s = ""
    if e & 0x8000:
        s += "-"
        e = (~e) & 0xFFFF
        if f == 0:
            e = (e + 1) & 0xFFFF
        f = (-f) & 0xFFFF
    elif fmt & 1:
        s += "+"
    lead = fmt & 2
    for p in (10000, 1000, 100, 10, 1):
        d, e = divmod(e, p)
        if lead or d:
            s += chr(48 + d)
            lead = 2
    if not lead:
        s += "0"
    if f == 0:
        return s + (".000000000" if fmt & 4 else "")
    F = sum((10**9 << i) >> 16 for i in range(16) if f >> i & 1)
    dig = f"{F:09d}"
    if not fmt & 4:
        dig = dig.rstrip("0")
    return s + "." + dig


def leer(mem_word, base):
    """Cadena terminada en 0 (un caracter por palabra); mem_word(i) da la palabra i."""
    out = []
    for k in range(24):
        c = mem_word(base + k)
        if c == 0:
            break
        out.append(chr(c))
    return "".join(out)


def parte_a(n):
    os.makedirs(TMP, exist_ok=True)
    p = os.path.join(TMP, "stub_todec.asm")
    open(p, "w").write(STUB)
    prog = L3.Program(p, os.path.join(ADIC, "benchmark_lc3", "lib"))
    cpu = L3.CPU(prog, None, max_steps=10**12)
    m = prog.entry
    stub, buf = m.base + m.labels["STUB"], m.base + m.labels["BUF"]
    rnd = random.Random(1)
    bordes = [(0, 0), (0, 1), (0x7FFF, 0xFFFF), (0x8000, 0), (0x8000, 1), (0xFFFF, 0xFFFF),
              (0xFFFF, 0), (1, 0x8000), (12, 0x5555), (0, 0xFFFF)]
    casos = [(e, f, fmt) for e, f in bordes for fmt in range(8)]
    casos += [(rnd.randrange(65536), rnd.randrange(65536), rnd.randrange(8)) for _ in range(n)]
    malos = 0
    for e, f, fmt in casos:
        cpu.pc, cpu.halted = stub, False
        cpu.R[0], cpu.R[1], cpu.R[2], cpu.R[3] = e, f, buf, fmt
        cpu.run()
        got = leer(lambda a: cpu.mem[a], buf)
        if got != todec_ref(e, f, fmt):
            malos += 1
            if malos <= 5:
                print("  MODELO != LC-3:", hex(e), hex(f), fmt, repr(got), repr(todec_ref(e, f, fmt)))
    print(f"A) modelo vs TODEC original (LC-3): {len(casos)} casos, {malos} diferencias")
    return malos


def parte_b():
    p = os.path.join(TMP, "stub_todec.asm")
    open(p, "w").write(STUB)
    prog = GA.Program(p, os.path.join(LAB3C, "benchmark", "lib"))
    base = os.path.join(TMP, "stub_todec_g23")
    prog.write(base)
    so = GS.cargar_imagen(os.path.join(SIM, "so_g23.hex"))
    cpu = GS.CPU(GS.cargar_imagen(base + ".hex"), so, "", 10**12)
    m = prog.entry
    stub, fin, buf = (m.base + m.labels[k] for k in ("STUB", "FIN", "BUF"))
    cpu.parada.add(fin)
    malos, total, instr = 0, 0, 0
    for f in range(65536):
        fmt = f % 8
        e = (f * 7919) & 0xFFFF            # partes enteras variadas, con y sin signo
        cpu.pc = stub
        cpu.R[0], cpu.R[1], cpu.R[2], cpu.R[3] = e, f, buf, fmt
        antes = cpu.count
        cpu.run()
        instr += cpu.count - antes
        got = leer(lambda k: cpu.rw(buf + 2 * k), 0)      # palabras cada 2 bytes
        # ademas, despues del '\0' no debe quedar nada escrito (como en la original)
        n = len(got)
        resto = [cpu.rw(buf + 2 * k) for k in range(n + 1, 24)]
        for k in range(24):                                # limpiar para el caso siguiente
            cpu.ww(buf + 2 * k, 0)
        if any(resto):
            got += "|basura despues del fin|"
        total += 1
        if got != todec_ref(e, f, fmt):
            malos += 1
            if malos <= 5:
                print("  G23 != modelo:", hex(e), hex(f), fmt, repr(got), repr(todec_ref(e, f, fmt)))
    print(f"B) TODEC ISA G23 vs modelo: {total} casos (todas las fracciones), {malos} diferencias, "
          f"{instr / total:.0f} instrucciones por llamada en promedio")
    return malos


def parte_c():
    """Todas las partes enteras (65 536) en los 8 formatos, con fraccion 0 en los
    formatos pares y una fraccion distinta de 0 en los impares (el signo de la
    parte entera depende de la fraccion)."""
    p = os.path.join(TMP, "stub_todec.asm")
    open(p, "w").write(STUB)
    prog = GA.Program(p, os.path.join(LAB3C, "benchmark", "lib"))
    base = os.path.join(TMP, "stub_todec_g23")
    prog.write(base)
    so = GS.cargar_imagen(os.path.join(SIM, "so_g23.hex"))
    cpu = GS.CPU(GS.cargar_imagen(base + ".hex"), so, "", 10**12)
    m = prog.entry
    stub, fin, buf = (m.base + m.labels[k] for k in ("STUB", "FIN", "BUF"))
    cpu.parada.add(fin)
    malos = total = 0
    for e in range(65536):
        for fmt in range(8):
            f = 0 if fmt % 2 == 0 else ((e * 40503) & 0xFFFF) | 1
            cpu.pc = stub
            cpu.R[0], cpu.R[1], cpu.R[2], cpu.R[3] = e, f, buf, fmt
            cpu.run()
            got = leer(lambda k: cpu.rw(buf + 2 * k), 0)
            n = len(got)
            if any(cpu.rw(buf + 2 * k) for k in range(n + 1, 24)):
                got += "|basura despues del fin|"
            for k in range(24):
                cpu.ww(buf + 2 * k, 0)
            total += 1
            if got != todec_ref(e, f, fmt):
                malos += 1
                if malos <= 5:
                    print("  G23 != modelo:", hex(e), hex(f), fmt, repr(got), repr(todec_ref(e, f, fmt)))
    print(f"C) TODEC ISA G23 vs modelo: {total} casos (todas las partes enteras en los 8 formatos), "
          f"{malos} diferencias")
    return malos


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    malos = parte_a(n) + parte_b()
    if "--enteros" in sys.argv:
        malos += parte_c()
    print("RESULTADO:", "TODO COINCIDE" if malos == 0 else f"{malos} DIFERENCIAS")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
