# Optimización del Benchmark Nativo (`optimizacion-benchmark`)

Este trabajo optimiza el código assembly del benchmark en `benchmark_nativo/programas/` (incluyendo `seno_taylor.asm`, ya consolidado junto con los demás módulos del benchmark nativo) sobre la **ISA nativa ya implementada**, sin modificar la ISA ni el simulador en este paso.

## Línea base (desde `desarrollo-ide`)

- **Instrucciones ejecutadas (23 operaciones)**: **286.572**
  - Driver (`menu_auto` + `principal`): **2.441**
  - Cadena de impresión (`outval` + `todec` + `sumover` + `from_qm_n` + `circlsh`): **115.477**
  - Rutinas matemáticas: **168.654**
- **Tamaño de binario**: **10.400 B** en `benchmark_auto.bin` (10.398 B de imagen + 2 B de cabecera; 10.450 B usados en memoria al ejecutar)
- **Salida estándar**: **1.617 bytes**

## Perfilado por módulo (23 operaciones)

| Módulo | Instrucciones | % Total | Tamaño (B) |
|---|---:|---:|---:|
| `seno_nd` (`seno_taylor.asm`) | 142.098 | 49,6% | 604 |
| `sumover` | 55.326 | 19,3% | — |
| `todec` | 50.242 | 17,5% | 502 |
| `circlsh` | 6.542 | 2,3% | — |
| `cordic_mult_g19` | 5.487 | 1,9% | 630 |
| `exp_g6` | 4.991 | 1,7% | 1.070 |
| `sqrt_nr_dq16_g9` | 4.247 | 1,5% | 544 |
| `cordic_log_g11` | 2.627 | 0,9% | 320 |
| `log_borchardt_g14` | 2.522 | 0,9% | 756 |
| `menu_auto` | 2.434 | 0,8% | 1.830 |
| `div_newton_g12` | 2.313 | 0,8% | 448 |
| `outval` | 2.029 | 0,7% | — |
| `from_qm_n` | 1.338 | 0,5% | — |
| Resto (`seno_cheb_pade_g30`, `tabla_sin_cos_g22`, etc.) | 4.376 | 1,5% | — |

## Propuestas de optimización identificadas

1. **`seno_nd` (`benchmark_nativo/programas/seno_taylor.asm`)**
   - Unificar los 4 bucles duplicados de multiplicación por sumas repetidas $O(N)$ (`BUCLE_T4_MULT`, `BUCLE_QUINTO`, `BUCLE_CUADRADO`, `BUCLE_CUBO` + acarreos) en una sola subrutina binaria shift-and-add $O(16)$ con `SHL`/`SHR`.
   - Reemplazar `BUCLE_DIV4096` por desplazamiento nativo `SHR #12` / `SHL #4` y `BUCLE_DIV1800` por división binaria con `SHL`/`CMP`/`SUB`.
   - **Impacto estimado**: ~139.000 instrucciones menos (~48,5% del total) y ~250–300 B menos de código, manteniendo resultados bit a bit.

2. **Cadena de impresión: `todec.asm` + `sumover`**
   - Eliminar el overhead de `LEA+LDW+JSRR SUMOVER`, el marco de pila en `SUMOVER` y la recarga de `R7` en `todec_dec_loop1`/`todec_dec_loop2` haciendo *inline* la suma de 32 bits con acarreo (`CMP`/`ADD`/`SUB`) y manteniendo `[fraccion_h, fraccion_l]` en registros durante `todec_dec_loop2`.
   - Usar `OR R0, R0, #2` nativo (en lugar de `NOT; AND #-3; NOT`) y `SHL` para el desplazamiento de 48 bits en `todec_dec_loop1`.
   - **Impacto estimado**: ~80.000–95.000 instrucciones menos en impresión y eliminación de punteros duplicados (`sub_sumover_*`, `p_base_*`, `p_expr_*`).

3. **`from_qm_n.asm` / `outval.asm` y rutinas matemáticas medianas (`cordic_mult_g19`, `exp_g6`, `sqrt_nr_dq16_g9`)**
   - En `FROM_QM_N`, reemplazar las 2 llamadas en bucle a `CIRCLSH` (6.542 instr) por desplazamientos nativos `SHL`/`SHR`/`SAR`.
   - Sustituir `LEA+LDW+JSRR` estáticos por `JSR` directo y secuencias `NOT+ADD` / bucles de desplazamiento en `outval`, `cordic_mult_g19`, `exp_g6` y `sqrt_nr_dq16_g9` por `SUB`/`CMP`/`SHL`/`SHR`.
   - **Impacto estimado**: ~6.500 instrucciones menos en `from_qm_n`/`circlsh` más ~4.000–7.000 instrucciones y reducción de tamaño en memoria en rutinas matemáticas.

## Convención de nomenclatura (`<número><letra>`)
- `<número>`: frente o módulo (`1` = `from_qm_n.asm` / `circlsh`; `2` = `todec.asm` y cadena de impresión asociada; `3` = `seno_taylor.asm` / `seno_nd`; `4+` = otras rutinas matemáticas o ajustes puntuales).
- `<letra>`: subpaso o micro-iteración dentro del mismo frente (`a`, `b`, `c`...).
- Regla: si cambia el módulo principal, se incrementa `<número>`; si se continúa el mismo frente en un paso acotado, se mantiene `<número>` y avanza `<letra>`.

## Bitácora de iteraciones

| Iteración | Módulo | Instr. Antes | Instr. Después | Bytes .bin | Tests |
|---|---|---:|---:|---:|---|
| 1 | `from_qm_n` (`from_qm_n.asm`) | 286.572 | 280.018 | 10.414 | `test_impresion.py` + `test_driver_auto.py` OK (12 ok, 92 skipped por falta de `LC3_BENCHMARK_DIR`); salida `benchmark_auto.bin` 1.617 B idéntica |
| 2a | `todec` (`todec.asm`, inline `SUMOVER`) | 280.018 | 214.502 | 10.382 | `test_impresion.py` + `test_driver_auto.py` OK (12 ok, 92 skipped por falta de `LC3_BENCHMARK_DIR`); salida `benchmark_auto.bin` 1.617 B idéntica |
| 2b | `todec` (`todec.asm`, fast-path `expr_h` y bucle 16-bit en `todec_dec_loop2`) | 214.502 | 213.576 | 10.444 | `test_impresion.py` + `test_driver_auto.py` OK (12 ok, 92 skipped por falta de `LC3_BENCHMARK_DIR`); salida `benchmark_auto.bin` 1.617 B idéntica |
| 3a | `seno_nd` (`seno_taylor.asm`, división binaria 16-bit en `BUCLE_DIV1800`) | 213.576 | 190.883 | 10.452 | `test_impresion.py` + `test_driver_auto.py` OK (12 ok, 92 skipped por falta de `LC3_BENCHMARK_DIR`); salida `benchmark_auto.bin` 1.617 B idéntica |
| 3b | `seno_nd` (`seno_taylor.asm`, subrutina binaria shift-and-add `MULT_B32768` unificando los 5 bucles de multiplicación) | 190.883 | 75.859 | 10.356 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); salida `benchmark_auto.bin` 1.617 B idéntica (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 4a | `cordic_mult_g19` (`cordic_multiplicacion.asm`, reemplazo de `DESP_DER_LOG`/`DESP_DER_ARIT` por `SHR #1`/`SAR #1`/`SAR #2` nativos) | 75.859 | 71.845 | 10.256 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); salida `benchmark_auto.bin` 1.617 B idéntica (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 5a | `exp_g6` (`exp_q3_12.asm`, reemplazo de `NOT+ADD+ADD` por `SUB` nativo en `g6_exp_busca`) | 71.845 | 71.565 | 10.248 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); salida `benchmark_auto.bin` 1.617 B idéntica (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 6a | `todec` (`todec.asm`, V 32 bits en limbs de 15 bits con tabla por nibbles, resta optimista de potencias de 10 con préstamo, cursor en R1 en la parte entera, bucle 16 bits cuando V < 32768) | 71.565 | 51.306 | 10.346 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); salida `benchmark_auto.bin` 1.617 B idéntica (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 7a | `todec` (`todec.asm`, extensión M en `isa-ext-m`: `DIVU`/`MODU` en parte entera; `MUL`/`MULHU` + tabla `todec_tab_lo` de 7 bits para `V` exacto, división de `V` en 3 ternas con `MULHU`/`DIVU`/`MODU` y `todec_emit3`; eliminación de `todec_tab_t` y `todec_tab_e`) | 51.306 | 41.152 | 10.190 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); `fastcheck.py rand 2000` (4.040 casos, 0 fallos, max 309 instr); salida `benchmark_auto.bin` 1.617 B idéntica (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 7b | `seno_nd`, `sqrt_nr_dq16_g9`, `exp_g6` (`seno_taylor.asm`, `sqrt_nr_dq16.asm`, `exp_q3_12.asm`, extensión M en `isa-ext-m`: `MUL`/`MULHU`/`DIVU`/`MODU` y `SHL`/`SHR` nativos en multiplicación Q3.12, división por 1800/6/120/42, producto Q7.8/normalización 32-bit en `sqrt_nr_dq16` y `G6_REDONDEA`/`g6_exp_mult` en `exp_q3_12`) | 41.152 | 29.699 | 9.650 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); verificación puntual de los 17 ángulos de `seno_taylor` vs `modelo_aritmetico`, 115 casos en `sqrt_nr_dq16` y bordes en `exp_q3_12`; salida `benchmark_auto.bin` 1.617 B idéntica (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 7c | `cordic_log_g11`, `log_borchardt_g14`, `div_newton_g12`, `seno_cheb_pade_g30` (`cordic_log.asm`, `log_borchardt_q8_7.asm`, `div_newton.asm`, `seno_cheb_pade.asm`, extensión M en `isa-ext-m`: despacho 4-bit con `SHR` en `CL_ASR_R5`/`CL_SHR_R5`; `MUL`/`DIVU`/`SHL`/`SHR` nativos en `log_borchardt_q8_7` eliminando auxiliares; `MUL`/`MULHU`/`SHL`/`SHR`/`SUB` en `div_newton`; `MUL`/`MULHU`/`DIVU`/`MODU`/`SHL`/`SHR`/`SUB` en `MULS15`/`MULU_Q14`/`DIVF` de `seno_cheb_pade`) | 29.699 | 22.621 | 9.082 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); verificación bit a bit en casos representativos y de borde de las 4 rutinas; salida `benchmark_auto.bin` 1.617 B idéntica (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 8a | `cordic_mult_g19`, `exp_g6`, `tabla_sin_cos_g22` (`cordic_multiplicacion.asm`, `exp_q3_12.asm`, `tabla_sin_cos.asm`, `isa-ext-m`: *inline* de `SUMA32`/`RESTA32`/`DESP_DER_32`/`PREPARAR_X`/`REDUCIR_Q78` en registros con `CMP`/`SUB`/`SHR`/`SHL`/`SAR` en `cordic_multiplicacion`; `[r_lo, r_mi]` y cursor de `G6_TABLA_D16` en registros en `g6_exp_busca` con `CMP`/`SUB`, más tabla de salto indexada `G6_SHIFT_TAB` con `SHR`/`SHL` en `g6_red_shift`; `SHR`/`MUL`/`SUB` nativos en `tabla_sin_cos` reemplazando `IDX5..IDX12`, `MUL_1..MUL_16` y `DIV5..DIV11`) | 22.621 | 21.023 | 8.686 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); verificación puntual de `CORDIC_MUL` (315 casos), `EXP_Q3_12` (17 casos) y `SENO_TABLA`/`COSENO_TABLA` (12 ángulos); `benchmark_auto.bin` `HALTED`, salida 1.617 B (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 8b | `cordic_log_g11`, `menu_auto` (`cordic_log.asm`, `menu_auto.asm`, `isa-ext-m`: tabla de salto indexada `CL_SH_TAB` sin marco de pila con `SHL`/`LEA`/`ADD`/`JSRR` y `SUB` directo en `cordic_log`; en `menu_auto`, `SHL` en `mm_show_menu`, salto directo sin `mm_init`/`mm_call`/`mm_swap_node`, ruta rápida silenciosa `mm_call_op_silent` y preservación del camino D2 `R0=0`) | 21.023 | 20.229 | 8.674 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); verificación bit a bit de 15 casos representativos de `CORDIC_LOG_BASE`; `benchmark_auto.bin` `HALTED`, salida 1.617 B (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 9a | `outval`, `todec`, `from_qm_n` (`outval.asm`, `todec.asm`, `from_qm_n.asm`, `isa-ext-m`: en `OUTVAL`, `JSR` directo sin `R4` con marco de 10 B y reutilización de `R2`/`R3` tras `TODEC`; en `FROM_QM_N`, ruta rápida sin marco de pila para `n=8/12/0/>=16` y tabla indexada con `MUL #6` para `1..15`; en `TODEC`, ruta rápida de 1–3 dígitos con `DIVU`/`MODU` en `todec_int`, reordenamiento de `MULHU`/`MUL` y omisión de `SHL+SHR` en rama positiva, `MUL #3` + `SHL #8` para `r_hi*768`, eliminación de `todec_endz` y emisión directa sin ceros finales con `todec_emit_last3` eliminando `todec_trim`) | 20.229 | 16.977 | 8.798 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); verificación bit a bit de 126 casos de `FROM_QM_N` y 798 casos de `TODEC`; `benchmark_auto.bin` `HALTED`, salida 1.617 B (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 9b | `exp_g6` (`exp_q3_12.asm`, `isa-ext-m`: *inline* de `G6_EXP_CALCULA` en `EXP_Q3_12`; reducción `g6_reduce` en registros sin tráfico a `TRABAJO`; búsqueda binaria `d=16,8,4,2,1` en `g6_exp_busca` con atajo `d=0`; paso de `V2:V1:V0` y `n` en registros a `G6_REDONDEA` con marco de 2 B y `R4`/`R7` en lugar de pila) | 16.977 | 16.482 | 8.818 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); verificación bit a bit y preservación de `R1–R6` en 24 casos críticos y vecinos de `EXP_Q3_12`; `benchmark_auto.bin` `HALTED`, salida 1.617 B (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 9c | `menu_auto` (`menu_auto.asm`, `isa-ext-m`: carga única de `n` en `R2` en `mm_call_op_show1`/`show2`/`show_res`; reutilización de `R2` y cero directo en `R1` en `mm_call_op_save_result`; puntero directo a rutina en nodos eliminando indirección `mm_sub_*` y 1 `LDW` en `mm_call_op_exec`/`silent`; unificación de `mm_p_base_3`/`5` en `mm_p_base_2`/`4`) | 16.482 | 16.307 | 8.748 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); `benchmark_auto.bin` `HALTED`, salida 1.617 B (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |
| 9d | `cordic_mult_g19`, `div_newton_g12`, `log_borchardt_g14` (`cordic_multiplicacion.asm`, `div_newton.asm`, `log_borchardt_q8_7.asm`, `isa-ext-m`: `SHR #8` sin `rq_ff00` en `cm_fin_lazo`; *inline* de las 5 llamadas a `dn_mult_modulo` en `DIV_NEWTON` con `dn_dos_q312` en `R1`; `BK_A`/`BK_B`/`CONST_64`/contador en registros en `BORCHARDT_KERNEL` y eliminación del marco de pila en `LEER_RAIZ_NORM_Q8_7`) | 16.307 | 16.171 | 8.686 | `test_impresion` + `test_driver_auto` OK (12 ok, 92 skipped); `benchmark_auto.bin` `HALTED`, salida 1.617 B (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) |

## Cierre (`isa-ext-m`)

- **Instrucciones finales:** **16.171** (vs. **286.572** línea base nativa: **-94,4%** / **17,7×**; vs. **357.503** LC-3: **-95,5%** / **22,1×**).
- **Tamaño final de binario:** **8.686 B** en `benchmark_nativo/benchmark_auto.bin` (vs. **10.400 B** línea base: **-16,5%**).
- **Salida estándar:** **1.617 bytes** (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`).
