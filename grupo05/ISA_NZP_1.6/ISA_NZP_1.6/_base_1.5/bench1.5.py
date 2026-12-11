#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
benchmark.py - Arnés de pruebas y análisis de rendimiento para la ISA-NZP.

Ensambla y simula un programa (o una carpeta de programas), y genera un
reporte del uso de instrucciones, separando las clásicas de la LC-3 y las
nuevas de la ISA-NZP.

Uso:
    python benchmark.py principal.asm [modulo.asm ...]
    python benchmark.py --carpeta lib -r
    python benchmark.py principal.asm --entrada "5\n3\n" --traza

Opciones:
    --carpeta DIR       Ensambla y simula todos los .asm de la carpeta.
    -r, --recursivo     Busca en subcarpetas (con --carpeta).
    --entrada TEXTO     Entrada para GETC/IN.
    --perfil            Muestra el desglose de instrucciones por etiqueta.
    --pila 0xFE00       Valor inicial de R6.
    --max N             Límite de instrucciones por simulación.
    --permitir-sqr      Habilita la instrucción SQR.
"""
import argparse
import os
import re
import sys
import time
from collections import Counter

import ensamblador
import isa
from simulador import SimuladorLC3Exp, ErrorSimulador

# Conjuntos de instrucciones para clasificar
INSTR_CLASICAS = {
    "ADD", "AND", "NOT", "BR", "JMP", "RET", "JSR", "JSRR", "LEA", "RTI", 
    "TRAP", "LD", "ST", "NOP", "HALT", "GETC", "OUT", "PUTS", "IN", "PUTSP"
}
INSTR_NUEVAS = {
    "LDB", "STB", "LDH", "STH", "MUL", "DIV", "MOD", "SHF", "SQR", 
    "LDR", "STR", "MOV", "SHL", "SHR", "SAR", "LDBL", "LDBH", "STBL", "STBH"
}

def clasificar_instrucciones(histograma):
    """Separa el histograma en clásicas y nuevas."""
    clasicas = Counter()
    nuevas = Counter()
    otras = Counter()

    for mn, count in histograma.items():
        if mn in INSTR_CLASICAS:
            clasicas[mn] += count
        elif mn in INSTR_NUEVAS:
            nuevas[mn] += count
        else:
            otras[mn] += count
            
    total_clasicas = sum(clasicas.values())
    total_nuevas = sum(nuevas.values())
    total_otras = sum(otras.values())
    total = total_clasicas + total_nuevas + total_otras

    return {
        "clasicas": clasicas,
        "nuevas": nuevas,
        "otras": otras,
        "total_clasicas": total_clasicas,
        "total_nuevas": total_nuevas,
        "total_otras": total_otras,
        "total": total
    }

def correr_benchmark(ruta_asm, modulos=None, entrada="", max_inst=5_000_000, pila=isa.PILA_INICIAL, perfil=False):
    """Ensambla y simula un archivo, devolviendo un diccionario con los resultados."""
    modulos = modulos or []
    rutas_asm = [ruta_asm] + modulos
    res = {
        "archivo": ruta_asm,
        "ok": False,
        "error": None,
        "tiempo_asm": 0.0,
        "tiempo_sim": 0.0,
        "instrucciones": 0,
        "histograma": Counter(),
        "clasificacion": None,
        "salida": "",
        "perfil": None
    }

    # 1. Ensamblado
    t0 = time.perf_counter()
    try:
        asm = ensamblador.Ensamblador(modo="nuevo")
        binario = asm.ensamblar_archivos(rutas_asm)
        res["tiempo_asm"] = time.perf_counter() - t0
    except ensamblador.ErrorEnsamblador as e:
        res["error"] = f"Error de ensamblado:\n" + "\n".join(e.errores)
        return res
    except Exception as e:
        res["error"] = f"Excepción en ensamblador: {e}"
        return res

    # 2. Simulación
    t0 = time.perf_counter()
    try:
        sim = SimuladorLC3Exp(entrada=entrada, eco=False, max_instrucciones=max_inst, pila_inicial=pila)
        sim.cargar_bytes(binario)
        sim.perfilar = perfil
        if perfil:
            # Simulamos que cargamos un .sym usando los símbolos del ensamblador
            sims = [(addr, nombre) for nombre, addr in asm.todos_simbolos]
            sim.simbolos = sorted(sims)
            
        sim.run()
        res["tiempo_sim"] = time.perf_counter() - t0
    except Exception as e:
        res["error"] = f"Excepción en simulador: {e}"
        return res

    # 3. Resultados
    res["ok"] = True
    res["instrucciones"] = sim.instrucciones
    res["histograma"] = sim.histograma
    res["clasificacion"] = clasificar_instrucciones(sim.histograma)
    res["salida"] = "".join(sim.salida)
    if perfil:
        res["perfil"] = sim.perfil_por_simbolo()
        
    if sim.motivo != "HALT":
        res["error"] = f"Simulación terminó con: {sim.motivo} {sim.error or ''}"

    return res

def imprimir_reporte(res, detallado=True):
    """Imprime un reporte formateado en consola."""
    print("=" * 70)
    print(f" BENCHMARK: {os.path.basename(res['archivo'])}")
    print("=" * 70)
    
    if not res["ok"]:
        print(f" [FALLÓ] {res['error']}")
        return
        
    c = res["clasificacion"]
    print(f" Tiempo de ensamblado  : {res['tiempo_asm']*1000:.2f} ms")
    print(f" Tiempo de simulación  : {res['tiempo_sim']*1000:.2f} ms")
    print(f" Instrucciones totales : {res['instrucciones']}")
    
    if res["error"]:
        print(f" Aviso                : {res['error']}")
        
    print("-" * 70)
    print(" DISTRIBUCIÓN DE INSTRUCCIONES")
    print("-" * 70)
    
    tot = c["total"] or 1
    pct_clas = (c["total_clasicas"] / tot) * 100
    pct_nuev = (c["total_nuevas"] / tot) * 100
    pct_otras = (c["total_otras"] / tot) * 100
    
    print(f" Clásicas LC-3 : {c['total_clasicas']:>8}  ({pct_clas:5.1f}%)")
    print(f" Nuevas NZP    : {c['total_nuevas']:>8}  ({pct_nuev:5.1f}%)")
    if pct_otras > 0:
        print(f" Otras         : {c['total_otras']:>8}  ({pct_otras:5.1f}%)")
    
    print("-" * 70)
    if detallado:
        print(" Top Instrucciones Clásicas:")
        for k, v in c["clasicas"].most_common(5):
            print(f"    {k:<10} : {v:>8}  ({(v/tot)*100:5.1f}%)")
        print("\n Top Instrucciones Nuevas (NZP):")
        for k, v in c["nuevas"].most_common(5):
            print(f"    {k:<10} : {v:>8}  ({(v/tot)*100:5.1f}%)")
            
    if res["perfil"]:
        print("-" * 70)
        print(" Instrucciones por etiqueta (Top 10):")
        for k, v in sorted(res["perfil"].items(), key=lambda x: -x[1])[:10]:
            print(f"    {k:<20} : {v:>8}  ({(v/tot)*100:5.1f}%)")
            
    print("\n Salida del programa:")
    salida = res["salida"].strip()
    if not salida:
        print("    (Sin salida)")
    else:
        for linea in salida.split("\n"):
            print(f"    | {linea}")
    print("=" * 70 + "\n")

def buscar_asm(carpeta, recursivo=False):
    rutas = []
    if recursivo:
        for raiz, _, archivos in os.walk(carpeta):
            rutas += [os.path.join(raiz, f) for f in archivos if f.lower().endswith(".asm")]
    else:
        rutas = [os.path.join(carpeta, f) for f in os.listdir(carpeta) if f.lower().endswith(".asm")]
    return sorted(rutas, key=lambda r: r.lower())

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Arnés de pruebas y benchmark para la ISA-NZP")
    ap.add_argument("archivos", nargs="*", help="principal.asm [modulos.asm ...]")
    ap.add_argument("--carpeta", metavar="DIR", help="procesar todos los .asm de la carpeta")
    ap.add_argument("-r", "--recursivo", action="store_true")
    ap.add_argument("--entrada", default="", help="entrada para el programa")
    ap.add_argument("--max", type=int, default=5_000_000)
    ap.add_argument("--pila", type=lambda x: int(x,0), default=isa.PILA_INICIAL)
    ap.add_argument("--perfil", action="store_true")
    ap.add_argument("--permitir-sqr", action="store_true")
    args = ap.parse_args(argv)

    if args.permitir_sqr:
        isa.CONFIG["sqr"] = True

    entrada = args.entrada.encode().decode("unicode_escape")

    if args.carpeta:
        if not os.path.isdir(args.carpeta):
            print(f"No existe la carpeta {args.carpeta}", file=sys.stderr)
            return 1
        rutas = buscar_asm(args.carpeta, args.recursivo)
        if not rutas:
            print(f"No hay archivos .asm en {args.carpeta}", file=sys.stderr)
            return 1
            
        print(f"Corriendo benchmark para {len(rutas)} archivos...")
        resultados = []
        for r in rutas:
            res = correr_benchmark(r, entrada=entrada, max_inst=args.max, pila=args.pila, perfil=args.perfil)
            resultados.append(res)
            imprimir_reporte(res, detallado=False)
            
        # Resumen final
        print("=" * 70)
        print(f" RESUMEN GLOBAL ({len(resultados)} archivos)")
        print("=" * 70)
        print(f" {'Archivo':<30} | {'Estado':<8} | {'Instr':>8} | {'% Nuevas':>8}")
        print("-" * 70)
        for r in resultados:
            nombre = os.path.basename(r["archivo"])
            if r["ok"]:
                pct = (r["clasificacion"]["total_nuevas"] / (r["clasificacion"]["total"] or 1)) * 100
                print(f" {nombre:<30} | {'OK':<8} | {r['instrucciones']:>8} | {pct:>7.1f}%")
            else:
                print(f" {nombre:<30} | {'FALLO':<8} | {'-':>8} | {'-':>8}")
        return 0

    if not args.archivos:
        ap.error("Indique un archivo .asm o use --carpeta DIR")
        
    principal = args.archivos[0]
    modulos = args.archivos[1:]
    
    res = correr_benchmark(principal, modulos, entrada, args.max, args.pila, args.perfil)
    imprimir_reporte(res, detallado=True)
    return 0 if res["ok"] else 1

if __name__ == "__main__":
    sys.exit(main())