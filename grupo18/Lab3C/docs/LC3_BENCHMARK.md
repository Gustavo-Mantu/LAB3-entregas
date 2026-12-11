# Benchmark LC-3 de la cátedra: compatibilidad y validación

Este documento describe cómo se valida el subsistema `lc3/` con los 38 archivos del
benchmark (`main_grupo27.asm` y los 37 de `lib/`), qué resultados se obtuvieron y qué
falta para declarar la compatibilidad completa.

**Estado: compatibilidad completa NO declarada.** Los 38 archivos se ensamblan, se enlazan
y se ejecutan sin adaptaciones (N1-N4). N5 está en OK en 26 archivos, comparado contra el
contrato escrito en cada módulo, no contra salidas de la cátedra. Hay 1 ERROR (g3, un
defecto del propio benchmark) y 10 BLOQUEADOS, porque falta una referencia o un contrato.

## 1. Cómo ejecutarlo

Desde la raíz del proyecto:

```bash
python3 -m benchmark_lc3.run_benchmark                 # informe en benchmark_lc3/resultados/
python3 -m benchmark_lc3.run_benchmark --benchmark /otra/carpeta --salida /tmp/informe
python3 -m benchmark_lc3.run_benchmark --actualizar-manifiesto   # reescribe "derivado" y "estado"
python3 -m unittest tests.test_lc3_benchmark -v
```

- Carpeta del benchmark: `--benchmark`, `$LC3_BENCHMARK_DIR` o, si no se indica ninguna,
  `/home/gregor/Escritorio/benchmark_actual`. Los archivos solo se leen. El manifiesto
  guarda su `sha256` y el runner falla si alguno cambió.
- Código de salida: 0 sin fallos reales; 1 con fallos reales; 2 si no encuentra la
  carpeta. Un "fallo real" es:
  - cualquier ERROR en N1-N4 o en un escenario de integración;
  - un original modificado;
  - un ERROR de contrato que no figure en `manifest.json` → `diferencias_conocidas`;
  - una diferencia conocida que dejó de reproducirse.

  La lista incluye también el inventario, los controles del enlace, los sitios T3 y la
  comparación de C6 con `main`.
- Salidas (`benchmark_lc3/resultados/`):
  - `informe.md` e `informe.json`: la matriz, el detalle por archivo y todos los casos;
  - `c6/opNN_<función>.md`: el informe individual de cada una de las 23 operaciones;
  - `drivers/C6-NN.asm`: los drivers C6, generados para ejecutarlos con el ensamblador de
    la cátedra (todavía no se probaron con él; ver §9);
  - `salida_main.txt`: la salida de consola completa de `main_grupo27`.
- Tarda unos segundos. Las pruebas no usan red ni el entorno web de la cátedra.

### Origen de los 38 archivos

- La copia utilizada en la evaluación contiene 38 archivos: `main_grupo27.asm` y 37 módulos
  organizados en `lib/`. No está en el repositorio. No se verificó de manera independiente
  su procedencia original.
- **Copia local (comprobado).** `manifest.json` registra el SHA-256 de cada uno de los 38
  archivos, y la copia local usada en la evaluación coincide con esas 38 huellas; el runner
  falla si alguno cambia. Esto asegura que todos los resultados de este documento se
  obtuvieron con la misma copia y que esa copia no cambió. No indica de dónde proviene.
- **Procedencia original (no verificada).** No se comprobó de qué repositorio o versión
  publicada de la cátedra provienen los 38 programas, ni se contrastaron sus SHA-256 con
  ninguna fuente externa.
- **Commit `91b7b34` de [LC-3-FIO](https://github.com/robertocarballo/LC-3-FIO).** Ese
  commit agrega un único archivo, `simuladorfuncional`, que forma parte de las herramientas
  de la cátedra revisadas en [§9](#9-referencias-pendientes). No es la fuente de los 38
  programas.
- Se ejecutaron con el subsistema LC-3 de Lab3C, sin modificar los originales. Los
  resultados de este documento son de nuestra evaluación: no son resultados oficiales ni
  una validación de la cátedra.

### Archivos de la fase

```text
benchmark_lc3/
├── manifest.json          38 módulos: configuración explícita + campos derivados y estado
├── run_benchmark.py       línea de comandos
├── harness.py             carga, N1-N3, ejecución con cobertura, drivers
├── escenarios.py          ejecuta C5, C6 y raíces, y compara con lo esperado
├── casos_c5.py            drivers por función pública (contratos citados)
├── casos_c6.py            las 23 operaciones y las sesiones interactivas del menú
├── casos_raices.py        g19 y g21 como raíces independientes
├── validacion.py          matriz N1-N5 y criterio de fallos
├── informe.py             informes Markdown/JSON
├── referencias/           README con lo que falta; catedra/<id>.txt cuando exista
├── adaptaciones/          README: no hubo adaptaciones (y por qué)
└── resultados/            generado por run_benchmark
docs/LC3_BENCHMARK.md      este documento
tests/test_lc3_benchmark.py
```

No se modificó ningún archivo de `lc3/` en esta fase.

## 2. Niveles de validación N1-N5

| Nivel | Criterio | Cómo se comprueba |
|---|---|---|
| N1 | El parser acepta el fuente | `lc3.assembler.lexer.lex` + `parser.parse` sin errores |
| N2 | Se genera el módulo objeto | tabla de símbolos + codificación (`assemble_source`) |
| N3 | Enlace sin problemas | cada archivo se enlaza **como raíz** con lo que necesita: externos resueltos, módulos contiguos, sin solapamientos y dentro de x3000-xFDFF |
| N4 | Termina bien | algún escenario ejecuta instrucciones del archivo y termina en HALT, sin error, sin agotar los pasos y con R6 igual al inicial |
| N5 | Resultado correcto | cada función pública tiene al menos un caso "total" que coincide con su contrato escrito o con una salida de la cátedra, y ningún caso falla |

Estados: OK, ERROR, BLOQUEADO (falta información; el informe dice cuál) y NO APLICA (por
ejemplo, N4/N5 de un archivo que solo tiene datos). Terminar en HALT nunca alcanza para
dar N5 por bueno.

## 3. T1/T2/T3 y adaptaciones

La clasificación sale de la *Auditoría LC-3 — Etapa 2* (págs. 14-17) y está en el
manifiesto: 24 T1 (dos marcados como "T1 con revisión": g19 y g21), 3 T2 (g5, g18, g23)
y 11 T3:

- g6, g11, g12, g14, g22;
- g27_getcfiltered, g27_getline, g27_fromhex, g27_fromdec, g27_todec;
- g27_main_menu_PROGRESO.

Es otra dimensión que N1-N5: describía cuánto costaba **portar** cada archivo a la ISA
nativa por bytes. El modo LC-3 direcciona palabras, así que **ninguno necesitó
adaptación** y `benchmark_lc3/adaptaciones/` está vacía (ver su README). El benchmark se
ejecuta solo en el subsistema LC-3; no es una prueba de portabilidad a la ISA nativa.

- T2: la regla de pila se reduce a R6 inicial = xFE00. Se comprueba que R6 vuelve a su
  valor en los casos C5 de g5, g18 y g23.
- T3: los sitios que la auditoría señaló con número de línea (tablas, cursores,
  recorridos de cadenas) se ejecutan todos. Son 9 grupos de líneas en 8 archivos:
  g6, g11 (2 grupos), g12, g14, g22, getcfiltered, getline y fromhex. Ver
  "Sitios T3" en el informe.

## 4. C5: drivers por función pública

Cada caso genera un **módulo raíz nuevo** (nunca se edita un original) que:

1. carga las entradas del contrato y pone un valor centinela distinto en los demás
   registros R0-R5;
2. llama a la función con `LD Rk, puntero; JSRR Rk`. Rk es R5 por defecto, o R4 cuando
   la función devuelve algo en R5;
3. termina con HALT.

El runner compara contra el contrato:

- los registros de salida;
- la preservación de los registros que el contrato promete conservar (con su valor de
  entrada; estos drivers no observan R7);
- que R6 vuelva igual;
- las palabras de estado del módulo (`ESTADO` de g10, `OVFV` de g18, `EST_EXP` y
  `NUM_ITER` de g6);
- las cadenas en memoria y la salida de consola.

Cada valor esperado sale **solo** de uno de estos orígenes:

- el encabezado o un comentario del propio módulo, citado en el caso;
- una fórmula que ese contrato define: producto exacto, truncamiento hacia cero,
  redondeo al más cercano, rotación.

La tolerancia se usa en un solo lugar: g1. Su cabecera describe un "error típico:
1 LSB" (línea 11) y no da ninguna cota máxima. El runner usa ese valor como **umbral
operativo**: acepta diferencias de hasta 1 LSB y el informe marca esos casos aparte. Es
una decisión del benchmark, no una garantía de la fuente, y no prueba que la rutina nunca
se desvíe más. En C5-g1-1 el resultado es x3FFF y el valor exacto x4000; en C5-g1-2,
xBFFF frente a xC000: 1 LSB en ambos. Un caso "parcial" solo comprueba un borde (dominio
inválido, preservación) y no alcanza para N5.

**Resultado: 117 de 119 casos correctos (100 de alcance total y 17 parciales; 2 de los
117, de g1, aceptados por el umbral operativo de 1 LSB), 2 con error (g3).**

Cubren 39 funciones: las 40 públicas, menos `DIV_NEWTON`, `CALCULAR_SENO` y
`MAIN_MENU`, más dos entradas documentadas que no se usan como externos (`DIVIDIR` y
`LOG_BORCHARDT_Q8_7`).

- `DIV_NEWTON` y `CALCULAR_SENO` no tienen contrato.
- `MAIN_MENU` se prueba con C6 y con las sesiones interactivas.
- `casos_c5.SIN_CONTRATO` lista qué falta en cada función sin contrato completo.

## 5. C6: las 23 operaciones del bloque automático

Nada se escribe a mano: los operandos y la función de cada operación se **extraen de la
imagen enlazada**.

- Los operandos salen del bloque `programa_del_menu_completo` de `main_grupo27.asm`.
- La función sale de `main_menu_op_table` (nodo → palabra 4 → etiqueta pública).

Cada operación se ejecuta **aislada**, con un driver que llama a `MAIN_MENU` y un bloque
de una sola operación:

- en modo verboso y en modo silencioso;
- comparando con el resultado de esa misma operación dentro de `main_grupo27`;
- comprobando que la salida de las 23 ejecuciones aisladas, concatenada, es **idéntica**
  a la de `main_grupo27` (lo es).

También se ejecutan el bloque completo en modo silencioso (los resultados en memoria son
iguales palabra por palabra) y el bloque corto `programa_del_menu`.

| # | Operación | Función | a, b | Resultado (R0[:R1]) | Contrato |
|---|---|---|---|---|---|
| 1 | Reducción de argumento | g20 `Reduccion_Argumento` | x25B3 | xF370 (-3216) | BLOQUEADO (+0.96 LSB del ideal) |
| 2 | Seno Taylor | g21 `CALCULAR_SENO` | 600 | x0DDB (3547) | BLOQUEADO (-0.24 LSB) |
| 3 | Seno tabla | g22 `SENO_TABLA` | x10C1 | x376C | BLOQUEADO (-0.32 LSB) |
| 4 | Seno Chebyshev-Padé | g30 `SEN_CHEB_PADE` | x10C1 | x376B | BLOQUEADO (-1.32 LSB) |
| 5 | Coseno tabla | g22 `COSENO_TABLA` | x10C1 | x2001 | BLOQUEADO (-0.11 LSB) |
| 6 | Base hexadecimal | g24 `SUB_BASE_HEX` | 1342 | imprime `Hexadecimal: 053E` | **OK** (texto exacto) |
| 7 | Base binaria | g24 `SUB_BASE_BIN` | xFBCA | imprime `Binario: 1111101111001010` | **OK** (texto exacto) |
| 8 | Raíz non-restoring | g23 `SQRT_NR` | x045B | x042D (1069) | **OK** (redondeo al más cercano) |
| 9 | Raíz Newton-Raphson DQ16 | g9 `SQRT_NR_DQ16` | x0004:x5B63 | x0002:x1700 | BLOQUEADO (+164 LSB de Q15.16) |
| 10 | Exponencial | g6 `EXP_Q3_12` | x1000 | x02B8 | **OK** (ejemplo del encabezado) |
| 11 | Potencia por multiplicaciones | g5 `Mul_Sucesiva_POW` | -2.0, 5 | xE000 (-32.0) | **OK** |
| 12 | Potencia binaria | g4 `EXP_RAPIDA` | -2, 5 | -32 | **OK** |
| 13 | Multiplicación CORDIC | g19 `CORDIC_MUL` | x0DD4, xF8C3 | x9BE8 | BLOQUEADO (-0.48 LSB) |
| 14 | Multiplicación shift-add | g3 `MULTIPLICARSHIFTANDADD` | x0DD4, xF8C3 | xFF9A:xE87C | **ERROR**: el exacto es xFF9B:xE87C |
| 15 | Multiplicación Booth | g18 `MULT_BOOTH` | x0DD4, xF8C3 | x9BE8 | **OK** (P[23:8] exacto) |
| 16 | División larga | g10 `DIV_LONG` | 1630, 828 | 503 | **OK** (truncado hacia cero) |
| 17 | División Newton-Raphson | g12 `DIV_NEWTON` | 1630, 828 | 504 | BLOQUEADO (+0.04 LSB) |
| 18 | División CORDIC | g1 `CORDIC_DIV` | x2000, x599A | x2DB7 | **OK con el umbral del runner** (0.35 LSB; umbral operativo de 1 LSB tomado del "error típico" de g1, no de una cota máxima) |
| 19 | Logaritmo Borchardt | g14 `LN_GENERAL_Q8_7` | x0100 | x0059 | BLOQUEADO (+0.28 LSB) |
| 20 | Logaritmo CORDIC | g11 `CORDIC_LOG_BASE` | x2000 | x0B18 | BLOQUEADO (+0.87 LSB) |
| 21 | MCD | g7 `MCD` | 48, 18 | 6 | **OK** |
| 22 | MCM | g7 `MCM` | 16, 38 | 304 | **OK** |
| 23 | Q3.12 → Q7.8 | g15 `G15_Q312_Q78` | 21980 | 1373 | **OK** (regla del ejemplo 516 → 32) |

**Resumen: las 23 terminan en HALT, sin errores de memoria ni de ejecución; contrato OK
en 12, ERROR en 1 (g3) y BLOQUEADO en 10.**

El [benchmark nativo](../benchmark_nativo/README.md) usa estas mismas 23 operaciones y sus
operandos: traduce a la ISA nativa 14 de ellas y exige que el total LC-3 de cada una, ejecutada
sola, sea el registrado en C6. Es un benchmark aparte: no cambia ninguno de los estados de esta
tabla.

Las diferencias en LSB respecto del valor matemático ideal son **solo informativas**:
ningún contrato de esas 10 operaciones fija una precisión, así que no se usan para
aprobar. Algunos comentarios de `main_grupo27.asm` no coinciden con sus operandos (por
ejemplo, "seno de 205 grados" con 600 décimas, o "pi/2" con 9651 = 3π/4). Por eso esos
comentarios no se usan como referencia.

### Sesiones interactivas del menú

Además del modo automático, se ejecuta `MAIN_MENU` con R0 = 0 y entrada fija:

| Caso | Entrada | Qué se comprueba |
|---|---|---|
| I-menu-1 | `d` | abre el menú y sale |
| I-menu-2 | `a48\n18\nxd` | MCD(48, 18) = 6 |
| I-menu-3 | `c1.5\nxd` | 1.5 → Q7.8 1.5 |

Estas sesiones ejercitan GETVAL, GETLINE, GETCFILTERED, FROMHEX, FROMDEC, TODEC, OUTVAL
y PAUSE dentro del programa real.

## 6. g19 y g21 como raíces independientes

Los dos archivos empiezan con `.ORIG x3000` y traen un programa de prueba propio (lectura
por teclado, llamada a la subrutina y HALT).

- **Como dependencias del menú**, el linker ignora ese `.ORIG` con una advertencia (las
  dos advertencias del enlace de `main`) y su programa no se ejecuta.
- **Como raíces**, se enlazan como raíces independientes: `harness.Benchmark.link` pasa
  todos los objetos al linker y fija `root=g19` o `root=g21`; el linker carga únicamente
  los módulos alcanzables desde esa raíz. Quedan en x3000, el PC inicial es x3000, el
  `.ORIG` se respeta y la imagen tiene un solo módulo.
  No se mezclan con `main_grupo27` ni se modifican.

| Caso | Entrada | Se comprueba | Origen de la expectativa | Resultado |
|---|---|---|---|---|
| R-g19-1 | `512\n768\n` | `RESULTADO_Q78` = 1536, `ESTADO` = 0, salida `Resultado en formato Q7.8: 1536` | encabezado de g19, líneas 8-10 y 43 | OK |
| R-g19-2 | `32767\n512\n` | `ESTADO` = 1, salida `DESBORDAMIENTO` | encabezado, líneas 11-12 y 43 | OK |
| R-g19-3 | `-640\n832\n` | termina, `ESTADO` = 0; `RESULTADO_Q78` = -2080 (informativo) | sin valor documentado | OK (parcial) |
| R-g21-1 | `60\n` | termina; `RESULTADO` = 3547, igual que la op. 2 del menú con la misma entrada (600) | sin contrato de precisión | OK (parcial) |
| R-g21-2 | `90.0\n` | termina; `RESULTADO` = 4096 (informativo) | sin contrato | OK (parcial) |
| R-g21-3 | `45.5\n` | termina; `RESULTADO` = 2921 (informativo) | sin contrato | OK (parcial) |

La salida completa de cada caso está en el informe; por ejemplo, la de R-g21-1 es el eco
`60`.

## 7. Resultados: matriz 38 × N1-N5

| Nivel | OK | ERROR | BLOQUEADO | NO APLICA |
|---|---|---|---|---|
| N1 | 38 | 0 | 0 | 0 |
| N2 | 38 | 0 | 0 | 0 |
| N3 | 38 | 0 | 0 | 0 |
| N4 | 37 | 0 | 0 | 1 (g27_getval_buffer, solo datos) |
| N5 | 26 | 1 (g3) | 10 | 1 (g27_getval_buffer) |

La matriz completa, con la evidencia de cada celda, está en
`benchmark_lc3/resultados/informe.md` y en el campo `estado` de cada módulo del
manifiesto.

- **N5 BLOQUEADO (10):** main_grupo27, g27_main_menu_PROGRESO, g11, g12, g14, g21, g22,
  g30, g9_sqrt_nr_dq16 y g9_sqrt_nr_q8.
- **Alcance de los N5 en OK.** Varios se apoyan en un ejemplo o en una inferencia, no en un
  contrato general:
  - g6: valor de ejemplo de la cabecera;
  - g15: regla inferida de un único ejemplo (516 → 32);
  - g19: ejemplo de la cabecera (512 × 768 → 1536);
  - g20: comentario junto a un dato (`TITA … -> R0=-653`), no una cabecera de contrato;
  - g4: el benchmark supone operandos enteros; la cabecera no indica el formato;
  - g1: resultados aceptados por el umbral operativo del runner (1 LSB), tomado de un
    "error típico" y no de una cota máxima (§4).

  g19 y g20 figuran en OK en N5 y en BLOQUEADO en C6 (operaciones 13 y 1): N5 usa los
  ejemplos documentados, y los operandos del menú no tienen un valor de referencia.
- **Enlace de `main_grupo27`** (todos los números contrastados con la ejecución actual):
  - 38 módulos, 7896 palabras: desde x3000 hasta x4ED7 inclusive (fin exclusivo x4ED8,
    que es lo que muestra `informe.md`);
  - 262 relocalizaciones locales y 48 externas (310 en total), las 310 verificadas una
    por una contra la tabla de símbolos;
  - 43 nombres externos hacia 42 destinos: 40 funciones y 2 datos (`BUFFER` y
    `BUFFER_END`), en 37 módulos con símbolos públicos;
  - grafo de 38 módulos sin ciclos;
  - 2 advertencias (los `.ORIG` de g19 y g21).
- **Ejecución de `main_grupo27`:**
  - HALT tras 357 505 instrucciones; la pila usa xFDF2-xFDFF y vuelve a xFE00;
  - 0 lecturas de N/Z/P fijados antes de un TRAP;
  - con R6 = 0 y memoria plana (como el simulador de la cátedra, según la revisión de su
    código) la salida y el bloque de resultados son idénticos.

## 8. Diferencias N5 encontradas

### g3 `MULTIPLICARSHIFTANDADD`: defecto del programa original

La suma de 32 bits del bucle detecta mal el acarreo en un caso: palabra baja anterior
positiva, sumando positivo y resultado con el bit 15 en 1. En ese caso entra a
`Q8_ACARREO` (líneas 70-71: `ADD R0, R0, #0` / `BRn Q8_ACARREO`), pero dos números menores
que x8000 nunca generan acarreo al sumarse.

- Caso mínimo: x3000 × x0003 → x0001:x9000; el exacto es x0000:x9000.
- Con los operandos del menú → xFF9A:xE87C (-101.09); el exacto es xFF9B:xE87C (-100.09).
- `tests/test_lc3_benchmark.py` → `TestG3Defect` descarta que el problema sea del
  simulador:
  - un modelo en Python del **mismo** algoritmo, rama por rama, da exactamente lo que
    devuelve el simulador en 63 pares;
  - el mismo modelo con esa rama corregida da el producto exacto.
- `OUTVAL` imprime correctamente el producto exacto (`-100.09…`, caso C5-outval-3):
  el error no está en la conversión a texto.
- Se clasifica como **defecto del benchmark**, no como diferencia de interpretación de la
  ISA ni como defecto de Lab3C. El original se conserva intacto.
- Figura en `diferencias_conocidas` (C5-g3-1, C5-g3-2 y C6-14). C5-g3-1 usa los mismos
  operandos que la operación 14 del menú.

### Otras observaciones (no son errores)

- **Bloque corto `programa_del_menu`** (comentado en `main_grupo27`): anota `x3396` como
  13,265625. En Q7.8 x3396 vale 51,59 y su multiplicación BOOTH desborda (OVFV = 1).
  Probablemente quiso decir `#3396` = x0D44. Ese bloque no se ejecuta en la configuración
  entregada.
- **g20:** el flag de cuadrante (R3) se calcula y después se pisa al restaurar R3. Queda
  como dato; el contrato no lo expone.

## 9. Referencias pendientes

No hay ninguna salida de la cátedra en el proyecto. La consigna remite al repositorio
`github.com/robertocarballo/LC-3-FIO`, que trae un ensamblador con `.EXTERNAL`
(`assembler`) y un simulador (`simuladorfuncional`). Ese repositorio (commit `91b7b34`)
se revisó, pero no se ejecutó durante el desarrollo, por lo que no hay salidas generadas
con él.

`benchmark_lc3/referencias/README.md` tiene:

- los comandos exactos para generar las salidas en un equipo local, sin tocar los originales;
- dónde dejarlas: `referencias/catedra/<id>.txt`;
- la lista completa de lo que falta.

En resumen, falta:

1. la salida de `main_grupo27` del simulador oficial;
2. el resultado (o la precisión garantizada) de las 10 operaciones bloqueadas;
3. los contratos que faltan en g11, g12, g14, g21, g22, g30 y g9;
4. la confirmación del defecto de g3;
5. las decisiones de la cátedra: edición de LC-3, R6 inicial y GETC sin entrada.

Cuando esos archivos existan, el runner los compara automáticamente: N5 pasa a OK o a
ERROR, con el primer carácter distinto (`test_cathedra_references_make_n5_decidable_...`
verifica ese mecanismo).

## 10. Limitaciones conocidas

- N5 en OK significa "coincide con el contrato escrito del módulo", no "coincide con la
  cátedra". Los contratos pueden estar mal (por ejemplo, la regla de redondeo inferida del
  único ejemplo de g15; ver la lista de §7). Por eso la referencia oficial sigue siendo
  necesaria.
- **Diferencias de semántica:**
  - Las dos diferencias conocidas con LC-3-FIO se midieron en un entorno externo (no en
    el equipo local de desarrollo), cambiando temporalmente la CPU en una copia
    descartable que no queda en el proyecto: LEA sin fijar N/Z/P (como en la 3.ª edición)
    y TRAP fijando N/Z/P según R1 (como LC-3-FIO).
    Con cualquiera de las dos, la salida de `main` es idéntica.
  - La prueba permanente es que no hay lecturas de N/Z/P posteriores a un TRAP.
  - En esa misma copia externa se comprobó que el runner sí detecta un defecto
    inyectado en la CPU (ADD #15 con un error de 1): devuelve código 1, con 20 fallos.
- Los TRAP se resuelven en Python: cada uno cuenta como **una** instrucción. Un simulador
  con sistema operativo en memoria contaría más.
- Las ejecuciones usan entradas fijas; el modo interactivo del menú se cubre con 3
  sesiones, no exhaustivamente.
- **Validación local:** en el equipo de desarrollo (Linux Mint, x86-64), con Python
  3.10.12 y PySide6 6.12.1, la suite de `tests/` de ese momento terminó en OK (2177
  pruebas, sin pruebas omitidas; ver [PRUEBAS.md §8](PRUEBAS.md#8-resultados-obtenidos)) y `run_benchmark` terminó con el código 0. El informe guardado en
  `benchmark_lc3/resultados/` corresponde a esa ejecución (Python 3.10.12, Linux
  5.15.0-202-generic). El código 0 no significa que todos los resultados cumplan su
  contrato: quedan el ERROR de g3 y los 10 BLOQUEADOS.

## 11. Pruebas manuales adicionales

Además del runner, se repitieron a mano algunos casos de C5 y uno de raíces en el equipo
local de desarrollo. Los casos de C5 usaron un driver construido en memoria con
`lc3.toolchain.build` y `lc3.simulator.runner.run_image` o `create_cpu`; R-g21-1 enlazó el
programa de g21 como raíz, con la misma entrada fija. No se escribieron archivos ni se
regeneró `resultados/`. Cuando hay un valor de referencia, se calculó de forma
independiente a partir de lo escrito en el fuente.

Alcance de estas pruebas:

- Son pruebas manuales y no forman parte del runner.
- Se aprobaron contra lo escrito en cada fuente y solo para las entradas ensayadas. No
  demuestran el comportamiento para todas las entradas.
- No son una validación de la cátedra: no hay salidas oficiales con qué compararlas (§9).
- Solo cuentan como requisitos verificados los registros que el contrato menciona. Lo que se
  vio de otros registros, del texto impreso o de las palabras de diagnóstico es observación.
- Donde la tabla no menciona registros, solo se documenta el resultado numérico: no hay
  constancia de qué registros comprobó cada driver.
- A diferencia de los drivers de §4, algunos drivers guardaron R7 con `ST R7` justo después
  de `JSRR`, para ver su valor al retornar.

| Módulo y rutina | Caso | Entrada → resultado | Comprobado contra el fuente | Solo observado |
|---|---|---|---|---|
| g7 `MCM` | C5-g7mcm-4 | MCM(-4, 6) → 12 | resultado exacto (`g7_mcm.asm:8-17`) | — |
| g7 `MCD` | C5-g7mcd-2 | MCD(-48, 18) → 6 | resultado exacto; R1-R3 preservados, R4-R5 «no se usan», R6-R7 «no se tocan» (`g7_mcd.asm:7-18`) | — |
| g10 `DIV_LONG` | C5-g10dl-2 | xF9A2 (-1630) / x033C (828) → xFE09 (-503) | truncamiento hacia cero (redondear hacia abajo daría xFE08); `ESTADO` = 0, con x5A5A escrito antes de la llamada; R1-R7 preservados, incluido R7 (`g10_division_larga.asm:5-18, 29-34`) | — |
| g9 `SQ9_ROTL32` | C5-g9rot-2 | x1234:xABCD, n = 8 → x34AB:xCD12 | rotación de 32 bits; R2 y R3 conservados (`g9_sq9_math_helpers.asm:2-4`) | R7 no fue verificado por el driver, aunque el contrato indica que se conserva (línea 4) |
| g9 `SQ9_Q8_TO_DQ16` | C5-g9cout-2 | xFF80 (-0.5) → xFFFF:x8000 | conversión Q7.8 → Q15.16, exacta (`g9_sq9_math_helpers.asm:52`) | preservación de registros: el contrato no la especifica |
| g15 `G15_Q312_Q78` | C5-g15-1 | 516 (Q3.12) → 32 (Q7.8) | el ejemplo del comentario inicial del fuente (`g15_G15_Q312_Q78.asm:1-4`); no es un contrato general (§7) | — |
| g18 `MULT_BOOTH` | C5-g18-1 | x0DD4 × xF8C3 → x9BE8 (P[23:8] de xFF9BE87C) | resultado; R1-R5 y R6; CC negativo (`g18_booth.asm:10-18`) | `PH`, `PL` y `OVFV` (la fuente los declara solo de diagnóstico); R7 no fue verificado al retornar por el driver, aunque la cabecera dice que se restaura |
| g20 `Reduccion_Argumento` | C5-g20-1 | 25081 (6,12 rad en Q3.12) → -653 (xFD73) | el ejemplo del comentario junto al dato `TITA` (`g20_Cordic_reduccion_de_argumento.asm:39`): 25081 - 2 × 12867 = -653; no hay cabecera de contrato (§7) | R1-R3 iguales a la entrada (los comentarios del código dicen que se guardan y restauran, pero no hay contrato); el mismo comentario de la línea 39 dice «R3=0», que no coincide con la restauración de R3 |
| g21 (programa de prueba) | R-g21-1 | entrada `60` (600 décimas) → `RESULTADO` = x0DDB (3547) | ninguna comprobación numérica: g21 no tiene contrato de precisión | el valor de `RESULTADO`, igual al de la op. 2 del menú con la misma entrada |
| g23 `SQRT_NR` | C5-g23-1 a C5-g23-6 | x0400 → x0400, x0200 → x02D4, x0000 → x0000, x7FFF → x16A1, x045B → x042D; xFFFF → x8000 | raíz en Q6.9 redondeada al más cercano (`g23_modulo_sqrt_nr.asm:21-26`); C5-g23-4 y C5-g23-5 distinguen redondeo de truncamiento; C5-g23-6 es parcial (entrada fuera de dominio) | — |
| g24 `SUB_BASE_HEX` y `SUB_BASE_BIN` | C5-g24-1 y C5-g24-3 | 1342 → `053E`; xFBCA → `1111101111001010` | los 4 dígitos hexadecimales y los 16 bits impresos (`g24_conversor_lc3_max.asm:6-11, 71-76`); xFBCA supone complemento a 2 | el prefijo (`Hexadecimal: `, `Binario: `), el salto de línea, las mayúsculas y los registros |
| g5 `Mul_Sucesiva_POW` | C5-g5-3 | (-2.0)^5: xFE00, 5 → xE000 (-32.0) | resultado exacto; R1-R5 y R6 (`g5_Mul_Sucesiva_POW.asm:3-6, 9-25`) | R7 al retornar: x3007, igual a la dirección de retorno (la cabecera solo dice que R7 «se apila») |

Los comandos de cada prueba no se guardaron en el proyecto.
