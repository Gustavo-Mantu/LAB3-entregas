# Benchmark comparativo: LC-3 clásico frente a la ISA nativa Lab3C

Subsistema independiente para medir cuántas instrucciones necesita cada arquitectura para
resolver el mismo problema. No modifica `lc3/`, `assembler/`, `simulator/`, `ide/` ni
`benchmark_lc3/`: solo usa sus APIs públicas.

**Estado: etapas E1 a E11 implementadas y cerradas: E1 (infraestructura de medición), E2 (MCD
por restas sucesivas), E3 (desplazamientos SHL, SHR y SAR), E4a (multiplicación 16 × 16 → 32,
nivel 1), E4b (multiplicación N2-b, nivel 2, solo nativa), E5 (división restoring con signo,
nivel 1), E6 (raíz cuadrada non-restoring, nivel 1), E7 (FROMHEX, cadena hexadecimal a valor,
nivel 1), E8 (SUMOVER, suma de 16 bits con acarreo, nivel 1), E9 (multiplicador de Booth Q7.8,
nivel 1), E10 (EXP_RAPIDA, potencia entera por exponenciación binaria, nivel 1) y E11 (potencia
Q7.8 por multiplicaciones sucesivas, g5, nivel 1, LC-3 y dos variantes nativas). También está
implementado y cerrado S1 (seno de Taylor de g21, diseño 2 × 2: LC-3 y nativa, con división por
restas o directa).**

Es una comparación experimental e independiente, no una validación oficial de la cátedra.

**Convención de signo.** Las diferencias de este documento se expresan como «nativa − LC-3»:
un valor negativo significa que la ISA nativa ejecutó menos instrucciones. El
[benchmark nativo](../benchmark_nativo/README.md) usa la convención opuesta (reducción =
(LC-3 − nativa) / LC-3, positiva cuando la nativa ejecuta menos) y lo indica en su documento.

**Relación con el benchmark nativo.** `benchmark_nativo/` reutiliza, sin modificarlas, rutinas
nativas de este directorio (E2, E5, E6, E8, E9, E10, E11 y S1 N-D) para ejecutar operaciones
del menú de la cátedra, y la infraestructura de medición (`medicion.py`). Son dos benchmarks
distintos: este compara rutinas escritas para el experimento; aquel, el recorrido automático
del menú traducido a la ISA nativa.

## Guía rápida

Todos los comandos se ejecutan **desde la raíz del proyecto** (la carpeta que contiene
`benchmark_comparativo/`, `lc3/`, `assembler/` y `simulator/`). Solo se usa la biblioteca
estándar de Python; `-B` evita que Python escriba `__pycache__` dentro del proyecto.

| Etapa | Módulo (tablas) | Pruebas |
|---|---|---|
| E1 | — (`medicion.py` es la infraestructura) | `test_medicion` |
| E2 | `mcd` | `test_mcd` |
| E3 | `desplazamientos` | `test_desplazamientos` |
| E4a | `multiplicacion` | `test_multiplicacion` |
| E4b | `multiplicacion_n2` | `test_multiplicacion_n2` |
| E5 | `division` | `test_division` |
| E6 | `raiz_nonrestoring` | `test_raiz_nonrestoring` |
| E7 | `fromhex` | `test_fromhex` |
| E8 | `sumover` | `test_sumover` |
| E9 | `booth` | `test_booth` |
| E10 | `exp_rapida` | `test_exp_rapida` |
| E11 | `potencia_q8` | `test_potencia_q8` |
| S1 | `seno_taylor` | `test_seno_taylor` |

```bash
python3 -B -m benchmark_comparativo.mcd                      # una etapa: imprime sus tablas, no escribe archivos
python3 -B -m benchmark_comparativo.division --detalle       # E3-E11 aceptan --detalle; E6 y E7, también --exhaustivo; S1, ver su sección
python3 -B -m unittest benchmark_comparativo.test_mcd -v     # las pruebas de una etapa
```

**`LC3_BENCHMARK_DIR`.** Indica la carpeta del benchmark de la cátedra (la que contiene
`main_grupo27.asm` y `lib/`). El comparativo la usa **solo** para las referencias de nivel 3
de E6 a E11 y de S1, que enlazan el módulo original de `lib/` sin modificarlo. Si la variable no está
definida, se prueba la carpeta del equipo de desarrollo. Si el módulo original no se
encuentra, esa referencia no se mide: el módulo de la etapa lo informa en su salida y la
clase de prueba correspondiente se omite (`skipIf`). Las mediciones de nivel 1 y 2 no
dependen de la carpeta. El benchmark original de la cátedra en sí no se puede ejecutar sin
sus archivos (ver [docs/LC3_BENCHMARK.md](../docs/LC3_BENCHMARK.md)).

**Regresión completa (12 módulos):**

```bash
LC3_BENCHMARK_DIR=/ruta/al/benchmark \
python3 -B -m unittest \
  benchmark_comparativo.test_potencia_q8 \
  benchmark_comparativo.test_exp_rapida \
  benchmark_comparativo.test_booth \
  benchmark_comparativo.test_sumover \
  benchmark_comparativo.test_fromhex \
  benchmark_comparativo.test_raiz_nonrestoring \
  benchmark_comparativo.test_division \
  benchmark_comparativo.test_multiplicacion_n2 \
  benchmark_comparativo.test_multiplicacion \
  benchmark_comparativo.test_desplazamientos \
  benchmark_comparativo.test_medicion \
  benchmark_comparativo.test_mcd
```

Resultado esperado: `Ran 241 tests` y `OK`. Es el resultado de la validación local que
ejecutó el autor en su equipo (Linux Mint, Python 3.10.12): 241 tests, `OK`, en 1478,322 s.
Sin la carpeta del benchmark, el total es el mismo, pero las clases de referencia de nivel 3
se informan como omitidas (`skipped`).

`python3 -m unittest discover` desde la raíz también descubre estas 241 pruebas y las 29 de
S1 (`test_seno_taylor`, seno de Taylor de g21), junto con las de `tests/` y las de
`benchmark_nativo/` (ver
[docs/PRUEBAS.md](../docs/PRUEBAS.md#1-cómo-ejecutarlas)). S1 se describe en
[su sección](#s1-seno-de-taylor-g21-diseño-2--2).

**Niveles de ejecución.** Para el trabajo diario, las pruebas del comparativo se reparten así
(comandos y tiempos en [docs/PRUEBAS.md](../docs/PRUEBAS.md#niveles-de-ejecución)):

- **rápida:** `test_medicion`, `test_mcd`, `test_desplazamientos`, `test_multiplicacion`,
  `test_multiplicacion_n2`, `test_sumover`, `test_fromhex`, `test_raiz_nonrestoring` y, de
  S1, las clases `ModeloTest`, `DivisionDirectaTest` y `R7Test`;
- **extendida:** `test_division`, `test_booth`, `test_exp_rapida`, `test_potencia_q8` y
  `test_seno_taylor` completo.

Las dos juntas cubren todas las pruebas del comparativo (las tres clases rápidas de S1 se
repiten en la extendida). La ejecución completa sigue siendo la referencia antes de cerrar una
etapa o preparar la entrega.

## Metodología adoptada

Tres niveles de comparación, que nunca se mezclan en la misma tabla:

1. **Mismo algoritmo y primitivas idiomáticas.** Igual estructura e igual cantidad de
   iteraciones; cada paso usa las instrucciones naturales de cada ISA. Es la comparación
   principal.
2. **Mejor implementación razonable de cada ISA**, cuando una ISA hace conveniente otro
   algoritmo. Se reporta por separado y se justifica.
3. **Implementaciones existentes** (módulos de `benchmark_actual`, `06_booth.asm`) como
   referencia informativa, no como comparación controlada.

- La métrica principal es la cantidad de **instrucciones dinámicas**.
- El tiempo de ejecución de Python **no** se usa para comparar las ISA.
- Instrucciones no son ciclos de reloj: ninguno de los dos simuladores modela ciclos, y una
  reducción de instrucciones no implica la misma reducción de tiempo en hardware.

## Síntesis de E1–E11 y S1

Resumen de las secciones de cada etapa, que siguen siendo la fuente de las cifras. Todas son
**instrucciones dinámicas** dentro de la ventana de medición, sobre el conjunto de casos de
cada etapa; no son ciclos, tiempo ni aceleración temporal.

| Etapa | Qué estudia | Nivel | Nativa frente a LC-3 |
|---|---|---|---|
| E1 | Infraestructura de medición | — | No compara |
| E2 | MCD por restas sucesivas | 1 | Menos: 4 instrucciones menos por llamada (2 si un operando es 0); el bucle cuesta lo mismo |
| E3 | Desplazamientos SHL, SHR y SAR | 1 y 2 (ver la etapa) | Menos o igual, salvo SHR y SAR variables con n = 0, donde LC-3 ejecuta menos (3 frente a 9). Con cantidad fija, 1 instrucción nativa frente a una secuencia de LC-3 de 1 (SHL con n = 1) a 53. Con cantidad variable, SHR y SAR comparan algoritmos distintos (nivel 2) |
| E4a | Multiplicación 16 × 16 → 32 | 1 | Sin ventaja: 1 instrucción **más** por llamada (+0,5 %) |
| E4b | Multiplicación N2-b | 2, solo nativa | Alcance distinto: compara dos implementaciones nativas, no dos ISA (N2-b, de 19 % a 24 % menos que la N1 nativa) |
| E5 | División restoring con signo | 1 | Menos, por poco y según los datos: −1,2 % en los grupos generales, −2,9 % en los aleatorios; con pocos bits en 1, igual o más |
| E6 | Raíz cuadrada non-restoring | 1 | Menos: −27,0 % en las entradas no negativas; con x < 0, la nativa ejecuta 6 frente a 4 |
| E7 | FROMHEX | 1 | Más: +9,4 %. Pesan la falta de `LD` relativo al PC y decisiones de esta comparación sobre las constantes; con otra decisión podría invertirse |
| E8 | SUMOVER | 1 | Más: +11,7 % (exactamente 3 o 4 por llamada: marco de pila y `LEA`). No usar desplazamientos fue una decisión de la comparación |
| E9 | Multiplicador de Booth Q7.8 | 1 | Menos: 57 125 frente a 827 712 en 150 casos |
| E10 | Potencia entera, EXP_RAPIDA | 1 | Menos en el total: −14,4 % en 243 casos, pero no en todos los casos |
| E11 | Potencia Q7.8 por multiplicaciones sucesivas (g5) | 1 | Más, en las dos variantes nativas: A +10,9 %, B +2,7 % |
| S1 | Seno de Taylor (g21), diseño 2 × 2 | 1 | Más: +1,84 % con división por restas, +1,36 % con división directa. La división directa reduce un 54 % en las dos ISA |

**Conclusiones principales de las últimas etapas:**

- **E9 (Booth).** La nativa ejecutó 57 125 instrucciones dinámicas frente a 827 712 de LC-3
  en los 150 casos: alrededor del 6,9 % (un 93,1 % menos). El 89,8 % del costo de LC-3 está
  en emular el desplazamiento a la derecha, que LC-3 no tiene; las ramas de Booth son las
  mismas. Es una diferencia de instrucciones, no un speedup temporal.
- **E10 (EXP_RAPIDA).** En los 243 casos la nativa ejecutó alrededor de un 14,4 % menos
  (1 250 248 frente a 1 460 396). Toda la ventaja está en calcular la mitad del exponente
  con `SHR`; las multiplicaciones por sumas son idénticas. Por caso, la nativa ejecuta
  menos en 200, lo mismo en 30 y más en 13 (marco de pila). La cifra vale para este
  algoritmo y este conjunto de casos.
- **E11 (Mul_Sucesiva_POW).** LC-3 ejecutó 794 168 instrucciones; la nativa A, 880 925, y la
  nativa B, 815 736: las dos variantes nativas ejecutaron más en el conjunto medido. El
  exceso combina la falta de `LD`/`ST` relativos al PC con decisiones de implementación: la
  fidelidad al original (separaciones por restas, que no aprovechan los desplazamientos) y
  dónde se guardan los datos (B, con los datos en el marco, evita el 75 % del exceso de A).
  No demuestra una limitación general de la ISA nativa.
- **S1 (seno de Taylor).** En 30 casos: L-F 8 027 306, L-D 3 690 407, N-F 8 175 056 y
  N-D 3 740 627 instrucciones dinámicas. Reemplazar las cuatro divisiones por 4096 por un
  cálculo directo reduce el conteo un 54,03 % en LC-3 y un 54,24 % en la nativa; la
  diferencia entre ISA es de +1,84 % (F) y +1,36 % (D). La reducción grande es del
  algoritmo, no de la ISA.

**Cómo leer la síntesis:**

- El resultado depende del algoritmo, de la implementación concreta, del uso de memoria y
  de las convenciones de llamada, no solo de la ISA. Cada etapa separa, en «Cómo leer la
  diferencia», qué parte se atribuye a la ISA y qué parte a decisiones de implementación.
- La ventaja nativa aparece sobre todo donde el algoritmo necesita desplazar a la derecha o
  mover bits entre palabras sin ramas (E3, E5, E6, E9, E10). Donde dominan los accesos a
  datos estáticos o el marco de pila, la nativa ejecuta más (E7, E8, E11 y, por poco, S1).
- Los porcentajes valen para estas implementaciones y estos casos; no son una propiedad
  universal de las arquitecturas.
- Instrucciones dinámicas no equivalen a ciclos ni a tiempo real.
- Es una comparación experimental propia, no una validación oficial de la cátedra.

## Medición (`medicion.py`)

Construye el programa en memoria y lo ejecuta con un bucle de `step()`:

| | LC-3 | ISA nativa |
|---|---|---|
| Construir | `lc3.toolchain.build` | `assembler.assembler.assemble` (+ `parse_program` y `build_symbol_table` para las etiquetas) |
| CPU | `lc3.simulator.runner.create_cpu` (R6 = xFE00) | `simulator.cpu.CPU` + `load_program` (R6 = 0) |
| Medir | `medir_lc3(programa, ventana, max_pasos)` | `medir_nativo(programa, ventana, max_pasos)` |

`max_pasos` vale 2.000.000 por omisión en `medir_lc3` y `medir_nativo`; si se alcanza sin
HALT, el estado es `LIMITE`. Cada etapa puede pasar un límite propio (E3, por ejemplo, usa
100.000).

Cada medición devuelve el estado (`HALTED`, `LIMITE`, `ERROR` o, en LC-3, `SIN_ENTRADA`),
el PC inicial y final, los registros finales y estos contadores, en total, dentro y fuera
de la ventana:

- **instrucciones** y **por mnemónico**, tal como los devuelve `step()`. En LC-3, `RET` aparece
  como `JMP` y `HALT` como `TRAP` (vector x25); en la nativa, `HALT` es una instrucción propia;
- **saltos BR ejecutados y tomados.** Se decide si un BR se toma con su máscara nzp y las
  banderas **antes** de ejecutarlo, y después se comprueba que el PC quedó en el destino o
  en la siguiente instrucción. Un salto tomado cuyo destino es la instrucción siguiente
  cuenta como tomado. JSR, JSRR y JMP se ven en el conteo por mnemónico;
- **lecturas y escrituras de datos**, derivadas del mnemónico según la semántica de cada CPU:

  | | 1 lectura | 2 lecturas | 1 escritura | 1 lectura + 1 escritura |
  |---|---|---|---|---|
  | LC-3 | LD, LDR | LDI | ST, STR | STI |
  | nativa | LDW, LDBL, LDBH | LDI | STW, STBL, STBH | STI |

  Se cuentan operaciones, no bytes. No incluyen la búsqueda de instrucciones;
- **TRAP por vector.**

### HALT y TRAP

- HALT cuenta como **una** instrucción en las dos ISA.
- Cada TRAP cuenta como una instrucción: el servicio se resuelve en Python. Los accesos a
  memoria internos de un servicio (por ejemplo `PUTS`) no se ven y **no** se suman a las
  lecturas y escrituras. Las rutinas que se comparen no deberían usar TRAP.

### Ventanas de medición

Separan el trabajo de la rutina del driver y la inicialización. Cada instrucción se asigna
a «dentro» o «fuera» según su PC inicial, y se cumple total = dentro + fuera.

- **`VentanaLlamada(entrada)`** (recomendada): cuenta desde la primera instrucción en
  `entrada` hasta el retorno al llamador, incluido. Incluye los auxiliares que la rutina
  llame, estén donde estén, y excluye las llamadas del driver a esos mismos auxiliares.
  Requiere entrar con `JSR` o `JSRR` (si no, `MedicionError`) y que la rutina vuelva a la
  dirección que la llamada dejó en R7. Desde C2 esto se comprueba: si la ejecución termina
  en `HALTED` con la ventana todavía abierta (la rutina volvió a otra dirección o no volvió),
  la medición se rechaza con `MedicionError` («la ventana por llamada no se cerró: la rutina
  no volvió al driver»). Con `LIMITE`, `ERROR` o `SIN_ENTRADA` no se lanza ese error: esos
  estados pueden cortar la rutina legítimamente y la medición se devuelve igual.
  `llamadas` cuenta las veces que la ventana se abre desde fuera. Una entrada recursiva a
  `entrada` mientras la ventana está abierta no suma otra llamada ni cambia la dirección de
  retorno: la ventana se cierra en el retorno de la llamada exterior.
- **`VentanaRangos(rangos)`**: cuenta las instrucciones cuyo PC está en alguno de los
  rangos `[inicio, fin)`. Para incluir un auxiliar hay que pasar su rango; si el driver
  también lo llama, esas instrucciones se cuentan igual.

Las direcciones están en palabras en LC-3 y en bytes en la nativa.

### Limitaciones conocidas

- Los accesos de los servicios TRAP no se cuentan.
- Los accesos se derivan del mnemónico; su correspondencia con la semántica de las CPU se
  verificó leyendo `lc3/simulator/cpu.py` y `simulator/cpu.py` y con pruebas de LD, ST, LDI,
  STI, LDW y STW. LDR, STR y LDBL no tienen prueba directa en `test_medicion.py`, pero sus
  conteos se verifican indirectamente contra modelos calculados a mano en las pruebas de
  etapa: LDR en E3 (`SHRV` y `SARV` de LC-3, `test_desplazamientos`) y en E7 (LC-3), LDBL en
  E7 (nativa, accesos por bloque en `test_fromhex`), y LDR y STR en E9 (LC-3, instrucciones,
  lecturas y escrituras por bloque en `test_booth`). LDBH, STBL y STBH no los usa ninguna
  etapa: solo se verificaron leyendo el código.
- No se cuentan ciclos ni tiempo.
- `memory_bytes_written` de la nativa no se usa: mide bytes distintos e incluye la imagen.

## Validación de E1

Programas mínimos en `validacion_e1/`, con los conteos esperados calculados a mano en sus
comentarios: aritmética, BR no tomado, BR tomado hacia la siguiente instrucción, bucle,
lectura, escritura, subrutina, auxiliar fuera del rango, llamada directa del driver al
auxiliar y HALT. `test_medicion.py` también comprueba LDI y STI, el límite de pasos, un
error de ejecución, y que el conteo de `step()` coincida con `run_image` y `run_program`.
Desde C2, `CierreVentanaTest` comprueba en las dos ISA el cierre de `VentanaLlamada`: retorno
correcto sin error, retorno a otra dirección y rutina sin retorno (los dos con
`MedicionError`), que la comprobación no afecta a `VentanaRangos` ni a la medición sin
ventana, y que `LIMITE` y `ERROR` con la ventana abierta no producen el error de cierre. El
estado `SIN_ENTRADA` (LC-3, GETC o IN sin entrada) todavía no tiene una prueba directa en
`test_medicion.py`; ninguna etapa lee entrada.

```bash
python3 -B -m unittest benchmark_comparativo.test_medicion -v
```

`-B` evita que Python escriba `__pycache__` dentro del proyecto.

## E2: MCD por restas sucesivas

Archivos: `programas/lc3/mcd_resta.asm`, `programas/nativo/mcd_resta.asm` (solo la rutina),
`mcd.py` (casos, oráculo, drivers, medición y tablas) y `test_mcd.py`.

### Contrato común

- **Entrada:** R0 = A, R1 = B, enteros con signo de 16 bits.
- **Salida:** R0 = MCD(|A|, |B|) ≥ 0. Si A = 0 devuelve |B|; si B = 0 devuelve |A|; si los dos
  son 0 devuelve 0.
- **Destruye:** R1.
- **Preserva:** R2-R7. LC-3 guarda R2 en memoria porque lo usa como temporal; la nativa no
  usa R2-R7.
- **Llamada:** con `JSR` o `JSRR` a `MCD`. Vuelve con `RET` en LC-3 y con `JMP R7` en la
  nativa.
- **Fuera de dominio:** -32768, porque su valor absoluto no existe en 16 bits con signo.
  `mcd.py` rechaza ese valor y no figura en los casos.

### Algoritmo

El mismo en las dos ISA: valores absolutos; si A = 0 devuelve B; si B = 0 devuelve A; mientras
A ≠ B, resta el menor del mayor. Diferencias idiomáticas, documentadas en cada fuente:

- **Nativa:** compara con `CMP` (con signo, sin desborde) y resta con `SUB`, sin temporal.
- **LC-3:** no tiene `SUB` ni `CMP`. Guarda -B en R1 y calcula A - B con una sola `ADD` en R2.
  Cuando B > A, el nuevo -B es A - B, que ya está en R2.
- En las dos, cada vuelta que resta ejecuta **5 instrucciones**. La diferencia está fuera
  del bucle: LC-3 necesita guardar y restaurar R2 (`ST`/`LD`) y negar B una vez
  (`NOT`/`ADD`).

### Casos

Definidos una sola vez en `mcd.CASOS` y usados por los dos drivers: (48, 18), (-48, 18),
(0, -7), (1071, 462), (9, 0) y (-35, -14). El oráculo es `math.gcd(|A|, |B|)`, independiente
de los dos programas.

### Medición

- **Driver:** generado en memoria a partir del mismo caso. Carga A, B y centinelas en
  R2-R6, llama a `MCD` con `JSR` y termina con `HALT`. Tiene 9 instrucciones en LC-3
  (7 `LD`, `JSR`, `HALT`) y 10 en la nativa (`LEA`, 7 `LDW`, `JSR`, `HALT`).
- **Ventana:** `VentanaLlamada(MCD)`, desde la primera instrucción de `MCD` hasta su
  retorno, incluido. El driver y su `HALT` quedan fuera; HALT se sigue contando en el
  total como en E1.
- **Validez de una fila:** se aceptan los contadores solo si la ejecución terminó en
  `HALT`, R0 coincide con el oráculo, R2-R6 conservan sus centinelas y hubo exactamente
  una llamada. Si no, la fila se marca ERROR y no se compara.
- **Métricas dentro de la ventana:** instrucciones, conteo por mnemónico, BR ejecutados
  y tomados, y lecturas y escrituras de datos.
- **Instrucciones estáticas:** las sentencias `Instruction` de la rutina según el parser
  de cada ISA (sin directivas, etiquetas ni datos). La prueba las contrasta con el tamaño
  ensamblado.

```bash
python3 -B -m benchmark_comparativo.mcd                    # tablas (no escribe archivos)
python3 -B -m unittest benchmark_comparativo.test_mcd -v   # pruebas de E2
```

### Resultados observados

Salida de `python3 -B -m benchmark_comparativo.mcd`. Los simuladores son deterministas,
así que el comando reproduce estos valores.

| Caso | Esperado | Resultado LC-3 | Instrucciones LC-3 | Resultado nativo | Instrucciones nativas | Diferencia (LC-3 − nativa) |
|---|---:|---:|---:|---:|---:|---:|
| MCD(48, 18) | 6 | 6 | 35 | 6 | 31 | 4 |
| MCD(-48, 18) | 6 | 6 | 37 | 6 | 33 | 4 |
| MCD(0, -7) | 7 | 7 | 13 | 7 | 11 | 2 |
| MCD(1071, 462) | 21 | 21 | 70 | 21 | 66 | 4 |
| MCD(9, 0) | 9 | 9 | 11 | 9 | 9 | 2 |
| MCD(-35, -14) | 7 | 7 | 34 | 7 | 30 | 4 |

Instrucciones estáticas de la rutina: LC-3 26, nativa 22.

Con A y B distintos de cero: LC-3 = 15 + 5·restas + 2·(operandos negativos) y
nativa = 11 + 5·restas + 2·(operandos negativos). La diferencia es constante (4) y no crece
con la cantidad de restas: el bucle cuesta lo mismo en las dos ISA. La nativa no accede a
memoria de datos; LC-3 hace 1 lectura y 1 escritura (guardar R2). Son cantidades de
instrucciones, no tiempo ni ciclos.

### Limitaciones

- El algoritmo de restas tiene un costo proporcional al cociente entre los operandos (por
  ejemplo, MCD(1000, 1) hace 999 restas). Los casos elegidos son moderados.
- La implementación LC-3 es la mejor razonable que encontramos con el mismo algoritmo
  (guardar -B). Otra variante LC-3 más ingenua recalcularía -B en cada vuelta y daría más
  instrucciones; no se usó para no penalizar a LC-3.
- Los resultados dependen de la convención de registros elegida: si el contrato
  permitiera destruir R2, LC-3 se ahorraría el `ST`/`LD`.

## E3: desplazamientos (SHL, SHR, SAR)

Archivos: `programas/lc3/desplazamientos_variable.asm`,
`programas/nativo/desplazamientos_variable.asm`, `desplazamientos.py` (oráculo, casos,
generador de secuencias fijas, drivers, medición y tablas) y `test_desplazamientos.py`.

### Contrato común

- `SHL(A,n) = (A << n) & xFFFF`, `SHR(A,n) = A >> n` (entran ceros) y `SAR(A,n)` = A
  interpretado con signo, desplazado replicando el bit 15, enmascarado a 16 bits.
- A es una palabra de 16 bits (0..xFFFF) y n está en 0..15. **Fuera de rango:**
  `desplazamientos.validar` lanza `ValueError` antes de generar o ensamblar nada (operación
  desconocida, A fuera de 16 bits, n fuera de 0..15 o no entero). Las rutinas Assembly no
  comprueban el rango: es una precondición, y el benchmark nunca la viola.
- Entrada R0 = A (y R1 = n en la modalidad variable); salida R0. Se pueden destruir R1-R3;
  R4-R7 se preservan. El driver pone centinelas en R4-R6 y se comprueban.

### Qué permite cada ISA

- **Nativa:** `SHL`, `SHR` y `SAR` existen, pero la cantidad es solo un **inmediato sin
  signo de 4 bits** (`simulator/isa.py`: `SHIFT_AMOUNT`; solo modo M = 1). No hay forma con
  la cantidad en un registro.
- **LC-3:** no tiene desplazamientos. `ADD R,R,R` equivale a desplazar 1 a la izquierda. No
  hay forma directa de desplazar a la derecha: se rota a la izquierda 16 - n veces (en cada
  rotación el bit 15 entra por el bit 0) y se deja con una máscara los 16 - n bits bajos.
  SAR de un negativo se calcula como `NOT(SHR(NOT A, n))`.

### Modalidades

- **Cantidad fija** (n conocido al ensamblar). La operación es una secuencia en línea entre
  las etiquetas `DSP_INI` y `DSP_FIN` del driver, medida con `VentanaRangos`. Como depende
  de n, la genera `desplazamientos.py`:
  - nativa: una instrucción, o ninguna si n = 0;
  - LC-3: `SHL` = n veces `ADD R0,R0,R0`; `SHR` = `ADD R0,R0,#0` + 16 - n rotaciones (3
    instrucciones cada una) + máscara (`LD` + `AND`, o `AND` inmediato si la máscara es
    ≤ 15); `SAR` = lo mismo sobre `NOT A` si A < 0, con `NOT` al final. Nada si n = 0.
- **Cantidad variable** (n en R1). Rutinas `SHLV`, `SHRV` y `SARV`, medidas con
  `VentanaLlamada`:
  - nativa: descompone n en binario. Lleva cada bit de n al signo de R1 con `SHL` y, si está
    en 1, aplica el desplazamiento fijo de 8, 4, 2 o 1;
  - LC-3 `SHLV`: **la misma descomposición**, con `AND` para probar los bits y sumas
    `ADD R0,R0,R0`. Comparación de nivel 1 (mismo algoritmo);
  - LC-3 `SHRV` y `SARV`: rotación de 16 - n posiciones en un bucle y máscara de una tabla
    (`LEA` + `LDR`). **Otro algoritmo**: componer desplazamientos a derecha de 8, 4, 2 y 1
    en LC-3 sería mucho más caro y penalizaría a LC-3 sin motivo. Comparación de nivel 2
    (mejor implementación razonable de cada ISA).

### Casos

Una sola colección (`desplazamientos.CASOS`) para las dos ISA y las dos modalidades: las 3
operaciones × n ∈ {0, 1, 4, 8, 15} × A ∈ {x0000, x0001, x0003, x7FFF, x8000, x8001, xFFFF,
x1234, xABCD}. Son 135 casos por modalidad y 540 ejecuciones en total. El oráculo es Python
puro.

```bash
python3 -B -m benchmark_comparativo.desplazamientos            # resumen
python3 -B -m benchmark_comparativo.desplazamientos --detalle  # además, cada caso
python3 -B -m unittest benchmark_comparativo.test_desplazamientos -v
```

### Resultados observados

Los 540 casos dan el resultado del oráculo en las dos ISA, con R4-R6 preservados.
Instrucciones dinámicas dentro de la ventana (mín–máx sobre los 9 valores de A; el rango
aparece solo en SAR de LC-3, que hace 2 instrucciones más si A < 0). La nativa no lee ni
escribe datos en ninguna fila.

**Cantidad fija**

| Op | n | LC-3 | Nativa | Estáticas LC-3 | Estáticas nativa | Lecturas LC-3 |
|---|---:|---:|---:|---:|---:|---:|
| SHL | 0 / 1 / 4 / 8 / 15 | 0 / 1 / 4 / 8 / 15 | 0 / 1 / 1 / 1 / 1 | 0 / 1 / 4 / 8 / 15 | 0 / 1 / 1 / 1 / 1 | 0 |
| SHR | 0 | 0 | 0 | 0 | 0 | 0 |
| SHR | 1 | 48 | 1 | 78 | 1 | 1 |
| SHR | 4 | 39 | 1 | 63 | 1 | 1 |
| SHR | 8 | 27 | 1 | 43 | 1 | 1 |
| SHR | 15 | 5 | 1 | 7 | 1 | 0 |
| SAR | 0 | 0 | 0 | 0 | 0 | 0 |
| SAR | 1 | 51–53 | 1 | 83 | 1 | 1 |
| SAR | 4 | 42–44 | 1 | 68 | 1 | 1 |
| SAR | 8 | 30–32 | 1 | 48 | 1 | 1 |
| SAR | 15 | 8–10 | 1 | 12 | 1 | 0 |

**Cantidad variable**

| Op | n | LC-3 | Nativa | Estáticas LC-3 | Estáticas nativa | Lecturas LC-3 |
|---|---:|---:|---:|---:|---:|---:|
| SHL | 0 / 1 / 4 / 8 / 15 | 9 / 10 / 13 / 17 / 24 | 9 / 10 / 10 / 10 / 13 | 24 | 13 | 0 |
| SHR | 0 | 3 | 9 | 16 | 13 | 0 |
| SHR | 1 | 98 | 10 | 16 | 13 | 1 |
| SHR | 4 | 80 | 10 | 16 | 13 | 1 |
| SHR | 8 | 56 | 10 | 16 | 13 | 1 |
| SHR | 15 | 14 | 13 | 16 | 13 | 1 |
| SAR | 0 | 3 | 9 | 22 | 13 | 0 |
| SAR | 1 | 102–104 | 10 | 22 | 13 | 1 |
| SAR | 4 | 84–86 | 10 | 22 | 13 | 1 |
| SAR | 8 | 60–62 | 10 | 22 | 13 | 1 |
| SAR | 15 | 18–20 | 13 | 22 | 13 | 1 |

Los saltos ejecutados y tomados de cada fila están en la salida del módulo.

**Lectura de los resultados** (cantidades de instrucciones, no tiempo ni ciclos):

- **Fórmulas, con r = 16 - n:**
  - nativa: 1 instrucción con cantidad fija (0 si n = 0) y 9 + (bits en 1 de n) con cantidad
    variable;
  - LC-3 con cantidad fija: SHL = n; SHR = 3r + 3 (3r + 2 si n ≥ 12); SAR = SHR + 3, o + 5 si
    A < 0;
  - LC-3 con cantidad variable: SHL = 9 + n; SHR = 8 + 6r; SAR = 12 + 6r, + 2 si A < 0
    (SHR y SAR dan 3 si n = 0).
- **SHL:** la diferencia crece con n (LC-3 necesita una suma por posición).
- **SHR y SAR:** la diferencia es mayor cuanto **menor** es n, porque LC-3 rota 16 - n
  posiciones.
- **n = 0 con cantidad variable:** LC-3 ejecuta menos (3 frente a 9). Su SHRV y SARV salen
  antes si n = 0; la nativa recorre siempre los 4 bits de n.

### Limitaciones y decisiones

- La cantidad fija se mide como secuencia en línea, sin llamada ni retorno. La variable
  incluye el retorno (y la prueba de n), como en E2.
- Con n = 0 y cantidad fija las dos ISA no emiten instrucciones: se mide 0 en las dos.
- La secuencia fija de LC-3 es genérica. Para algunos n existen secuencias especializadas
  más cortas (por ejemplo, SHR o SAR de 15 se pueden resolver con una prueba de signo); no
  se usaron, y los valores de n = 15 en LC-3 son una cota superior razonable, no el mínimo.
- Con cantidad variable, SHR y SAR comparan **algoritmos distintos** (nivel 2), porque LC-3
  no tiene un desplazamiento a derecha de 1 bit sobre el que repetir. SHL compara el mismo
  algoritmo (nivel 1).
- La rutina nativa podría salir antes si n = 0 a cambio de 2 instrucciones más en los demás
  casos; no se hizo.
- La tabla de máscaras de LC-3 (16 palabras) ocupa memoria de datos y no se cuenta como
  instrucción estática.

## E4a: multiplicación 16 × 16 → 32 con signo (nivel 1)

Archivos: `programas/lc3/multiplicacion_n1.asm`, `programas/nativo/multiplicacion_n1.asm`
(solo la rutina `MUL`), `multiplicacion.py` (casos, oráculo, modelo de costos, drivers,
medición y tablas) y `test_multiplicacion.py`. Ninguna de las dos ISA tiene instrucción de
multiplicación. No se usa g3 ni las rutinas Booth de punto fijo.

### Contrato común

- **Entrada:** R0 = A, R1 = B, enteros con signo de 16 bits, **incluido -32768**.
- **Salida:** R0 = **HI** (bits 31..16) y R1 = **LO** (bits 15..0) de A·B, en complemento a 2
  de 32 bits. El resultado es exacto en todo el dominio: |A·B| ≤ 2³⁰, así que no hay
  desborde.
- **Registros:**
  - R2-R5 se destruyen (|A|, |B| desplazándose, contador, signo);
  - **R6 se conserva exactamente**;
  - **R7 contiene al salir la dirección de retorno** que dejó `JSR`/`JSRR`. No se exige que
    conserve el valor que tenía antes de la llamada, porque la llamada lo reemplaza.
- **Memoria:** la rutina no lee ni escribe datos, y no usa pila ni TRAP.

### Algoritmo (el mismo en las dos ISA)

Suma y desplazamiento del bit más significativo al menos significativo, sobre magnitudes
(|-32768| = x8000, tratado sin signo), con negación de 32 bits al final si los signos
difieren. En cada una de las 16 vueltas, en este orden:

1. se inspecciona el bit 15 de R3 (todavía sin desplazar);
2. HI:LO se desplaza una posición a la izquierda;
3. si el bit era 1, se suma |A| a LO;
4. si hubo acarreo, se incrementa HI;
5. se desplaza R3;
6. se incrementa el contador (de -16 a 0).

**Acarreo sin bandera C.** Como el sumando es |A| ≤ x8000, hay acarreo si y solo si LO era
negativo antes de sumar y la suma no lo es. La demostración y la comprobación exhaustiva
sobre todo ese dominio están en el diseño de E4. La regla no vale para sumandos mayores
que x8000; para eso existe una regla general, que se usará en E4b si hace falta.

Diferencias idiomáticas: la nativa prueba el signo con `CMP R,#0` y desplaza con
`SHL R,R,#1`, donde LC-3 usa `ADD R,R,#0` y `ADD R,R,R`. El contador -16 necesita dos
`ADD #-8` en la nativa (su inmediato va de -8 a 7) y uno solo en LC-3.

### Validación

Se ejecuta el Assembly real con los ensambladores y simuladores del proyecto: 664
ejecuciones por ISA. Son los 20 casos de la colección, los 144 pares de borde (todas las
combinaciones de 0, ±1, ±2, 255, 256, 32767, -32767, -32768, x5555 y xAAAA) y 500 pares
aleatorios con semilla 2026. En cada ejecución se comprueba:

- que termina en HALT;
- HI y LO por separado contra el oráculo, `(A·B) mod 2³²`;
- que HI:LO leído con signo es igual a A·B;
- que R6 conserva el centinela;
- que **R7 al volver**, copiado en R2 por el driver (`MUL_DRV_RETORNO ADD R2,R7,#0`), es la
  dirección de retorno;
- que hubo exactamente una llamada y 0 lecturas y 0 escrituras dentro de la ventana;
- que fuera de la ventana queda exactamente el driver: LC-3 7 `LD`, `JSR`, `ADD`, `TRAP`;
  nativa `LEA`, 7 `LDW`, `JSR`, `ADD`, `HALT`.

```bash
python3 -B -m benchmark_comparativo.multiplicacion            # resumen y colección
python3 -B -m benchmark_comparativo.multiplicacion --detalle  # las 664 ejecuciones
python3 -B -m unittest benchmark_comparativo.test_multiplicacion -v
```

### Resultados observados (ventana: la llamada a `MUL`, retorno incluido)

| Métrica | LC-3 | Nativa |
|---|---:|---:|
| Ejecuciones válidas | 664/664 | 664/664 |
| Coinciden con el modelo de costos | 664/664 | 664/664 |
| Instrucciones estáticas | 45 | 46 |
| Instrucciones dinámicas: mín / máx | 172 / 223 | 173 / 224 |
| Instrucciones dinámicas: total (664) | 130 636 | 131 300 |
| BR ejecutados / tomados (total) | 49 337 / 34 776 | 49 337 / 34 776 |
| Lecturas / escrituras de datos | 0 / 0 | 0 / 0 |

- **La nativa ejecuta exactamente una instrucción más por llamada, en las 664 ejecuciones.**
  Es la segunda `ADD #-8` del contador. Los saltos son idénticos, y cada `ADD` de prueba o
  desplazamiento de LC-3 corresponde a un `CMP` o `SHL` de la nativa.
- Con el mismo algoritmo, el repertorio nativo no ahorra instrucciones: el algoritmo solo
  necesita desplazar a la izquierda y probar signos, y LC-3 hace las dos cosas con una
  instrucción. Las ventajas de `SHR`/`SAR` aparecerían solo con otro algoritmo (nivel 2,
  E4b).
- **Modelo de costos** (`multiplicacion.costo_modelo`): recorre el algoritmo en Python, sin
  ejecutar Assembly:
  - total = 9 + 3·(entradas negativas) + Σ vueltas + epílogo (+1 en la nativa);
  - vuelta = 10 + [bit 15 de LO] + 2·[bit del multiplicador] + [acarreo];
  - epílogo = 3 si el producto es ≥ 0; si no, 7, más 1 si LO quedó en 0 al negar.
- Son cantidades de instrucciones, no tiempo ni ciclos.

### Limitaciones

- Es una sola variante (nivel 1). Las mejores implementaciones por ISA (nivel 2) quedan
  para E4b.
- El costo depende de los datos (bits de |B|, acarreos, signo), entre 172 y 223
  instrucciones en LC-3. Las cifras de la tabla corresponden a la colección indicada.
- La rutina hace siempre 16 vueltas: no aprovecha multiplicadores chicos.

## E4b: multiplicación N2-b, producto desplazado a la derecha (nivel 2, solo nativa)

Archivos: `programas/nativo/multiplicacion_n2b.asm` (rutina `MUL`), `multiplicacion_n2.py`
y `test_multiplicacion_n2.py`. E4a no se modificó: `multiplicacion_n2.py` toma de
`multiplicacion.py` los casos, el oráculo y la medición de N1, que usa como referencia.
**No hay versión LC-3:** cada vuelta necesita desplazar 32 bits a la derecha, y LC-3 no
tiene desplazamiento a derecha (E3: un SHR de 1 bit le cuesta 48 instrucciones).

### Contrato

El mismo que E4a: R0 = A, R1 = B (todo el dominio, -32768 incluido); salida R0 = HI y
R1 = LO en complemento a 2; R2-R5 se destruyen; R6 se conserva; R7 al salir = dirección de
retorno; sin TRAP, sin llamadas y sin memoria de datos.

### Algoritmo

Sobre magnitudes (|-32768| = x8000, sin signo):

1. HI = 0 y LO = |B|.
2. En cada una de las **16 vueltas**:
   - si el bit 0 de LO es 1, HI ← HI + |A|;
   - se desplaza el par HI:LO **lógicamente a la derecha**, con `SHL R4,HI,#15` (bit 0 de
     HI → bit 15), `SHR LO`, `OR LO,LO,R4` y `SHR HI`.
3. Si los signos difieren, se niega HI:LO en 32 bits, igual que en E4a.

Son 32 instrucciones estáticas, sin saltos dentro del desplazamiento.

**Sin detección de acarreo (invariante).** Antes de cada suma, HI < |A| si |A| > 0, y
HI = 0 si |A| = 0. Entonces HI + |A| < 2·|A| ≤ 65536 (o vale 0), y después del
desplazamiento HI = ⌊(HI + |A|)/2⌋ < |A| otra vez. La suma nunca sale de 16 bits. Se
comprobó así:

- en el diseño, sobre todos los pares de magnitudes;
- en `test_multiplicacion_n2.py`, ejecutando la CPU nativa real paso a paso y mirando HI y
  |A| antes de cada suma, en las 664 entradas y en los operandos chicos.

**`SHR`, no `SAR`.** La suma puede dejar el bit 15 de HI en 1, y un desplazamiento
aritmético lo replicaría. Una prueba verifica en el simulador que `SHR x8001` da x4000 y
`SAR` da xC000. Con `SAR` en la rutina, 253 de las 664 ejecuciones dan un resultado
erróneo.

### Validación

Son las mismas 664 entradas de E4a (colección, 144 pares de borde y 500 aleatorios con
semilla 2026), más 144 pares de operandos chicos (|x| ≤ 32). En cada ejecución se
comprueba:

- HALT;
- HI y LO por separado contra el oráculo, y el producto con signo;
- R6 conservado;
- R7 al volver, copiado en R2 por el driver;
- una sola llamada;
- 0 lecturas y 0 escrituras;
- que fuera de la ventana quede exactamente el driver.

Los 10 casos de la revisión matemática están en una prueba aparte.

```bash
python3 -B -m benchmark_comparativo.multiplicacion_n2            # resumen por grupos
python3 -B -m benchmark_comparativo.multiplicacion_n2 --detalle  # cada ejecución
python3 -B -m unittest benchmark_comparativo.test_multiplicacion_n2 -v
```

### Resultados observados (ventana: la llamada a `MUL`, retorno incluido)

N2-b sobre las 664 entradas de E4a: **664/664 válidas**, todas iguales al modelo de costos.

| Métrica | Valor |
|---|---|
| Instrucciones estáticas | 32 |
| Instrucciones dinámicas: mín / máx / total | 140 / 163 / 100 650 |
| BR ejecutados / tomados | 23 562 / 17 414 |
| Lecturas / escrituras | 0 / 0 |

Modelo de costos: 140 + 3·(entradas negativas) + (bits en 1 de |B|), más 4 si los signos
difieren (5 si LO queda en 0 al negar).

**Por grupo** (instrucciones por llamada; tres implementaciones distintas):

| Grupo | E4a LC-3 N1: mín–máx (media) | E4a nativa N1 | E4b nativa N2-b |
|---|---|---|---|
| Colección (20) | 172–223 (184,8) | 173–224 (185,8) | 140–162 (147,5) |
| Pares de borde (144) | 172–223 (189,2) | 173–224 (190,2) | 140–163 (149,5) |
| Aleatorios de rango completo (500) | 180–217 (199,4) | 181–218 (200,4) | 143–160 (152,3) |
| Operandos chicos, \|x\| ≤ 32 (144) | 172–189 (179,7) | 173–190 (180,7) | 140–152 (146,1) |

N2-b frente a N1, en totales por grupo: entre -19,1 % (operandos chicos) y -24,0 %
(aleatorios) respecto de N1 nativa, y entre -18,7 % y -23,6 % respecto de N1 LC-3. En las
664 entradas, N2-b ejecutó menos instrucciones que N1 en todos los casos (es una propiedad
observada sobre estas entradas, no una ley general).

### Cómo leer la diferencia

Es una **comparación de implementaciones** (nivel 2), no un mismo algoritmo en dos ISA. La
diferencia mezcla causas que no se pueden separar del todo:

- **Algoritmo:** en el producto desplazado a la derecha, la suma nunca acarrea, así que no
  hay que detectar acarreo ni ramificar según el signo de LO. Una vuelta cuesta 8
  instrucciones (+1 si el bit es 1), frente a 10–14 en N1.
- **ISA:** ese algoritmo solo es razonable porque la nativa tiene `SHR` y desplaza los 32
  bits en 4 instrucciones sin saltos. En LC-3 costaría mucho más que N1, así que la ventaja
  del algoritmo existe **gracias** a `SHR`, pero no se le puede atribuir toda a la ISA.
- **Instrucciones y contador:** las dos rutinas nativas cargan el contador -16 con dos
  `ADD #-8`. N2-b ahorra el `AND R1,R1,#0` del prólogo porque LO empieza siendo |B|. La
  diferencia de 1 instrucción entre N1 LC-3 y N1 nativa viene de E4a (el contador).
- Son cantidades de instrucciones, no tiempo ni ciclos.

### Limitaciones

- No hay una versión LC-3 de N2-b. La comparación con LC-3 es contra su propia mejor
  implementación medida (N1), no contra el mismo algoritmo.
- Las medias dependen del grupo de entradas; ninguna sirve como medida universal de
  rendimiento.
- El costo de N2-b depende de los bits en 1 de |B| (no de |A|). No se probó intercambiar
  los operandos (sería N2-a, que no estaba autorizado).

## E5: división restoring con signo (nivel 1, LC-3 y nativa)

Archivos: `programas/lc3/division_restoring.asm` y `programas/nativo/division_restoring.asm`
(rutina `DIVIDIR`), `division.py` y `test_division.py`.

La especificación es `DIVIDIR` de `g10_division_larga.asm` (benchmark original, que no se
modifica). Las dos rutinas son implementaciones propias con **el mismo contrato, el mismo
algoritmo y la misma estrategia general, expresadas de forma idiomática en cada ISA**. No
son una traducción instrucción por instrucción. `DIV_LONG` (el envoltorio con s = 8 que usa
el menú) queda fuera de E5.

### Contrato

- **Entrada:** R0 = a, R1 = b (enteros con signo de 16 bits, x8000 incluido); R2 = s, de 0
  a 16. Fuera de ese rango de s el comportamiento no está definido y no se prueba.
- **Salida:** R0 = truncar_hacia_cero(a · 2^s / b).
  - b = 0 → R0 = 0 y `DIV_ESTADO` = 1.
  - Cociente > 32767 → R0 = x7FFF y `DIV_ESTADO` = 2.
  - Cociente < −32768 → R0 = x8000 y `DIV_ESTADO` = 2. −32768 exacto **no** satura.
  - Si no hay error, `DIV_ESTADO` = 0.
- `DIV_ESTADO` es una palabra de memoria de la rutina: se escribe 0 al entrar y se
  sobrescribe con 1 o 2 si hay error. Arranca con el centinela x5A5A, para que se vea que la
  rutina realmente la escribe.
- **Registros:** R1-R5 se preservan; R6 vuelve igual; R7 no se usa y al salir tiene la
  dirección de retorno. Las banderas NZP al volver no están definidas.
- **Memoria:** LC-3 escribe `DIV_ESTADO` y su zona `DIV_G1..DIV_G5`; la nativa escribe
  `DIV_ESTADO` y un marco de 10 bytes debajo de R6. Nada más (se verifica, ver abajo).
- La nativa exige además que R6 apunte a una pila con al menos 10 bytes libres. LC-3 no
  es reentrante; la nativa tampoco, por `DIV_ESTADO`.

### Algoritmo (el mismo en las dos ISA)

1. Si b = 0: R0 = 0 y ESTADO = 1.
2. Se trabaja con magnitudes sin signo (|x8000| = 32768) y se recuerda si los signos
   difieren.
3. Pre-desplazamiento: (alta:baja) = (0 : |a|) << s, **un bit por vuelta** (s vueltas).
4. Desborde previo: si alta ≥ |b|, el cociente no entra en 16 bits.
5. **16 vueltas fijas** desde el bit más significativo: (resto:cociente) <<= 1;
   - si el bit 15 del resto es 1, se resta siempre;
   - si no, se hace la resta de prueba en un temporal y solo se confirma si da ≥ 0.
6. Se aplica el signo con el desborde posterior: positivo ≤ x7FFF; negativo ≤ x8000.

Están prohibidas en las dos ISA: la salida anticipada, la normalización, la variante
non-restoring, el desenrollado y comparar magnitudes con `CMP`.

**Comparaciones sin `CMP`.** Antes de cada desplazamiento resto < |b| ≤ 32768, así que el
resto desplazado cabe en 16 bits sin signo.

- Si su bit 15 es 0, resto − |b| está en [−32768, 32766]: no desborda y su signo decide
  exactamente.
- Si es 1, resto ≥ 32768 ≥ |b|, y la resta es exacta.

Se comprobó de forma exhaustiva en un modelo de 16 bits del paso: los 1.073.774.592 pasos
posibles (todo |b| de 1 a 32768, todo resto previo < |b|, los dos bits entrantes) dan
cociente y resto exactos. Lo mismo vale para la prueba de desborde previo con todo par
(alta ≤ 32768, |b|). Esa comprobación es un análisis aparte, no forma parte de estos
archivos. En el simulador, `test_division.py` ejecuta casos que pasan por la rama de
bit 15, y prueba que decidir con `CMP` falla con b = x8000.

**Corrección a la especificación previa.** La especificación decía que la rama "resto ≥
x8000" era necesaria porque ahí la prueba de signo no servía. **No es así**: la resta de
prueba también daría resto − |b| en [0, 32767] y la confirmaría. Se verificó con el mismo
análisis exhaustivo, y quitando la rama de las dos rutinas: 0 errores en 637 casos. Es un
**atajo** del original (`L_SIEMPRE`), que ahorra instrucciones; se conserva porque forma
parte del algoritmo autorizado.

### Diferencias idiomáticas (de expresión, no de algoritmo)

| Paso | LC-3 | Nativa |
|---|---|---|
| Guardar R1-R5 | 5 `ST` a una zona estática (como el original) | Marco en la pila: 2 `ADD` y 5 `STW`; 5 `LDW` y 2 `ADD` al salir |
| `DIV_ESTADO` | `ST` | `LEA` + `STW` |
| Signo | Se alterna con `NOT` por cada operando negativo | `XOR R5, R0, R1` (bit 15) |
| Divisor | Se guarda −\|b\|; la resta de prueba es `ADD` | Se guarda \|b\|; se resta con `SUB` (mismo resultado y mismas banderas) |
| Desplazamiento del par | Doblar con `ADD`; una rama según el bit que sale | `SHR #15`, `SHL`, `SHL`, `OR`, sin ramas |
| x8000 al saturar | `LD` de una constante | `AND`, `ADD #1`, `SHL #15` (sin memoria) |
| Contador −16 | `AND`, `ADD #-16` | `AND`, `ADD #-8`, `ADD #-8` (el inmediato es de 4 bits) |
| Redundancias del original | Se quitó el `ADD R1,R1,#0` del lazo (las banderas ya son de R1) | — |

**Por qué la nativa usa la pila.** Sin `ST` relativo al PC, guardar en una zona estática
exige un registro base libre, y al entrar no hay ninguno: R0-R2 son entradas, R3-R5 hay que
preservarlos, R6 es la pila y R7 el retorno. Es una consecuencia de la ISA, no una elección
de estilo.

**Disposición (la misma en las dos).** Los bloques de error (`DIV_ERR`) y `DIV_ESTADO`
están antes de la entrada. Así, todos los `LEA` de la nativa alcanzan `DIV_ESTADO` (±127
bytes): con los errores al final, como en el original, quedaban fuera de alcance. Como
consecuencia, la división por cero termina con un `BRnzp` al epílogo en las dos ISA; el
negativo sin desborde cae directo en el epílogo, también en las dos.

### Medición y ventanas

Por caso y por ISA hay cuatro tipos de ejecución, todas sin modificar `medicion.py`:

| Ejecución | Ventana | Para qué |
|---|---|---|
| A | `VentanaLlamada(DIVIDIR)` | **La medición.** HALT apenas vuelve: se observan R0-R6 |
| B | `VentanaLlamada(DIVIDIR)` | Después de volver copia R7 a R1 y carga `DIV_ESTADO` en R2 (en LC-3, HALT pisa R7). Sus conteos dentro deben ser idénticos a los de A |
| 7 por bloque | `VentanaRangos` sobre `DIV_P`, `DIV_INI`, `DIV_PRE`, `DIV_LAZO`, `DIV_POST`, `DIV_ERR`, `DIV_E` | La suma de los 7 debe coincidir exactamente con A (instrucciones, mnemónicos, BR y accesos). Los accesos de cada bloque deben ser los del diseño |
| Memoria | Ninguna (APIs públicas de cada CPU, sin medir) | Antes y después: solo cambian `DIV_ESTADO` y la zona de guardado (LC-3) o el marco de pila (nativa); además se comprueban sus valores |

Fuera de la ventana queda solo el driver:
- A: LC-3 `LD`×7, `JSR`, `TRAP`; nativa `LEA`, `LDW`×7, `JSR`, `HALT`.
- B: además `ADD` y la carga de `DIV_ESTADO`.

### Casos

| Grupo | Casos | Contenido |
|---|---:|---|
| Colección | 37 | Los 6 casos C5 de `DIVIDIR` y los 3 de `DIV_LONG` (como entrada directa con s = 8); cero; b = 0; exactos y con resto en los 4 signos; x8000 y x7FFF como a y como b; −32768 exacto; los dos tipos de desborde con s = 16 |
| Bordes | 1125 | a y b de {0, ±1, ±2, 3, 7, 255, 256, ±16384, 32766, 32767, −32767, −32768}; s de {0, 1, 8, 15, 16} |
| Frontera de saturación | 100 | a con cociente exacto en ±32766, ±32767, 32768, −32768, −32769, ±65535 y ±65536 (frontera entre desborde previo y posterior) |
| Barrido de s | 51 | (1630, 828), (−1, 3), (−32768, 32767) con s de 0 a 16 |
| Aleatorios uniformes | 500 | Semilla 2026; a y b uniformes en 16 bits; s uniforme en 0..16 |
| Aleatorio estratificado | 250 | Semilla 20265: 100 con ESTADO 0, 50 con ESTADO 1 y 4 × 25 con ESTADO 2 (positivo o negativo, desborde previo o posterior). **Se informa aparte; no entra en los promedios generales** |

**Oráculo:** enteros de Python, independiente del algoritmo: n = a · 2^s;
q = signo · (|n| // |b|); saturación y ESTADO según el contrato.

### Validación

`test_division.py` (22 pruebas, alrededor de un minuto):
- oráculo y dominio;
- tamaño, reproducibilidad y cobertura de los grupos;
- estáticas y contigüidad de los bloques;
- que la nativa no use `CMP` ni `SAR`;
- en **todos** los casos de todos los grupos (1985 distintos), ejecuciones A y B: resultado y
  ESTADO contra el oráculo, R1-R6, R7, igualdad de A y B, y LC-3 = nativa;
- en un subconjunto de 436 casos, las 7 ventanas por bloque (la suma es igual al total; los
  accesos por bloque; prólogo y epílogo constantes) y la memoria;
- en el simulador, que el lazo da 16 vueltas y el pre-desplazamiento s, y que la rama de
  bit 15 se ejecuta y da el resultado correcto;
- dos mutaciones que deben fallar: decidir con `CMP`, y saturar el negativo x8000.

`python3 -B -m benchmark_comparativo.division` hace todo lo anterior con **todos** los
casos.

**Mutaciones probadas aparte** (no en las pruebas), sobre 637 casos:

| Mutación | LC-3 inválidas | Nativa inválidas |
|---|---:|---|
| `SAR` en vez de `SHR` en el lazo nativo | — | 379 |
| Decidir con `CMP` | — | 78 |
| Sin la prueba de desborde previo | 7 | 7 |
| Sin el caso negativo x8000 | 27 | 27 |
| Sin la rama de bit 15 | 0 | 0 (ver la corrección más arriba) |

### Resultados observados (ventana: la llamada a `DIVIDIR`, retorno incluido)

Ejecutados en el entorno de desarrollo. En los 2.063 casos de los 6 grupos, por ISA, las
ejecuciones fueron todas válidas, con resultado y ESTADO idénticos entre LC-3 y nativa. Las
cifras son las de `python3 -B -m benchmark_comparativo.division`.

| Métrica (grupos generales, sin el estratificado: 1813 casos) | LC-3 | Nativa |
|---|---:|---:|
| Instrucciones estáticas (parser) | 82 | 84 |
| Dinámicas: mín / máx | 20 / 340 | 27 / 330 |
| Dinámicas: total / media | 377525 / 208,2 | 372891 / 205,7 |
| BR ejecutados / tomados | 139992 / 95312 | 98295 / 62436 |
| Lecturas / escrituras de datos | 9471 / 11363 | 9065 / 11363 |

| Grupo | LC-3 media | Nativa media | Nativa − LC-3 |
|---|---:|---:|---:|
| Colección (37) | 178,5 | 178,3 | −0,2 (−0,1 %) |
| Bordes (1125) | 194,6 | 193,7 | −0,9 (−0,5 %) |
| Frontera de saturación (100) | 201,2 | 200,5 | −0,8 (−0,4 %) |
| Barrido de s (51) | 237,0 | 236,7 | −0,3 (−0,1 %) |
| Aleatorios uniformes (500) | 239,6 | 232,6 | −7,1 (−2,9 %) |
| *Estratificado (250), aparte* | *187,5* | *186,0* | *−1,5 (−0,8 %)* |

| Estrato | LC-3 media | Nativa media |
|---|---:|---:|
| ESTADO 0 (100) | 241,1 | 235,2 |
| ESTADO 1 (50) | 20,0 | 27,0 |
| ESTADO 2, positivo, previo (25) | 132,8 | 131,9 |
| ESTADO 2, positivo, posterior (25) | 303,5 | 301,0 |
| ESTADO 2, negativo, previo (25) | 129,8 | 127,8 |
| ESTADO 2, negativo, posterior (25) | 304,4 | 303,9 |

**Por bloque.** Las estáticas salen del parser y de las etiquetas; las dinámicas son la
media sobre los 500 aleatorios uniformes.

| Bloque | Estáticas LC-3 / nativa | Dinámicas LC-3 / nativa | Accesos (lect./escr.) por llamada |
|---|---|---|---|
| `DIV_P` (guardar) | 5 / 7 | 5,00 / 7,00 | 0/5 en las dos |
| `DIV_INI` | 15 / 13 | 11,96 / 10,97 | 0/1 en las dos (ESTADO = 0) |
| `DIV_PRE` | 12 / 11 | 55,89 / 52,53 | 0/0 |
| `DIV_LAZO` | 20 / 17 | 155,04 / 148,07 | 0/0 |
| `DIV_POST` | 11 / 11 | 5,17 / 5,17 | 0/0 |
| `DIV_ERR` | 13 / 17 | 0,57 / 0,81 | Con error: LC-3 1/1 (lee x8000 si es desborde), nativa 0/1 |
| `DIV_E` (restaurar y volver) | 6 / 8 | 6,00 / 8,00 | 5/0 en las dos |
| Total | 82 / 84 | 239,63 / 232,56 | |

### Cómo leer la diferencia

Es el mismo algoritmo (nivel 1); las diferencias vienen de cómo se expresa cada paso.

**Fórmula exacta en los casos sin error.** De contar los caminos del fuente sale:

LC-3 − nativa = −5 + (operandos negativos) + popcount(|a| >> (16 − s)) + 2 · popcount((|a| << s) mod 2^16)

Se comprobó contra las mediciones de los 1.428 casos con ESTADO = 0 (incluido el
estratificado), sin ninguna diferencia.

- **Lo que cuesta más en la nativa** (−5 fijo):
  - el marco de pila: +2 al guardar y +2 al restaurar, por no tener `ST`/`LD` relativos al
    PC;
  - el contador −16: +1, por el inmediato de 4 bits;
  - `ESTADO = 0`: `LEA` + `STW` frente a `ST`, compensado en `DIV_INI` por el `XOR` y por
    no calcular −|b|.
- **Lo que cuesta más en LC-3:**
  - cada bit en 1 que sale de la palabra baja: +2 en el lazo y +1 en el pre-desplazamiento,
    por la rama que necesita LC-3 para pasar ese bit de una palabra a la otra; la nativa lo
    hace sin ramas con `SHR #15` y `OR`;
  - +1 por operando negativo, por la alternancia de signo frente al `XOR`.
- **Consecuencia:** el resultado depende de los datos. Con dividendos de pocos bits en 1 la
  nativa ejecuta igual o más instrucciones; con muchos, menos. Ejemplos: 6/3 da 183 frente a
  184; 32767/32767 da 209 frente a 184. La colección y los bordes mezclan los dos tipos y sus
  medias quedan casi iguales; los aleatorios uniformes tienen en promedio la mitad de los
  bits en 1, y ahí la nativa ejecuta un 2,9 % menos.
- **Errores:** b = 0 cuesta 20 frente a 27 (+7 en la nativa: pila, `LEA` + `STW` y la
  prueba de b). En el desborde, la nativa arma x8000 con 3 instrucciones en lugar de un `LD`.
- **Saltos:** LC-3 ejecuta un 42 % más de BR (139992 frente a 98295), por las ramas del
  desplazamiento.
- **Memoria:** escrituras iguales (11363); LC-3 hace 406 lecturas más: el `LD` de x8000 en
  los desbordes.
- Son cantidades de instrucciones, no tiempo ni ciclos. No permiten afirmar que una
  arquitectura sea más rápida.

### Estimaciones de la especificación frente a lo medido

- Prólogo más epílogo: estimado 11 / 15, medido 11 / 15.
- Instrucciones por vuelta del lazo: estimado 9, 12 o 9 en las dos ISA (más 2 en LC-3 si
  sale un 1). Lo confirma la fórmula: en `DIV_LAZO`, LC-3 − nativa = −1 + 2 · (bits en 1
  que salen).

### Limitaciones y advertencias

- Las medias dependen mucho de los datos (de los bits en 1 del dividendo desplazado). Ningún
  promedio es una medida universal.
- La convención de guardado no es la misma, y no puede serlo: zona estática en LC-3, pila en
  la nativa. Pesa unas 4 instrucciones por llamada, que se informan aparte (`DIV_P`,
  `DIV_E`).
- La disposición con los errores antes de la entrada es una decisión de E5 (autorizada) para
  el alcance de `LEA`. Se aplica igual en las dos ISA, pero cambia los conteos de los caminos
  de error respecto del original.
- s fuera de 0..16 no se prueba. Las banderas al volver no se comprueban.
- La verificación de memoria solo ve las palabras cuyo valor cambia dentro de la imagen, más
  todas las escrituras fuera de ella; una escritura del mismo valor dentro de la imagen no
  es visible. Por eso `DIV_ESTADO` arranca en x5A5A, y los valores guardados se comprueban
  explícitamente.
- `test_division.py` mide bloques y memoria sobre un subconjunto (436 casos) para no tardar
  más de un minuto; el módulo lo hace con todos (unos 2 minutos).
- El benchmark original solo probó `DIVIDIR` con 6 casos. Su comportamiento en los bordes
  (x8000, s = 16, desborde posterior) no se validó en el simulador; E5 no lo ejecuta, porque
  lo usa solo como especificación.

## E6: raíz cuadrada non-restoring (nivel 1, LC-3 y nativa)

Archivos: `programas/lc3/raiz_nonrestoring.asm` y `programas/nativo/raiz_nonrestoring.asm`
(rutina `SQRT_NR`), `raiz_nonrestoring.py` y `test_raiz_nonrestoring.py`.

La especificación es `SQRT_NR` de `g23_modulo_sqrt_nr.asm`, del benchmark original, que no
se modifica ni se copia. "NR" significa aquí *non-restoring*; no tiene relación con el
Newton-Raphson de g9 (`SQRT_NR_Q8`, `SQRT_NR_DQ16`).

Las dos rutinas son implementaciones propias con el mismo contrato y el mismo algoritmo,
expresadas de forma idiomática en cada ISA. El original se mide aparte, solo como
referencia.

### Contrato

- **Entrada:** R0 = x en Q7.8.
- **x de 0 a x7FFF:** R0 = nint(√(1024·x)), que es √x en Q6.9 redondeada al más cercano.
  - Error menor que 0,5 LSB, es decir, menor que 0,0009765625.
  - No hay empates: 4096·x es par y (2q+1)² es impar.
  - El resultado va de 0 a 5793 (x16A1).
- **x < 0:** R0 = x8000, sin tocar la pila.
- **Registros:** R1-R4 se apilan y se restauran; R5 y R7 no se modifican; R6 vuelve igual.
- **Pila:** solo si x ≥ 0. Cuatro palabras en LC-3 ([R6−4, R6−1]) u ocho bytes en la
  nativa ([R6−8, R6−1]).
- Las banderas al volver no forman parte del contrato.

### Algoritmo (el mismo en las dos ISA)

Dígito a dígito, *non-restoring*, con **13 vueltas fijas**. Sea D = x·2¹⁰, de 26 bits; R es
el resto parcial con signo y Q la raíz parcial.

1. En cada vuelta: R = 4R + (el siguiente par de bits de D, del más significativo al
   menos); si R ≥ 0, R = R − (4Q+1); si no, R = R + (4Q+3); después Q = 2Q + [R ≥ 0].
2. Corrección final: si R < 0, R = R + 2Q + 1 (queda R = D − Q²).
3. Redondeo: si R > Q, Q = Q + 1 (equivale a √D ≥ Q + ½).

Están prohibidos: Newton-Raphson, tablas, menos bits, otra cantidad de vueltas, la salida
anticipada, el desenrollado y truncar en lugar de redondear.

**Transformaciones autorizadas (D2), aplicadas en las dos ISA:**

1. −(4Q+1) = NOT(4Q): en complemento a dos, NOT y = −y − 1.
2. El doblado de Q se hace al principio de la vuelta (Q' = 2Q). Entonces 4Q = Q' + Q', y el
   bit de Q se decide con las banderas del ADD que actualiza el resto.

Las dos se comprobaron en un modelo, en las 32.768 entradas no negativas: el resultado, el
resto final y el R, el Q y la rama de **cada vuelta** coinciden con el original.

**Cotas** (verificadas en un modelo Python sobre todo el dominio, no en los simuladores):

- |R| después de actualizarlo en cada vuelta: como máximo 11585.
- El valor intermedio 4R + par, antes de actualizar R: como máximo 23172 en valor absoluto.
  Es mayor que 11585; por eso 11585 **no** es una cota de todos los valores intermedios.
- 4Q: como máximo 11584. Q final: como máximo 5793.

Como 23172 < 32768, ningún valor intermedio sale del rango de 16 bits con signo: no hay
desbordes.

### Diferencias idiomáticas

| Paso | LC-3 | Nativa |
|---|---|---|
| Bajar el par de bits | Por bit: doblar R, probar el bit 15 de x, sumar 1, doblar x (de 8 a 10 instrucciones por vuelta, con ramas) | `SHR R4,R0,#14`, `SHL R0,#2`, `SHL R2,#2`, `OR` (4, sin ramas). Va `SHR` (lógico) porque `SAR` replicaría el bit 15 |
| Probar el signo de R | `ADD R2,R2,#0` | Gratis: el `OR` que baja el par es la última instrucción y deja las banderas de R |
| 4Q | `ADD R4,R3,R3`, una vez antes de la decisión | El mismo `ADD`, pero repetido en las dos ramas, porque R4 está ocupado bajando el par. Se ejecuta una vez por vuelta y suma 1 estática |
| Redondeo R > Q | `NOT`, `ADD #1`, `ADD`, `BRnz` (como el original) | `CMP R2,R3` y `BRnz` |
| Pila | `ADD R6,#-4`, `STR`/`LDR` (offsets en palabras), `ADD R6,#4` | `ADD R6,#-8`, `STW`/`LDW` (0, 2, 4, 6). Para sumar 8 hacen falta `ADD #7` y `ADD #1` (el inmediato llega a 7) |
| Contador 13 | `AND`, `ADD #13` | `AND`, `ADD #7`, `ADD #6` |
| x8000 en el error | `LD SQ_ERR` (1 lectura) | `AND`, `ADD #1`, `SHL #15` (sin memoria) |

**`CMP` (D3).** Solo se usa para R > Q en el redondeo. Es exacto porque en ese punto R y Q
son valores con signo acotados, no magnitudes sin signo: R ya está corregido y vale entre 0
y 2Q, y Q antes de redondear no pasa de 5792 (en el modelo, el máximo de R y de Q en ese
punto es 11511). Una prueba exige
que la rutina nativa tenga un solo `CMP`, y una mutación (R ≥ Q en lugar de R > Q) falla
cuando R = Q, por ejemplo con x = 1023.

### Medición

Se usa la de E5 sin modificar E1:
- **Ejecución A:** `VentanaLlamada(SQRT_NR)`; HALT apenas vuelve y se observan R0-R6.
- **Ejecución B:** después de volver copia R7 a R1. Sus conteos dentro de la ventana deben
  ser idénticos a los de A.
- **Ocho ventanas por bloque** (`VentanaRangos`), cuya suma debe ser exactamente A:

| Bloque | Contenido | Accesos (lect./escr.) |
|---|---|---|
| `SQ_ENT` | Prueba de negativo | 0/0 |
| `SQ_P` | Apilar | 0/4 si x ≥ 0 |
| `SQ_INI` | Contador, R y Q | 0/0 |
| `SQ_LAZO` | 13 vueltas | 0/0 |
| `SQ_CORR` | Corrección final | 0/0 |
| `SQ_RED` | Redondeo y R0 = Q | 0/0 |
| `SQ_E` | Desapilar y volver | 4/0 si x ≥ 0 |
| `SQ_NEG` | Error | LC-3 1/0 (`LD SQ_ERR`); nativa 0/0 |

- **Memoria, fuera de la medición:** con x ≥ 0 solo se escribe el marco de pila, con los
  valores de R1-R4; con x < 0 no se escribe nada. La imagen no cambia.

### Casos

| Grupo | Casos | Contenido |
|---|---:|---|
| Colección documentada | 12 | Los 5 casos C5 positivos, x045B (C6), 1, 2, 3, 4, x7FFE, xFFFF y x8000 |
| Bordes | 57 | x de 5 a 16 y de 32750 a 32765; 255, 256, 257; 2ⁿ y 2ⁿ ± 1. Son 57, un desvío respecto de los aproximadamente 60 propuestos |
| Raíces exactas | 182 | x = m², con m de 0 a 181 (resultado 32·m) |
| Frontera de redondeo | 200 | 100 x con parte fraccionaria de √(1024x) más cercana a ½ por debajo, y 100 por arriba |
| Aleatorios no negativos | 500 | Semilla 2026: 500 casos con 498 valores distintos |
| Negativos | 100 | x8000, x8001, xC000, xFFFF y 96 más con semilla 20266 |
| Exhaustivo | 32768 | Opcional (`--exhaustivo`); aparte de las medias |

**Oráculo:** enteros de Python, independiente del Assembly.
- Con x < 0, x8000.
- Si no, q = isqrt(1024x), más 1 si 4·1024·x > (2q+1)².
- Además se comprueba la cota (2q−1)² < 4096x < (2q+1)²; con q = 0, solo x = 0.
- La tolerancia es cero.

### Validación

`test_raiz_nonrestoring.py` tiene 24 pruebas (unos 20 segundos):
- **Oráculo:** valores conocidos y la cota en todo el dominio.
- **Grupos:** tamaño, reproducibilidad y contenido.
- **Estructura:** las estáticas coinciden con el ensamblado (LC-3: 53 instrucciones más
  `SQ_ERR`; nativa: 49); la nativa usa `SHR` y un solo `CMP`.
- **Todos los casos (1029 entradas distintas), ejecuciones A y B:**
  - resultado exacto y cota;
  - R1-R6 y R7;
  - igualdad de A y B;
  - LC-3 igual a nativa.
- **Un subconjunto de 197 casos:**
  - las 8 ventanas suman el total;
  - los accesos de cada bloque son los previstos;
  - la memoria: el negativo no escribe la pila, el positivo apila las 4 palabras.
- **En la CPU real, paso a paso:**
  - el lazo da 13 vueltas;
  - en cada vuelta, R, Q' y x desplazado coinciden con el método (los 26 bits del
    radicando);
  - la corrección final y el redondeo hacia arriba ocurren exactamente cuando deben.
- **Mutaciones que deben fallar:** `SAR` en lugar de `SHR`, truncar en lugar de redondear,
  R ≥ Q en lugar de R > Q y 12 vueltas.
- **El original g23:** se prueba solo si su carpeta está disponible.

**Mutaciones probadas aparte**, sobre 369 entradas (colección, bordes, frontera y 100
aleatorios):

| Mutación | LC-3 inválidas | Nativa inválidas |
|---|---:|---:|
| `SAR` en lugar de `SHR` | — | 312 |
| Truncar en lugar de redondear | 125 | 125 |
| R ≥ Q en lugar de R > Q | 13 | 13 |
| 12 vueltas | 366 | 366 |

### Resultados observados (ventana: la llamada a `SQRT_NR`, retorno incluido)

Ejecutados en el entorno de desarrollo, en modo normal (sin `--exhaustivo`). Hay 1051
ejecuciones por ISA (1029 entradas distintas):

- 949 entradas no negativas;
- 102 negativas: las 100 del grupo negativo, más x8000 y xFFFF de la colección documentada.

Fueron todas válidas en las dos ISA, con resultados idénticos.

| Métrica (949 entradas no negativas de los grupos normales) | LC-3 | Nativa |
|---|---:|---:|
| Instrucciones estáticas (parser) | 53 | 49 |
| Dinámicas: mín / máx | 249 / 284 | 184 / 206 |
| Dinámicas: total / media | 252713 / 266,3 | 184356 / 194,3 |
| BR ejecutados / tomados | 70545 / 49569 | 45871 / 31567 |
| Lecturas / escrituras de datos | 3796 / 3796 | 3796 / 3796 |

| Grupo | LC-3 media | Nativa media | Nativa − LC-3 |
|---|---:|---:|---:|
| Colección (12; incluye 2 negativos) | 216,3 | 159,0 | −26,5 % |
| Bordes (57) | 264,5 | 193,2 | −27,0 % |
| Raíces exactas (182) | 261,6 | 191,1 | −26,9 % |
| Frontera de redondeo (200) | 267,8 | 195,3 | −27,1 % |
| Aleatorios no negativos (500) | 267,8 | 195,2 | −27,1 % |
| Negativos (100) | 4 | 6 | +2 |

**Por bloque.** Las estáticas salen de las etiquetas; las dinámicas son la media sobre los
aleatorios no negativos.

| Bloque | Estáticas LC-3 / nativa | Dinámicas LC-3 / nativa |
|---|---|---|
| `SQ_ENT` | 2 / 2 | 2,00 / 2,00 |
| `SQ_P` | 5 / 5 | 5,00 / 5,00 |
| `SQ_INI` | 4 / 5 | 4,00 / 5,00 |
| `SQ_LAZO` | 23 / 17 | 241,80 / 169,23 |
| `SQ_CORR` | 5 / 5 | 3,46 / 3,46 |
| `SQ_RED` | 6 / 4 | 5,51 / 3,51 |
| `SQ_E` | 6 / 7 | 6,00 / 7,00 |
| `SQ_NEG` | 2 / 4 | 0 / 0 (con x < 0: 2 / 4) |

### Cómo leer la diferencia

**Fórmula exacta para x ≥ 0.** De contar los caminos del fuente sale:

LC-3 − nativa = 65 + popcount(x)

Se comprobó contra las mediciones de las 949 entradas no negativas, sin ninguna diferencia.

- **Por vuelta:** 5 instrucciones más en LC-3, más 1 por cada bit en 1 de x que se baja. En
  13 vueltas son 65 más popcount(x).
  - Bajar el par cuesta en LC-3 de 8 a 10 instrucciones con ramas, frente a 4 sin ramas en
    la nativa, que tiene `SHR` y `SHL`.
  - En la nativa la prueba del signo de R es gratis, por el `OR`.
  - La nativa recupera 1 de esas instrucciones porque repite el cálculo de 4Q en cada rama.
- **Fuera del lazo** se compensan:
  - el bloque de redondeo cuesta 2 menos en la nativa, pero eso no es íntegramente efecto de
    la ISA: 1 instrucción viene del `CMP` nativo frente a la secuencia de comparación de
    LC-3, y la otra de que LC-3 conserva la forma original del cálculo (`NOT`, `ADD #1`,
    `ADD`). La transformación con `NOT` que le ahorraría esa instrucción no estaba
    autorizada para ese bloque;
  - el contador (+1) y la restauración de R6 (+1) cuestan 2 más en la nativa.
- **Negativos:** 4 frente a 6, porque la nativa arma x8000 con 3 instrucciones en lugar de un
  `LD`.
- **Saltos:** LC-3 ejecuta un 54 % más de BR, por las ramas al bajar los bits.
- **Accesos a memoria:** iguales (4 escrituras y 4 lecturas de pila por llamada con x ≥ 0).
- Es el mismo algoritmo, así que casi toda la diferencia es de expresión. Aun así, son
  cantidades de instrucciones, no tiempo ni ciclos.

### Referencia: el original g23 (nivel 3, aparte)

El archivo original se enlaza tal cual desde la carpeta del benchmark (variable
`LC3_BENCHMARK_DIR`) con un driver que llama `LD R5` / `JSRR R5`, como indica su encabezado.
Se mide solo la llamada a `SQRT_NR`. **No es una tercera implementación equivalente** y no
entra en las medias ni en las comparaciones entre ISA.

- Estáticas: 57.
- En los 1051 casos dio el resultado del oráculo.
- Se verificó además que R1-R4 y R6 vuelven con su valor y que R5 conserva la dirección de
  `SQRT_NR` con la que se hizo la llamada.
- **No se verificó R7:** el driver termina en HALT, que en LC-3 sobrescribe R7.
- **Tampoco se verificó la memoria:** el original no pasa por la comprobación de memoria.

| Grupo | Original: mín / máx / media | LC-3 propia (E6): media |
|---|---|---:|
| Colección documentada | 4 / 313 / 244,5 | 216,3 |
| Bordes | 282 / 334 / 302,3 | 264,5 |
| Raíces exactas | 277 / 312 / 296,7 | 261,6 |
| Frontera de redondeo | 282 / 332 / 307,6 | 267,8 |
| Aleatorios no negativos | 287 / 327 / 307,5 | 267,8 |
| Negativos | 4 / 4 / 4 | 4 |

La diferencia con la LC-3 propia viene de las transformaciones D2: por vuelta, 4
instrucciones menos cuando R ≥ 0 y 2 menos cuando R < 0.

### Limitaciones

- El modo `--exhaustivo` no se ejecutó en el desarrollo; solo se probó la función con 40
  entradas. Las 32.768 entradas no negativas están comprobadas en un modelo Python, no en
  los simuladores.
- `test_raiz_nonrestoring.py` mide bloques y memoria sobre un subconjunto de 197 casos; el
  módulo lo hace con todos (alrededor de un minuto).
- Si `LC3_BENCHMARK_DIR` no apunta al benchmark, la referencia del original se omite y su
  prueba se saltea.
- Las banderas al volver no se comprueban.

## E7: FROMHEX, cadena hexadecimal a valor (nivel 1, LC-3 y nativa)

Archivos: `programas/lc3/fromhex.asm` y `programas/nativo/fromhex.asm` (rutina `FROMHEX`),
`fromhex.py` y `test_fromhex.py`.

La especificación es `FROMHEX` de `g27_fromhex.asm`, del benchmark original, que no se
modifica ni se copia. En el original solo la llama el menú de g27, con cadenas de un
carácter. Las dos rutinas son implementaciones propias con el mismo algoritmo. El original
se mide aparte, como referencia de nivel 3.

### Contrato y límites

- **Entrada:** R0 = dirección de la cadena, terminada en 0.
  - LC-3: **un carácter por palabra** (`.STRINGZ` de LC-3).
  - Nativa: **un carácter por byte** (`.STRINGZ` nativo).
- **Salida:** R0 = valor; R5 = banderas (bit 0 INVALID_INPUT, bit 1 OVERFLOW, bits 15..2 en
  0).
- **Válidos:** `0-9`, `a-f` y `A-F`. Cualquier otro carácter (espacio, signo, `x`, `\n`, …)
  es inválido.
- **Cadena vacía:** R0 = 0 y R5 = 1.
- **OVERFLOW:** se activa si se consumieron **más de 4 dígitos válidos**. Se decide por la
  cantidad de dígitos, no por el valor: `"00001"` da OVERFLOW.
- **Registros:** R1-R4 se preservan en una zona estática (no es reentrante); R6 y R7 no se
  usan.
- No usa pila, TRAP ni llamadas. Solo escribe la zona estática: R1-R4 y la dirección
  inicial.

| Propiedad | Tipo |
|---|---|
| R5 en todos los casos | **Contractual** (encabezado del original) |
| R0 en cadenas válidas de 1 a 4 dígitos | **Contractual** |
| R0 con INVALID u OVERFLOW (dígitos consumidos hasta el corte, mód 2¹⁶) | **Deducido** del código del original; no es una garantía documentada |
| Corte en el primer carácter inválido; OVERFLOW por cantidad de dígitos | Deducido del código |
| Preservación de R1-R4 | Deducida del código (los casos C5 del original no la comprobaban) |

**Dominio de la comparación:** caracteres ASCII que los dos ensambladores pueden escribir
en `.STRINGZ` (del 32 al 126, más `\t`, `\n` y `\r`). Los bytes de x80 a xFF quedan fuera:
en LC-3 son palabras positivas y `LDBL` los carga negativos (con extensión de signo). El
estado final es el mismo (INVALID y corte en ese carácter), pero las ramas que se recorren
son otras: en LC-3 "mayor que el límite superior" en las tres pruebas, en la nativa "menor
que el límite inferior". Por eso la cantidad de instrucciones difiere.

### Algoritmo (el del original, en las dos ISA)

1. Guardar R1-R4 y la **dirección inicial** (la usa la prueba de OVERFLOW). El puntero de
   recorrido se inicializa con `ADD R1,R0,#0`, en lugar de releerlo de memoria como hace el
   original (D5: 1 lectura menos, las mismas instrucciones). R0 = 0 y R5 = 0.
2. Si el primer carácter es 0: INVALID y fin.
3. **Bucle:**
   - R2 = 0 y c = carácter; si c = 0, salir.
   - Tres pruebas de rango **en secuencia y no excluyentes**, con constantes negativas:
     dígitos (R2 = −48), minúsculas (R2 = −97 + 10) y mayúsculas (R2 = −65 + 10).
   - Si R2 = 0: INVALID y salir.
   - Si no: R0 = R0·16 + c + R2 y avanzar un carácter.
4. Si puntero − (inicio + 4) > 0: OVERFLOW.
5. Restaurar R1-R4.

Se conservan expresamente las tres pruebas no excluyentes, las constantes −97 y −65 seguidas
de "+10" (D9) y la relectura de la dirección inicial para OVERFLOW. No hay tablas de
traducción ni otra clasificación.

### Diferencias de representación y de expresión

| Paso | LC-3 | Nativa | Origen |
|---|---|---|---|
| Leer el carácter | `LDR`; avanzar 1 palabra | `LDBL` (1 byte, con extensión de signo; actualiza NZP); avanzar 1 byte | Representación. Las dos hacen 1 lectura por carácter |
| Cargar cada constante | `LD` (1 instrucción) | `LEA Rk` + `LDW Rk,Rk,#0` (2), con el propio registro destino como base (D3) | ISA: no hay `LD` relativo al PC. Decisión: no usar un registro base permanente |
| Guardar R1-R4 y el inicio | 5 `ST` | `LEA R5` + 5 `STW`. R5 es salida, así que está libre al entrar; después se pone en 0 (D4) | ISA |
| Restaurar | 4 `LD` | `LEA R4` + 4 `LDW` (R4 se carga último). R5 y R7 no se tocan | ISA |
| "+10" en las letras | `ADD #10` | `ADD #7` + `ADD #3` | ISA: inmediato de 4 bits. Decisión D9: conservar la estructura del original |
| ×16 | 4 `ADD R0,R0,R0` | `SHL R0,R0,#4` | ISA |
| Activar una bandera | `NOT`, `AND #-2` / `#-3`, `NOT` | `OR R5,R5,#1` / `#2` | ISA |
| Prueba de OVERFLOW | `NOT`, `ADD #1`, `ADD` | `SUB` (resta de direcciones; **no** `CMP`, que compara con signo y fallaría si la cadena cruzara x8000) | ISA |

**Disposición.** Es la misma en las dos ISA: los datos (zona estática y 6 constantes) van
después del bloque de acumulación, que termina con `BRnzp` y nunca cae en ellos. Así todos
los `LEA` de la nativa entran en −128..127. Los offsets reales, decodificados del
ensamblado, van de −36 a +116; el más largo es el `LEA R5, FH_R1` del prólogo. Una prueba
los decodifica y comprueba alcances y destinos.

### Medición

Se usa la de E5 y E6, sin modificar E1:
- **Ejecución A:** `VentanaLlamada(FROMHEX)`; se observan R0-R6.
- **Ejecución B:** después de volver copia R7 a R1. Sus conteos dentro de la ventana deben
  ser idénticos a los de A.
- **Diez bloques** (`VentanaRangos`) que suman exactamente el total: `FH_P`, `FH_VACIA`,
  `FH_LEER`, `FH_DIG`, `FH_MIN`, `FH_MAY`, `FH_VAL`, `FH_ACUM`, `FH_DESB` y `FH_E`.
  - Los accesos esperados por bloque se calculan desde los caracteres: 1 lectura por vuelta
    en `FH_LEER`; 1, 2 o 3 lecturas de constantes por prueba de rango; 5 escrituras en el
    prólogo; 4 lecturas en el epílogo.
- **Memoria, fuera de la medición:**
  - la cadena y el resto de la imagen no cambian;
  - la zona estática termina con R1-R4 y la dirección inicial;
  - no hay escrituras fuera de la imagen.
- Se cuentan las operaciones de lectura y escritura de datos; no los bytes ni el fetch.

### Casos (800 ejecuciones por ISA, 590 cadenas distintas)

| Grupo | Casos | Contenido |
|---|---:|---|
| Colección | 20 | Los 4 casos C5 (`"1F"`, `"a"`, `"1G"`, `"12345"`); `"0"` a `"9"`; `"FFFF"`, `"ffff"`, `"0000"`, `"7FFF"`, `"8000"`, `"AbCd"` |
| Un carácter | 35 | Los 22 válidos; los vecinos de los 6 límites (`/`, `:`, `@`, `G`, el acento grave y `g`); espacio, `x`, `+`, `-`, `\n`, `~`, `!` |
| Válidas de 1 a 4 dígitos | 200 | 50 por longitud, con mayúsculas y minúsculas mezcladas (semilla 20271) |
| Vacía | 1 | `""` |
| Inválidos | 18 | Un inválido en cada posición de 1 a 6 (`"1aB2c"[:k] + "G"`); `"0x1F"`, `" 1F"`, `"1F "`, `"-1"`, `"+1"`, `"1F\n"`, `"1F\r"`, `"\t1"`, `"1.5"`, `"1,5"`, `"G1"`, `"zz"` |
| Desborde | 26 | `"00001"`, `"12345G"`, `"FFFFF"`, `"123456789"`, `"abcdef"`, `"000000000"` y 5 por longitud de 5 a 8 (semilla 20272) |
| Aleatorias | 500 | Semilla 2026: longitud de 0 a 6, 80 % de caracteres hexadecimales. **Hay 382 cadenas distintas**, porque las cortas se repiten |

En las 800 ejecuciones, R0 es contractual en 395 y deducido en 405.

**Oráculo:** enteros de Python, sin reproducir las instrucciones.
- Vacía → (0, 1).
- Si no: por cada carácter hexadecimal, valor = (16·valor + dígito) mód 2¹⁶; al primer
  inválido, INVALID y corte.
- OVERFLOW si se consumieron más de 4 dígitos.

### Validación

`test_fromhex.py` tiene 24 pruebas (unos 15 segundos):
- **Oráculo:** casos C5, semántica de errores y dominio.
- **Grupos:** tamaño, reproducibilidad y cobertura exigida.
- **Estructura:**
  - estáticas iguales al ensamblado (LC-3: 68 instrucciones más 11 palabras de datos;
    nativa: 71 instrucciones, 142 bytes, más 22 de datos);
  - bloques contiguos;
  - offsets reales de los 12 `LEA` nativos, de `LD`/`ST` en LC-3 y de `LDW`/`STW`/`LDBL`/
    `LDR`;
  - instrucciones usadas: sin `CMP`, TRAP, llamadas ni R6.
- **Todas las cadenas distintas (590), ejecuciones A y B:**
  - lo **contractual**;
  - lo **deducido**, por separado;
  - R1-R4, R6 y R7;
  - igualdad de A y B;
  - LC-3 igual a nativa.
- **Un subconjunto de 132 cadenas:**
  - los 10 bloques suman el total;
  - los accesos de cada bloque son los previstos;
  - la memoria;
  - la cadena vacía: 5 lecturas (1 carácter más 4 de restauración) y ningún bloque del
    bucle.
- **Mutaciones que deben fallar:** umbral de OVERFLOW 3 en las dos ISA, `SHL #3`, "+9" en
  las minúsculas y `LDW` en lugar de `LDBL`.
- **El original g27:** se prueba solo si su carpeta está disponible.

**Mutaciones probadas aparte**, sobre 96 cadenas:

| Mutación | Inválidas |
|---|---:|
| Umbral de OVERFLOW 3 (LC-3 y nativa) | 7 y 7 |
| `SHL #3` (nativa) | 48 |
| "+9" en minúsculas (nativa) | 31 |
| `LDW` en lugar de `LDBL` (nativa) | 76 |

### Resultados observados (modo normal; ventana: la llamada a `FROMHEX`, retorno incluido)

Ejecutados en el entorno de desarrollo. Las 800 ejecuciones fueron válidas en las dos ISA,
con R0 y R5 idénticos.

| Métrica (800 ejecuciones) | LC-3 | Nativa |
|---|---:|---:|
| Instrucciones estáticas (parser) | 68 | 71 |
| Dinámicas: mín / máx | 19 / 271 | 19 / 302 |
| Dinámicas: total / media | 71029 / 88,8 | 77675 / 97,1 |
| BR ejecutados / tomados | 16660 / 9400 | 16660 / 9400 |
| Lecturas / escrituras de datos | 17645 / 4000 | 17645 / 4000 |

| Grupo | LC-3 media | Nativa media | Nativa − LC-3 |
|---|---:|---:|---:|
| Colección (20) | 85,5 | 93,0 | +8,6 % |
| Un carácter (35) | 49,1 | 53,0 | +8,0 % |
| Válidas de 1 a 4 dígitos (200) | 96,5 | 105,9 | +9,8 % |
| Vacía (1) | 19 | 19 | 0 |
| Inválidos (18) | 80,4 | 87,6 | +8,9 % |
| Desborde (26) | 213,5 | 233,2 | +9,2 % |
| Aleatorias (500) | 82,6 | 90,2 | +9,3 % |

**Por bloque.** Las estáticas salen de las etiquetas; las dinámicas son la media sobre las
500 aleatorias.

| Bloque | Estáticas LC-3 / nativa | Dinámicas LC-3 / nativa |
|---|---|---|
| `FH_P` | 8 / 9 | 8,00 / 9,00 |
| `FH_VACIA` | 6 / 4 | 2,70 / 2,35 |
| `FH_LEER` | 3 / 3 | 7,68 / 7,68 |
| `FH_DIG` | 7 / 10 | 13,48 / 18,49 |
| `FH_MIN` | 8 / 12 | 9,34 / 13,09 |
| `FH_MAY` | 8 / 12 | 11,16 / 15,52 |
| `FH_VAL` | 6 / 4 | 6,08 / 5,21 |
| `FH_ACUM` | 8 / 5 | 13,87 / 8,67 |
| `FH_DESB` | 9 / 6 | 5,25 / 4,23 |
| `FH_E` | 5 / 6 | 5,00 / 6,00 |

### Cómo leer la diferencia

**Fórmula exacta.** De contar los caminos de cada bloque sale:

nativa − LC-3 = [cadena no vacía] · (1 − 2·[OVERFLOW]) + Σ por dígito consumido (+2 si es
`0-9`, +4 si es `A-F`, +5 si es `a-f`) + (para el carácter inválido, si lo hay: +1 o +2 por
cada una de las tres pruebas, según quede por debajo o por encima del rango, − 2)

Se comprobó contra las mediciones de los 800 casos, sin ninguna diferencia.

- **Lo que suma en la nativa:**
  - cada lectura de constante cuesta 1 instrucción más (`LEA` + `LDW` frente a `LD`);
  - cada "+10" cuesta 1 más (inmediato de 4 bits);
  - el prólogo y el epílogo cuestan 1 más cada uno (`LEA` de la base).
- **Lo que ahorra la nativa:**
  - `SHL #4` (−3 por dígito);
  - `OR` para las banderas (−2 cada una);
  - `SUB` en la prueba de OVERFLOW.
- **Balance:** un dígito cuesta +2 en la nativa (+3 por constantes, +1 y +1 por las otras
  dos pruebas, −3 por `SHL`); una mayúscula +4; una minúscula +5.
- **Saltos y accesos a memoria:** idénticos en las dos ISA, porque la estructura de control
  y las lecturas son las mismas.
- **Atribución:** no todo es efecto de la ISA. La falta de `LD` relativo al PC y el
  inmediato de 4 bits son de la ISA. **No** usar un registro base permanente para las
  constantes (D3) y conservar "constante + 10" (D9) son decisiones de esta comparación,
  tomadas para mantener el mismo algoritmo y la misma estructura que el original. Con otra
  decisión sobre las constantes, el resultado podría invertirse.
- Son cantidades de instrucciones, no tiempo ni ciclos.

### Modo exhaustivo

```
python3 -B -m benchmark_comparativo.fromhex --exhaustivo
```

Prueba las 65536 cadenas de `"0000"` a `"FFFF"` (mayúsculas) en las dos ISA (ejecución A)
contra el oráculo, e informa cuántas comprobó, cuántas fueron válidas y la media de
instrucciones. Está desactivado por defecto y las pruebas no lo usan. **No se ejecutó
completo en el desarrollo:** solo se probó con 40 cadenas, tanto la función como la tabla
del informe.

### Referencia: el original g27 (nivel 3, aparte)

Se enlaza tal cual desde `LC3_BENCHMARK_DIR` (por defecto
`/home/gregor/Escritorio/benchmark_actual`) y se llama con `LD R4` / `JSRR R4`, como en sus
casos C5. Se mide solo la llamada a `FROMHEX`. **No es una tercera implementación
equivalente** y no entra en las medias ni en las comparaciones entre ISA.

- Estáticas: 68.
- En los 800 casos dio el resultado del oráculo, incluido lo deducido.
- Se comprobaron R1-R3 y R6, y que R4 vuelve con la dirección de `FROMHEX`. **No se
  verificaron R7** (HALT lo sobrescribe) **ni la memoria.**
- Observado: en los 800 casos ejecutó **exactamente** las mismas instrucciones que la LC-3
  propia, porque D5 cambia una lectura de memoria por una copia entre registros. Es una
  propiedad observada en estas entradas.

### Limitaciones

- La comparación depende de D3 (constantes con `LEA` + `LDW` en cada uso). Es la decisión
  que más pesa en el resultado.
- R0 con INVALID u OVERFLOW, el corte en el primer inválido y OVERFLOW por cantidad de
  dígitos son comportamiento deducido del código del original, no documentado.
- Los bytes de x80 a xFF y los caracteres de control que `.STRINGZ` no puede escribir
  quedan fuera del dominio.
- `--exhaustivo` no se ejecutó completo.
- Si `LC3_BENCHMARK_DIR` no apunta al benchmark, la referencia se omite y su prueba se
  saltea.
- Las banderas NZP al volver no se comprueban.

## E8: SUMOVER, suma de 16 bits con acarreo (nivel 1, LC-3 y nativa)

Archivos: `programas/lc3/sumover.asm` y `programas/nativo/sumover.asm` (rutina `SUMOVER`),
`sumover.py` y `test_sumover.py`.

La especificación es `SUMOVER` de `g27_sumover.asm`, del benchmark original, que no se
modifica ni se copia. La usan `g27_todec` y `g27_fromdec`: 4 llamadas, siempre con acarreo
de entrada 0, para sumar las palabras bajas de números de 32 bits. Las dos rutinas son
implementaciones propias **fieles** al algoritmo y a la estructura de ramas del original,
incluidas sus redundancias. El original se mide aparte, como referencia de nivel 3.

### Contrato

- **Entrada:** R0 = A, R1 = B (palabras de 16 bits) y R2 = acarreo de entrada, 0 o 1. Otros
  valores quedan fuera del dominio y no se prueban.
- **Salida:** R0 = (A + B + cin) mód 65536 y R2 = acarreo de salida **sin signo** (0 o 1).
- **No hay salida de desbordamiento con signo.** El oráculo lo calcula solo para clasificar
  casos.
- **Registros:** R1, R3, R4 y R5 se preservan; R6 vuelve igual; R7 al salir contiene la
  dirección de retorno. Las banderas NZP no forman parte del contrato.
- **LC-3:** guarda R1, R3 y R4 en una zona estática (`SO_R1`, `SO_R3`, `SO_R4`), como el
  original. No usa la pila y **no es reentrante**.
- **Nativa:** guarda R1, R3 y R4 en un marco de **6 bytes de pila**, [R6−6, R6−1], y restaura
  R6 exactamente.
  - **Precondición:** R6 apunta a una pila válida con al menos 6 bytes libres debajo.
  - No escribe ningún dato estático; las constantes x7FFF y x8000 solo se leen.
  - Por eso **puede ser reentrante** si cada invocación usa una pila propia y válida.

**Desvío respecto de la autorización inicial, resuelto antes de implementar.** La
autorización decía "guardar R3, R4 y R5" en la nativa. Pero la estructura fiel enmascara B
dentro del propio R1, como el original (`AND R1,R1,R4`), y nunca usa R5. Por eso se guardan
**R1, R3 y R4**, igual que en LC-3. Se consultó y se aprobó antes de escribir código.

### Algoritmo (el del original, en las dos ISA)

Sea a = 2¹⁵·a₁₅ + a′ y b = 2¹⁵·b₁₅ + b′, con a′, b′ < 2¹⁵:

1. k = a₁₅ + b₁₅ (se cuentan con ramas).
2. Se enmascaran a y b con x7FFF y se calcula T = cin + a′ + b′.
3. c15 = bit 15 de T; k = k + c15.
4. R0 = (T & x7FFF) + (x8000 si k es impar).
5. R2 = bit 1 de k (k ≤ 3).

**Demostración.**
- T ≤ 1 + 2·32767 = 65535, así que cabe en 16 bits sin signo y no hay desborde intermedio.
- A + B + cin = 2¹⁵·k + (T mód 2¹⁵), con T mód 2¹⁵ < 2¹⁵.
- Por lo tanto, la suma mód 2¹⁶ es 2¹⁵·(k mód 2) + (T mód 2¹⁵), y el acarreo es ⌊k/2⌋, que
  es el bit 1 de k.

**Acarreo y desborde con signo no son lo mismo.** V = c15 ⊕ C. Por ejemplo, x7FFF + 1 da
C = 0 y V = 1; xFFFF + 1 da C = 1 y V = 0. `SUMOVER` solo devuelve C.

No se usa la regla de acarreo bit a bit, ni desplazamientos, ni ninguna otra fórmula
(alternativa F, D3).

### Diferencias entre LC-3 y nativa (todas impuestas por la ISA)

| Paso | LC-3 | Nativa |
|---|---|---|
| Guardar R1, R3 y R4 | 3 `ST` a una zona estática | `ADD R6,#-6` y 3 `STW` (offsets 0, 2, 4). Al entrar no hay registro libre para usar como base de una zona estática (R0-R2 son entradas, R3-R5 se preservan, R6 es la pila, R7 el retorno) y no existe `ST` relativo al PC |
| Restaurar | 3 `LD` | 3 `LDW` y `ADD R6,#6` |
| Constantes x7FFF y x8000 | `LD` | `LEA` + `LDW` (no hay `LD` relativo al PC) |
| Todo lo demás | `ADD`, `AND` y `BR` | Las **mismas** instrucciones, en el mismo orden y con las mismas ramas, incluidas las redundancias del original (la prueba `ADD R3,R3,#0` y el guardado de R1) |

No hay ninguna diferencia algorítmica.

### Medición

Se usa la de E5 a E7, sin modificar E1:
- **Ejecución A:** `VentanaLlamada(SUMOVER)`; se observan R0-R6.
- **Ejecución B:** después de volver copia R7 a R1. Debe contar lo mismo que A dentro de la
  ventana.
- **Seis bloques**, que suman exactamente el total:

| Bloque | Contenido | Accesos (lect./escr.) |
|---|---|---|
| `SO_P` | Guardado | 0/3 |
| `SO_MSB` | Inicialización y bits 15 de A y B | 0/0 |
| `SO_SUMA` | Máscara, suma de 15 bits y c15 | 1/0 (x7FFF) |
| `SO_RES` | Composición del resultado | 1/0 solo si k es impar (x8000) |
| `SO_C` | Acarreo de salida | 0/0 |
| `SO_E` | Restauración y retorno | 3/0 |

- **Memoria, fuera de la medición:**
  - LC-3 solo cambia `SO_R1`, `SO_R3` y `SO_R4` (con B, R3 y R4) y no escribe fuera de la
    imagen;
  - la nativa no cambia la imagen y solo escribe los 6 bytes del marco, con B, R3 y R4.

### Casos (1013 por ISA; 971 distintos)

| Grupo | Casos | Contenido |
|---|---:|---|
| Colección | 13 | Los 4 C5. 6 sumas como las de los llamadores (cin = 0, palabras bajas de ±1.000.000.000). Los exigidos: x7FFF + 1 (C = 0, V = 1), xFFFF + 1 (C = 1, V = 0), x8000 + x8000 (C = 1) y xFFFF + xFFFF + 1 (xFFFF, C = 1) |
| Bordes | 200 | {0, 1, x4000, x7FFE, x7FFF, x8000, x8001, xC000, xFFFE, xFFFF}² × cin {0, 1} |
| Clases | 200 | 50 por clase: sin C ni V, solo C, solo V, C y V (semilla 20281) |
| Iguales y opuestos | 100 | a + a y a + (−a), con cin 0 y 1, para 25 valores (semilla 20282) |
| Aleatorios | 500 | (A, B, cin) uniformes, semilla 2026 |

**Oráculo:** s = a + b + cin; resultado = s & xFFFF; acarreo = s >> 16. Es independiente
del conteo de bits 15. No se hizo una comprobación exhaustiva de las 2³³ combinaciones (D7):
la corrección general la da la demostración.

### Validación

`test_sumover.py` tiene 22 pruebas (unos 12 segundos):
- **Oráculo:** casos C5; los 4 casos exigidos (acarreo frente a desborde con signo); el
  dominio del acarreo de entrada (2, 3, −1 y xFFFF se rechazan); y la descomposición del
  algoritmo, sin desborde intermedio.
- **Grupos:** tamaño, reproducibilidad y cobertura (incluido el resultado 0).
- **Estructura:**
  - estáticas iguales al ensamblado (LC-3: 34 instrucciones más 5 palabras; nativa: 38
    instrucciones más 4 bytes);
  - bloques contiguos;
  - offsets de `LEA`, `LD`/`ST` y `LDW`/`STW`;
  - **misma estructura de ramas:** los mismos `BR` y `AND`, y los `ADD` de LC-3 más los 2
    del marco; sin desplazamientos, `OR`, `XOR`, `CMP` ni `SUB`.
- **Todos los casos distintos (971), ejecuciones A y B:**
  - resultado y acarreo;
  - R1, R3, R4, R5 y R6;
  - una sola llamada y R7;
  - igualdad de A y B;
  - LC-3 igual a nativa;
  - y la diferencia exacta de instrucciones (abajo).
- **Un subconjunto de 154 casos:** los 6 bloques suman el total, los accesos de cada bloque
  y la memoria.
- **Mutaciones que deben fallar:** no contar c15, tomar el acarreo del bit 0 de k y un
  offset de pila equivocado.
- **El original g27:** se prueba solo si su carpeta está disponible.

**Mutaciones probadas aparte**, sobre 407 casos (colección, bordes y clases):

| Mutación | LC-3 inválidas | Nativa inválidas |
|---|---:|---:|
| Sin contar c15 | 207 | 207 |
| Acarreo = bit 0 de k | 317 | 317 |
| `LDW R3,R6,#4` en lugar de `#2` | — | 407 |

### Resultados observados (ventana: la llamada a `SUMOVER`, retorno incluido)

Ejecutados en el entorno de desarrollo. Las 1013 ejecuciones fueron válidas en las dos ISA,
con R0 y R2 idénticos.

| Métrica (1013 ejecuciones) | LC-3 | Nativa |
|---|---:|---:|
| Instrucciones estáticas (parser) | 34 | 38 |
| Dinámicas: mín / máx | 26 / 33 | 29 / 37 |
| Dinámicas: total / media | 29879 / 29,50 | 33381 / 32,95 |
| BR ejecutados / tomados | 5603 / 3063 | 5603 / 3063 |
| Lecturas / escrituras de datos | 4515 / 3039 | 4515 / 3039 |

| Grupo | LC-3 media | Nativa media | Nativa − LC-3 |
|---|---:|---:|---:|
| Colección (13) | 29,62 | 33,00 | +11,4 % |
| Bordes (200) | 29,54 | 33,04 | +11,8 % |
| Clases (200) | 29,61 | 33,14 | +11,9 % |
| Iguales y opuestos (100) | 29,34 | 32,52 | +10,8 % |
| Aleatorios (500) | 29,46 | 32,93 | +11,8 % |

| Clase, en todos los grupos | Casos | LC-3 media | Nativa media |
|---|---:|---:|---:|
| Sin C ni V | 327 | 27,79 | 31,39 |
| Solo C | 380 | 30,95 | 34,26 |
| Solo V | 148 | 29,00 | 33,00 |
| C y V | 158 | 30,00 | 33,00 |

**Por bloque.** Las estáticas salen de las etiquetas; las dinámicas son la media sobre los
500 aleatorios.

| Bloque | Estáticas LC-3 / nativa | Dinámicas LC-3 / nativa |
|---|---|---|
| `SO_P` | 3 / 4 | 3,00 / 4,00 |
| `SO_MSB` | 9 / 9 | 7,99 / 7,99 |
| `SO_SUMA` | 7 / 8 | 6,51 / 7,51 |
| `SO_RES` | 5 / 6 | 3,93 / 4,40 |
| `SO_C` | 6 / 6 | 4,03 / 4,03 |
| `SO_E` | 4 / 5 | 4,00 / 5,00 |

### Cómo leer la diferencia

**Fórmula exacta**, comprobada en las 971 entradas distintas:

nativa − LC-3 = 3 + [k impar]

- +1 por reservar el marco de pila;
- +1 por liberarlo;
- +1 por el `LEA` de x7FFF;
- +1 más por el `LEA` de x8000, cuando se carga.

**Atribución.** Todo el excedente proviene de dos ausencias de la ISA nativa: no hay `LD`/`ST`
relativos al PC, así que hacen falta `LEA` y un marco de pila. Los saltos y los accesos a
memoria son idénticos, y el resto del código es el mismo. Aun así, que la nativa no aproveche
desplazamientos sin ramas es una **decisión de esta comparación** (alternativa F), no una
limitación de la ISA: con la alternativa idiomática el resultado se invertiría. Son cantidades
de instrucciones, no tiempo ni ciclos.

### Estimaciones del diseño frente a lo medido

- LC-3: estimado de 26 a 33 dinámicas; medido de 26 a 33.
- Nativa (F): estimado LC-3 + 3 o + 4; medido exactamente 3 + [k impar] en todos los casos.

### Referencia: el original g27 (nivel 3, aparte)

Se enlaza tal cual desde `LC3_BENCHMARK_DIR` y se llama con `LD R5` / `JSRR R5`, como en C5.
**No es una tercera implementación equivalente** y no entra en medias ni comparaciones.

- Estáticas: 34. Las 1013 ejecuciones coinciden con el oráculo.
- Se comprobaron R1, R3, R4 y R6, y que R5 conserva la dirección de `SUMOVER`. **No se
  verificaron R7 ni la memoria.**
- Observado: ejecuta exactamente las mismas instrucciones que la LC-3 propia en todos los
  casos, porque esta reproduce su estructura sin cambios.

### Limitaciones

- La nativa usa la pila (con su precondición sobre R6) y LC-3 una zona estática: el contrato
  de memoria difiere por imposición de la ISA.
- El acarreo de entrada 1 no lo usan los llamadores reales; lo respaldan el comentario del
  original y sus casos C5.
- El acarreo de entrada fuera de {0, 1} no se prueba.
- No se comprobaron las 2³³ combinaciones (D7).
- Las banderas NZP al volver no se comprueban.
- La referencia del original depende de `LC3_BENCHMARK_DIR`.

## E9: multiplicador de Booth Q7.8 (nivel 1, LC-3 y nativa)

Archivos: `programas/lc3/booth.asm` y `programas/nativo/booth.asm` (rutina `MULT_BOOTH`),
`booth.py` y `test_booth.py`.

La especificación es `MULT_BOOTH` de `g18_booth.asm`, del benchmark original, que no se
modifica ni se enlaza desde las versiones propias. Es Booth de base 2, 16 × 16 → 32 bits, con
el resultado reducido a Q7.8. La versión LC-3 es **fiel** al original: el mismo algoritmo, las
mismas ramas, el mismo marco de pila y las mismas subrutinas `SHR1`/`ASR1`. La nativa usa el
mismo algoritmo con las primitivas de su ISA. El original se mide aparte, como referencia de
nivel 3.

### Contrato

| Cláusula | Origen |
|---|---|
| Entrada: R0 = X, R1 = Y, Q7.8 con signo; cualquier par es válido | Documentada en el encabezado de `g18` |
| Salida: R0 = P[23:8] | Documentada |
| R0 = ⌊s(X)·s(Y) / 256⌋ mód 65536 | Deducida: \|P\| ≤ 2³⁰ cabe en 32 bits en complemento a dos, y sus bits 23..8 son ⌊P/256⌋ mód 2¹⁶ |
| R0 es la **única salida del contrato**; con desbordamiento el valor da la vuelta | Decisión de E9 |
| R1-R5 se preservan; R6 vuelve con su valor | Documentada |
| R7 al volver contiene la dirección de retorno | LC-3: documentado que se apila y se restaura; que sea la dirección de retorno se deduce. Nativa: R7 no se escribe |
| PH, PL, RES y OVFV son datos de **diagnóstico** (fuera del contrato, pero se verifican) | Documentada |
| OVFV = 1 ⇔ ⌊P/256⌋ ∉ [−32768, 32767] | El original documenta "PH fuera de [−128, 127]"; la equivalencia se deduce y la prueba la comprueba con la fórmula del código |
| Banderas NZP al volver: fuera del contrato | Decisión de E9 (el original sí documenta "CC = signo de RES") |
| Memoria escrita: solo el marco y los datos del módulo; **no es reentrante** | Deducida del código |

- **LC-3:** marco de **7 palabras**, [R6−7, R6−1]: R1-R5, R7 y el contador. Datos estáticos:
  PH, PL, RES, OVFV, MCAND, MNEG, QM1 y Q0SAVE.
- **Nativa:** marco de **dos niveles y 18 bytes**, [R6−18, R6−1]. Datos estáticos: solo PH,
  PL, RES y OVFV.
- **Precondición:** R6 apunta a una pila con al menos 7 palabras (LC-3) o 18 bytes (nativa)
  libres debajo.

**Marco nativo.** `OFFSET5` llega a −16..15 bytes: con una sola base no se alcanzan las 9
palabras (R1-R5 más 4 variables). S es R6 al entrar.

| Nivel | R6 | Offset | Dirección | Contenido |
|---|---|---|---|---|
| 2 | S−18 | `#0` | S−18 | MCAND |
| 2 | S−18 | `#2` | S−16 | MNEG |
| 2 | S−18 | `#4` | S−14 | QM1 |
| 2 | S−18 | `#6` | S−12 | Q0SAVE |
| 1 | S−10 | `#0` | S−10 | R1 |
| 1 | S−10 | `#2` | S−8 | R2 (contador durante la rutina) |
| 1 | S−10 | `#4` | S−6 | R3 |
| 1 | S−10 | `#6` | S−4 | R4 |
| 1 | S−10 | `#8` | S−2 | R5 |

- Prólogo: `ADD R6,#-8`, `ADD R6,#-2`, `STW` R1..R5, `ADD R6,#-8`.
- Epílogo: `ADD R6,#7`, `ADD R6,#1`, `LDW` R1..R5, `ADD R6,#7`, `ADD R6,#3`, `JMP R7`.
- −18 / +18, con un único camino de salida: R6 vuelve a S. No hay superposiciones: son 9
  palabras distintas y contiguas.

### Algoritmo (el del original, en las dos ISA)

A:Q:Q₋₁ (16 + 16 + 1 bits), M = X, MNEG = NOT(M) + 1. Dieciséis vueltas:

1. d = Q₋₁ − Q[0]: si d = +1, A' = A + M; si d = −1, A' = A + MNEG; si no, A' = A.
2. {A:Q} se desplaza un bit a la derecha: Q = {A'[0], Q[15:1]} y A = {E, A'[15:1]}.
3. **E es la extensión del acumulador de 17 bits:** E = 1 si A' < 0 **y A' ≠ x8000**. A' =
   x8000 solo aparece cuando la suma desbordó (el valor real es +32768), así que E = 0. Un
   desplazamiento aritmético simple (`SAR`) daría E = 1 y fallaría, por ejemplo, en
   (x8000, x0001).

Después: PH:PL = A:Q (el producto exacto de 32 bits), RES = P[23:8] y
OVF = ((PH + x0080) AND xFF00) ≠ 0.

Antes de implementar se comprobó un modelo en C del algoritmo contra los **2³² pares**: el
producto de 32 bits, RES y OVFV coinciden siempre con la aritmética exacta. Es un modelo, no
el código ensamblado; el código se valida con los casos de abajo.

### Diferencias entre LC-3 y nativa (primitivas idiomáticas)

| Paso | LC-3 (fiel al original) | Nativa |
|---|---|---|
| Desplazar Q un bit con relleno a0 | `JSR SHR1`: bucle de 15 vueltas con centinela (unas 97-113 instrucciones) | `AND`, `SHL #15`, `SHR #1`, `OR` |
| Desplazar A con relleno E | Mismas ramas `ECERO`/`ECUNO`, `JSR SHR1` | Mismas ramas `ECERO`/`ECUNO`; `SHR #1` y el bit 15 de R3 (`SHR #15`, `SHL #15`, `OR`) |
| d = Q₋₁ − q0 | `NOT`, `ADD`, `LD`, `ADD` | `LDW`, `SUB` |
| Conversión P >>a 8 | 8 vueltas de `SHR1` + `ASR1` | `SHL #8`, `SHR #8`, `OR`: desplazamiento directo (**primitiva idiomática, decisión 4**) |
| OVF | `LD` x0080 y xFF00, `AND` | x0080 armado con `SHL #7`; "AND xFF00 ≠ 0" como "SHR #8 ≠ 0" |
| Contador | En el marco (R6+6), porque R6 es la pila | R2, guardado y restaurado |
| M, MNEG, Q₋₁, q0 | Zona estática (`ST`/`LD`) | Marco de pila (no hay `ST` relativo al PC) |
| Diagnósticos | `ST` | `LEA` + `STW` |

La nativa no usa `SAR` ni `JSR`.

### Medición

La misma de E5 a E8, sin modificar E1:
- **Ejecución A:** `VentanaLlamada(MULT_BOOTH)`, que incluye las `JSR` internas de LC-3; se
  observan R0-R6.
- **Ejecución B:** después de volver copia R7 a R1. Debe contar lo mismo que A dentro de la
  ventana.
- **Bloques** (`VentanaRangos`), que suman exactamente el total. Cada bloque se compara con su
  fórmula de costo: instrucciones, lecturas y escrituras.

| Bloque | Contenido |
|---|---|
| `BT_P` | Marco y guardado |
| `BT_INI` | M, MNEG, Q, A, Q₋₁ y contador |
| `BT_LAZO` | 16 vueltas (en LC-3, sin el cuerpo de `SHR1`; las `JSR` cuentan aquí) |
| `BT_CONV` | PH, PL y RES (LC-3: 8 vueltas) |
| `BT_OVF` | OVFV |
| `BT_E` | Restauración y retorno |
| `BT_SHR` | Solo LC-3: `SHR1`/`ASR1`, el desplazamiento emulado |

- **Memoria, fuera de la medición:**
  - antes de ejecutar se escribe el centinela x5A5A en PH, PL, RES y OVFV;
  - se registran **todas** las escrituras a memoria. El conjunto debe ser exactamente el marco
    más los datos del módulo, con los valores finales esperados: registros guardados, R7 y
    contador en LC-3, M, −M y Q₋₁ = q0 = Y[15], y los cuatro diagnósticos.
  - La nativa no hace escrituras de byte.

### Casos: 150 únicos por ISA

| Grupo | Casos | Contenido |
|---|---:|---|
| Bordes | 100 | {0, 1, xFFFF, x0100, xFF00, x7FFF, x8000, x8001, x4000, xC000}². Incluye los C5 (xFF00, x0100) y (x4000, x4000), y (x8000, x0001) |
| Generales | 40 | C5 (x0DD4, xF8C3) y (x0D44, xF8C3); especiales (x8000, x73C2), (x8000, xD804) y (x8000, xFC0B); 35 de `random.Random(2026)` |
| Sin desbordamiento | 10 | C5 (x0200, x0300) y 9 con OVFV = 0, del mismo generador |

No hay duplicados entre grupos. Hay 61 casos con OVFV = 1 y 89 con OVFV = 0.

**Oráculo** (solo `//` y `%` de Python, sin desplazar enteros negativos):
- P = s(X)·s(Y)
- R0 = RES = (P // 256) % 65536
- P32 = P % 2³²; PH = P32 // 65536; PL = P32 % 65536
- OVFV = 0 si −32768 ≤ P // 256 ≤ 32767; si no, 1

### Validación

`test_booth.py` tiene 24 pruebas (102,6 s en el entorno de desarrollo). Las mediciones de los
150 casos se calculan una vez y las comparten todas las pruebas (`booth.medir_todos`).
- **Oráculo:**
  - C5 contra `benchmark_lc3.casos_c5.booth_res`;
  - redondeo hacia −∞, por ejemplo (xFFFF, x0001) → xFFFF;
  - x8000 × x8000 y x8000 × x0001;
  - coherencia de PH/PL/OVFV con la fórmula del original;
  - el modelo del algoritmo igual al oráculo en los 150 casos y 3000 aleatorios.
- **Casos:** 100 + 40 + 10 = 150 únicos, reproducibles con la semilla 2026; cobertura de C5,
  de los especiales, de OVFV 0 y 1 y de las tres clases de A' (≥ 0, < 0, x8000).
- **Estructura:**
  - estáticas iguales al ensamblado (LC-3: 104 instrucciones más 11 palabras; nativa: 73
    instrucciones más 8 bytes);
  - bloques contiguos;
  - offsets del marco (LC-3: `LDR`/`STR` 0..6; nativa: `LDW`/`STW` 0..8 con base R6, y
    0..6 con base R1 para los diagnósticos);
  - la secuencia `ADD R6` −8, −2, −8, +7, +1, +7, +3;
  - la nativa sin `SAR` ni `JSR`; LC-3 con 4 `JSR` a `SHR1`/`ASR1`.
- **Los 150 casos, en las dos ISA:**
  - R0 contra el oráculo, y los cuatro diagnósticos;
  - R1-R6;
  - una sola llamada y R7 = dirección de retorno;
  - A = B;
  - la suma de los bloques igual al total;
  - cada bloque y el total iguales a la fórmula;
  - las direcciones escritas y el marco.
- **Mutaciones**, aplicadas en memoria sobre los 100 bordes. Se evalúan **solo por la salida
  contractual R0**: cada una debe invalidar **exactamente** los bordes en los que el modelo
  predice un R0 distinto del oráculo. Los diagnósticos PH, PL, RES y OVFV **no intervienen**
  en el criterio de las mutaciones (esas corridas no verifican memoria):

| Mutación | Cambio | Bordes inválidos LC-3 / nativa (predichos) |
|---|---|---|
| Excepción E | `BRnp BT_ECUNO` → `BRnzp` (A' = x8000 da E = 1) | 4 / 4 (4): (x8000, x0001), (x8000, xFFFF), (x8000, x7FFF), (x8000, x8001) |
| Ocho vueltas de conversión | LC-3: contador −8 → −7. Nativa: `SHL #8` → `#9` y `SHR #8` → `#7` | 68 / 68 (68) |
| Complemento a dos de MNEG | Sin el `ADD R1,R1,#1` | 81 / 81 (81) |

  La mutación de E aprobada en el diseño decía "eliminar `ADD R1,R4,R4` / `BRnp`". Eso haría
  E = 0 para **todo** A' negativo, que es otra mutación. Se usó `BRnzp`, que modela
  exactamente "A' = x8000 da E = 1".

  En consecuencia, la mutación E invalida 4 bordes **por R0**, aunque también altera los
  diagnósticos en otros casos: en los bordes, A' = x8000 aparece en 9 pares (todos con
  X = x8000), y en 5 de ellos cambia PH pero no R0. Las ejecuciones normales (no mutadas) sí
  verifican los cuatro diagnósticos contra el oráculo en los 150 casos.
- **El original g18:** se prueba solo si su carpeta está disponible.

### Resultados observados (ventana: la llamada a `MULT_BOOTH`, retorno incluido)

Ejecutados en el entorno de desarrollo (Python 3.13). Las 150 ejecuciones fueron válidas en
las dos ISA, con R0 y los cuatro diagnósticos iguales al oráculo.

| Métrica (150 casos) | LC-3 | Nativa |
|---|---:|---:|
| Instrucciones estáticas (parser) | 104 | 73 |
| Tamaño ensamblado | 115 palabras | 154 bytes |
| Dinámicas: mín / máx | 5303 / 5946 | 363 / 414 |
| Dinámicas: total / media | 827712 / 5518,08 | 57125 / 380,83 |
| BR ejecutados / tomados | 233247 / 185066 | 8847 / 7127 |
| Lecturas / escrituras de datos | 15298 / 10650 | 6072 / 6600 |

| Grupo | LC-3 media | Nativa media | Nativa / LC-3 |
|---|---:|---:|---:|
| Bordes (100) | 5459,64 | 372,50 | 0,068 |
| Generales (40) | 5637,00 | 398,70 | 0,071 |
| Sin desbordamiento (10) | 5626,80 | 392,70 | 0,070 |

| Bloque | Estáticas LC-3 / nativa | Dinámicas medias LC-3 / nativa | % del total LC-3 / nativa |
|---|---|---|---|
| `BT_P` | 7 / 8 | 7,00 / 8,00 | 0,1 % / 2,1 % |
| `BT_INI` | 10 / 11 | 10,00 / 11,00 | 0,2 % / 2,9 % |
| `BT_LAZO` | 33 / 28 | 417,02 / 337,02 | 7,6 % / 88,5 % |
| `BT_CONV` | 19 / 7 | 110,00 / 7,00 | 2,0 % / 1,8 % |
| `BT_OVF` | 9 / 9 | 7,81 / 7,81 | 0,1 % / 2,1 % |
| `BT_E` | 9 / 10 | 9,00 / 10,00 | 0,2 % / 2,6 % |
| `BT_SHR` | 17 / — | 4957,25 / — | 89,8 % / — |

### Fórmulas de costo (derivadas del código y comprobadas en los 150 casos)

Por vuelta i de Booth: d ∈ {0, +1, −1} y la clase de A' (≥ 0, < 0 distinto de x8000, x8000).

- δ(d) = 0, 4 o 3, igual en las dos ISA.
- e(A') en LC-3 = 5, 6 o 7; e′(A') en la nativa = 1, 2 o 3.

**LC-3**

  total = 143 + 2·OVF + Σᵢ [20 + δ(dᵢ) + e(A'ᵢ)] + T_SHR

- T_SHR = Σ sobre las 48 llamadas de [97 + popcount(arg >> 1) + 2·[relleno = 0]] + 8.
  - 32 llamadas en el bucle, con (Q, a0) y (A', E).
  - 16 en la conversión, con (lo, hi[0]) y `ASR1`(hi). Cada `ASR1` suma 1: el +8.
- 143 = P 7 + INI 10 + CONV 110 + OVF 7 + E 9.
- Medido: T_SHR va de 4760 a 5384.

**Nativa**

  total = 43 + 2·OVF + Σᵢ [19 + δ(dᵢ) + e′(A'ᵢ)]

- 43 = P 8 + INI 11 + CONV 7 + OVF 7 + E 10.

**Diferencia exacta:**

  LC-3 − nativa = 180 + T_SHR

- 100 en los bloques fijos (sobre todo la conversión: 110 contra 7);
- 80 en el bucle: 5 por vuelta, sin contar `SHR1`;
- T_SHR: el desplazamiento a la derecha emulado.

Las lecturas y escrituras por bloque también tienen fórmula (en `booth.costo`) y coinciden en
los 150 casos.

### Cómo leer la diferencia

- La nativa ejecuta el **6,9 %** de las instrucciones de LC-3 (380,83 frente a 5518,08 de
  media).
- El **89,8 %** del costo de LC-3 está en `SHR1`/`ASR1`: LC-3 no tiene desplazamiento a la
  derecha, y cada bit cuesta un bucle de 15 vueltas. Es la ausencia de una primitiva, no una
  diferencia de algoritmo: las ramas de Booth (d, E) son las mismas.
- Sin `SHR1`, el bucle de LC-3 cuesta 417 instrucciones y el nativo 337. Las 80 de diferencia
  (5 por vuelta × 16) **no se deben solo a la ISA**:
  - 32 por la ISA: LC-3 calcula d con `NOT` + `ADD` donde la nativa usa `SUB` (2 × 16);
  - 16 por la convención de llamada de `SHR1`: la copia del resultado con `ADD R4,R0,#0`
    (1 × 16);
  - 32 por una decisión de implementación: el contador en el marco con `LDR`/`STR` en LC-3
    (fiel al original) frente al contador en R2 de la nativa (decisión 8) (2 × 16).

  Las `JSR` de LC-3 y los desplazamientos en línea de la nativa se compensan en el conteo
  neto: no aportan a estas 80.
- La conversión directa con `SHL`/`SHR #8` (decisión 4) ahorra 103 instrucciones fijas y 16
  llamadas a `SHR1`/`ASR1` (medido). **Estimación hipotética, no medida ni implementada:** si la
  nativa repitiera 8 vueltas de un bit (desplazar el par hi:lo con `SHR`, `SAR`, el bit de
  arrastre y el contador), su costo subiría en algunas decenas de instrucciones, pero seguiría
  muy lejos del de LC-3, porque cada vuelta seguiría usando desplazamientos nativos y no el
  bucle de 15 vueltas de `SHR1`.
- Son cantidades de instrucciones, no tiempo ni ciclos.

### Referencia: el original g18 (nivel 3, aparte)

Se enlaza tal cual desde `LC3_BENCHMARK_DIR` y se llama con `LD R5` / `JSRR R5`. No entra en
medias ni comparaciones.

- Estáticas: 104, igual que la LC-3 propia.
- Los 150 casos coinciden con el oráculo: R0 y PH/PL/RES/OVFV, estos leídos con
  `address_of`.
- Se comprobaron R1-R4, R6 y que R5 conserva la dirección de `MULT_BOOTH`. **No se verificó
  R7**, porque HALT lo pisa.
- Observado: en los 150 casos el conteo es **idéntico** al de la LC-3 propia (instrucciones,
  mnemónicos, saltos y accesos), porque esta reproduce su código sin cambios.

### Tiempo de ejecución (entorno de desarrollo, Python 3.13)

- `test_booth`: 102,6 s (24 pruebas).
- `python3 -B -m benchmark_comparativo.booth`: 80,6 s.
- La estimación previa (alrededor de 1 minuto) no contaba las 7 ventanas por bloque de LC-3 en
  cada uno de los 150 casos.
- En Python 3.10 cabe esperar más tiempo: no se midió.

### Limitaciones

- La nativa usa la pila (marco de 18 bytes) y LC-3 marco más zona estática; ninguna de las dos
  es reentrante, por los diagnósticos.
- La exhaustividad sobre 2³² pares se comprobó en un modelo del algoritmo, no en el
  simulador: el simulador corrió 150 casos por ISA.
- Las banderas NZP al volver no se comprueban (el original las documenta).
- La referencia del original depende de `LC3_BENCHMARK_DIR`.

## E10: potencia entera por exponenciación binaria, EXP_RAPIDA (nivel 1, LC-3 y nativa)

Archivos: `programas/lc3/exp_rapida.asm` y `programas/nativo/exp_rapida.asm` (rutina
`EXP_RAPIDA`), `exp_rapida.py` y `test_exp_rapida.py`.

La especificación es `EXP_RAPIDA` de `g4_potencia.asm`, del benchmark original, que no se
modifica ni se enlaza desde las versiones propias. El menú la llama como "EXP BINARIA" con dos
enteros leídos con `getval`, sin restringir el dominio. La versión LC-3 es **fiel** al
original: el mismo orden de operaciones, las mismas ramas y el mismo guardado estático. La
nativa conserva la estructura y las multiplicaciones por sumas sucesivas, y cambia solo la
mitad del exponente. El original se mide aparte, como referencia de nivel 3.

**Pregunta de la etapa.** En E3, E5 y E9 la ventaja nativa venía de primitivas que dominaban
el costo. Aquí conviven dentro de la misma rutina una parte sensible a la ISA (la mitad del
exponente) y una parte neutra (las multiplicaciones por sumas). ¿Cuánto de la ventaja
sobrevive según cuál domine?

### Contrato y dominio

- **Entrada:** R0 = B y R1 = E, enteros de 16 bits con signo.
- **Dominio:** E ≥ 0; B ≠ x8000 si E ≥ 1; B^E ∈ [−32768, 32767]; 0^0 = 1.
- **Salida:** R0 = B^E exacto, en complemento a dos.
- **Registros:** R1-R5 se preservan; R6 vuelve con su valor; R7 al volver contiene la
  dirección de retorno; NZP fuera del contrato.
- **LC-3:** guardado estático (`EX_GR1..EX_GR5` y `EX_PARIDAD`), como el original: **no es
  reentrante**. No usa R6.
- **Nativa:** marco de pila de **12 bytes**, [R6−12, R6−1]:
  - R1-R5 en los offsets 0, 2, 4, 6 y 8, y la paridad en el 10;
  - se abre con `ADD R6,#-8`, `ADD R6,#-4` y se cierra con `ADD R6,#7`, `ADD R6,#5`;
  - **precondición:** R6 apunta a una pila válida con al menos 12 bytes libres debajo. El
    original no la tiene (no usa R6): es una diferencia de contrato impuesta por la ISA (no
    hay `ST`/`LD` relativos al PC ni un registro libre para usar como base de una zona
    estática).
- **Fuera del dominio no hay contrato y no se prueba.** Comportamiento del original,
  deducido del código y observado en corridas sueltas durante la inspección: E < 0 da 1 (o
  −1 si B < 0 y E es impar); 255² da 0; B = x8000 con E ≥ 1 da 0.

**Demostración de que el dominio evita desbordes intermedios.** El contador de cada
producto es R2 = |B|^(2^r). Empieza en |B| ≤ 32767 (B ≠ x8000), y solo se eleva al cuadrado si
queda otra ronda, es decir, si 2^(r+1) ≤ E; entonces |B|^(2^(r+1)) ≤ |B^E| ≤ 32768, y 32768 =
2¹⁵ no es una potencia par de un entero. Por lo tanto el contador nunca tiene el bit 15 en 1
(si lo tuviera, `BRnz` haría 0 sumas). Cada producto parcial es ≤ |B^E|; el único x8000
transitorio aparece en (−2)^15, (−8)^5 y (−32)^3, y la negación final da x8000 = −32768, que es
el resultado correcto.

### Algoritmo (el del original, en las dos ISA)

1. Guardar R1-R5. R2 = B, R3 = E, R4 = 1. Guardar la paridad del **E original**.
2. Si B < 0: R5 = 1 y R2 = |B| (`NOT` + 1).
3. Mientras R3 > 0:
   - si R3 es impar: R4 = R4 · R2, por sumas sucesivas (R2 veces);
   - R3 = ⌊R3/2⌋;
   - si R3 > 0: R2 = R2 · R2, por sumas sucesivas (R2 veces).
4. R0 = R4; se niega si B < 0 y E es impar. Restaurar R1-R5.

**Única sustitución algorítmica deliberada:** la mitad del exponente.

| | LC-3 (fiel) | Nativa |
|---|---|---|
| R3 = ⌊R3/2⌋ | Bucle de restas de 2 (`AND`, `ADD`, bucle de 4 instrucciones, `ADD`): 5 + 4⌊R3/2⌋ | `SHR R3, R3, #1`: 1 |
| Prueba de salida posterior | `ADD R3,R3,#0` y `BRnz` | Igual. El `ADD` es redundante (`SHR` ya fija NZP) y se conserva para mantener la estructura de control |

Para R3 ∈ [1, 32767], `SHR #1` da exactamente ⌊R3/2⌋; la mitad solo se ejecuta con R3 > 0.
Todo lo demás (multiplicaciones, cuadrados, control y signo) son las mismas instrucciones en
el mismo orden. Las otras diferencias son de expresión: `ST`/`LD` frente a `STW`/`LDW` en el
marco, dos `ADD R6` en el prólogo y en el epílogo, y `RET` frente a `JMP R7`.

### Medición

La misma de E5 a E9, sin modificar E1: ejecuciones A y B, ocho bloques con `VentanaRangos`
que suman exactamente el total y se comparan con su fórmula, y verificación de memoria (se
registran **todas** las escrituras: LC-3 solo las 6 palabras de la zona estática; la nativa
solo las 6 palabras del marco, sin escrituras de byte; con sus valores finales).

| Bloque | Contenido | Categoría |
|---|---|---|
| `EX_P` | Guardado (LC-3 `ST`; nativa marco y `STW`) | Prólogo, epílogo y pila |
| `EX_INI` | Copias, R4 = 1, paridad, \|B\| | Inicialización y signo |
| `EX_LAZO` | R3 > 0 y paridad de R3 | Control del bucle y paridad |
| `EX_MUL` | R4 = R4 · R2 | Multiplicaciones y cuadrados |
| `EX_MITAD` | Mitad y prueba de salida | Mitad del exponente |
| `EX_CUAD` | R2 = R2 · R2 y vuelta | Multiplicaciones y cuadrados |
| `EX_POST` | Signo | Inicialización y signo |
| `EX_E` | Restauración y retorno | Prólogo, epílogo y pila |

### Fórmulas de costo (derivadas del código)

Notación: L = bit_length(E), s₂(E) = cantidad de bits en 1 de E, R2_r = |B|^(2^r),
n = [B < 0].

| Bloque | LC-3 | Nativa |
|---|---|---|
| `EX_P` | 5 | 7 |
| `EX_INI` | 9 + 3n | 9 + 3n |
| `EX_LAZO` | 4L (2 si E = 0) | igual |
| `EX_MUL` | Σ sobre los bits en 1 de E de (5 + 5·R2_r) | igual |
| `EX_MITAD` | 7L + 4(E − s₂(E)) | 3L |
| `EX_CUAD` | Σ_{r=0}^{L−2} (6 + 5·R2_r) | igual |
| `EX_POST` | 3 + n·(3 + 2·[E impar]) | igual |
| `EX_E` | 6 | 8 |

- La mitad de LC-3 viene de 7 + 4⌊E_r/2⌋ por ronda y de la identidad de Legendre
  Σ_{r≥1} ⌊E/2^r⌋ = E − s₂(E).
- LC-3 total: 25 + 6n si E = 0; si no, 23 + 6n + 2n·[E impar] + 11L + 4(E − s₂(E)) + los
  productos.
- **Diferencia:** nativa − LC-3 = 4 − 4L − 4(E − s₂(E)) para E ≥ 1, y +4 para E = 0.
  - −4L − 4(E − s₂(E)): la mitad, **sustitución deliberada**, y la ISA (no hay
    desplazamiento a la derecha en LC-3);
  - +4: dos `ADD R6` en el prólogo y dos en el epílogo, **decisión de implementación**
    impuesta por la ausencia de `ST` relativo al PC.
- También hay fórmula de lecturas y escrituras por bloque (en `exp_rapida.costo`).

**Validación empírica (medida):**
- Fórmula LC-3: coincide con la LC-3 propia en los 243 casos, total y bloque por bloque
  (instrucciones, lecturas y escrituras), y con el original en los 243 casos.
- Fórmula nativa: coincide con la medición en los 243 casos.
- La **estimación** nativa de la inspección (LC-3 + 4 − 4L − 4(E − s₂(E))), hecha antes de
  implementar, coincidió exactamente con lo medido en los 243 casos: no hubo diferencia que
  explicar.

### Casos: 243 únicos por ISA

"Moderado" significa costo LC-3 ≤ 25 000 instrucciones según la fórmula.

| Grupo | Casos | Contenido |
|---|---:|---|
| C5 | 5 | (−2,5), (7,0), (3,4), (−3,3), (2,14) |
| Exhaustivo moderado E = 3-15 | 152 | **Todos** los pares del dominio con 3 ≤ E ≤ 15 y costo ≤ 25 000, menos los 4 C5 que ya están en su grupo. Es exhaustivo **dentro del subconjunto moderado**, no de todo E = 3-15: el dominio tiene 170 pares y se excluyen 14 por costo, (±9..±13, 4) y (±3, 8 y 9) |
| Bordes | 42 | B ∈ {0, ±1, ±2, ±3, ±70, ±32767, x8000} con E ∈ {0, 1, 2}, filtrados al dominio y al costo; B ∈ {−1, 0, 1} con E ∈ {16, 255, 1000, 4999} |
| Aleatorios | 40 | `random.Random(2026)`: 20 con E = 2 y \|B\| ≤ 70, después 20 con E = 1 y \|B\| ≤ 4990 |
| Pesados | 4 | (1, 32767), (−181, 2), (13, 4), (32767, 1) |

- Sin duplicados entre grupos. Todos los casos están dentro del dominio.
- La prueba recorre B en todo [−32767, 32767] para comprobar que el exhaustivo no omite
  ningún par del subconjunto.
- Cobertura comprobada: 0^0, B positiva, negativa y 0 (con E > 0), E par e impar,
  resultados positivos y negativos, x8000 con E = 0, y los tres casos que dan −32768:
  (−2,15), (−8,5) y (−32,3).
- Costo LC-3 por grupo (suma / máximo): C5 2575 / 1634; exhaustivo 328 833 / 20 978;
  bordes 129 857 / 24 916; aleatorios 395 181 / 23 526; pesados 603 950 / 164 776.
- (13, 4) reemplaza a (−1, 32767): otra estructura de rondas (dos cuadrados y una sola
  multiplicación final de 28 561 sumas). (−181, 2) es el máximo del dominio (164 776) y prueba
  la base negativa.

**Oráculo:** `B ** E` de Python. Se comprueba que el resultado está en [−32768, 32767]
**antes** de codificarlo en 16 bits; fuera del dominio el oráculo lanza un error, no
enmascara.

### Validación

`test_exp_rapida.py` tiene 25 pruebas (336,5 s en el entorno de desarrollo). Las mediciones
se calculan una vez y las comparten todas las pruebas (`exp_rapida.medir_todos`).
- **Oráculo:** C5, 0^0, x8000^0, 0^5, los tres −32768; fuera del dominio no se codifica;
  el modelo del algoritmo coincide con el oráculo en los 243 casos y 600 aleatorios.
- **Casos:** tamaños, unicidad, reproducibilidad, costos moderados y pesados, exhaustividad
  dentro del subconjunto moderado (con el recorrido completo de B) y cobertura.
- **Estructura:**
  - estáticas iguales al ensamblado (LC-3: 61 instrucciones más 6 palabras; nativa: 59
    instrucciones, 118 bytes);
  - bloques contiguos; los bloques neutros tienen las mismas estáticas en las dos ISA;
  - la nativa tiene un solo `SHR` y ningún `SHL`, `SAR`, `OR`, `XOR`, `SUB`, `CMP`, `JSR`
    ni `JSRR`; conserva el `ADD R3,R3,#0`; marco con los offsets y ajustes aprobados.
- **Los 243 casos, en las dos ISA:** R0 exacto; R1-R6; una sola llamada, R7 = dirección de
  retorno y A = B; suma de bloques = total; cada bloque y el total = fórmula; la estimación
  nativa = medido; bloques neutros idénticos entre ISA; memoria escrita exacta.
- **El original g4:** estáticas 61; los 243 casos válidos; su conteo = fórmula = LC-3 propia.

### Mutaciones

Se aplican en memoria y se corren sobre los casos moderados de C5, exhaustivo y bordes con
costo LC-3 ≤ 5000 (180 casos); **nunca sobre los pesados**. Un caso se considera inválido
cuando falla cualquiera de las comprobaciones de la ejecución A: resultado (R0), preservación
de R1-R6 o estructura de la llamada (una sola llamada, HALT y driver). Cada mutación debe
invalidar **exactamente** los casos en los que el modelo del algoritmo con esa mutación
predice un R0 distinto del oráculo, en las dos ISA; los conjuntos obtenidos coinciden con
esos predichos, pero el criterio del test no depende exclusivamente de R0. La prueba
comprueba además que cada caso invalidado ejerce la condición alterada.

| Mutación | Cambio | Inválidos LC-3 / nativa (predichos) | Por qué fallan (condición comprobada) | Ejemplo |
|---|---|---|---|---|
| Paridad después de dividir | El `AND`/`ST` de la paridad pasa al final de la mitad | 51 / 51 (51) | La última mitad deja R3 = 0, así que la paridad guardada es 0 y nunca se niega: fallan exactamente los B < 0 con E impar, **salvo (−2, 15)**: −32768 negado en 16 bits vuelve a ser x8000 | (−2, 5) da 32 |
| Error de uno en la mitad | LC-3: `BRn EX_DFIN` → `BRnz`. Nativa: `ADD R3,#-1` antes del `SHR` (las dos dan ⌊(R3−1)/2⌋) | 45 / 45 (45) | Difiere de ⌊R3/2⌋ solo con R3 par: todo caso invalidado halla un R3 par en alguna ronda | (3, 4) |
| `BRnz` → `BRn` en el contador | En el bucle de R4 · R2 | 167 / 167 (167) | El bucle suma R2 + 1 veces; solo hay multiplicación con E ≥ 1, y los 13 casos que no fallan son los de E = 0 | (2, 14) |
| Signo sin mirar la paridad | Se quitan `LD`/`LDW` de la paridad, `ADD` y `BRz` | 29 / 29 (29) | Se niega siempre que B < 0: fallan exactamente los B < 0 con E par | (−3, 4) da −81 |

### Resultados observados (ventana: la llamada a `EXP_RAPIDA`, retorno incluido)

Ejecutados en el entorno de desarrollo (Python 3.13). Las 243 ejecuciones fueron válidas en
las dos ISA, con R0 igual al oráculo.

| Métrica (243 casos) | LC-3 | Nativa |
|---|---:|---:|
| Instrucciones estáticas (parser) | 61 | 59 |
| Tamaño ensamblado | 67 palabras | 118 bytes |
| Dinámicas: mín / máx | 25 / 164 776 | 29 / 164 768 |
| Dinámicas: total / media | 1 460 396 / 6009,86 | 1 250 248 / 5145,05 |
| BR ejecutados / tomados | 602 156 / 301 526 | 497 255 / 248 746 |
| Lecturas / escrituras de datos | 1324 / 1458 | 1324 / 1458 |

| Grupo | Casos | LC-3 total / máx | Nativa total / máx | Nativa / LC-3 (totales) |
|---|---:|---|---|---:|
| C5 | 5 | 2575 / 1634 | 2475 / 1578 | 0,961 |
| Exhaustivo moderado | 152 | 328 833 / 20 978 | 325 421 / 20 958 | 0,990 |
| Bordes | 42 | 129 857 / 24 916 | 54 473 / 24 908 | 0,419 |
| Aleatorios | 40 | 395 181 / 23 526 | 395 021 / 23 518 | 1,000 |
| Pesados | 4 | 603 950 / 164 776 | 472 858 / 164 768 | 0,783 |

| Caso | LC-3 | Nativa |
|---|---:|---:|
| (1, 32767) | 131 500 | 436 |
| (−181, 2) | 164 776 | 164 768 |
| (13, 4) | 143 800 | 143 780 |
| (32767, 1) | 163 874 | 163 874 |

**Por categoría** (totales de los 243 casos; medidos):

| Categoría | LC-3 | Nativa | ¿Depende de la ISA? |
|---|---:|---:|---|
| Mitad del exponente | 213 097 (14,6 %) | 1977 (0,2 %) | Sí: sustitución deliberada (restas / `SHR`) |
| Multiplicaciones y cuadrados | 1 238 264 (84,8 %) | 1 238 264 (99,0 %) | No: mismas instrucciones |
| Control del bucle y paridad | 2662 | 2662 | No |
| Inicialización y signo | 3700 | 3700 | No (`ST`/`LD` y `STW`/`LDW` cuentan igual) |
| Prólogo, epílogo y pila | 2673 | 3645 | Implementación: zona estática frente a marco (+4 por llamada) |

Sin los 4 pesados (239 casos), la mitad es el 9,6 % del costo de LC-3 y las multiplicaciones
el 89,4 %.

### Cómo leer la diferencia

- **La diferencia depende de qué domina, no de la ISA en general.** La fórmula exacta
  (nativa − LC-3 = 4 − 4L − 4(E − s₂(E))) muestra que solo la mitad cambia:
  - con exponente grande y base ±1 o 0, la mitad lo es todo: (1, 32767) pasa de 131 500 a
    436 (0,3 %);
  - con base grande, dominan las sumas sucesivas, idénticas en las dos ISA: (−181, 2),
    (13, 4) y los aleatorios quedan prácticamente iguales (proporción 1,000);
  - con E = 0 la nativa ejecuta **4 más** (29 frente a 25) y con E = 1 **lo mismo**: el marco
    de pila cuesta 4 y la mitad de una sola ronda ahorra exactamente 4.
- En los 243 casos: la nativa ejecuta menos en 200, lo mismo en 30 (E = 1) y más en 13
  (E = 0). La proporción por caso va de 0,003 a 1,16.
- **Atribución.** Toda la ventaja nativa (211 120 instrucciones en el total) viene de la
  mitad del exponente, que combina la ISA (LC-3 no tiene desplazamiento a la derecha) con la
  decisión de usar `SHR`. El +4 por llamada de la nativa (972 en total) viene del marco de
  pila, una decisión de implementación impuesta por la falta de `ST` relativo al PC. Las
  multiplicaciones por sumas (el 84,8 % del costo de LC-3) son idénticas porque así se
  decidió: la nativa tampoco tiene `MUL`, y un desplazar-y-sumar cambiaría el algoritmo
  (nivel 2, no medido).
- Son cantidades de instrucciones, no tiempo ni ciclos.

### Referencia: el original g4 (nivel 3, aparte)

Se enlaza tal cual desde `LC3_BENCHMARK_DIR` y se llama con `LD R5` / `JSRR R5`. No entra en
medias ni comparaciones.

- Estáticas: 61, igual que la LC-3 propia.
- Los 243 casos coinciden con el oráculo; se comprobaron R1-R4, R6 y que R5 conserva la
  dirección de `EXP_RAPIDA`. **No se verificaron R7 ni la memoria.**
- Observado: en los 243 casos el conteo es idéntico al de la LC-3 propia y a la fórmula.

### Tiempo de ejecución (entorno de desarrollo, Python 3.13)

- `test_exp_rapida`: 336,5 s (25 pruebas).
- `python3 -B -m benchmark_comparativo.exp_rapida`: 317,5 s (corrido en paralelo con las
  pruebas, en una máquina de 2 núcleos).
- Observación inferida de los tiempos totales de esta batería (no una medición sistemática
  del rendimiento por instrucción): el simulador nativo pareció unas dos veces más lento por
  instrucción que el LC-3. Además, los pesados (−181, 2), (13, 4) y (32767, 1) cuestan casi
  lo mismo en las dos ISA. Eso explicaría que el tiempo superara la estimación de la
  inspección (unos 145 s), que suponía la misma velocidad en las dos.

### Limitaciones y casos fuera del contrato

- El dominio pesado (E = 2 con |B| > 70, E = 4 con |B| ≥ 9, E = 1 con |B| > 4990, E = 8 o 9
  con |B| = 3) solo se ejecuta en los 4 pesados; el resto queda cubierto por la fórmula, no
  por el simulador.
- Fuera del dominio (E < 0, desborde, B = x8000 con E ≥ 1) no hay contrato ni pruebas.
- La nativa requiere una pila válida (12 bytes); el original no usa R6.
- La LC-3 propia y el original no son reentrantes (guardado estático).
- Las banderas NZP al volver no se comprueban. R7 y la memoria del original no se verifican.
- La referencia del original depende de `LC3_BENCHMARK_DIR`.

## E11: potencia Q7.8 por multiplicaciones sucesivas, g5 (nivel 1, LC-3 y dos variantes nativas)

Archivos: `programas/lc3/potencia_q8.asm`, `programas/nativo/potencia_q8.asm` (variante A),
`programas/nativo/potencia_q8_marco.asm` (variante B), `potencia_q8.py` y
`test_potencia_q8.py`. Rutinas `POTENCIA` y `PQ_MULT`.

La especificación es `Mul_Sucesiva_POW` y `MULT` de `g5_Mul_Sucesiva_POW.asm`, del benchmark
original, que no se modifica ni se enlaza desde las versiones propias. El menú la llama como
"POTENCIA (MULTIPLICACIONES SUCESIVAS)" (Q7.8 y entero, resultado Q7.8).

**Pregunta de la etapa.** ¿Cuánto cuesta acceder a datos estáticos dentro de un bucle caliente
(la carga de −256 en cada vuelta de la fase 2 de `MULT`) y cuánto de ese costo se evita
trasladando los datos al marco de pila? Además, es la primera etapa con **llamadas anidadas en
las dos ISA** (`POTENCIA` llama a `MULT` B − 1 veces).

**Comparación principal:** LC-3 propia frente a nativa A y nativa B, con el **mismo algoritmo**:
- potencia por multiplicaciones sucesivas, con truncamiento hacia cero en cada multiplicación
  y corte en el primer x8000;
- `MULT` por sumas sucesivas en dos fases;
- separaciones en base 256 **por restas en las tres** (decisión 4): no se usan `SHR #8` ni
  máscaras, para no repetir E9/E10 y aislar el acceso a datos.

**Referencia adicional:** el original g5, de nivel 3, aparte.

### Contratos

**POTENCIA**

| Elemento | Contrato |
|---|---|
| Entrada | R0 = A (Q7.8 con signo), R1 = B (entero con signo) |
| Dominio | Cualquier A; 0 ≤ B ≤ 32767 |
| B < 0 | x8000 (error de entrada, documentado en el original; se prueban −1 y −32768) |
| B = 0 | A = 0: x8000 (0^0); A ≠ 0, incluido x8000: x0100 |
| B ≥ 1 | A = 0: 0. A = x8000: x8000. Si no: r = A y B − 1 veces r = MULT(r, A), cortando en el primer x8000 |
| x8000 | Centinela de error. En B = 1 coincide con la representación de la entrada A = x8000, y también con −128.0 (que se informa como desborde) |
| Registros | R1-R6 se preservan; R7 al volver contiene la dirección de retorno; NZP fuera del contrato |

**MULT (auxiliar, contrato separado)**

| Elemento | Contrato |
|---|---|
| Entrada | R0 = a, R1 = b (Q7.8) |
| Salida | x8000 si a o b es x8000. Si no, q = ⌊\|a\|·\|b\| / 256⌋; q ≥ 32768 da x8000; si no, ±q (negativo si exactamente un operando es negativo): truncamiento hacia cero |
| Registros | R1-R6 se preservan; R7 no se modifica |

El error por b = x8000 **no se alcanza desde POTENCIA**: si A = x8000, salta antes el error
por a. Por eso hay una batería auxiliar que llama a `MULT` directamente.

**Almacenamiento (decisiones, no propiedades de la ISA):**

| | LC-3 (fiel) | Nativa A | Nativa B |
|---|---|---|---|
| Marco de POTENCIA | 4 palabras: R1, R2, R3, R7 | 8 bytes: #0 R1, #2 R2, #4 R3, #6 R7 | 10 bytes: los mismos y #8 copia de x8000 |
| Marco de MULT (anidado) | 5 palabras: R1-R5 | 10 bytes: R1-R5 en #0..#8 | 16 bytes: R1-R5 en #0..#8, #10 SGN, #12 BF, #14 copia de −256 |
| Pila total | 9 palabras | 18 bytes | 26 bytes |
| Datos estáticos | `PQ_UNO`, `PQ_ERRQ`, `PM_NEG256`, `PM_ERRQ`, `PM_SGNV`, `PM_BFV` | Los mismos, con `LEA` + `LDW`/`STW` | Ninguno |
| Escribe en datos estáticos | `PM_SGNV` y `PM_BFV` en cada MULT, salvo el error por operando x8000 | Igual | Nada |
| Reentrancia | No | No | Sí, si cada invocación usa una pila propia y válida |
| x0100 (A^0) y x8000 de MULT | `LD` | `LEA` + `LDW` | Armados en el registro solo cuando se usan (`AND`, `ADD`, `SHL`) |
| Retorno | `RET` | `JMP R7` | `JMP R7` |

- Precondición de las nativas: R6 apunta a una pila válida con 18 (A) o 26 (B) bytes libres.
- En A, los datos de `MULT` están en el medio de la rutina, justo después del `BRnzp` del
  bucle de separación de |b| (esa posición solo se alcanza saltando): así todos los `LEA`
  quedan dentro de ±127 bytes sin agregar instrucciones ejecutadas.

### Modelo de MULT: validación previa (inspección de E11)

- **Demostrado por análisis del código:** los operandos x8000 van a `MULT_DESB`; el signo es
  negativo si exactamente un operando es negativo; las separaciones dan BI = ⌊\|b\|/256⌋,
  BF = \|b\| mód 256, AI y AF igual con \|a\|, sin dar la vuelta; la fase 1 deja BI·\|a\|; la
  fase 2 suma AI y los acarreos ⌊BF·AF/256⌋, con el acumulador fraccionario siempre en
  [0, 255]; el total es ⌊\|a\|\|b\|/256⌋; como R0 solo crece y cada suma se revisa con `BRn`,
  hay error si y solo si q ≥ 32768.
- **Observado en el original, en memoria:** 2196 llamadas directas a `MULT` (885 con error)
  sin ninguna diferencia en R0 ni en R1-R6, y conteos iguales a la fórmula en las 1311 sin
  error; 1076 casos (456 con error) iguales a la transliteración paso a paso; 368 casos de
  `POTENCIA` iguales al modelo y a sus fórmulas.

### Fórmulas y modelos

- **MULT LC-3 sin error (cerrada):** 43 + 4na + 4nb + 4s + 9BI + 5AI + 8BF + 3C, con na y nb
  = operando negativo, s = exactamente uno negativo, C = ⌊BF·AF/256⌋.
- **Modelo paso a paso** (`potencia_q8.modelo`): transliteración del control de las tres
  rutinas, con los tramos que cambian entre implementaciones (tabla `TRAMOS`). Da el conteo
  por bloque, los accesos a datos y los valores de los marcos, también en los caminos de error.
- **POTENCIA LC-3 (cerrada):** 16 (B < 0); 19 o 20 (B = 0); 18 (A = 0); 20 (B = 1);
  21 + Σ(M_k + 6) sin error; 24 + Σ_{k<j}(M_k + 6) + M_j con corte en la llamada j.
- **Estimaciones de la inspección** (casos sin corte, B ≥ 2), que eran hipótesis:
  - A = LC-3 + 1 + (B − 1)·(9 + BF), con BF = \|A\| mód 256;
  - B = LC-3 + 6 + 7·(B − 1).

**Validación (medida):**

| Comprobación | LC-3 | A | B |
|---|---:|---:|---:|
| Total = modelo (todos los casos) | 241/241 | 241/241 | 241/241 |
| Instrucciones de MULT = modelo (todos) | 241/241 | 241/241 | 241/241 |
| Bloques = modelo (subconjunto) | 64/64 | 64/64 | 64/64 |
| Accesos a datos = modelo (subconjunto) | 64/64 | 64/64 | 64/64 |
| MULT directa = modelo | 28/28 | 28/28 | 28/28 |
| Fórmula cerrada de POTENCIA LC-3 | 241/241 | — | — |
| Estimación de la inspección (128 casos sin corte con B ≥ 2) | — | 128/128 | 128/128 |

Las estimaciones nativas coincidieron exactamente con la medición: no hubo diferencia que
explicar.

### Casos: 241 únicos

| Grupo | Casos | Contenido |
|---|---:|---|
| C5 | 8 | Los 8 del original. El único vector de C6, (−2.0)^5, es C5-3: no se repite |
| Grilla | 138 | 24 bases (±1.0, ±2.0, ±3.0, ±11.0, ±0.5, ±0.75, ±1.5, ±1/256, ±(1 + 1/256), ±255/256, x7FFF, x8001, x8000, 0) × B ∈ {0, 1, 2, 3, 5, 8}, sin los de C5 |
| Truncamientos no exactos | 22 | 1.1, 0.9, −1.1, 1.333, −0.668 y 1.004 con B ∈ {2, 3, 4, 6}, sin repetidos |
| Desborde en la llamada j | 21 | Para j = 1..7 y B = j + 1: la menor base positiva que desborda en la llamada j, su opuesta y la anterior (que no desborda) |
| Error de entrada | 1 | B = −32768 (B = −1 está en C5) |
| Largos | 4 | 1.0^1000, (−1.0)^999, 0.5^40, (1 + 1/256)^200 |
| Aleatorios | 40 | `random.Random(2026)`: \|A\| ≤ 3.0 y B de 1 a 8 |
| Corte temprano | 7 | La base que desborda en la llamada j con B = j + 3: quedan 2 llamadas sin hacer |

- **Oráculo:** aritmética entera, sin separaciones en base 256 ni bucles (`mult_oraculo`,
  `oraculo`). Se contrastó contra la división truncada hacia cero en 20 000 pares aleatorios y
  contra `_pow_q8` de C6: coincide en todos los casos representables salvo 0^0, donde C6 da
  1.0 y el contrato de g5 da x8000 (error documentado).
- **Subconjunto detallado** (64 casos), fijado por una regla en el código antes de medir e
  igual para las tres: C5, una de cada seis de la grilla, uno de cada tres truncamientos y
  desbordes, el error, los 7 cortes, 0.5^40 y (1 + 1/256)^200, y uno de cada cinco
  aleatorios. Se excluyen 1.0^1000 y (−1.0)^999 solo por el tiempo de las ventanas por bloque;
  su medición agregada completa sí está.
- **Batería auxiliar de MULT** (28 llamadas directas): a = x8000, b = x8000, ambos x8000,
  x8000 con 0, ambos negativos, signos opuestos, q = 0 por truncamiento (con y sin signo),
  q = 32767, q = 32768 (±), valores cerca del límite (11.3125² y 11.316²), desborde en la
  fase 1 y en la fase 2, y acarreos de la fase 2.

### Verificaciones

`test_potencia_q8.py` tiene 24 pruebas.
- **En los 241 casos, para las tres implementaciones:**
  - R0 contra el oráculo;
  - R1-R6;
  - R7 = dirección de retorno (ejecución B) y A = B;
  - HALT, una sola llamada medida y el driver fuera de la ventana;
  - memoria: se registran todas las escrituras y se comparan con el modelo: los dos marcos
    anidados con sus valores finales; `PM_SGNV`/`PM_BFV` en LC-3 y A solo en los caminos que
    los escriben; ninguna escritura estática en B; ninguna escritura de byte;
  - total e instrucciones de MULT contra el modelo, y la fórmula cerrada en LC-3.
- **Subconjunto:** los bloques suman exactamente el total y cada uno coincide con el modelo; la
  ventana de accesos a datos coincide con el modelo.
- **Estructura:** estáticas (LC-3 109, igual que el original; A 123; B 126); las nativas no
  usan `SHR`, `SAR`, `SUB`, `OR`, `XOR` ni `CMP` (separaciones por restas); A usa `LEA` y B no
  tiene `.FILL` ni `LEA`; offsets del marco de B; alcance de los `LEA` de A.

### Mutaciones

Se aplican en memoria y se corren en las tres implementaciones sobre 151 casos (C5, grilla con
B ≤ 3, truncamientos, desbordes, error y cortes; nunca los largos). Un caso es inválido si falla
el resultado, la preservación de R1-R6 o la estructura de la llamada; en "sin corte" también se
verifica la memoria. Cada mutación debe invalidar **exactamente** el conjunto predicho, el mismo
en las tres implementaciones.

| Mutación | Cambio | Inválidos (cada impl.) | Cómo se comprueba que se ejerce |
|---|---|---:|---|
| Perder el acarreo de la fase 2 | Se quita `ADD R0, R0, #1 ; acarreo` | 53 | Predicho por el modelo; cada caso tuvo algún acarreo (BF·AF ≥ 256) en la ejecución correcta |
| No cortar ante x8000 | Se quita `BRz PQ_FIN` del bucle | 10 | R0 sigue siendo x8000: **solo lo detecta la memoria** (marcos de las llamadas de más). Son los casos con corte en j < B − 1, incluidos los 7 de corte temprano |
| Signo | Se quita el `ADD R0, R0, #1` que marca el resultado negativo | 11 | Todos con A negativa |
| No guardar R7 | Se quitan el guardado y la restauración de R7 en POTENCIA | 26 (de 77) | Solo fallan los casos que ejecutan `JSR MULT` (no vuelven al driver); los demás siguen válidos. Se usa C5 y la grilla con B ≤ 2, con un tope de 20 000 pasos |
| Offset de marco | MULT restaura R4 desde la ranura de R5 | 98 | Exactamente los casos que llaman a MULT (falla la preservación de R4) |
| Carga de −256 en la fase 2 | Se carga BF en lugar de −256 (LC-3: `LD PM_BFV`; A: `LEA PM_BFV`; B: `LDW R6, #12`) | 57 | Todos con BF > 0 (la fase 2 se ejecuta): demuestra que la carga estática (LC-3, A) o del marco (B) se ejercita |

### Resultados observados (ventana: la llamada a POTENCIA, retorno incluido, con todas las MULT)

Ejecutados en el entorno de desarrollo (Python 3.13). Las 241 ejecuciones fueron válidas en
las tres implementaciones.

| Métrica (241 casos) | LC-3 | Nativa A | Nativa B |
|---|---:|---:|---:|
| Instrucciones estáticas | 109 | 123 | 126 |
| Tamaño ensamblado | 115 palabras | 258 bytes | 252 bytes |
| Dinámicas: total / media | 794 168 / 3295,30 | 880 925 / 3655,29 | 815 736 / 3384,80 |
| Dinámicas: mín / máx | 16 / 70 879 | 18 / 79 862 | 22 / 77 871 |
| En MULT / en POTENCIA | 772 239 / 21 929 | 855 877 / 25 048 | 792 315 / 23 421 |
| BR ejecutados / tomados | 270 907 / 121 563 | 270 907 / 121 563 | 270 907 / 121 563 |
| Lecturas / escrituras de datos | 90 340 / 20 920 | 90 340 / 20 920 | 90 261 / 24 013 |
| Instrucciones de acceso a datos y constantes (modelo, verificado en el subconjunto) | 80 812 | 161 624 | 93 342 |

| Grupo | Casos | LC-3 | A (A − LC-3) | B (B − LC-3) |
|---|---:|---:|---:|---:|
| C5 | 8 | 2197 | 2406 (+209) | 2305 (+108) |
| Grilla | 138 | 219 064 | 241 143 (+22 079) | 221 825 (+2761) |
| Truncamientos | 22 | 61 813 | 68 328 (+6515) | 62 386 (+573) |
| Desborde en la llamada j | 21 | 108 890 | 119 699 (+10 809) | 109 632 (+742) |
| Error de entrada | 1 | 16 | 18 (+2) | 22 (+6) |
| Largos | 4 | 190 236 | 215 546 (+25 310) | 205 905 (+15 669) |
| Aleatorios | 40 | 181 053 | 199 792 (+18 739) | 182 510 (+1457) |
| Corte temprano | 7 | 30 899 | 33 993 (+3094) | 31 151 (+252) |
| **Total** | 241 | 794 168 | 880 925 (+86 757) | 815 736 (+21 568) |

**Por categoría** (subconjunto de 64 casos, ventanas medidas):

| Categoría | LC-3 | A | B |
|---|---:|---:|---:|
| Prólogo y epílogo de POTENCIA y MULT | 6021 | 6903 | 7376 |
| Constantes armadas en el marco (B) | 0 | 0 | 1892 |
| Separaciones en base 256 | 15 973 | 17 188 | 15 973 |
| Fase 1 | 3090 | 3090 | 3090 |
| Fase 2 | 179 128 | 198 869 | 179 128 |
| Signo, casos y bucle de llamadas | 8634 | 9841 | 8642 |
| Errores | 26 | 52 | 72 |
| Llamadas `JSR MULT` (incluidas arriba) | 409 | 409 | 409 |

**Descomposición exacta de la diferencia** (todos los casos, a partir del modelo, que coincide
con la medición en los 241 totales y en los bloques del subconjunto):

| Origen | A − LC-3 | B − LC-3 |
|---|---:|---:|
| Carga de −256 dentro de la fase 2 (una por vuelta) | +60 902 | 0 |
| Otros accesos a datos estáticos (SGN, BF, −256 antes de cada separación, x8000 de POTENCIA, x0100, errores) | +19 910 | 0 |
| Constantes armadas en el marco (−256 por MULT, x8000 por POTENCIA) | 0 | +12 372 |
| x0100 y x8000 de error armados en el registro | 0 | +158 |
| Marcos: ajustes de R6 adicionales (inmediato de −8..7; en B, marcos más grandes) | +5945 | +9038 |
| **Total** | **+86 757** | **+21 568** |

**Accesos a memoria de la variante B.** Las diferencias de lecturas y escrituras de la tabla de
resultados (LC-3: 90 340 / 20 920; A: 90 340 / 20 920; B: 90 261 / 24 013) son parte del diseño
de almacenamiento en marcos, no errores de conteo:
- LC-3 y A hacen los mismos accesos: cada `LD`/`LDR` es un `LDW` y cada `ST`/`STR` es un `STW`;
  el `LEA` calcula la dirección pero no lee memoria.
- B tiene **79 lecturas menos** porque arma en el registro, sin leer memoria, x0100 para A^0
  (23 casos) y x8000 para el error de MULT (56 ejecuciones de `PM_DESB`), que LC-3 y A cargan
  de datos estáticos.
- B tiene **3093 escrituras más** por las copias de constantes en los marcos: 241 copias de
  x8000 en el marco de POTENCIA (una por llamada) y 2852 copias de −256 en el marco de MULT
  (una por llamada).
- Los demás accesos coinciden en cantidad: SGN, BF y las cargas de −256 y x8000 dentro de los
  bucles pasan a `STW`/`LDW` relativos a R6.

### Cómo leer la diferencia

- **En esta comparación, ninguna variante nativa ejecuta menos que LC-3.** Es consecuencia de
  la decisión 4: con las separaciones por restas, la nativa no aprovecha sus desplazamientos
  (ver E9 y E10), y solo quedan los costos de acceso a datos y de marco.
- **Efecto de la ISA (sin `LD`/`ST` relativos al PC):** con los datos donde los pone el
  original (variante A), cada acceso cuesta dos instrucciones (`LEA` + `LDW`/`STW`) en lugar
  de una. Las instrucciones de acceso a datos se duplican exactamente (80 812 → 161 624), y el
  70 % del exceso de A (60 902 de 86 757) viene de la carga de −256 **dentro de la fase 2**,
  que se repite en cada vuelta. Los accesos a memoria en sí son los mismos (90 340 lecturas y
  20 920 escrituras en LC-3 y en A): lo que cambia es el cálculo de la dirección.
- **Efecto de la decisión de almacenamiento (variante B):** llevar los datos al marco anula el
  costo dentro del bucle (`LDW R2, R6, #14` es una sola instrucción, como `LD`), a cambio de un
  costo fijo por llamada: armar y guardar −256 (4) y un marco más grande (3 más en prólogo y
  epílogo de MULT). Por eso B − LC-3 = 6 + 7·(B − 1) sin corte, independiente de la base, y
  B evita el 75 % del exceso de A (65 189 instrucciones).
- **Cuándo B pierde más:** con bases enteras (BF = 0), la fase 2 no se ejecuta y el costo fijo
  de B no se amortiza: en los largos 1.0^1000 y (−1.0)^999, B ejecuta casi tanto como A
  (69 957 y 77 871 frente a 71 950 y 79 862).
- **Llamadas anidadas:** `JSR`, retornos y marcos cuestan lo mismo en las dos ISA salvo por el
  tamaño del inmediato de `ADD R6` (−8..7 frente a −16..15 de LC-3): 409 `JSR` en el
  subconjunto en las tres; el prólogo y el epílogo suman 6021, 6903 y 7376.
- **Reentrancia:** B es reentrante y A y LC-3 no. Es una propiedad de la decisión de
  almacenamiento de cada versión, no de la ISA.
- Son cantidades de instrucciones, no tiempo ni ciclos.

### Referencia: el original g5 (nivel 3, aparte)

Se enlaza tal cual desde `LC3_BENCHMARK_DIR` y se llama con `LD R5` / `JSRR R5`. No entra en
la comparación principal ni se ajusta.

- Estáticas: 109, igual que la LC-3 propia.
- Los 241 casos válidos (R0, R1-R4, R5 = dirección de entrada, R6). **No se verificaron R7 ni
  la memoria.**
- Observado: en los 241 casos el conteo es idéntico al de la LC-3 propia y a la fórmula
  cerrada.

### Tiempo de ejecución (entorno de desarrollo, Python 3.13)

- `test_potencia_q8`: 348,4 s (24 pruebas).
- `python3 -B -m benchmark_comparativo.potencia_q8`: 263,1 s.
- Las dos se corrieron al mismo tiempo, en una máquina de 2 núcleos.

### Limitaciones

- La comparación excluye por decisión las separaciones con desplazamientos: no mide la mejor
  versión nativa posible.
- Las ventanas por bloque y de acceso a datos se midieron en el subconjunto de 64 casos; la
  descomposición para los 241 casos sale del modelo, verificado contra la medición.
- 1.0^1000 y (−1.0)^999 no están en el subconjunto detallado.
- No se probaron exponentes mayores que 1000 (dominio hasta 32 767).
- NZP, R7 y memoria del original no se verifican.
- La referencia del original depende de `LC3_BENCHMARK_DIR`.
- Validación local en Python 3.10.12: ver la sección siguiente.

### Validación local y regresión completa

- **E11 en Python 3.10.12 (equipo del usuario), ejecutada:**
  `LC3_BENCHMARK_DIR=/home/gregor/Escritorio/benchmark_actual python3 -B -m unittest
  benchmark_comparativo.test_potencia_q8 -v`

  ```
  Ran 24 tests in 518.858s

  OK
  ```
- **Regresión completa E1-E11, ejecutada por el autor en su equipo** (Linux Mint, Python
  3.10.12), con los 12 módulos de prueba del comando de la [guía rápida](#guía-rápida):

  ```
  Ran 241 tests in 1478.322s

  OK
  ```

  Los 241 tests son los 235 de E1-E11 (24 de E11, 25 de E10 y 186 de E1-E9) más los 6 de
  `CierreVentanaTest`, agregados a `test_medicion` por la corrección C2 de la medición (que
  sean 241, como los casos de E11, es una coincidencia). Esta ejecución la hizo el autor; la
  documentación solo registra su resultado.

## S1: seno de Taylor (g21), diseño 2 × 2

Compara la rutina `CALCULAR_SENO` de `lib/g21_senotaylor_subrutina.asm` en LC-3 y en la ISA
nativa, con dos formas de dividir por 4096. Así se separan dos efectos: el de la ISA y el de
un cambio de algoritmo aplicado igual en las dos. Código: `seno_taylor.py`,
`programas/lc3/seno_taylor.asm`, `programas/nativo/seno_taylor.asm` y `test_seno_taylor.py`.

### Contrato

g21 no tiene un contrato escrito: este es el que se observa en el fuente.

- **Entrada:** `R0` = ángulo en décimas de grado (entero con signo de 16 bits), válido de 0 a
  3600. Fuera de ese rango, `R0` = xFFFF y los registros quedan restaurados.
- **Salida:** `R0` = seno en Q3.12 (4096 = 1,0), en complemento a dos, con truncamientos.
- **Registros:** guarda y restaura `R1`–`R5` y `R7` en un bloque estático; `R3` apunta a ese
  bloque durante la rutina. La versión LC-3 no usa `R6`.
- **Precondición nativa:** en N-F y N-D, `R6` debe apuntar a una pila válida, porque la rutina
  usa la palabra `R6 − 2`. La ISA nativa no tiene `ST` relativo al PC y, en una traducción
  fiel, no queda un registro libre para el primer guardado.
- Usa variables estáticas: no es reentrante.

### Algoritmo

Reduce el ángulo al primer cuadrante y guarda el signo; calcula x = a · 12868 / 1800 en Q3.12,
luego x², x³ y x⁵, y suma S = x − x³/6 + x⁵/120 − (x⁵/120 · x²/4096)/42 con el signo del
cuadrante. Todos los productos son **sumas sucesivas** sobre dos palabras en base 32768
(`R4` < 32768, `R5` = cantidad de desbordes) y todas las divisiones son **restas sucesivas**.

### Las cuatro variantes

| Variante | ISA | División por 4096 | Origen | Instrucciones estáticas |
|---|---|---|---|---:|
| L-F | LC-3 | restas sucesivas | copia fiel de la rutina original (`programas/lc3/seno_taylor.asm`) | 295 |
| L-D | LC-3 | directa: 8 · `R5` con tres `ADD`, más los bits 14–12 de `R4` con `AND` y máscaras (15 instrucciones) | generada en memoria a partir de L-F | 295 |
| N-F | nativa | restas sucesivas | traducción fiel a la ISA nativa (`programas/nativo/seno_taylor.asm`) | 319 |
| N-D | nativa | directa: (`R5` SHL 3) OR (`R4` SHR 12), 3 instrucciones | generada en memoria a partir de N-F | 263 |

- L-D y N-D no tienen archivo propio: se generan reemplazando **solo** las cuatro divisiones
  por 4096, así que el resto del texto es idéntico a L-F y N-F. Las divisiones por 1800, 6,
  120 y 42 y todas las multiplicaciones siguen siendo por restas y sumas sucesivas.
- La división directa calcula Q = 8 · `R5` + ⌊`R4` / 4096⌋, que es exacta porque `R4` < 32768.
  `DivisionDirectaTest` la ejecuta en el simulador para todos los `R4` de 0 a 32767, con
  varios valores de `R5`.

### Medición y casos

- Ventana: la llamada a `CALCULAR_SENO`, retorno incluido (`VentanaLlamada`). El driver queda
  fuera.
- 30 casos: 14 de cuadrantes y sus bordes (0, 1, 2, 899, 900, 901, 1799, 1800, 1801, 2699,
  2700, 2701, 3599 y 3600), 6 en la frontera de x⁵ ≥ 32768 (868 a 870 y 2730 a 2732),
  5 representativos (300, 455, 1350, 2250 y 3150), 4 inválidos (xFFFF, 3601, x8000 y x7FFF) y
  1 aleatorio (semilla 20261203).
- En cada caso y cada variante, las pruebas comprueban que `R0` coincide con el modelo
  aritmético (y, en L-D y N-D, con L-F y N-F), que los registros se conservan, que la rutina
  vuelve con `R7` intacto (captura en el driver) y que el conteo dinámico es igual al modelo
  de costo de esa variante. Los bloques y los valores intermedios se comprueban en un
  subconjunto de casos.
- L-F se contrasta además con el original g21 enlazado desde `LC3_BENCHMARK_DIR` (referencia
  de nivel 3, `OriginalTest`, que se omite si no está la carpeta).

### Resultados observados (30 casos; ventana: la llamada a `CALCULAR_SENO`)

| Variante | Instrucciones dinámicas | Frente a la misma ISA con restas | Frente a LC-3 con la misma división |
|---|---:|---:|---:|
| L-F | 8 027 306 | — | — |
| L-D | 3 690 407 | −54,03 % | — |
| N-F | 8 175 056 | — | +1,84 % |
| N-D | 3 740 627 | −54,24 % | +1,36 % |

Los totales son la suma de los modelos de costo en los 30 casos; las pruebas comprueban que
la medición de cada caso coincide con su modelo.

### Cómo leer la diferencia

- El cambio de algoritmo pesa mucho más que la ISA: la división directa reduce alrededor del
  54 % en las dos, mientras que la diferencia entre ISA no llega al 2 %. La reducción grande
  es una optimización del algoritmo, no una ventaja de una arquitectura.
- La nativa ejecuta más en las dos formas de dividir. N-F es una traducción fiel: sin `LD` y
  `ST` relativos al PC, cada acceso a una variable estática necesita `LEA` + `LDW`/`STW` o un
  acceso relativo a `R3` o `R6`.
- Con división directa, la versión nativa (3 instrucciones) es más corta que la de LC-3
  (15, con 3 saltos). Eso reduce la diferencia absoluta de 147 750 a 50 220 instrucciones,
  pero no la invierte.
- Son instrucciones dinámicas, no ciclos ni tiempo.

### Comandos

Desde la raíz del proyecto:

```bash
python3 -B -m benchmark_comparativo.seno_taylor                 # 30 casos de N-F frente al modelo y a L-F
python3 -B -m benchmark_comparativo.seno_taylor --lf            # 30 casos de L-F frente al modelo
LC3_BENCHMARK_DIR=/ruta/al/benchmark \
python3 -B -m benchmark_comparativo.seno_taylor --etapa1        # modelo frente al original g21 (--sin-bloques: sin la medición por bloques)
LC3_BENCHMARK_DIR=/ruta/al/benchmark \
python3 -B -m unittest benchmark_comparativo.test_seno_taylor -v
```

El módulo no tiene `--detalle`. Ningún comando imprime las variantes L-D y N-D: sus cifras
salen de los modelos de costo y de `DFuncionalTest`, que compara cada caso medido con su
modelo.

### Validación local

Ejecutada por el autor en su equipo (Linux Mint, Python 3.10.12), con el comando de prueba
anterior:

```
Ran 29 tests in 1461.887s

OK
```

### Limitaciones

- El contrato se dedujo del fuente: g21 no tiene uno escrito.
- N-F es una traducción fiel del original, no la mejor implementación nativa posible
  (nivel 2).
- La variante D cambia solo las cuatro divisiones por 4096; las demás divisiones y las
  multiplicaciones siguen siendo por restas y sumas sucesivas.
- N-F y N-D necesitan `R6` apuntando a una pila válida; L-F y L-D no usan `R6`.
- Los bloques y los valores intermedios se verificaron en un subconjunto de casos; el total
  de los 30 casos sale de comparar cada caso con el modelo de costo.
- No se midieron ciclos, tiempo real, caché, pipeline, consumo ni latencia.
