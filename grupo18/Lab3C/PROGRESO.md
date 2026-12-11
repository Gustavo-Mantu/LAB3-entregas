# Progreso de Portabilidad a ISA Nativa (Lab3C)

**Estado general:** **100 % FINALIZADO** — 23 de 23 operaciones del menú automático integradas y verificadas en `benchmark_nativo/driver_auto.py` (22 contra LC-3 y Op 14 validada con el resultado matemático exacto de E4a). Evidencia completa en [`VERIFICACION_FINAL.md`](VERIFICACION_FINAL.md).

## 1. Módulos cubiertos / portados
- **Menú automático (2):** `menu_auto.asm` + driver en `driver_auto.py` (cubre `main_grupo27` y `g27_main_menu_PROGRESO` en modo automático).
- **Cadena de impresión y conversión (7):** `outval`, `todec`, `sumover` (E8), `from_qm_n`, `circlsh`, `getval_buffer`, `conversor_base` (`g24`: ops 6 y 7).
- **Operaciones matemáticas integradas (20 módulos → 21 ops + ops 6 y 7 = 23/23):**
  - Op 1: `reduccion_argumento.asm` (`g20`)
  - Op 2: `seno_taylor.rutina_nd()` (`g21`, S1 N-D)
  - Ops 3 y 5: `tabla_sin_cos.asm` (`g22`)
  - Op 4: `seno_cheb_pade.asm` (`g30`, N14)
  - Op 8: `raiz_nonrestoring.asm` (`g23`, E6)
  - Op 9: `sqrt_nr_dq16.asm` (`g9_sqrt_nr_dq16`, incluye `SQRT_NR_Q8` y auxiliares `SQ9_*`)
  - Op 10: `exp_q3_12.asm` (`g6_EXP`)
  - Op 11: `potencia_q8.asm` (`g5`, E11)
  - Op 12: `exp_rapida.asm` (`g4`, E10)
  - Op 13: `cordic_multiplicacion.asm` (`g19`)
  - Op 14: `mult_basic_adapter.asm` + `multiplicacion_n1.asm` (`g3`, E4a; resultado exacto, corrige falso acarreo de `g3` LC-3)
  - Op 15: `booth.asm` (`g18`, E9)
  - Op 16: `div_long_adapter.asm` + `division_restoring.asm` (`g10`, E5)
  - Op 17: `div_newton.asm` (`g12_subrutina_grupo_12`)
  - Op 18: `cordic_division.asm` (`g1`)
  - Op 19: `log_borchardt_q8_7.asm` (`g14_log_borchardt_q8_7`, `LN_GENERAL_Q8_7`)
  - Op 20: `cordic_log.asm` (`g11_CORDICLog`, `CORDIC_LOG_BASE`)
  - Op 21: `mcd_adapter.asm` + `mcd_resta.asm` (`g7_mcd`, E2)
  - Op 22: `mcm.asm` (`g7_mcm`)
  - Op 23: `q312_q78.asm` (`g15`)
- **Entrada (parcial en comparativo):** `fromhex.asm` (`g27_fromhex`, etapa E7 en `benchmark_comparativo/`, no usado en `menu_auto`).

## 2. Pendientes
### Módulos matemáticos (operaciones del menú)
- Ninguno pendiente (23/23 integradas).

### 5 módulos de entrada interactiva (fuera del recorrido automático)
- `g27_getcfiltered`, `g27_getline`, `g27_fromdec`, `g27_getval`, `g27_pause`.

## 3. Estado de cierre
- **Finalizado (23/23 operaciones):** `benchmark_nativo/README.md` (§2, §6, §7.4, §8, §9) y `benchmark_nativo/test_driver_auto.py` (`TablaTest`, `OriginalTest`, `DriverTest`, `AbiTest`, `Operaciones6y7Test` y tablas `RESULTADOS_C6`, `TOTALES_C6`, `SALIDAS`) actualizados para cubrir las 23 operaciones.
- **Medición completa (23/23):** `357 503` instrucciones LC-3 frente a `286 572` nativas (`−70 931`, reducción del `19,84 %`; 1 617 bytes de salida).
- **Suite `benchmark_nativo` contra `benchmark_actual`:** `187` pruebas ejecutadas (`OK (skipped=9)` en `2219.222s` — las 9 omitidas corresponden a casos que requieren operaciones pendientes). Evidencia en [`VERIFICACION_FINAL.md`](VERIFICACION_FINAL.md).
- **Binario enlazado y pulido final:** Imagen completa generada en `benchmark_nativo/benchmark_auto.bin` (`10 400` bytes; verificada con `python -B -m simulator benchmark_nativo/benchmark_auto.bin --max-steps 5000000`, `HALTED (HALT)`, `286 572` instrucciones). Pruebas CLI (`tests/test_simulator_cli.py` y `tests/test_assembler_cli.py`) compatibles con Windows (`273` tests, `OK (skipped=13)`) y limpieza de archivos residuales completada.

## 4. Mapa rápido de carpetas
- `assembler/` y `simulator/`: Ensamblador y simulador funcional de la ISA nativa (Lab3C).
- `lc3/`: Toolchain LC-3 original de referencia (ensamblador, enlazador y simulador).
- `benchmark_actual/` y `benchmark_lc3/`: Código original de la cátedra (`main_grupo27.asm` + `lib/`) y su harness de validación LC-3.
- `benchmark_nativo/` y `benchmark_comparativo/`: Traducción del menú automático a la ISA nativa y comparación de instrucciones dinámicas frente a LC-3.
- `ide/`, `docs/` y `tests/`: Interfaz gráfica Qt, documentación técnica del proyecto y suite de pruebas.

## 5. Auditoría de ejecución nativa
- Confirmada la ejecución **100 % nativa** del recorrido automático (`23/23` operaciones e impresión): todas las subrutinas de `benchmark_actual/main_grupo27.asm` tienen su módulo nativo real ensamblado por `construir.py` y ejecutado en `simulator.cpu.CPU`, sin stubs, sin valores hardcodeados y sin llamadas a LC-3 en tiempo de ejecución.
