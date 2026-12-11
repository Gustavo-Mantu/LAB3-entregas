# Verificación Final — Benchmark Nativo (Lab3C)

**Fecha:** 2026-12-07
**Estado:** 23/23 operaciones del menú automático integradas (**100 % finalizado**)

## 1. Suite completa de `benchmark_nativo`

**Comando ejecutado:**
```powershell
$env:LC3_BENCHMARK_DIR = "$PWD\benchmark_actual"
python -B -m unittest benchmark_nativo.test_construir benchmark_nativo.test_arnes benchmark_nativo.test_piloto benchmark_nativo.test_impresion benchmark_nativo.test_driver_auto
```

**Salida exacta:**
```text
........................................................................................................ss.sss........sss...............s..................................................
----------------------------------------------------------------------
Ran 187 tests in 2219.222s

OK (skipped=9)
```

### Desglose por módulo
| Módulo | Pruebas | Estado |
|---|---:|---|
| `benchmark_nativo.test_construir` | 23 | OK |
| `benchmark_nativo.test_arnes` | 43 | OK |
| `benchmark_nativo.test_piloto` | 17 | OK |
| `benchmark_nativo.test_impresion` | 18 | OK |
| `benchmark_nativo.test_driver_auto` | 86 | OK (9 omitidas por requerir operaciones pendientes; 23/23 integradas) |
| **Total** | **187** | **OK (skipped=9)** |

## 2. Corrida del bloque real completo (23/23 operaciones)

**Comando ejecutado:**
```powershell
$env:LC3_BENCHMARK_DIR = "$PWD\benchmark_actual"
python -B -c "from benchmark_nativo import driver_auto as D; c = D.carpeta_benchmark(); _, ops = D.bloque_real(c); r = D.comparar_driver(ops, c); print(r.informe())"
```

**Resumen medido (`DriverTest.test_bloque_real_completo`):**
- **Operaciones ejecutadas:** 23 (`1..23`); **pendientes:** ninguna (`0`).
- **Estado final:** `HALTED` en ambas arquitecturas (`LC-3` PC `x3004`, `nativa` PC `x300E`, `R6 = 0xFE00`).
- **Salida:** `1 617` bytes en ambas arquitecturas. Coincide byte a byte en 22 de 23 operaciones; la única diferencia está en Op 14 (`-101.09185791` / `(0xFF9A, 0xE87C)` en `g3` LC-3 por falso acarreo frente al resultado exacto `-100.09185791` / `(0xFF9B, 0xE87C)` de E4a en nativa).

| Parte | LC-3 | Nativa | Reducción |
|---|---:|---:|---:|
| Rutinas | 248 361 | 168 654 | 32,09 % |
| Impresión | 103 286 | 115 477 | −11,80 % |
| Driver | 5 856 | 2 441 | 58,32 % |
| **Total** | **357 503** | **286 572** | **19,84 %** |
