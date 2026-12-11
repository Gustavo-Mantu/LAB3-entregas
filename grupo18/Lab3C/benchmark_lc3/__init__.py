"""
benchmark_lc3 - Validación del subsistema LC-3 (lc3/) con el benchmark de la cátedra.

Herramienta de la fase 6. No forma parte del núcleo lc3/: lo usa como cualquier otro
cliente (ensamblador, linker y CPU) y nunca modifica los archivos del benchmark.

    harness.py        infraestructura común: carga, N1-N3, ejecución con cobertura,
                      drivers y comparación de expectativas
    casos_c5.py       drivers por función pública (contratos citados del fuente)
    casos_c6.py       las 23 operaciones del bloque automático del menú
    casos_raices.py   g19 y g21 como raíces independientes
    validacion.py     arma la matriz N1-N5 y el informe
    run_benchmark.py  línea de comandos (ver docs/LC3_BENCHMARK.md)
"""
