#!/usr/bin/env python3
"""
Prueba del modo INTERACTIVO del menu del Grupo 27 (entrada por teclado).

Ejecuta el mismo guion de teclas en la LC-3 original (simulador de referencia,
con su sistema operativo) y en la ISA G23 (version optimizada, ensamblada con
-O -D -S), y compara la salida de consola completa. Cubre el codigo que el modo
automatico del benchmark no ejecuta: menus, lectura de numeros, buffers.

Uso: python interactivo.py [guion.txt ...]   (por defecto todos los de interactivo/)
     python interactivo.py --ver "teclas"    (muestra la salida de la LC-3)
"""
import glob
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

MAIN = os.path.join(AQUI, "interactivo", "main_interactivo.asm")
LIB_LC3 = os.path.join(ADIC, "benchmark_lc3", "lib")
LIB_G23 = os.path.join(LAB3C, "benchmark", "lib")


def correr_lc3(teclas):
    p = L3.Program(MAIN, LIB_LC3)
    so = L3.Program(os.path.join(ADIC, "lc3_ref", "lc3os.asm"), None)
    c = L3.CPU(p, so, entrada_teclado=teclas, max_steps=20_000_000)
    c.fin_sin_teclado = True
    c.run()
    return "".join(c.out), c.count - c.count_os


_G23 = None


def correr_g23(teclas):
    global _G23
    if _G23 is None:
        lista = None
        cad = os.path.join(LAB3C, "benchmark", "cadenas_empaquetadas.json")
        if os.path.exists(cad):
            import json
            lista = [(c["modulo"], c["etiqueta"]) for c in json.load(open(cad, encoding="utf-8"))["cadenas"]]
        pg = GA.Program(MAIN, LIB_G23, optimizar=True, sin_muerto=True, empaquetar=lista)
        base = os.path.join(AQUI, "interactivo", "_main_g23")
        pg.write(base)
        _G23 = GS.cargar_imagen(base + ".hex")
    so = GS.cargar_imagen(os.path.join(SIM, "so_g23.hex"))
    c = GS.CPU(_G23, so, teclas, 20_000_000)
    c.fin_sin_teclado = True
    try:
        c.run()
        err = None
    except GS.Excepcion as e:
        err = str(e)
    return "".join(c.out), c.count, err


def leer_guion(path):
    """Archivo de texto: cada linea es lo que se teclea; '\n' final = Enter.
    Las lineas que empiezan con '#' son comentarios."""
    teclas = []
    for line in open(path, encoding="utf-8").read().splitlines():
        if line.startswith("#"):
            continue
        teclas.append(line.replace("<ENTER>", "\n").replace("<ESC>", "\x1b"))
    return "".join(teclas)


def main(argv):
    if len(argv) > 1 and argv[1] == "--ver":
        t = argv[2] if len(argv) > 2 else ""
        out, n = correr_lc3(t.replace("<ENTER>", "\n").replace("<ESC>", "\x1b"))
        print(out)
        print(f"--- {n} instrucciones")
        return 0
    guiones = argv[1:] or sorted(glob.glob(os.path.join(AQUI, "interactivo", "*.txt")))
    malos = 0
    for g in guiones:
        teclas = leer_guion(g)
        o3, n3 = correr_lc3(teclas)
        og, ng, err = correr_g23(teclas)
        ok = (o3 == og) and not err
        malos += not ok
        print(f"{os.path.basename(g):32s} {'IGUAL' if ok else 'DIFIERE'}   LC-3 {n3:8d}  G23 {ng:8d}"
              + (f"   EXCEPCION: {err}" if err else ""))
        if not ok and not err:
            for i, (a, b) in enumerate(zip(o3, og)):
                if a != b:
                    print("   LC-3:", repr(o3[max(0, i - 80):i + 80]))
                    print("   G23 :", repr(og[max(0, i - 80):i + 80]))
                    break
            else:
                print("   longitudes", len(o3), len(og))
    print("RESULTADO:", "TODO IGUAL" if malos == 0 else f"{malos} GUIONES DIFIEREN")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
