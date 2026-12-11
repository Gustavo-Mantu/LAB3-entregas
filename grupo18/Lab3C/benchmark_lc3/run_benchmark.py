"""
run_benchmark.py - Validación reproducible del benchmark LC-3 (fase 6).

Desde la raíz del proyecto:

    python3 -m benchmark_lc3.run_benchmark
    python3 benchmark_lc3/run_benchmark.py --benchmark /ruta/al/benchmark

Opciones:
    --benchmark DIR           carpeta con main_grupo27.asm y lib/ (por defecto
                              $LC3_BENCHMARK_DIR o /home/gregor/Escritorio/benchmark_actual)
    --salida DIR              dónde escribir el informe (por defecto benchmark_lc3/resultados)
    --referencias DIR         salidas de la cátedra (por defecto benchmark_lc3/referencias/catedra)
    --actualizar-manifiesto   reescribe los campos "derivado" y "estado" de manifest.json
    --silencioso              no muestra el avance

Código de salida: 0 si no hay fallos reales (ver validacion.real_failures), 1 si los
hay, 2 si no se encuentra el benchmark. Los archivos del benchmark solo se leen.
"""

import argparse
import json
import os
import sys

if __package__ in (None, ""):                      # ejecutado como script
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from benchmark_lc3.harness import DEFAULT_BENCHMARK_DIR  # noqa: E402
from benchmark_lc3.informe import write_reports  # noqa: E402
from benchmark_lc3.validacion import (  # noqa: E402
    MANIFEST_PATH,
    REFERENCES_DIR,
    load_manifest,
    real_failures,
    validate,
)

DEFAULT_OUTPUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultados")


def update_manifest(manifest, report, path=MANIFEST_PATH):
    """Escribe "derivado" y "estado" de cada módulo (no toca la configuración ni sha256)."""
    rows = {row["modulo"]: row for row in report["matriz"]}
    for module in manifest["modulos"]:
        row = rows.get(module["id"])
        if row is None:
            continue
        module["derivado"] = row["derivado"]
        module["estado"] = {level: {"estado": row[level]["estado"],
                                    "resumen": row[level]["error"] or row[level]["observacion"]
                                    or row[level]["evidencia"]}
                            for level in ("N1", "N2", "N3", "N4", "N5")}
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validación del benchmark LC-3 (fase 6)")
    parser.add_argument("--benchmark", default=DEFAULT_BENCHMARK_DIR)
    parser.add_argument("--salida", default=DEFAULT_OUTPUT)
    parser.add_argument("--referencias", default=REFERENCES_DIR)
    parser.add_argument("--actualizar-manifiesto", action="store_true")
    parser.add_argument("--silencioso", action="store_true")
    args = parser.parse_args(argv)

    if not os.path.isdir(args.benchmark):
        print(f"ERROR: no existe la carpeta del benchmark: {args.benchmark}", file=sys.stderr)
        return 2
    log = (lambda *_: None) if args.silencioso else (lambda m: print(f"... {m}", flush=True))
    manifest = load_manifest()
    report = validate(args.benchmark, manifest, args.referencias, log=log)
    failures = real_failures(report, manifest)
    write_reports(report, failures, args.salida)
    if args.actualizar_manifiesto:
        update_manifest(manifest, report)

    summary = report["resumen"]
    print("\nMatriz N1-N5 (38 archivos):")
    for level, counts in summary["niveles"].items():
        print(f"  {level}: " + ", ".join(f"{k} {v}" for k, v in counts.items() if v))
    c5, c6 = summary["c5"], summary["c6"]
    print(f"C5: {c5['ok']}/{c5['casos']} correctos ({c5['por_tolerancia']} por tolerancia), "
          f"{c5['error']} con error")
    print(f"C6: {c6['terminan_en_halt']}/{c6['operaciones']} en HALT; contrato OK "
          f"{c6['contrato_ok']}, ERROR {c6['contrato_error']}, BLOQUEADO {c6['contrato_bloqueado']}")
    roots = summary["raices"]
    print(f"Raíces: {roots['total']} con validación total, {roots['parcial']} con validación "
          f"parcial, {roots['error']} con error (" +
          ", ".join(f"{k} {v['presentacion']}" for k, v in roots["casos"].items()) + ")")
    print(f"Informe: {os.path.join(args.salida, 'informe.md')}")
    if failures:
        print(f"\nFALLOS REALES ({len(failures)}):")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print("\nSin fallos reales. Las diferencias conocidas del benchmark figuran como ERROR en "
          "la matriz.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
