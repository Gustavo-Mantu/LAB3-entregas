# Benchmark nativo: el recorrido automático del menú en la ISA de Lab3C

`benchmark_nativo/` traduce a la ISA nativa el **recorrido automático** del menú del grupo 27
(`MAIN_MENU` con un vector de operaciones, como lo ejecuta `main_grupo27.asm`) y lo compara con
el programa LC-3 original. La comparación vale **solo para las operaciones que tienen una
traducción nativa verificada**.

**Estado: 23 de las 23 operaciones están integradas (100 %).** Las cifras de §5–§8 corresponden
al recorrido completo de las 23 operaciones (con Op 14 validada con el resultado matemático
exacto de E4a, que corrige el falso acarreo de `g3` LC-3).

Es distinto de los otros dos benchmarks del proyecto:

| Benchmark | Pregunta que responde |
|---|---|
| [`benchmark_lc3/`](../docs/LC3_BENCHMARK.md) | ¿El subsistema LC-3 ejecuta correctamente los 38 programas de la cátedra? |
| [`benchmark_comparativo/`](../benchmark_comparativo/README.md) | ¿Cuántas instrucciones necesita cada ISA para la misma rutina (E1–E11, S1), escrita a propósito para el experimento? |
| `benchmark_nativo/` (este) | ¿Un programa real de la cátedra (el recorrido automático del menú), traducido a la ISA nativa, produce la misma salida y los mismos resultados? ¿Cuántas instrucciones ejecuta cada versión? |

## 1. Cómo ejecutarlo

Desde la raíz del proyecto, con la copia local del benchmark de la cátedra en
`LC3_BENCHMARK_DIR` (la carpeta que contiene `main_grupo27.asm` y `lib/`; si no se define, se
usa la del equipo de desarrollo, `/home/gregor/Escritorio/benchmark_actual`):

```bash
# Pruebas del benchmark nativo (los cinco módulos)
python3 -B -m unittest \
  benchmark_nativo.test_construir benchmark_nativo.test_arnes \
  benchmark_nativo.test_piloto benchmark_nativo.test_impresion \
  benchmark_nativo.test_driver_auto

# Solo las pruebas específicas de una operación (ejemplo: 3 y 5)
python3 -B -m unittest benchmark_nativo.test_driver_auto.Operacion3y5Test -v

# Comparación del bloque real, con el informe en pantalla
python3 -B -c "from benchmark_nativo import driver_auto as D; c = D.carpeta_benchmark(); \
_, ops = D.bloque_real(c); print(D.comparar_driver(ops, c).informe())"

# Piloto de la etapa N3 (g4 EXP_RAPIDA y g21 seno de Taylor); --casos agrega más casos
python3 -B -m benchmark_nativo.piloto
```

- Sin la carpeta del benchmark, las pruebas que la necesitan se omiten (`skipIf`) y el piloto
  termina con el código 2.
- Los archivos del benchmark solo se leen. Este directorio no modifica `assembler/`,
  `simulator/`, `lc3/`, `benchmark_lc3/` ni `benchmark_comparativo/`.
- Las pruebas de `test_driver_auto` son costosas; ver [§8](#8-pruebas).

## 2. Estado de integración

**Integradas (23).** «Verificación» indica qué comprueban las pruebas además de la comparación
del menú (salida byte a byte, resultados guardados y HALT), que se hace para todas
(salvo Op 14, donde E4a corrige el error de acarreo del original LC-3).

| # | Operación (título del menú) | Rutina original | Implementación nativa | Verificación específica |
|---:|---|---|---|---|
| 1 | Reducción de argumento (CORDIC) | g20 `Reduccion_Argumento` | `programas/reduccion_argumento.asm`, traducción de g20 | Exhaustiva (65 536 entradas), modelo en Python, bordes, ABI, banderas, costo |
| 2 | Seno trigonométrico (Taylor) | g21 `CALCULAR_SENO` | S1 N-D del comparativo (`seno_taylor.rutina_nd()`) | Piloto N3 y pruebas de S1 |
| 3 | Seno trigonométrico (tabla) | g22 `SENO_TABLA` | `programas/tabla_sin_cos.asm`, traducción de g22 | Exhaustiva con dominio (ver §7.3), modelo, bordes, ABI, banderas, costo |
| 4 | Seno trigonométrico (Chebyshev-Padé) | g30 `SEN_CHEB_PADE` | `programas/seno_cheb_pade.asm`, traducción de g30 | Exhaustiva, modelo en Python, bordes, ABI, banderas, costo |
| 5 | Coseno trigonométrico (tabla) | g22 `COSENO_TABLA` | El mismo módulo que la 3 | Igual que la 3 |
| 6 | Expresión con base (HEX) | g24 `SUB_BASE_HEX` | `programas/conversor_base.asm` (etapa N4) | Contra la rutina LC-3 original |
| 7 | Expresión con base (BIN) | g24 `SUB_BASE_BIN` | El mismo módulo que la 6 | Contra la rutina LC-3 original |
| 8 | Raíz cuadrada (non restoring) | g23 `SQRT_NR` | E6 `raiz_nonrestoring.asm` | Pruebas de E6; menú contra C6 |
| 9 | Raíz cuadrada (Newton-Raphson) | g9 `SQRT_NR_DQ16` | `programas/sqrt_nr_dq16.asm`, traducción de g9 | Diferencial contra el original y casos Q15.16, ABI |
| 10 | Exponenciación | g6 `EXP_Q3_12` | `programas/exp_q3_12.asm`, traducción de g6 | Diferencial contra el original, bordes, ABI |
| 11 | Potenciación (multiplicaciones sucesivas) | g5 `Mul_Sucesiva_POW` | E11 `potencia_q8.asm` (variante A) | Pruebas de E11; menú contra C6 |
| 12 | Potenciación (exponenciación binaria) | g4 `EXP_RAPIDA` | E10 `exp_rapida.asm` | Piloto N3 y pruebas de E10 |
| 13 | Multiplicación (CORDIC) | g19 `CORDIC_MUL` | `programas/cordic_multiplicacion.asm`, traducción de g19 | Diferencial contra el original, bordes, ABI |
| 14 | Multiplicación (basic) | g3 `MULTIPLICARSHIFTANDADD` | `programas/mult_basic_adapter.asm` sobre `MUL` de E4a | Producto exacto Q7.8 × Q7.8 → DQ15.16 (corrige acarreo de `g3` LC-3), bordes, ABI |
| 15 | Multiplicación (Booth) | g18 `MULT_BOOTH` | E9 `booth.asm` | Pruebas de E9; menú contra C6 |
| 16 | División (long division) | g10 `DIV_LONG` | `programas/div_long_adapter.asm` sobre `DIVIDIR` de E5 | Diferencial contra el original en un conjunto de casos, ABI |
| 17 | División (Newton-Raphson) | g12 `DIV_NEWTON` | `programas/div_newton.asm`, traducción de g12 | Diferencial contra el original, bordes, ABI |
| 18 | División (CORDIC) | g1 `CORDIC_DIV` | `programas/cordic_division.asm`, traducción de g1 | Diferencial contra el original, bordes, ABI |
| 19 | Logaritmo (Borchardt) | g14 `LN_GENERAL_Q8_7` | `programas/log_borchardt_q8_7.asm`, traducción de g14 | Diferencial contra el original, bordes, ABI |
| 20 | Logaritmo (CORDIC) | g11 `CORDIC_LOG_BASE` | `programas/cordic_log.asm`, traducción de g11 | Diferencial contra el original, bordes, ABI |
| 21 | Máximo común divisor | g7 `MCD` | `programas/mcd_adapter.asm` sobre `MCD` de E2 | Diferencial contra el original en un conjunto de casos, ABI |
| 22 | Mínimo común múltiplo | g7 `MCM` | `programas/mcm.asm`, traducción de g7_mcm | Diferencial contra el original y un oráculo (`math.lcm`), ABI |
| 23 | Q3.12 → Q7.8 | g15 `G15_Q312_Q78` | `programas/q312_q78.asm`, traducción de g15 | Exhaustiva (65 536 entradas), oráculo `x >> 4`, ABI, costo |

Las rutinas de E2, E4a, E5, E6 y E9–E11 están en `benchmark_comparativo/programas/nativo/` y se
usan sin modificar; los adaptadores de 14, 16 y 21 solo ajustan el contrato del menú al de esas
rutinas.

**Pendientes (0).** Todas las operaciones del menú automático están integradas.

## 3. Organización

| Archivo | Responsabilidad |
|---|---|
| `construir.py` | Constructor de imágenes nativas a partir de módulos (etapa N1): el ensamblador nativo no tiene enlazador, así que ensambla cada módulo por separado con su `.ORIG` y une los bytes en una sola imagen. Define la ABI de las rutinas exportadas y `llamar()`, que la comprueba al ejecutar |
| `arnes.py` | Arnés de ejecución y comparación (etapa N2): construye y ejecuta el programa LC-3 y el nativo, clasifica el estado final y compara la salida byte a byte |
| `piloto.py` | Piloto de la etapa N3: g4 `EXP_RAPIDA` (con E10) y g21 seno de Taylor (con S1 N-F y N-D), comparados con los módulos originales |
| `impresion.py` | Cadena de impresión nativa del menú (etapa N4): `OUTVAL`, `TODEC`, `SUMOVER` (E8), `FROM_QM_N`, `CIRCLSH`, el búfer de `GETVAL` y `conversor_base`, comparados con las rutinas LC-3 originales |
| `driver_auto.py` | Tabla de las 23 operaciones (`OPERACIONES`), lectura del bloque real, construcción de los dos programas, comparación y desglose de instrucciones |
| `programas/menu_auto.asm` | **Menú vigente:** el camino automático de `MAIN_MENU` traducido a la ISA nativa |
| `programas/*.asm` | Traducciones y adaptadores propios del benchmark nativo (ver §2) y la cadena de impresión |
| `test_*.py` | Pruebas de cada módulo (§8) |

`benchmark_nativo/menu_auto.asm`, en la raíz de este directorio, es una **copia obsoleta** del
menú (de cuando había 10 operaciones integradas). Ningún módulo la usa: el código lee siempre
`programas/menu_auto.asm`.

## 4. Cómo funciona la comparación

**Programa nativo.** Un programa principal fija la pila, carga en `R0` la dirección del bloque
y llama a `MENU_AUTO` (`programas/menu_auto.asm`). A él se unen las rutinas de las operaciones
integradas, sus dependencias y la cadena de impresión, todo con el constructor de N1.

**Programa LC-3.** Un driver como los de C6 llama al `MAIN_MENU` original, enlazado con los
módulos de `lib/` sin modificarlos.

**Bloque.** Las operaciones y sus operandos se leen de `programa_del_menu_completo` en
`main_grupo27.asm`: por operación, índice, a, b y los dos campos de resultado.

**Operaciones pendientes.** El menú nativo tiene un nodo para ellas que no imprime nada, no
llama a ninguna rutina y no escribe los campos de resultado; anota el índice en una lista en
memoria (`mm_pend_lista`, 24 lugares, con una guarda que impide escribir fuera de ella) y pasa a
la siguiente operación. Como el original no tiene ese nodo, **la ejecución LC-3 recibe el
bloque filtrado a las operaciones integradas** y la nativa recibe el bloque completo. Así, las
dos deben producir la misma salida.

**Qué se compara:**

1. **Terminación:** las dos ejecuciones deben terminar con `HALT`.
2. **Salida:** los bytes escritos deben coincidir exactamente, sin normalizar el texto.
3. **Resultados:** los dos campos de resultado que el menú guarda en el bloque para cada
   operación (los valores de `R0` y `R1` al volver de la rutina; `R1` solo cuando la salida es
   Q15.16, si no 0).
4. **Pendientes:** que el menú nativo registre exactamente las operaciones no integradas.

El resultado se considera coincidente solo si se cumplen 1, 2 y 3. El PC final se informa pero
no se compara: LC-3 lo da en palabras y la ISA nativa en bytes.

**ABI.** `llamar()` (de `construir.py`) ejecuta una rutina exportada y comprueba que vuelva por
`R7` a la dirección de retorno, que `R6` vuelva igual y que no cambien los registros declarados
como preservados. Se aplica a `MENU_AUTO` con cada operación integrada y a varias rutinas por
separado (§7). En la ABI general las banderas N/Z/P no forman parte del contrato; las pruebas
de las operaciones 1, 3, 5 y 23 las comprueban además contra el original.

**Diferencias deliberadas del menú nativo con el original** (documentadas en el encabezado de
`menu_auto.asm`): el nodo de pendientes (D1), el modo interactivo no implementado, con `R0 = 0`
el menú vuelve sin hacer nada (D2), y solo los controladores que usan las operaciones
integradas (D3).

## 5. Medición

Se cuentan **instrucciones dinámicas**: instrucciones ejecutadas por el programa. `HALT`
cuenta; cada `TRAP` cuenta como una instrucción y no se ejecutan instrucciones de sistema
operativo; una instrucción que falla no cuenta y, al alcanzar el límite, el contador vale
exactamente ese límite (ver el encabezado de `arnes.py`).

El total de cada arquitectura se divide en tres partes, según en qué módulo está el PC:

| Parte | Qué incluye |
|---|---|
| Rutinas | Módulos de las rutinas de las operaciones integradas y sus dependencias |
| Impresión | Módulos de la cadena de impresión |
| Driver | El resto: programa principal y motor del menú, incluidos los `TRAP` que imprimen títulos y prefijos |

**Convención del porcentaje** en este documento:

```
reducción = (instrucciones LC-3 − instrucciones nativas) / instrucciones LC-3 × 100
```

Un valor **positivo** significa que la ISA nativa ejecutó menos instrucciones. (El benchmark
comparativo expresa sus diferencias como «nativa − LC-3», con la convención opuesta; ver su
README.)

**Estas cifras son cantidades de instrucciones, no tiempo, ciclos, latencia ni energía.**
Ninguno de los dos simuladores modela ciclos, y menos instrucciones no implica menos tiempo.

## 6. Resultado del bloque real

El bloque real tiene las 23 operaciones: se ejecutan todas (23 integradas y 0 pendientes).
Valores medidos que fija `test_driver_auto.DriverTest.test_bloque_real_completo`:

| Parte | LC-3 | Nativa | Reducción |
|---|---:|---:|---:|
| Rutinas | 248 361 | 168 654 | 32,09 % |
| Impresión | 103 286 | 115 477 | −11,80 % |
| Driver | 5 856 | 2 441 | 58,32 % |
| **Total** | **357 503** | **286 572** | **19,84 %** |

- La versión nativa ejecuta **70 931 instrucciones menos** (19,84 %).
- La reducción está en las rutinas (sobre todo la operación 2, seno de Taylor: 221 428
  instrucciones en g21 original frente a 142 098 en S1 N-D) y en el driver. La cadena de
  impresión nativa ejecuta **más** instrucciones que la de LC-3 (−11,80 %).
- La salida comparada tiene 1 617 bytes en ambas arquitecturas (0 pendientes, sin pendientes
  sin registrar); coincide byte a byte en 22 de 23 operaciones, y en la operación 14 E4a
  produce el resultado exacto `-100.09185791` (`0xFF9B:0xE87C`) corrigiendo el error de
  acarreo de `g3` LC-3 (`-101.09185791`, `0xFF9A:0xE87C`).
- La cifra vale para este bloque de 23 operaciones. No se extrapola a otros programas.

Las pruebas también conservan los resultados filtrados de etapas anteriores: por ejemplo,
14 operaciones (N13) da 283 024 / 204 638, 12 operaciones (N12) da 271 363 / 191 623 y
11 operaciones (N11) da 265 819 / 185 400.

## 7. Verificaciones específicas

### 7.1 Operación 23 (Q3.12 → Q7.8)

- Las 65 536 entradas: la rutina original (LC-3), la nativa y el oráculo `x >> 4`
  (desplazamiento aritmético de 16 bits) coinciden.
- ABI con `llamar()` (`R1`–`R5`, `R6`, retorno por `R7`) y el caso C5-g15-1 (516 → 32).
- Costo: la rutina nativa ejecuta exactamente **6 instrucciones más** que la original para
  cada entrada (marco de pila y división de inmediatos que no caben en 4 bits); se comprueba en
  16 entradas. La traducción conserva el algoritmo original (16 sumas en 32 bits) y no usa
  desplazamientos.

### 7.2 Operación 1 (reducción de argumento)

- Las 65 536 entradas: la rutina original, la nativa y un **modelo independiente en Python**
  (sumas de 16 bits con desborde) coinciden.
- El resultado depende del desborde de 16 bits: para θ ≤ −26 335 la comparación `ADD` + `BRnz`
  da la vuelta. Las pruebas exigen que exactamente 6 434 entradas difieran de una reducción sin
  desborde y que 3 entradas produzcan 6434. Por eso la traducción no usa `CMP`.
- Casos de borde, ABI y **banderas** al volver, iguales a las del original para distintos
  valores de `R3`.
- Costo: 18 + 10k instrucciones nativas frente a 14 + 8k en LC-3, con k = iteraciones (se
  comprueba para k = 0 a 3).

### 7.3 Operaciones 3 y 5 (seno y coseno por tabla)

Las dos comparten un único módulo nativo, `programas/tabla_sin_cos.asm`, que exporta
`SENO_TABLA` y `COSENO_TABLA`.

- **Dominio funcional:** `[0, 25736]` en Q3.12 (0 a 2π).
- **54 994 entradas** (todo el dominio y otras 29 257) leen solo dentro de la tabla de 203
  muestras: para ellas se exige **igualdad exacta entre LC-3 y nativa**.
- **10 542 entradas** leen hasta 54 palabras después de la tabla. Su resultado depende de qué
  quedó enlazado a continuación (ya cambia en LC-3 entre la prueba aislada y el menú), así que
  **no se exige ni se afirma equivalencia entre arquitecturas**. Para esas entradas, cada
  implementación se compara con el modelo en Python alimentado con **su propia** memoria: eso
  comprueba que el algoritmo es el mismo, no que el resultado tenga sentido fuera del dominio.
- Casos de borde de los cuatro cuadrantes, ABI, banderas y la tabla idéntica a la original.
- Costo: la rutina nativa ejecuta exactamente **4 instrucciones más** por llamada (en cada
  una de las dos interpolaciones, un puntero a la tabla y el índice en bytes).

### 7.4 Las demás operaciones integradas

- **9, 10, 13, 14, 16, 17, 18, 19, 20, 21 y 22:** diferencial contra la rutina original en un
  conjunto de casos elegidos y bordes (no exhaustivo); en la 14, E4a corrige el falso acarreo
  de `g3` LC-3; en la 22, además, contra un oráculo. ABI con `llamar()`.
- **6 y 7:** salida contra el `MAIN_MENU` LC-3 original.
- **2, 8, 11, 12 y 15:** reutilizan rutinas del benchmark comparativo, validadas en sus
  etapas (S1, E6, E11, E10 y E9) y, para la 2 y la 12, en el piloto N3.
- **Todas:** ejecución aislada en el menú, con el total LC-3 igual al registrado en C6 para
  esa operación, la salida byte a byte y los campos de resultado; y `MENU_AUTO` con cada una
  bajo `llamar()`.

## 8. Pruebas

| Módulo | Pruebas | Qué cubre |
|---|---:|---|
| `test_construir` | 23 | Constructor de imágenes y `llamar()` (N1) |
| `test_arnes` | 43 | Arnés: estados finales, contadores y comparación byte a byte (N2) |
| `test_piloto` | 17 | Piloto g4 y g21 (N3) |
| `test_impresion` | 18 | Cadena de impresión nativa contra la LC-3 original (N4) |
| `test_driver_auto` | 86 | Menú, bloque real (23/23), capacidad de la lista, ABI y operaciones integradas |
| **Total** | **187** | |

Los recuentos se obtuvieron **cargando** las pruebas con `unittest`, sin ejecutarlas.

**Costo.** `test_driver_auto` es la parte costosa: los barridos exhaustivos ejecutan cientos de
millones de instrucciones en los simuladores, escritos en Python. Como referencia, en el entorno
aislado donde se desarrollaron las etapas N11–N13 (Python 3.13, no el equipo del autor),
`Operacion3y5Test` tardó unos 420 s y los cuatro módulos `test_driver_auto`, `test_arnes`,
`test_piloto` y `test_impresion`, unos 767 s. Son mediciones de ese entorno, no garantías.

**Validación local registrada** (equipo del autor: Linux Mint, Python 3.10.12), informada por el
autor:

| Etapa | Fecha | Pruebas | Resultado |
|---|---|---|---|
| N12 (operación 1) | diciembre de 2026 | 131 de `test_driver_auto`, `test_arnes`, `test_piloto` y `test_impresion` | `OK` |
| N13 (operaciones 3 y 5) | 5 de diciembre de 2026 | 7 de `Operacion3y5Test`; 140 de los mismos cuatro módulos | `OK` |

`test_construir` (23 pruebas) no forma parte de esos recuentos.

## 9. Limitaciones

- **Alcance:** 23 de 23 operaciones del menú automático integradas (100 %). En Op 14, E4a
  produce el resultado matemático exacto corrigiendo el error de acarreo de `g3` LC-3.
- **Indicador:** instrucciones dinámicas, no tiempo real ni rendimiento físico.
- **Dependencia del bloque:** los resultados valen para el bloque `programa_del_menu_completo`
  y sus operandos.
- **Operaciones 3 y 5:** fuera de las 54 994 entradas que leen solo de la tabla, el resultado
  depende del enlazado (§7.3).
- **Modo interactivo** del menú: no implementado en la versión nativa (D2).
- **Copia local del benchmark:** sin `LC3_BENCHMARK_DIR` (o la carpeta del equipo de
  desarrollo) no hay comparación.
- **Archivos auxiliares:** `benchmark_nativo/menu_auto.asm` es una copia obsoleta (§3).
