# Validación del benchmark LC-3 (fase 6)

Python 3.12.10 · Windows-10-10.0.19045-SP0  
Benchmark: `C:\Users\marti\OneDrive\Escritorio\lab03_C\Lab3C\benchmark_actual`

## Resumen

| Nivel | OK | ERROR | BLOQUEADO | NO APLICA |
|---|---|---|---|---|
| N1 | 38 | 0 | 0 | 0 |
| N2 | 38 | 0 | 0 | 0 |
| N3 | 38 | 0 | 0 | 0 |
| N4 | 37 | 0 | 0 | 1 |
| N5 | 26 | 1 | 10 | 1 |

- C5: 117/119 casos correctos (2 aceptados por el umbral operativo del runner, tomado de un «error típico» de la fuente, que no es una cota máxima), 2 con error, 39 funciones con al menos un caso.
- C6: 23/23 operaciones terminan en HALT; contrato OK 12, ERROR 1, BLOQUEADO 10.
- Raíces independientes: 2 con validación total, 4 con validación parcial, 0 con error (R-g19-1 OK — validación total, R-g19-2 OK — validación total, R-g19-3 OK — validación parcial, R-g21-1 OK — validación parcial, R-g21-2 OK — validación parcial, R-g21-3 OK — validación parcial)
- Menú interactivo: I-menu-1 OK, I-menu-2 OK, I-menu-3 OK
- Enlace: 38 módulos, 7896 palabras (desde x3000, fin exclusivo x4ED8), 262 relocalizaciones locales + 48 externas = 310 (310 verificadas), 43 nombres externos hacia 42 destinos, ciclos: 0.

### Fallos del proceso (deciden el código de salida)

- ninguno: el proceso termina con código 0. Eso no significa que todos los resultados cumplan su contrato (ver los errores funcionales y los BLOQUEADOS).

Errores funcionales del programa original (N5 = ERROR), reproducidos y registrados en `manifest.json` → `diferencias_conocidas`. No son fallos del proceso y no cambian el código de salida:

- `g3_MultiplicacionSHIFTandADD`: C5-g3-1: R0 = xFF9A (-102), esperado xFF9B (-101); C5-g3-2: R0 = x0001 (1), esperado x0000 (0); C6-14: R0 = xFF9A (-102), esperado xFF9B (-101)

## Matriz 38 × N1-N5

| Archivo | Clase | N1 | N2 | N3 | N4 | N5 |
|---|---|---|---|---|---|---|
| `main_grupo27.asm` | T1 | OK | OK | OK | OK | BLOQUEADO |
| `lib\g10_division_larga.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g11_CORDICLog.asm` | T3 | OK | OK | OK | OK | BLOQUEADO |
| `lib\g12_subrutina_grupo_12.asm` | T3 | OK | OK | OK | OK | BLOQUEADO |
| `lib\g14_log_borchardt_q8_7.asm` | T3 | OK | OK | OK | OK | BLOQUEADO |
| `lib\g15_G15_Q312_Q78.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g18_booth.asm` | T2 | OK | OK | OK | OK | OK |
| `lib\g19_cordic_multiplicacion.asm` | T1 con revisión | OK | OK | OK | OK | OK |
| `lib\g1_cordic_division.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g20_Cordic_reduccion_de_argumento.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g21_senotaylor_subrutina.asm` | T1 con revisión | OK | OK | OK | OK | BLOQUEADO |
| `lib\g22_Tabla_SIN_y_COS.asm` | T3 | OK | OK | OK | OK | BLOQUEADO |
| `lib\g23_modulo_sqrt_nr.asm` | T2 | OK | OK | OK | OK | OK |
| `lib\g24_conversor_lc3_max.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g27_circlsh.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g27_from_qm_n.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g27_fromdec.asm` | T3 | OK | OK | OK | OK | OK |
| `lib\g27_fromhex.asm` | T3 | OK | OK | OK | OK | OK |
| `lib\g27_getcfiltered.asm` | T3 | OK | OK | OK | OK | OK |
| `lib\g27_getline.asm` | T3 | OK | OK | OK | OK | OK |
| `lib\g27_getval.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g27_getval_buffer.asm` | T1 | OK | OK | OK | NO APLICA | NO APLICA |
| `lib\g27_main_menu_PROGRESO.asm` | T3 | OK | OK | OK | OK | BLOQUEADO |
| `lib\g27_outval.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g27_pause.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g27_sumover.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g27_to_qm_n.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g27_todec.asm` | T3 | OK | OK | OK | OK | OK |
| `lib\g30_seno_cheb_pade.asm` | T1 | OK | OK | OK | OK | BLOQUEADO |
| `lib\g3_MultiplicacionSHIFTandADD.asm` | T1 | OK | OK | OK | OK | ERROR |
| `lib\g4_potencia.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g5_Mul_Sucesiva_POW.asm` | T2 | OK | OK | OK | OK | OK |
| `lib\g6_EXP.asm` | T3 | OK | OK | OK | OK | OK |
| `lib\g7_mcd.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g7_mcm.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g9_sq9_math_helpers.asm` | T1 | OK | OK | OK | OK | OK |
| `lib\g9_sqrt_nr_dq16.asm` | T1 | OK | OK | OK | OK | BLOQUEADO |
| `lib\g9_sqrt_nr_q8.asm` | T1 | OK | OK | OK | OK | BLOQUEADO |

### Detalle por archivo

#### `main_grupo27.asm`
- **N1 OK**: 147 líneas con contenido, 6 instrucciones, 1 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 141 palabras (.ORIG x3000), 4 etiquetas, 1 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x4ED7 (7896 palabras, 38 módulos), 1 referencias externas propias resueltas, 310 relocalizaciones aplicadas, sin solapamientos; 0 módulos del benchmark no hacen falta — g19_cordic_multiplicacion: advertencia: se ignora .ORIG x3000 de 'g19_cordic_multiplicacion': módulo dependiente reubicado en x34D9; g21_senotaylor_subrutina: advertencia: se ignora .ORIG x3000 de 'g21_senotaylor_subrutina': módulo dependiente reubicado en x37BB
- **N4 OK**: ejecutado en 1 escenarios que terminan en HALT sin error: MAIN (6); 6 instrucciones en el módulo
- **N5 BLOQUEADO**: el bloque automático llama a la función correcta en 23/23 operaciones y guarda los resultados en el bloque; la salida concatenada de las 23 operaciones aisladas es idéntica a la de main: True — falta la salida de la cátedra para main_grupo27 (referencias/catedra/MAIN.txt): el formato del texto de la calculadora no está especificado en ningún contrato

#### `lib\g10_division_larga.asm`
- **N1 OK**: 107 líneas con contenido, 97 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 106 palabras (sin .ORIG (reubicable)), 28 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3069 (106 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 13 escenarios que terminan en HALT sin error: MAIN (289), C6-16 (289), C6-16s (289), C6-bloque-silencioso (289) y 9 más; 2654 instrucciones en el módulo
- **N5 OK**: de 10 casos: 10 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (DIV_LONG) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g11_CORDICLog.asm`
- **N1 OK**: 159 líneas con contenido, 113 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 156 palabras (sin .ORIG (reubicable)), 34 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x309B (156 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 6 escenarios que terminan en HALT sin error: MAIN (2511), C6-20 (2511), C6-20s (2511), C6-bloque-silencioso (2511) y 2 más; 10080 instrucciones en el módulo
- **N5 BLOQUEADO**: 2 casos de borde/preservación correctos — falta referencia o contrato -> CORDIC_LOG_BASE: la precisión del resultado no está documentada (solo los casos m<=0)

#### `lib\g12_subrutina_grupo_12.asm`
- **N1 OK**: 252 líneas con contenido, 189 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 221 palabras (sin .ORIG (reubicable)), 55 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x30DC (221 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 4 escenarios que terminan en HALT sin error: MAIN (2244), C6-17 (2244), C6-17s (2244), C6-bloque-silencioso (2244); 8976 instrucciones en el módulo
- **N5 BLOQUEADO**: 0 casos de borde/preservación correctos — falta referencia o contrato -> DIV_NEWTON: el archivo no tiene encabezado: solo el menú indica el formato (Q8, Q8 -> Q8) (lib/g27_main_menu_PROGRESO.asm:919); falta la precisión o el resultado esperado

#### `lib\g14_log_borchardt_q8_7.asm`
- **N1 OK**: 495 líneas con contenido, 282 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 456 palabras (sin .ORIG (reubicable)), 84 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x31C7 (456 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 7 escenarios que terminan en HALT sin error: MAIN (2403), C6-19 (2403), C6-19s (2403), C6-bloque-silencioso (2403) y 3 más; 12045 instrucciones en el módulo
- **N5 BLOQUEADO**: 3 casos de borde/preservación correctos — falta referencia o contrato -> LN_GENERAL_Q8_7: sin contrato de entrada/salida (solo el título del módulo y el formato Q8.7); falta el resultado esperado o la precisión

#### `lib\g15_G15_Q312_Q78.asm`
- **N1 OK**: 54 líneas con contenido, 42 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 46 palabras (sin .ORIG (reubicable)), 11 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x302D (46 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 6 escenarios que terminan en HALT sin error: MAIN (214), C6-23 (214), C6-23s (214), C6-bloque-silencioso (214) y 2 más; 1261 instrucciones en el módulo
- **N5 OK**: de 2 casos: 2 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (G15_Q312_Q78) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g18_booth.asm`
- **N1 OK**: 117 líneas con contenido, 104 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 115 palabras (sin .ORIG (reubicable)), 24 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3072 (115 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 10 escenarios que terminan en HALT sin error: MAIN (5714), C6-15 (5714), C6-15s (5714), C6-bloque-silencioso (5714) y 6 más; 56193 instrucciones en el módulo
- **N5 OK**: de 6 casos: 5 de alcance total y 1 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (MULT_BOOTH) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g19_cordic_multiplicacion.asm`
- **N1 OK**: 548 líneas con contenido, 396 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 670 palabras (.ORIG x3000), 132 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x329D (670 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 9 escenarios que terminan en HALT sin error: MAIN (5107), C6-13 (5107), C6-13s (5107), C6-bloque-silencioso (5107) y 5 más; 32492 instrucciones en el módulo
- **N5 OK**: de 6 casos: 3 de alcance total y 2 parciales coinciden con el contrato escrito, 1 bloqueados por falta de referencia (CORDIC_MUL) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g1_cordic_division.asm`
- **N1 OK**: 38 líneas con contenido, 33 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 36 palabras (sin .ORIG (reubicable)), 9 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3023 (36 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 6 escenarios que terminan en HALT sin error: MAIN (143), C6-18 (143), C6-18s (143), C6-bloque-silencioso (143) y 2 más; 850 instrucciones en el módulo
- **N5 OK**: de 3 casos: 3 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (CORDIC_DIV); aceptados por el umbral operativo del runner, tomado de un «error típico» de la fuente que no es una cota máxima, en C5-g1-1, C5-g1-2, C6-18 — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g20_Cordic_reduccion_de_argumento.asm`
- **N1 OK**: 37 líneas con contenido, 24 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 32 palabras (sin .ORIG (reubicable)), 12 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x301F (32 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 5 escenarios que terminan en HALT sin error: MAIN (22), C6-01 (22), C6-01s (22), C6-bloque-silencioso (22) y 1 más; 118 instrucciones en el módulo
- **N5 OK**: de 2 casos: 1 de alcance total y 0 parciales coinciden con el contrato escrito, 1 bloqueados por falta de referencia (Reduccion_Argumento) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g21_senotaylor_subrutina.asm`
- **N1 OK**: 433 líneas con contenido, 342 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 377 palabras (.ORIG x3000), 89 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3178 (377 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 7 escenarios que terminan en HALT sin error: MAIN (221428), C6-02 (221428), C6-02s (221428), C6-bloque-silencioso (221428) y 3 más; 1876415 instrucciones en el módulo
- **N5 BLOQUEADO**: 3 casos de borde/preservación correctos — falta referencia o contrato -> CALCULAR_SENO: sin encabezado de contrato; el menú duda de la unidad ("grados * 0.1 ?", lib/g27_main_menu_PROGRESO.asm:925); falta unidad confirmada y precisión

#### `lib\g22_Tabla_SIN_y_COS.asm`
- **N1 OK**: 565 líneas con contenido, 298 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 515 palabras (sin .ORIG (reubicable)), 54 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3202 (515 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 9 escenarios que terminan en HALT sin error: MAIN (668), C6-03 (331), C6-03s (331), C6-05 (337) y 5 más; 3673 instrucciones en el módulo
- **N5 BLOQUEADO**: 2 casos de borde/preservación correctos — falta referencia o contrato -> COSENO_TABLA: solo formato (Q3.12 -> Q1.14) y preservación; falta la precisión de la tabla | SENO_TABLA: solo formato (Q3.12 -> Q1.14) y preservación; falta la precisión de la tabla

#### `lib\g23_modulo_sqrt_nr.asm`
- **N1 OK**: 59 líneas con contenido, 57 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 58 palabras (sin .ORIG (reubicable)), 11 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3039 (58 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 10 escenarios que terminan en HALT sin error: MAIN (300), C6-08 (300), C6-08s (300), C6-bloque-silencioso (300) y 6 más; 2674 instrucciones en el módulo
- **N5 OK**: de 7 casos: 6 de alcance total y 1 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (SQRT_NR) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g24_conversor_lc3_max.asm`
- **N1 OK**: 94 líneas con contenido, 69 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 105 palabras (sin .ORIG (reubicable)), 24 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3068 (105 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 10 escenarios que terminan en HALT sin error: MAIN (307), C6-06 (175), C6-06s (175), C6-07 (132) y 6 más; 1865 instrucciones en el módulo
- **N5 OK**: de 6 casos: 6 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (SUB_BASE_BIN, SUB_BASE_HEX) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_circlsh.asm`
- **N1 OK**: 27 líneas con contenido, 19 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 21 palabras (sin .ORIG (reubicable)), 7 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3014 (21 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 33 escenarios que terminan en HALT sin error: MAIN (6390), C6-01 (241), C6-02 (116), C6-03 (183) y 29 más; 15934 instrucciones en el módulo
- **N5 OK**: de 4 casos: 4 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (CIRCLSH) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_from_qm_n.asm`
- **N1 OK**: 37 líneas con contenido, 27 instrucciones, 1 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 33 palabras (sin .ORIG (reubicable)), 8 etiquetas, 1 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3035 (54 palabras, 2 módulos), 1 referencias externas propias resueltas, 1 relocalizaciones aplicadas, sin solapamientos; 36 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 26 escenarios que terminan en HALT sin error: MAIN (996), C6-01 (53), C6-02 (26), C6-03 (52) y 22 más; 2333 instrucciones en el módulo
- **N5 OK**: de 4 casos: 4 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (FROM_QM_N) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_fromdec.asm`
- **N1 OK**: 266 líneas con contenido, 216 instrucciones, 1 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 241 palabras (sin .ORIG (reubicable)), 48 etiquetas, 1 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3117 (280 palabras, 2 módulos), 1 referencias externas propias resueltas, 1 relocalizaciones aplicadas, sin solapamientos; 36 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 7 escenarios que terminan en HALT sin error: I-menu-2 (188), I-menu-3 (1058), C5-fromdec-1 (1091), C5-fromdec-2 (1063) y 3 más; 4646 instrucciones en el módulo
- **N5 OK**: de 3 casos: 3 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (FROMDEC) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_fromhex.asm`
- **N1 OK**: 88 líneas con contenido, 68 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 79 palabras (sin .ORIG (reubicable)), 19 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x304E (79 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 7 escenarios que terminan en HALT sin error: I-menu-1 (57), I-menu-2 (114), I-menu-3 (114), C5-fromhex-1 (80) y 3 más; 650 instrucciones en el módulo
- **N5 OK**: de 4 casos: 2 de alcance total y 2 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (FROMHEX) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_getcfiltered.asm`
- **N1 OK**: 38 líneas con contenido, 27 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 32 palabras (sin .ORIG (reubicable)), 10 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x301F (32 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 5 escenarios que terminan en HALT sin error: I-menu-1 (39), I-menu-2 (78), I-menu-3 (78), C5-getcf-1 (85) y 1 más; 337 instrucciones en el módulo
- **N5 OK**: de 2 casos: 2 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (GETCFILTERED) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_getline.asm`
- **N1 OK**: 37 líneas con contenido, 28 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 33 palabras (sin .ORIG (reubicable)), 8 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3020 (33 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 5 escenarios que terminan en HALT sin error: I-menu-2 (80), I-menu-3 (49), C5-getline-1 (58), C5-getval-1 (40) y 1 más; 276 instrucciones en el módulo
- **N5 OK**: de 1 casos: 1 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (GETLINE) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_getval.asm`
- **N1 OK**: 84 líneas con contenido, 53 instrucciones, 7 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 75 palabras (sin .ORIG (reubicable)), 23 etiquetas, 7 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x32D9 (730 palabras, 9 módulos), 7 referencias externas propias resueltas, 11 relocalizaciones aplicadas, sin solapamientos; 29 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 4 escenarios que terminan en HALT sin error: I-menu-2 (76), I-menu-3 (43), C5-getval-1 (38), C5-getval-2 (43); 200 instrucciones en el módulo
- **N5 OK**: de 2 casos: 2 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (GETVAL) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_getval_buffer.asm`
- **N1 OK**: 3 líneas con contenido, 0 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 33 palabras (sin .ORIG (reubicable)), 2 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3020 (33 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 NO APLICA**: solo datos (33 palabras, sin instrucciones) — lo usan GETVAL/OUTVAL como buffer: ver N4 de g27_getval y g27_outval
- **N5 NO APLICA**: módulo de datos (BUFFER/BUFFER_END): sin comportamiento

#### `lib\g27_main_menu_PROGRESO.asm`
- **N1 OK**: 751 líneas con contenido, 249 instrucciones, 29 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 2605 palabras (sin .ORIG (reubicable)), 254 etiquetas, 29 externos, 260 relocalizaciones locales
- **N3 OK**: raíz en x3000-x4E4A (7755 palabras, 37 módulos), 29 referencias externas propias resueltas, 309 relocalizaciones aplicadas, sin solapamientos; 1 módulos del benchmark no hacen falta — g19_cordic_multiplicacion: advertencia: se ignora .ORIG x3000 de 'g19_cordic_multiplicacion': módulo dependiente reubicado en x3E79; g21_senotaylor_subrutina: advertencia: se ignora .ORIG x3000 de 'g21_senotaylor_subrutina': módulo dependiente reubicado en x415B
- **N4 OK**: ejecutado en 52 escenarios que terminan en HALT sin error: MAIN (2093), C6-01 (125), C6-01s (97), C6-02 (125) y 48 más; 9256 instrucciones en el módulo
- **N5 BLOQUEADO**: el bloque automático llama a la función correcta en 23/23 operaciones y guarda los resultados en el bloque; la salida concatenada de las 23 operaciones aisladas es idéntica a la de main: True — falta la salida de la cátedra para main_grupo27 (referencias/catedra/MAIN.txt): el formato del texto de la calculadora no está especificado en ningún contrato

#### `lib\g27_outval.asm`
- **N1 OK**: 47 líneas con contenido, 31 instrucciones, 3 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 40 palabras (sin .ORIG (reubicable)), 12 etiquetas, 3 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3191 (402 palabras, 6 módulos), 3 referencias externas propias resueltas, 5 relocalizaciones aplicadas, sin solapamientos; 32 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 30 escenarios que terminan en HALT sin error: MAIN (1518), C6-01 (58), C6-02 (55), C6-03 (58) y 26 más; 3369 instrucciones en el módulo
- **N5 OK**: de 3 casos: 3 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (OUTVAL) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_pause.asm`
- **N1 OK**: 16 líneas con contenido, 11 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 47 palabras (sin .ORIG (reubicable)), 4 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x302E (47 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 3 escenarios que terminan en HALT sin error: I-menu-2 (11), I-menu-3 (11), C5-pause-1 (11); 33 instrucciones en el módulo
- **N5 OK**: de 1 casos: 1 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (PAUSE) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_sumover.asm`
- **N1 OK**: 47 líneas con contenido, 34 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 39 palabras (sin .ORIG (reubicable)), 12 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3026 (39 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 32 escenarios que terminan en HALT sin error: MAIN (49625), C6-01 (2748), C6-02 (2371), C6-03 (3506) y 28 más; 112670 instrucciones en el módulo
- **N5 OK**: de 4 casos: 4 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (SUMOVER) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_to_qm_n.asm`
- **N1 OK**: 23 líneas con contenido, 14 instrucciones, 1 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 19 palabras (sin .ORIG (reubicable)), 7 etiquetas, 1 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3027 (40 palabras, 2 módulos), 1 referencias externas propias resueltas, 1 relocalizaciones aplicadas, sin solapamientos; 36 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 5 escenarios que terminan en HALT sin error: I-menu-3 (13), C5-toqmn-1 (13), C5-toqmn-2 (13), C5-toqmn-3 (13) y 1 más; 65 instrucciones en el módulo
- **N5 OK**: de 3 casos: 3 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (TO_QM_N) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g27_todec.asm`
- **N1 OK**: 262 líneas con contenido, 193 instrucciones, 1 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 236 palabras (sin .ORIG (reubicable)), 48 etiquetas, 1 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3112 (275 palabras, 2 módulos), 1 referencias externas propias resueltas, 1 relocalizaciones aplicadas, sin solapamientos; 36 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 36 escenarios que terminan en HALT sin error: MAIN (44757), C6-01 (2336), C6-02 (1781), C6-03 (2667) y 32 más; 102447 instrucciones en el módulo
- **N5 OK**: de 4 casos: 4 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (TODEC) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g30_seno_cheb_pade.asm`
- **N1 OK**: 186 líneas con contenido, 156 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 181 palabras (sin .ORIG (reubicable)), 49 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x30B4 (181 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 5 escenarios que terminan en HALT sin error: MAIN (909), C6-04 (909), C6-04s (909), C6-bloque-silencioso (909) y 1 más; 3666 instrucciones en el módulo
- **N5 BLOQUEADO**: 1 casos de borde/preservación correctos — falta referencia o contrato -> SEN_CHEB_PADE: aproximación minimax sin error máximo documentado

#### `lib\g3_MultiplicacionSHIFTandADD.asm`
- **N1 OK**: 96 líneas con contenido, 77 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 84 palabras (sin .ORIG (reubicable)), 18 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3053 (84 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 10 escenarios que terminan en HALT sin error: MAIN (331), C6-14 (331), C6-14s (331), C6-bloque-silencioso (331) y 6 más; 3088 instrucciones en el módulo
- **N5 ERROR**: 3 de 7 casos fallan — error: C5-g3-1: R0 = xFF9A (-102), esperado xFF9B (-101); C5-g3-2: R0 = x0001 (1), esperado x0000 (0); C6-14: R0 = xFF9A (-102), esperado xFF9B (-101)

#### `lib\g4_potencia.asm`
- **N1 OK**: 79 líneas con contenido, 61 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 67 palabras (sin .ORIG (reubicable)), 17 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3042 (67 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 9 escenarios que terminan en HALT sin error: MAIN (218), C6-12 (218), C6-12s (218), C6-bloque-silencioso (218) y 5 más; 3447 instrucciones en el módulo
- **N5 OK**: de 6 casos: 6 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (EXP_RAPIDA) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g5_Mul_Sucesiva_POW.asm`
- **N1 OK**: 116 líneas con contenido, 109 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 115 palabras (sin .ORIG (reubicable)), 26 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3072 (115 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 12 escenarios que terminan en HALT sin error: MAIN (471), C6-11 (471), C6-11s (471), C6-bloque-silencioso (471) y 8 más; 4081 instrucciones en el módulo
- **N5 OK**: de 9 casos: 9 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (Mul_Sucesiva_POW) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g6_EXP.asm`
- **N1 OK**: 524 líneas con contenido, 267 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 505 palabras (sin .ORIG (reubicable)), 53 etiquetas, 0 externos, 2 relocalizaciones locales
- **N3 OK**: raíz en x3000-x31F8 (505 palabras, 1 módulos), 0 referencias externas propias resueltas, 2 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 6 escenarios que terminan en HALT sin error: MAIN (4888), C6-10 (4888), C6-10s (4888), C6-bloque-silencioso (4888) y 2 más; 29437 instrucciones en el módulo
- **N5 OK**: de 3 casos: 3 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (EXP_Q3_12) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g7_mcd.asm`
- **N1 OK**: 53 líneas con contenido, 41 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 44 palabras (sin .ORIG (reubicable)), 11 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x302B (44 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 11 escenarios que terminan en HALT sin error: MAIN (41), C6-21 (41), C6-21s (41), C6-bloque-silencioso (41) y 7 más; 98653 instrucciones en el módulo
- **N5 OK**: de 7 casos: 7 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (MCD) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g7_mcm.asm`
- **N1 OK**: 87 líneas con contenido, 66 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 72 palabras (sin .ORIG (reubicable)), 20 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3047 (72 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 9 escenarios que terminan en HALT sin error: MAIN (123), C6-22 (123), C6-22s (123), C6-bloque-silencioso (123) y 5 más; 197408 instrucciones en el módulo
- **N5 OK**: de 6 casos: 6 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (MCM) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g9_sq9_math_helpers.asm`
- **N1 OK**: 65 líneas con contenido, 47 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 55 palabras (sin .ORIG (reubicable)), 17 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3036 (55 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 15 escenarios que terminan en HALT sin error: MAIN (238), C6-09 (238), C6-09s (238), C6-bloque-silencioso (238) y 11 más; 2846 instrucciones en el módulo
- **N5 OK**: de 10 casos: 10 de alcance total y 0 parciales coinciden con el contrato escrito, 0 bloqueados por falta de referencia (SQ9_DQ16_TO_Q8, SQ9_Q8_TO_DQ16, SQ9_ROTL32) — validado contra el contrato del módulo, no contra una salida de la cátedra

#### `lib\g9_sqrt_nr_dq16.asm`
- **N1 OK**: 97 líneas con contenido, 66 instrucciones, 4 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 81 palabras (sin .ORIG (reubicable)), 26 etiquetas, 4 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x3104 (261 palabras, 3 módulos), 4 referencias externas propias resueltas, 4 relocalizaciones aplicadas, sin solapamientos; 35 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 7 escenarios que terminan en HALT sin error: MAIN (30), C6-09 (30), C6-09s (30), C6-bloque-silencioso (30) y 3 más; 204 instrucciones en el módulo
- **N5 BLOQUEADO**: 2 casos de borde/preservación correctos — falta referencia o contrato -> SQRT_NR_DQ16: sin precisión documentada; solo negativos y cero

#### `lib\g9_sqrt_nr_q8.asm`
- **N1 OK**: 139 líneas con contenido, 105 instrucciones, 0 .EXTERNAL, .END presente
- **N2 OK**: módulo objeto de 125 palabras (sin .ORIG (reubicable)), 33 etiquetas, 0 externos, 0 relocalizaciones locales
- **N3 OK**: raíz en x3000-x307C (125 palabras, 1 módulos), 0 referencias externas propias resueltas, 0 relocalizaciones aplicadas, sin solapamientos; 37 módulos del benchmark no hacen falta
- **N4 OK**: ejecutado en 7 escenarios que terminan en HALT sin error: MAIN (3521), C6-09 (3521), C6-09s (3521), C6-bloque-silencioso (3521) y 3 más; 17704 instrucciones en el módulo
- **N5 BLOQUEADO**: 2 casos de borde/preservación correctos — falta referencia o contrato -> SQRT_NR_Q8: "aproximación de sqrt(x)" sin precisión; solo el rango está documentado

## Sitios T3 señalados por la auditoría

| Archivo | Líneas | Qué es | Estado | Ejecutado en |
|---|---|---|---|---|
| `g11_CORDICLog` | [53, 54, 55] | tabla SEQ_I con LEA + ADD R5,R5,R4 | OK | MAIN |
| `g11_CORDICLog` | [70, 85] | tabla LUT_ATANH con LEA | OK | MAIN |
| `g12_subrutina_grupo_12` | [98, 99, 100] | TABLA_LUT indexada (auditoría: líneas 98-100) | OK | MAIN |
| `g14_log_borchardt_q8_7` | [218, 219, 220] | TABLA_SQRT indexada (auditoría: líneas 218-220) | OK | C5-g14-3 |
| `g22_Tabla_SIN_y_COS` | [281, 282, 286, 287] | índice con ADD R4,R4,R4 + LEA + ADD R5,R5,R4 (auditoría: líneas 281-287) | OK | MAIN |
| `g27_fromhex` | [80] | avance del puntero de la cadena (auditoría: línea 80) | OK | I-menu-1 |
| `g27_getcfiltered` | [27, 30, 44] | recorrido del filtro de a 2 caracteres (auditoría: líneas 27, 30, 44) | OK | I-menu-1 |
| `g27_getline` | [35, 36] | escritura de una palabra por carácter (auditoría: líneas 35-36) | OK | I-menu-2 |
| `g6_EXP` | [196] | tabla con paso -2 sobre TRABAJO (auditoría: "línea 196") | OK | MAIN |

## C5: drivers por función pública

| Caso | Función | Alcance | Estado | Detalle |
|---|---|---|---|---|
| C5-g1-1 | `g1_cordic_division:CORDIC_DIV` | total | OK (umbral del runner) | R0 = x3FFF (16383), esperado x4000 (16384): diferencia de 1 LSB, aceptada por el umbral operativo del runner (1 LSB); la fuente lo describe como error típico, no como cota máxima (lib/g1_cordic_division.asm:11 ("error tipico: 1 LSB")) |
| C5-g1-2 | `g1_cordic_division:CORDIC_DIV` | total | OK (umbral del runner) | R0 = xBFFF (-16385), esperado xC000 (-16384): diferencia de 1 LSB, aceptada por el umbral operativo del runner (1 LSB); la fuente lo describe como error típico, no como cota máxima (lib/g1_cordic_division.asm:11 ("error tipico: 1 LSB")) |
| C5-g3-1 | `g3_MultiplicacionSHIFTandADD:MULTIPLICARSHIFTANDADD` | total | ERROR | R0 = xFF9A (-102), esperado xFF9B (-101) |
| C5-g3-2 | `g3_MultiplicacionSHIFTandADD:MULTIPLICARSHIFTANDADD` | total | ERROR | R0 = x0001 (1), esperado x0000 (0) |
| C5-g3-3 | `g3_MultiplicacionSHIFTandADD:MULTIPLICARSHIFTANDADD` | total | OK | 1.0 x 1.0 |
| C5-g3-4 | `g3_MultiplicacionSHIFTandADD:MULTIPLICARSHIFTANDADD` | total | OK | 1/256 x 1/256 |
| C5-g3-5 | `g3_MultiplicacionSHIFTandADD:MULTIPLICARSHIFTANDADD` | total | OK | máximo positivo al cuadrado |
| C5-g3-6 | `g3_MultiplicacionSHIFTandADD:MULTIPLICARSHIFTANDADD` | total | OK | -1.0 x 2.0 |
| C5-g4-1 | `g4_potencia:EXP_RAPIDA` | total | OK | (-2)^5 = -32 |
| C5-g4-2 | `g4_potencia:EXP_RAPIDA` | total | OK | (7)^0 = 1 |
| C5-g4-3 | `g4_potencia:EXP_RAPIDA` | total | OK | (3)^4 = 81 |
| C5-g4-4 | `g4_potencia:EXP_RAPIDA` | total | OK | (-3)^3 = -27 |
| C5-g4-5 | `g4_potencia:EXP_RAPIDA` | total | OK | (2)^14 = 16384 |
| C5-g5-1 | `g5_Mul_Sucesiva_POW:Mul_Sucesiva_POW` | total | OK | 2.0^3 = 8.0 |
| C5-g5-2 | `g5_Mul_Sucesiva_POW:Mul_Sucesiva_POW` | total | OK | 1.5^2 = 2.25 (exacto en Q7.8) |
| C5-g5-3 | `g5_Mul_Sucesiva_POW:Mul_Sucesiva_POW` | total | OK | (-2.0)^5 = -32.0 (operandos del menú, op. 11) |
| C5-g5-4 | `g5_Mul_Sucesiva_POW:Mul_Sucesiva_POW` | total | OK | 3.0^0 = 1.00 |
| C5-g5-5 | `g5_Mul_Sucesiva_POW:Mul_Sucesiva_POW` | total | OK | 0^0 -> error x8000 |
| C5-g5-6 | `g5_Mul_Sucesiva_POW:Mul_Sucesiva_POW` | total | OK | exponente negativo -> error x8000 |
| C5-g5-7 | `g5_Mul_Sucesiva_POW:Mul_Sucesiva_POW` | total | OK | 0^5 = 0 |
| C5-g5-8 | `g5_Mul_Sucesiva_POW:Mul_Sucesiva_POW` | total | OK | 16.0^2 = 256 no entra en Q7.8 -> x8000 |
| C5-g6-1 | `g6_EXP:EXP_Q3_12` | total | OK | e^1: x1000 -> x02B8 (ejemplo del encabezado) |
| C5-g6-2 | `g6_EXP:EXP_Q3_12` | total | OK | e^3: x3000 -> x1416 (ejemplo del encabezado) |
| C5-g7mcd-1 | `g7_mcd:MCD` | total | OK | MCD(48, 18) = 6 |
| C5-g7mcd-2 | `g7_mcd:MCD` | total | OK | MCD(-48, 18) = 6 |
| C5-g7mcd-3 | `g7_mcd:MCD` | total | OK | MCD(0, -7) = 7 |
| C5-g7mcd-4 | `g7_mcd:MCD` | total | OK | MCD(9, 0) = 9 |
| C5-g7mcd-5 | `g7_mcd:MCD` | total | OK | MCD(0, 0) = 0 |
| C5-g7mcd-6 | `g7_mcd:MCD` | total | OK | MCD(32767, 1) = 1 |
| C5-g7mcm-1 | `g7_mcm:MCM` | total | OK | MCM(6, 8) = 24 |
| C5-g7mcm-2 | `g7_mcm:MCM` | total | OK | MCM(16, 38) = 304 |
| C5-g7mcm-3 | `g7_mcm:MCM` | total | OK | MCM(0, 5) = 0 |
| C5-g7mcm-4 | `g7_mcm:MCM` | total | OK | MCM(-4, 6) = 12 |
| C5-g7mcm-5 | `g7_mcm:MCM` | total | OK | MCM(32767, 32766) = x8000 |
| C5-g9rot-1 | `g9_sq9_math_helpers:SQ9_ROTL32` | total | OK | ROTL32(x8001:x0001, 1) |
| C5-g9rot-2 | `g9_sq9_math_helpers:SQ9_ROTL32` | total | OK | ROTL32(x1234:xABCD, 8) |
| C5-g9rot-3 | `g9_sq9_math_helpers:SQ9_ROTL32` | total | OK | ROTL32(xF0F0:x0F0F, 0) |
| C5-g9rot-4 | `g9_sq9_math_helpers:SQ9_ROTL32` | total | OK | ROTL32(x8000:x0000, 31) |
| C5-g9cin-1 | `g9_sq9_math_helpers:SQ9_DQ16_TO_Q8` | total | OK | Q15.16 2.5 -> Q7.8 x0280 (exacto) |
| C5-g9cin-2 | `g9_sq9_math_helpers:SQ9_DQ16_TO_Q8` | total | OK | 0.75 LSB se redondea hacia arriba (x0001) |
| C5-g9cin-3 | `g9_sq9_math_helpers:SQ9_DQ16_TO_Q8` | total | OK | 0.25 LSB se redondea hacia abajo (x0000) |
| C5-g9cout-1 | `g9_sq9_math_helpers:SQ9_Q8_TO_DQ16` | total | OK | Q7.8 x0180 -> Q15.16 x0001:x8000 |
| C5-g9cout-2 | `g9_sq9_math_helpers:SQ9_Q8_TO_DQ16` | total | OK | Q7.8 xFF80 -> Q15.16 xFFFF:x8000 |
| C5-g9cout-3 | `g9_sq9_math_helpers:SQ9_Q8_TO_DQ16` | total | OK | Q7.8 x7FFF -> Q15.16 x007F:xFF00 |
| C5-g9q8-1 | `g9_sqrt_nr_q8:SQRT_NR_Q8` | parcial | OK | 3.0 está fuera de rango -> 0 |
| C5-g9q8-2 | `g9_sqrt_nr_q8:SQRT_NR_Q8` | parcial | OK | 16.004 está fuera de rango -> 0 |
| C5-g9dq-1 | `g9_sqrt_nr_dq16:SQRT_NR_DQ16` | parcial | OK | negativo -> 0 |
| C5-g9dq-2 | `g9_sqrt_nr_dq16:SQRT_NR_DQ16` | parcial | OK | sqrt(0) = 0 |
| C5-g10-1 | `g10_division_larga:DIVIDIR` | total | OK | 6 / 3 = 2 |
| C5-g10-2 | `g10_division_larga:DIVIDIR` | total | OK | -7 / 2 = -3 (truncado hacia cero) |
| C5-g10-3 | `g10_division_larga:DIVIDIR` | total | OK | Q7.8 6.367 / 3.234 con s=8 |
| C5-g10-4 | `g10_division_larga:DIVIDIR` | total | OK | divisor 0 -> R0=0, ESTADO=1 |
| C5-g10-5 | `g10_division_larga:DIVIDIR` | total | OK | cociente positivo que no entra -> x7FFF, ESTADO=2 |
| C5-g10-6 | `g10_division_larga:DIVIDIR` | total | OK | cociente negativo que no entra -> x8000, ESTADO=2 |
| C5-g10dl-1 | `g10_division_larga:DIV_LONG` | total | OK | 6.367 / 3.234 (operandos del menú, op. 16) |
| C5-g10dl-2 | `g10_division_larga:DIV_LONG` | total | OK | -6.367 / 3.234 |
| C5-g10dl-3 | `g10_division_larga:DIV_LONG` | total | OK | divisor 0 -> 0, ESTADO=1 |
| C5-g11-1 | `g11_CORDICLog:CORDIC_LOG_BASE` | parcial | OK | ln(0) -> x8000 |
| C5-g11-2 | `g11_CORDICLog:CORDIC_LOG_BASE` | parcial | OK | ln(-1.0) -> x8000 |
| C5-g14-1 | `g14_log_borchardt_q8_7:LOG_BORCHARDT_Q8_7` | parcial | OK | x = 0 -> -1 |
| C5-g14-2 | `g14_log_borchardt_q8_7:LOG_BORCHARDT_Q8_7` | parcial | OK | b = 0 -> -1 |
| C5-g14-3 | `g14_log_borchardt_q8_7:LN_GENERAL_Q8_7` | parcial | OK | ln(1.5) en Q8.7: solo ejecución (recorre TABLA_SQRT; sin valor documentado) |
| C5-g15-1 | `g15_G15_Q312_Q78:G15_Q312_Q78` | total | OK | 516 (Q3.12) -> 32 (Q7.8), ejemplo del encabezado |
| C5-g18-1 | `g18_booth:MULT_BOOTH` | total | OK | 13.828125 x -7.23828125 (operandos del menú, op. 15) |
| C5-g18-2 | `g18_booth:MULT_BOOTH` | total | OK | 13.265625 x -7.23828125 |
| C5-g18-3 | `g18_booth:MULT_BOOTH` | total | OK | 2.0 x 3.0 = 6.0 |
| C5-g18-4 | `g18_booth:MULT_BOOTH` | total | OK | -1.0 x 1.0 = -1.0 |
| C5-g18-5 | `g18_booth:MULT_BOOTH` | parcial | OK | 64.0 x 64.0: desborda -> OVFV=1 |
| C5-g19-1 | `g19_cordic_multiplicacion:CORDIC_MUL` | total | OK | 512 x 768 -> 1536 (ejemplo del encabezado) |
| C5-g19-2 | `g19_cordic_multiplicacion:CORDIC_MUL` | parcial | OK | b = -32768 -> estado 2 (b inválido) |
| C5-g20-1 | `g20_Cordic_reduccion_de_argumento:Reduccion_Argumento` | total | OK | 6.12 rad (25081) -> -653 (ejemplo del fuente) |
| C5-g22-1 | `g22_Tabla_SIN_y_COS:SENO_TABLA` | parcial | OK | SENO_TABLA(1.0472): preservación |
| C5-g22-2 | `g22_Tabla_SIN_y_COS:COSENO_TABLA` | parcial | OK | COSENO_TABLA(1.0472): preservación |
| C5-g23-1 | `g23_modulo_sqrt_nr:SQRT_NR` | total | OK | sqrt(x0400) |
| C5-g23-2 | `g23_modulo_sqrt_nr:SQRT_NR` | total | OK | sqrt(x0200) |
| C5-g23-3 | `g23_modulo_sqrt_nr:SQRT_NR` | total | OK | sqrt(x0000) |
| C5-g23-4 | `g23_modulo_sqrt_nr:SQRT_NR` | total | OK | sqrt(x7FFF) |
| C5-g23-5 | `g23_modulo_sqrt_nr:SQRT_NR` | total | OK | sqrt(x045B) |
| C5-g23-6 | `g23_modulo_sqrt_nr:SQRT_NR` | parcial | OK | x < 0 -> x8000 |
| C5-g24-1 | `g24_conversor_lc3_max:SUB_BASE_HEX` | total | OK | 1342 -> 053E |
| C5-g24-2 | `g24_conversor_lc3_max:SUB_BASE_HEX` | total | OK | xFFFF -> FFFF |
| C5-g24-3 | `g24_conversor_lc3_max:SUB_BASE_BIN` | total | OK | xFBCA -> 16 bits |
| C5-g24-4 | `g24_conversor_lc3_max:SUB_BASE_BIN` | total | OK | 0 -> 16 ceros |
| C5-g30-1 | `g30_seno_cheb_pade:SEN_CHEB_PADE` | parcial | OK | sen(0) = 0 y preservación |
| C5-circlsh-1 | `g27_circlsh:CIRCLSH` | total | OK | CIRCLSH(x8000, x0001, 1) |
| C5-circlsh-2 | `g27_circlsh:CIRCLSH` | total | OK | CIRCLSH(x1234, xABCD, 4) |
| C5-circlsh-3 | `g27_circlsh:CIRCLSH` | total | OK | CIRCLSH(xFFFF, x0000, 0) |
| C5-circlsh-4 | `g27_circlsh:CIRCLSH` | total | OK | CIRCLSH(x8001, x4002, 16) |
| C5-sumover-1 | `g27_sumover:SUMOVER` | total | OK | xFFFF + x0001 + 0 |
| C5-sumover-2 | `g27_sumover:SUMOVER` | total | OK | x0001 + x0002 + 1 |
| C5-sumover-3 | `g27_sumover:SUMOVER` | total | OK | x8000 + x8000 + 1 |
| C5-sumover-4 | `g27_sumover:SUMOVER` | total | OK | x7FFF + x0000 + 1 |
| C5-fromqmn-1 | `g27_from_qm_n:FROM_QM_N` | total | OK | x0180 con n=8 |
| C5-fromqmn-2 | `g27_from_qm_n:FROM_QM_N` | total | OK | xFF80 con n=8 |
| C5-fromqmn-3 | `g27_from_qm_n:FROM_QM_N` | total | OK | x1000 con n=12 |
| C5-fromqmn-4 | `g27_from_qm_n:FROM_QM_N` | total | OK | x2000 con n=15 |
| C5-toqmn-1 | `g27_to_qm_n:TO_QM_N` | total | OK | x0001:x8000 a n=8 |
| C5-toqmn-2 | `g27_to_qm_n:TO_QM_N` | total | OK | xFFFF:x8000 a n=8 |
| C5-toqmn-3 | `g27_to_qm_n:TO_QM_N` | total | OK | x0001:x0000 a n=12 |
| C5-fromhex-1 | `g27_fromhex:FROMHEX` | total | OK | "1F" -> x001F, sin error |
| C5-fromhex-2 | `g27_fromhex:FROMHEX` | total | OK | "a" -> x000A, sin error |
| C5-fromhex-3 | `g27_fromhex:FROMHEX` | parcial | OK | "1G" -> INVALID_INPUT |
| C5-fromhex-4 | `g27_fromhex:FROMHEX` | parcial | OK | "12345" -> OVERFLOW |
| C5-fromdec-1 | `g27_fromdec:FROMDEC` | total | OK | "12.5" -> 12 y x8000 |
| C5-fromdec-2 | `g27_fromdec:FROMDEC` | total | OK | "0.25" -> 0 y x4000 |
| C5-fromdec-3 | `g27_fromdec:FROMDEC` | total | OK | "42" -> 42 y 0 |
| C5-todec-1 | `g27_todec:TODEC` | total | OK | x000C:x8000 -> "12.5" |
| C5-todec-2 | `g27_todec:TODEC` | total | OK | xFFFF:x8000 -> "-0.5" |
| C5-todec-3 | `g27_todec:TODEC` | total | OK | x0000:x0000 -> "0" |
| C5-todec-4 | `g27_todec:TODEC` | total | OK | x0064:x4000 -> "100.25" |
| C5-getcf-1 | `g27_getcfiltered:GETCFILTERED` | total | OK | filtro "09adAD", entrada "xb" -> acepta "b" |
| C5-getcf-2 | `g27_getcfiltered:GETCFILTERED` | total | OK | filtro "09", entrada "a/7" -> acepta "7" |
| C5-getline-1 | `g27_getline:GETLINE` | total | OK | entrada "12.5\n" -> buffer "12.5" |
| C5-getval-1 | `g27_getval:GETVAL` | total | OK | n=0, "42\n" -> 42 |
| C5-getval-2 | `g27_getval:GETVAL` | total | OK | n=8, "1.5\n" -> x0180 |
| C5-outval-1 | `g27_outval:OUTVAL` | total | OK | Q7.8 x0180 -> 1.5 |
| C5-outval-2 | `g27_outval:OUTVAL` | total | OK | entero 42 |
| C5-outval-3 | `g27_outval:OUTVAL` | total | OK | Q15.16 xFF9B:xE87C -> -100.09... (producto exacto de la op. 14) |
| C5-pause-1 | `g27_pause:PAUSE` | total | OK | muestra un mensaje y consume una tecla |

## C6: las 23 operaciones del bloque automático

Cada operación tiene su informe en `c6/`.

| # | Operación | Función | Resultado | Ejecución | Contrato |
|---|---|---|---|---|---|
| 1 | ==REDUCCION DE ARGUMENTO (CORDIC)== | `Reduccion_Argumento` | xF370 (-3216) | HALTED, 5587 instr. | BLOQUEADO: sin referencia: falta resultado de referencia para a=9651 (o precisión documentada) |
| 2 | ==SENO TRIGONOMETRICO (TAYLOR)== | `CALCULAR_SENO` | x0DDB (3547) | HALTED, 225906 instr. | BLOQUEADO: sin referencia: falta resultado de referencia o precisión de la serie de Taylor |
| 3 | ==SENO TRIGONOMETRICO (TABLE)== | `SENO_TABLA` | x376C (14188) | HALTED, 6926 instr. | BLOQUEADO: sin referencia: falta resultado de referencia o precisión de la tabla |
| 4 | ==SENO TRIGONOMETRICO (CHEVYSHEV-PADE)== | `SEN_CHEB_PADE` | x376B (14187) | HALTED, 6886 instr. | BLOQUEADO: sin referencia: falta resultado de referencia o error máximo |
| 5 | ==COSENO TRIGONOMETRICO (TABLE)== | `COSENO_TABLA` | x2001 (8193) | HALTED, 4821 instr. | BLOQUEADO: sin referencia: falta resultado de referencia o precisión de la tabla |
| 6 | ==EXPRESION CON BASE (HEX)== | `SUB_BASE_HEX` | x053E (1342) | HALTED, 510 instr. | OK: la salida contiene 'Hexadecimal: 053E' |
| 7 | ==EXPRESION CON BASE (BIN)== | `SUB_BASE_BIN` | xFBCA (-1078) | HALTED, 509 instr. | OK: la salida contiene 'Binario: 1111101111001010' |
| 8 | ==RAIZ CUADRADA (NON RESTORING)== | `SQRT_NR` | x042D (1069) | HALTED, 6979 instr. | OK: resultado exacto x042D (1069) |
| 9 | ==RAIZ CUADRADA (NEWTON-RAPHSON)== | `SQRT_NR_DQ16` | x0002 (2) | HALTED, 10698 instr. | BLOQUEADO: sin referencia: falta resultado de referencia o precisión de Newton-Raphson |
| 10 | ==EXPONENCIACION== | `EXP_Q3_12` | x02B8 (696) | HALTED, 7680 instr. | OK: resultado exacto x02B8 (696) |
| 11 | ==POTENCIACION (MULTIPLICACIONES SUCESIVAS)== | `Mul_Sucesiva_POW` | xE000 (-8192) | HALTED, 1646 instr. | OK: resultado exacto xE000 (-8192) |
| 12 | ==POTENCIACION (EXPONENCIACION BINARIA)== | `EXP_RAPIDA` | xFFE0 (-32) | HALTED, 875 instr. | OK: resultado exacto xFFE0 (-32) |
| 13 | ==MULTIPLICACION (CORDIC)== | `CORDIC_MUL` | x9BE8 (-25624) | HALTED, 12516 instr. | BLOQUEADO: sin referencia: falta resultado de referencia para estos operandos o precisión de CORDIC |
| 14 | ==MULTIPLICACION (BASIC)== | `MULTIPLICARSHIFTANDADD` | xFF9A (-102) : xE87C (-6020) | HALTED, 8511 instr. | ERROR: R0 = xFF9A (-102), esperado xFF9B (-101) |
| 15 | ==MULTIPLICACION (BOOTH)== | `MULT_BOOTH` | x9BE8 (-25624) | HALTED, 13123 instr. | OK: resultado exacto x9BE8 (-25624) |
| 16 | ==DIVISION (LONG DIVISION)== | `DIV_LONG` | x01F7 (503) | HALTED, 9055 instr. | OK: resultado exacto x01F7 (503) |
| 17 | ==DIVISION (NEWTON-RAPHSON)== | `DIV_NEWTON` | x01F8 (504) | HALTED, 10288 instr. | BLOQUEADO: sin referencia: falta contrato (precisión) o resultado de referencia |
| 18 | ==DIVISION (CORDIC)== | `CORDIC_DIV` | x2DB7 (11703) | HALTED, 6326 instr. | OK: 0.347 LSB del valor exacto: dentro del umbral operativo del runner (1 LSB), tomado de un «error típico» de la fuente, no de una cota máxima |
| 19 | ==LOGARITMO== (BORCHARDT) | `LN_GENERAL_Q8_7` | x0059 (89) | HALTED, 5557 instr. | BLOQUEADO: sin referencia: falta contrato (precisión) o resultado de referencia |
| 20 | ==LOGARITMO== (CORDIC) | `CORDIC_LOG_BASE` | x0B18 (2840) | HALTED, 6404 instr. | BLOQUEADO: sin referencia: falta resultado de referencia o precisión |
| 21 | ==MAXIMO COMUN DIVISOR== | `MCD` | x0006 (6) | HALTED, 757 instr. | OK: resultado exacto x0006 (6) |
| 22 | ==MINIMO COMUN MULTIPLO== | `MCM` | x0130 (304) | HALTED, 845 instr. | OK: resultado exacto x0130 (304) |
| 23 | ==Q3.12 -> Q7.8== | `G15_Q312_Q78` | x055D (1373) | HALTED, 6044 instr. | OK: resultado exacto x055D (1373) |

- Salida concatenada de las 23 operaciones aisladas idéntica a la de main_grupo27: True
- Bloque completo en modo silencioso: OK (resultados iguales a main: True)
- Bloque corto `programa_del_menu`: OK (3 operaciones)

## Raíces independientes (g19, g21)

Validación total: 2 · validación parcial: 4 · errores: 0. Un caso parcial solo comprueba lo que su fuente documenta (terminación, estado): no valida el resultado funcional.

| Caso | Raíz | Entrada | Resultado | Valores | Salida |
|---|---|---|---|---|---|
| R-g19-1 | `g19_cordic_multiplicacion` en x3000 | `'512\n768\n'` | OK — validación total | RESULTADO_Q78=x0600 (1536), ESTADO=x0000 (0) | `'--- MULTIPLICACION POR CORDIC ---\nPrimer factor (entero Q7.8): 512\nSegundo factor (entero Q7.8): 768\nResultado en formato Q7.8: 1536\n'` |
| R-g19-2 | `g19_cordic_multiplicacion` en x3000 | `'32767\n512\n'` | OK — validación total | ESTADO=x0001 (1) | `'--- MULTIPLICACION POR CORDIC ---\nPrimer factor (entero Q7.8): 32767\nSegundo factor (entero Q7.8): 512\nDESBORDAMIENTO: no entra en Q7.8\n'` |
| R-g19-3 | `g19_cordic_multiplicacion` en x3000 | `'-640\n832\n'` | OK — validación parcial | ESTADO=x0000 (0), RESULTADO_Q78=xF7E0 (-2080) | `'--- MULTIPLICACION POR CORDIC ---\nPrimer factor (entero Q7.8): -640\nSegundo factor (entero Q7.8): 832\nResultado en formato Q7.8: -2080\n'` |
| R-g21-1 | `g21_senotaylor_subrutina` en x3000 | `'60\n'` | OK — validación parcial | RESULTADO=x0DDB (3547) | `'60'` |
| R-g21-2 | `g21_senotaylor_subrutina` en x3000 | `'90.0\n'` | OK — validación parcial | RESULTADO=x1000 (4096) | `'90.0'` |
| R-g21-3 | `g21_senotaylor_subrutina` en x3000 | `'45.5\n'` | OK — validación parcial | RESULTADO=x0B69 (2921) | `'45.5'` |

## Menú interactivo

- I-menu-1 OK: abrir el menú y salir con [d] (entrada `'d'`, 148 instrucciones)
- I-menu-2 OK: [a] MCD con 48 y 18, una tecla y [d] (entrada `'a48\n18\nxd'`, 1253 instrucciones)
- I-menu-3 OK: [c] Q3.12 -> Q7.8 con 1.5, una tecla y [d] (entrada `'c1.5\nxd'`, 4451 instrucciones)

## main_grupo27

- OK: HALTED tras 357505 instrucciones; pila usada xFDF2-xFDFF (14 palabras); separación con la imagen: 44826 palabras; lecturas de N/Z/P tras un TRAP: 0.
- Con R6 = 0 y memoria plana (condiciones de LC-3-FIO): OK (salida igual: True, bloque igual: True, 357505 instrucciones)
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/MAIN.txt

