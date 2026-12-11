#!/usr/bin/env python3
"""
Modelo de ciclos: estima el tiempo de ejecucion del benchmark, no solo las
instrucciones, con el MISMO modelo de ciclos por instruccion para la LC-3 y
para la ISA LOVELACE.

Tiempo = instrucciones x CPI x periodo del reloj. Cada instruccion usa solo las
etapas que necesita, un ciclo cada una: busqueda (IF), decodificacion (ID),
ejecucion (EX), acceso a memoria (MEM) y escritura del registro (WB):

  salto condicional o incondicional (BR, BRR, BRX, JMP, RET)  IF ID EX            3
  ALU, logicas, corrimientos, LEA, DBP, JSR, JSRR             IF ID EX WB         4
  guardado (ST, STR, STB, STBH)                                IF ID EX MEM        4
  carga (LD, LDR, LDB, LDBH)                                   IF ID EX MEM WB     5
  LDI / STI (LC-3, dos accesos a memoria)                                          7 / 6
  PUSH / POP de k registros                                    IF ID + k MEM + 1   3 + k
  TRAP y RTI (vector o PC y PSR en la pila)                                        6
  MUL, MULH, MULHU: multiplicador secuencial, un bit por ciclo IF ID 16xEX WB      19
  DIV, REM, DIVU, REMU: divisor secuencial, un bit por ciclo   IF ID 17xEX WB      20

El periodo del reloj se supone igual en las dos ISA: con instrucciones de varios ciclos
lo fija la etapa mas lenta (el acceso a memoria o la suma de 16 bits); el
multiplicador y el divisor secuenciales hacen una suma por ciclo, asi que no lo
alargan. Para ver cuanto depende el resultado de MUL y DIV, se repite el calculo
con MUL y DIV el doble de lentas.

Uso: python modelo_ciclos.py [salida.json]
"""
import json
import os
import sys
from collections import Counter

AQUI = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(AQUI)                              # carpeta lab3c/ de la entrega
SIM = os.path.join(LAB, "simulador")                     # simulador entregado
sys.path.insert(0, SIM)
sys.path.insert(0, os.path.join(AQUI, "lc3_ref"))
import lc3_ref as L3                      # noqa: E402
import simulador as S                     # noqa: E402
from isa import mnemonico                 # noqa: E402

CICLOS = {"salto": 3, "alu": 4, "guarda": 4, "carga": 5, "LDI": 7, "STI": 6, "trap": 6, "mul": 19, "div": 20}
CLASE = {}
for m in ("BR", "BRR", "BRX", "JMP", "RET", "NOP"):
    CLASE[m] = "salto"
for m in ("ADD", "ADDI", "SUB", "ADC", "ADDX", "AND", "ANDI", "OR", "XOR", "NOT", "LEA", "LSL", "LSR", "ASR",
          "RLC", "DBP", "JSR", "JSRR"):
    CLASE[m] = "alu"
for m in ("ST", "STR", "STB", "STBH"):
    CLASE[m] = "guarda"
for m in ("LD", "LDR", "LDB", "LDBH"):
    CLASE[m] = "carga"
for m in ("TRAP", "RTI"):
    CLASE[m] = "trap"
for m in ("MUL", "MULH", "MULHU"):
    CLASE[m] = "mul"
for m in ("DIV", "REM", "DIVU", "REMU"):
    CLASE[m] = "div"
CLASE["LDI"], CLASE["STI"] = "LDI", "STI"
LC3_OP = {0: "BR", 1: "ADD", 2: "LD", 3: "ST", 4: "JSR", 5: "AND", 6: "LDR", 7: "STR", 8: "RTI", 9: "NOT",
          10: "LDI", 11: "STI", 12: "JMP", 14: "LEA", 15: "TRAP"}


def raiz(m):
    """Mnemonico base: BRnzp -> BR, BRRz -> BRR, BRNC -> BRX."""
    if m.startswith("BRR"):
        return "BRR"
    if m in ("BRC", "BRNC", "BRV", "BRNV", "BRHI", "BRLS"):
        return "BRX"
    if m.startswith("BR"):
        return "BR"
    return m


def ciclos_g23(w, mult=1):
    """(clase, ciclos) de una instruccion de la ISA LOVELACE."""
    m = raiz(mnemonico(w))
    if m in ("PUSH", "POP"):
        return "pila", 3 + bin(w & 0xFF).count("1")
    c = CICLOS[CLASE[m]]
    return CLASE[m], (c * mult if CLASE[m] in ("mul", "div") else c)


def resumen(hits, ciclos_de, por_clase=None):
    n = c = 0
    for a, k in hits.items():
        clase, ci = ciclos_de(a)
        n += k
        c += k * ci
        if por_clase is not None:
            por_clase[clase] = por_clase.get(clase, 0) + k * ci
    return n, c


def medir_lc3(main, lib):
    p = L3.Program(main, lib)
    so = L3.Program(os.path.join(AQUI, "lc3_ref", "lc3os.asm"), None)
    cpu = L3.CPU(p, so, max_steps=200_000_000)
    cpu.run()
    usuario = Counter({a: k for a, k in cpu.hits.items() if a >= 0x3000})
    so_h = Counter({a: k for a, k in cpu.hits.items() if a < 0x3000})

    def cic(a):
        clase = CLASE[LC3_OP[cpu.mem[a] >> 12]]
        return clase, CICLOS[clase]
    clases = {}
    return resumen(usuario, cic, clases), resumen(so_h, cic), clases


def medir_g23(hexpath, mult=1):
    so = S.cargar_imagen(os.path.join(SIM, "so_g23.hex"))
    cpu = S.CPU(S.cargar_imagen(hexpath), so, "", 200_000_000)
    cpu.run()

    def cic(a):
        return ciclos_g23(cpu.rw(a), mult)
    clases = {}
    return resumen(cpu.hits, cic, clases), resumen(cpu.hits_so, cic), clases


def main(salida=None):
    lc3_main = os.path.join(AQUI, "benchmark_lc3", "main_benchmark.asm")
    lc3_lib = os.path.join(AQUI, "benchmark_lc3", "lib")
    g23_hex = os.path.join(LAB, "benchmark", "benchmark_g23.hex")
    (n3, c3), (n3s, c3s), cl3 = medir_lc3(lc3_main, lc3_lib)
    (ng, cg), (ngs, cgs), clg = medir_g23(g23_hex)
    (_, cg2), _, _ = medir_g23(g23_hex, mult=2)
    filas = [("LC-3 original", n3, c3, n3s, c3s), ("LOVELACE", ng, cg, ngs, cgs)]
    print(f"{'':16s} {'Instr.':>9s} {'Ciclos':>10s} {'CPI':>5s}   {'Instr. SO':>9s} {'Ciclos SO':>10s}")
    for nom, n, c, ns, cs in filas:
        print(f"{nom:16s} {n:9,d} {c:10,d} {c / n:5.2f}   {ns:9,d} {cs:10,d}")
    print(f"Mejora en instrucciones: {n3 / ng:.2f} veces;  en ciclos (tiempo): {c3 / cg:.2f} veces")
    print(f"Con MUL y DIV el doble de lentas: {cg2:,d} ciclos, mejora {c3 / cg2:.2f} veces")
    print(f"Incluyendo el sistema operativo: {(c3 + c3s) / (cg + cgs):.2f} veces")
    res = {"modelo": CICLOS,
           "lc3": {"instrucciones": n3, "ciclos": c3, "instr_so": n3s, "ciclos_so": c3s, "por_clase": cl3},
           "g23": {"instrucciones": ng, "ciclos": cg, "instr_so": ngs, "ciclos_so": cgs, "ciclos_muldiv_x2": cg2,
                   "por_clase": clg}}
    if salida:
        json.dump(res, open(salida, "w", encoding="utf-8"), indent=1)
    return res


if __name__ == "__main__":
    main(*sys.argv[1:2])
