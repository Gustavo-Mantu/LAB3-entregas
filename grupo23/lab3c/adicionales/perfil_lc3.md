# Perfil del benchmark en la LC-3 original

- Instrucciones del programa (criterio web): **357 505**
- Instrucciones del SO (OUT/PUTS/HALT  no las cuenta la web): 22 074
- Memoria: **7896 palabras**

## Por opcode (programa)

| Opcode | Ejecutadas | % |
|---|---:|---:|
| ADD | 168 201 | 47.05 |
| BR | 123 911 | 34.66 |
| LD | 24 128 | 6.75 |
| AND | 17 695 | 4.95 |
| ST | 12 686 | 3.55 |
| LDR | 4 653 | 1.30 |
| RET | 2 168 | 0.61 |
| JSRR | 1 923 | 0.54 |
| STR | 813 | 0.23 |
| NOT | 583 | 0.16 |
| JSR | 245 | 0.07 |
| LEA | 218 | 0.06 |
| TRAP | 210 | 0.06 |
| JMP | 71 | 0.02 |

## Por módulo

| Módulo | Ejecutadas | % |
|---|---:|---:|
| g21_senotaylor_subrutina | 221 428 | 61.94 |
| g27_sumover | 49 625 | 13.88 |
| g27_todec | 44 757 | 12.52 |
| g27_circlsh | 6 390 | 1.79 |
| g18_booth | 5 714 | 1.60 |
| g19_cordic_multiplicacion | 5 107 | 1.43 |
| g6_exp | 4 888 | 1.37 |
| g9_sqrt_nr_q8 | 3 521 | 0.98 |
| g11_cordiclog | 2 511 | 0.70 |
| g14_log_borchardt_q8_7 | 2 403 | 0.67 |
| g12_subrutina_grupo_12 | 2 244 | 0.63 |
| g27_main_menu_progreso | 2 093 | 0.59 |
| g27_outval | 1 518 | 0.42 |
| g27_from_qm_n | 996 | 0.28 |
| g30_seno_cheb_pade | 909 | 0.25 |
| g22_tabla_sin_y_cos | 668 | 0.19 |
| g5_mul_sucesiva_pow | 471 | 0.13 |
| g3_multiplicacionshiftandadd | 331 | 0.09 |
| g24_conversor_lc3_max | 307 | 0.09 |
| g23_modulo_sqrt_nr | 300 | 0.08 |
| g10_division_larga | 289 | 0.08 |
| g9_sq9_math_helpers | 238 | 0.07 |
| g4_potencia | 218 | 0.06 |
| g15_g15_q312_q78 | 214 | 0.06 |
| g1_cordic_division | 143 | 0.04 |
| g7_mcm | 123 | 0.03 |
| g7_mcd | 41 | 0.01 |
| g9_sqrt_nr_dq16 | 30 | 0.01 |
| g20_cordic_reduccion_de_argumento | 22 | 0.01 |
| entrada | 6 | 0.00 |

## Las 30 zonas más costosas (por etiqueta)

| Módulo : etiqueta | Ejecutadas | % |
|---|---:|---:|
| g21_senotaylor_subrutina : BUCLE_T4_MULT | 26 938 | 7.53 |
| g21_senotaylor_subrutina : BUCLE_QUINTO | 25 660 | 7.18 |
| g21_senotaylor_subrutina : BUCLE_CUADRADO | 24 614 | 6.88 |
| g21_senotaylor_subrutina : BUCLE_CUBO | 24 562 | 6.87 |
| g27_todec : TODEC_DEC_LOOP2 | 19 802 | 5.54 |
| g21_senotaylor_subrutina : BUCLE_DIV_X5 | 15 466 | 4.33 |
| g21_senotaylor_subrutina : BUCLE_DIV_X3 | 14 104 | 3.95 |
| g27_sumover : SUMOVER | 13 939 | 3.90 |
| g21_senotaylor_subrutina : RESTA_DIV_X5 | 13 533 | 3.79 |
| g21_senotaylor_subrutina : BUCLE_DIV4096 | 13 474 | 3.77 |
| g21_senotaylor_subrutina : RESTA_DIV_X3 | 12 345 | 3.45 |
| g21_senotaylor_subrutina : RESTA1800 | 12 162 | 3.40 |
| g21_senotaylor_subrutina : RESTA4096 | 11 790 | 3.30 |
| g27_sumover : SUMOVER_SUM | 11 166 | 3.12 |
| g21_senotaylor_subrutina : BUCLE_DIV1800 | 10 462 | 2.93 |
| g27_sumover : SUMOVER_RET | 6 696 | 1.87 |
| g27_sumover : SUMOVER_TEST_CARRY | 6 396 | 1.79 |
| g27_sumover : SUMOVER_RESULTANT | 6 380 | 1.78 |
| g27_todec : TODEC_DEC_LOOP1 | 4 965 | 1.39 |
| g27_sumover : SUMOVER_TEST_B | 4 390 | 1.23 |
| g27_todec : TODEC_DEC_CONT1_SK2 | 3 456 | 0.97 |
| g21_senotaylor_subrutina : BUCLE_DIV_T2 | 3 134 | 0.88 |
| g21_senotaylor_subrutina : BUCLE_MULT | 3 132 | 0.88 |
| g21_senotaylor_subrutina : ACARREO_CUBO | 2 935 | 0.82 |
| g21_senotaylor_subrutina : ACARREO_CUADRADO | 2 805 | 0.78 |
| g27_todec : TODEC_DEC_CONTINUE1 | 2 628 | 0.74 |
| g18_booth : SLAZO | 2 607 | 0.73 |
| g21_senotaylor_subrutina : ACARREO_QUINTO | 2 576 | 0.72 |
| g27_circlsh : CIRCLSH_LOOP | 2 548 | 0.71 |
| g18_booth : SNOBIT | 2 290 | 0.64 |

## Patrones que la ISA nueva podría reemplazar

| Patrón | Instrucciones ejecutadas | % del total |
|---|---:|---:|
| BRnzp (salto incondicional) | 42 050 | 11.76 |
| ADD r r #-1 + BR (contador de lazo) | 41 098 | 11.50 |
| ADD r r #0 (solo para fijar CC / test) | 29 344 | 8.21 |
| ADD r s #0 (MOV entre registros) | 23 270 | 6.51 |
| ST/LD de resguardo de registros (prologo/epilogo) | 13 251 | 3.71 |
| ADD r r r  (corrimiento a la izquierda x2) | 9 867 | 2.76 |
| AND r r #0 (poner en cero) | 7 181 | 2.01 |
| RET/JMP | 2 239 | 0.63 |
| JSR/JSRR (llamadas) | 2 168 | 0.61 |
| ST/LD R7 (guardar retorno: subrutina anidada) | 1 824 | 0.51 |
| NOT + ADD #1 (negacion en complemento a 2) | 752 | 0.21 |
| TRAP (E/S) | 210 | 0.06 |
