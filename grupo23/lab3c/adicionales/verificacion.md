# Verificación de LOVELACE contra la LC-3

Resumen de las pruebas que comprueban que el benchmark da **la misma salida que en la LC-3** y que cada subrutina
reescrita devuelve **los mismos resultados** que la original. Las cifras son las que dan las pruebas de
[`pruebas/`](pruebas/), ejecutadas el 3/12/2026 desde esta entrega con el simulador de `simulador/`, y coinciden
con las de `python construir.py` en el repositorio completo del grupo. Los comandos están en el
[`README.md`](README.md) de esta carpeta.

## 1. Benchmark completo (23 operaciones, modo automático)

| Versión | Instrucciones | vs LC-3 | Bytes | Salida |
|---|---:|---:|---:|---|
| LC-3 original (benchmark definitivo) | 357 505 | — | 15 792 | referencia |
| LOVELACE, porte sin optimizar | 357 576 | +0,02 % | 15 800 | idéntica |
| + subrutinas reescritas | 18 699 | −94,8 % | 14 780 | idéntica |
| + optimización de mirilla (`-O`) | 17 905 | −95,0 % | 14 596 | idéntica |
| + eliminación de código muerto (`-D`) | 17 905 | −95,0 % | 13 512 | idéntica |
| + cadenas empaquetadas (`-S`) | **17 905** | **−95,0 %** | **11 980** | idéntica |

Contando también el sistema operativo: LC-3 379 579 → LOVELACE 28 855 (−92,4 %, 13,15 veces menos).
Con el modelo de ciclos por instrucción ([`modelo_ciclos.py`](modelo_ciclos.py)): 1 333 071 ciclos en la LC-3 contra
93 454 en LOVELACE, es decir, 19,97 veces menos instrucciones y 14,26 veces menos ciclos (11,28 si `MUL` y `DIV`
tardaran el doble; 10,41 contando el sistema operativo).

La versión «porte sin optimizar» está en [`benchmark_sin_optimizar/`](benchmark_sin_optimizar/).

## 2. Modo interactivo (menú por teclado)

Cinco guiones de teclado recorren las 23 funciones del menú con valores normales y bordes (línea más larga que el
buffer, caracteres inválidos, hexadecimal, división por cero). Se compara la consola completa entre la LC-3 y
LOVELACE.

| Guion | Resultado | Instrucciones LC-3 | Instrucciones LOVELACE |
|---|---|---:|---:|
| 01_raiz_pot_exp | idéntica | 119 126 | 41 663 |
| 02_mul_div | idéntica | 192 297 | 65 209 |
| 03_trig_log | idéntica | 917 932 | 48 367 |
| 04_enteros_bases | idéntica | 40 274 | 20 229 |
| 05_bordes | idéntica | 29 750 | 12 366 |

## 3. Prueba diferencial de las subrutinas reescritas

Cada subrutina se ejecuta con las mismas entradas (aleatorias y bordes) en la LC-3 original y en LOVELACE, y se
comparan los resultados y los registros que la subrutina debe conservar.

| Subrutina | Casos | Diferencias | Instrucciones LC-3 | Instrucciones LOVELACE |
|---|---:|---:|---:|---:|
| SUMOVER (G27) | 444 | 0 | 17 126 | 6 291 |
| CIRCLSH (G27) | 360 | 0 | 963 149 | 10 531 |
| TODEC (G27) | 444 | 0 | 1 331 921 | 101 045 |
| FROM_QM_N (G27) | 792 | 0 | 146 046 | 48 956 |
| SQRT_NR (G23) | 894 | 0 | 284 831 | 162 561 |
| Booth (G18) | 444 | 0 | 2 495 852 | 14 023 |
| SQ9_MULQ (G9) | 348 | 0 | 150 008 | 4 235 |
| SQRT_Q8 (G9) | 1 032 | 0 | 3 739 449 | 300 724 |
| MULS15 (G30) | 681 | 0 | 133 051 | 12 372 |
| MULU_Q14 (G30) | 681 | 0 | 133 270 | 12 372 |
| SHIFT_RIGHT_1 (G14) | 792 | 0 | 91 404 | 8 845 |
| MULT_UNSIGNED (G14) | 792 | 0 | 100 168 | 10 429 |
| DIV_UNSIGNED (G14) | 792 | 0 | 147 989 | 75 389 |
| DIV_NEWTON (G12) | 504 | 0 | 1 335 356 | 615 629 |
| ASR (G11) | 492 | 0 | 41 716 | 14 517 |
| Seno por Taylor (G21) | 421 | 0 | 77 904 984 | 48 191 |
| CORDIC_MUL (G19) | 961 | 0 | 4 297 471 | 627 965 |

## 4. Pruebas exhaustivas (todas las entradas posibles)

| Rutina | Qué se compara | Resultado |
|---|---|---|
| TODEC (G27) | Las 65 536 fracciones contra un modelo validado con la LC-3, en los 8 formatos; además, todas las partes enteras en los 8 formatos (524 288 casos) | 0 diferencias |
| EXP (G6) | Las 65 536 entradas Q3.12 contra la rutina original en la LC-3: resultado, variables de estado y registros | 0 diferencias |
| Tabla de seno y coseno (G22) | Las 65 536 entradas Q3.12 de la versión V3, portada, contra la LC-3, y los registros que deben conservarse | 0 diferencias |

En la ejecución del 3/12/2026, `TODEC` se probó completo (las 65 536 fracciones y las 524 288 partes enteras,
0 diferencias). Las pruebas completas de EXP y del G22 tardan varios minutos, por eso por defecto se corre una
muestra (676 entradas de cada una, 0 diferencias); la completa se ejecuta con
`python adicionales/pruebas/exhaustivo_exp.py 1` y `python adicionales/pruebas/exhaustivo_g22.py 1`.

## 5. Pruebas de las instrucciones

81 pruebas automáticas de cada instrucción de la ISA (resultado y banderas, extensión de signo, orden de bytes,
excepciones, `PUSH`/`POP`, `TRAP`, codificación bit a bit, ensamblador y desensamblador): **81 de 81**, en
[`pruebas/test_isa.py`](pruebas/test_isa.py).
