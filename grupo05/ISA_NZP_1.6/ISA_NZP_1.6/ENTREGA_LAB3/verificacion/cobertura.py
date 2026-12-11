#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cobertura.py - Que lineas de codigo de benchmark/ ejecutan el benchmark automatico + el fuzz.
    python cobertura.py [N_casos_fuzz] [semilla] [--lineas archivo.asm]"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))  # raíz: ensamblador, simulador, isa
import os, random, sys, collections
import ensamblador
from simulador import SimuladorLC3Exp
import fuzz_interactivo as F

AQUI = os.path.dirname(os.path.abspath(__file__))      # carpeta verificacion/
RAIZ = os.path.dirname(AQUI)                            # raíz de la entrega

def correr(ruta, entrada, maxi):
    a = ensamblador.Ensamblador("nuevo")
    b = a.ensamblar_archivos([ruta])
    return a, b

def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 150
    rnd = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 1)
    ver = sys.argv[sys.argv.index("--lineas") + 1] if "--lineas" in sys.argv else None
    visto = collections.defaultdict(set)      # archivo -> lineas ejecutadas
    total = collections.defaultdict(set)
    for ruta, ent, mx in [(os.path.join(RAIZ, "benchmark", "main_grupo27.asm"), "", 20_000_000)] + \
                         [(os.path.join(RAIZ, "benchmark", "main_interactivo.asm"), F.generar(rnd), 3_000_000) for _ in range(n)]:
        a, b = (cache.get(ruta) if (cache := globals().setdefault("_c", {})) and ruta in cache else (None, None))
        if a is None:
            a, b = correr(ruta, ent, mx)
            _c[ruta] = (a, b)
        por = {it.addr: it for it in a.items}
        sim = SimuladorLC3Exp(entrada=ent, eco=False, max_instrucciones=mx)
        sim.cargar_bytes(b)
        sim.perfilar = True
        sim.run()
        for it in a.items_instruccion():
            total[os.path.basename(it.linea.archivo)].add(it.linea.nro)
        for pc in sim.perfil_pc:
            it = por.get(pc)
            if it is not None:
                visto[os.path.basename(it.linea.archivo)].add(it.linea.nro)
    print(f"{'archivo':44s} {'instr':>6s} {'ejec':>6s}  cobertura")
    for f in sorted(total):
        t, v = len(total[f]), len(visto[f])
        print(f"{f:44s} {t:6d} {v:6d}  {100.0 * v / t:5.1f}%")
    if ver:
        print(f"\nLineas NO ejecutadas en {ver}:")
        for nro in sorted(total[ver] - visto[ver]):
            print("  ", nro)
if __name__ == "__main__":
    main()
