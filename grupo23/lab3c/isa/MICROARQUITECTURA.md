# LOVELACE — Microarquitectura propuesta y costo en hardware

La consigna pide diseñar la ISA, no construir el procesador. El tiempo de ejecución se estima con un
**modelo de ciclos por instrucción** (`modelo_ciclos.py`): a cada instrucción ejecutada se le asigna una
cantidad de ciclos según su clase y se suman. No es un procesador diseñado ni simulado. Este documento
justifica esas cantidades: muestra **cómo se implementaría** la ISA LOVELACE sobre el camino de datos de la
LC-3 de Patt y Patel, **de dónde sale cada número de ciclos** y **cuánto hardware agrega** cada instrucción
nueva, comparado con lo que ahorra en el benchmark. Es un esquema por bloques: no se diseñaron las
compuertas.

## 1. Supuestos (los mismos para las dos ISA)

- Camino de datos como el de la LC-3 en Patt y Patel, donde cada instrucción tarda varios ciclos: un bus
  interno de 16 bits, un banco de 8
  registros con dos puertos de lectura y uno de escritura, una ALU y una unidad de control con una
  máquina de estados.
- **La memoria responde en un ciclo** (en la LC-3 real se espera la señal R). Como el supuesto es el mismo
  para las dos ISA, no favorece a ninguna.
- Cada instrucción usa solo las etapas que necesita, un ciclo cada una: búsqueda (IF), decodificación y
  lectura de registros (ID), ejecución (EX), acceso a memoria (MEM) y escritura del registro (WB).
- **El período del reloj es el mismo en las dos ISA**: lo fija la etapa más lenta, que es la suma de 16 bits
  o el acceso a memoria (sección 4).

## 2. Camino de datos

![Camino de datos supuesto para el modelo de ciclos por instrucción](camino_de_datos.svg)

En el informe (Figura 6) los mismos bloques nuevos se dibujan con la notación del camino de datos del
material de la cátedra; este esquema, con bus, IR, MAR y MDR, es el que justifica los ciclos del modelo.

| Bloque | En la LC-3 | Cambio en la ISA LOVELACE | Instrucciones que lo usan |
|---|---|---|---|
| PC | Incremento +1 | Incremento **+2** (direcciones de byte) | todas |
| Sumador de direcciones | PC o BaseR + SEXT(offset) | El offset entra **corrido un lugar** (×2): es un cableado, no agrega compuertas | `BR`, `LD`, `ST`, `LDR`, `STR`, `LEA`, `JSR`, `BRR`, `DBP`, `BRX` |
| ALU | ADD, AND, NOT | + `SUB` (B invertido y acarreo de entrada 1), `ADC` (acarreo de entrada = C), `ADDX` (B corrido ×2), `OR`, `XOR`; salen el acarreo y el desborde | `SUB`, `ADC`, `ADDX`, `OR`, `XOR` |
| PSR | Privilegio y N Z P | **+ C y V** | `ADD`, `SUB`, `ADC`, `ADDX`, corrimientos, `BRX` |
| **Desplazador de barril** (nuevo) | — | 17 bits (los 16 del registro y C) en 5 niveles de 1, 2, 4, 8 y 16 lugares | `LSL`, `LSR`, `ASR`, `RLC` |
| **Unidad MUL/DIV** (nueva) | — | Secuencial, **un bit por ciclo**, con dos registros de desplazamiento (A de 17 bits y Q de 16) y el **sumador de la ALU** | `MUL`, `MULH`, `MULHU`, `DIV`, `REM`, `DIVU`, `REMU` |
| **Detector de signo/cero** (nuevo) | — | Mira el registro leído: bit 15 y un NOR de 16 entradas | `BRR`, `DBP` |
| **Codificador de prioridad** (nuevo) | — | Elige el próximo registro de la máscara de 8 bits | `PUSH`, `POP` |
| Memoria | Palabras de 16 bits | **Dos bancos de bytes** (par = byte bajo, impar = byte alto) con escritura habilitada por byte; una palabra usa los dos bancos a la vez | todas las de memoria |
| **Selección de byte** (nueva) | — | Elige el byte bajo o el alto, extiende el signo (`LDB`) o lo combina con el registro (`LDBH`) | `LDB`, `LDBH`, `STB`, `STBH` |
| **Control de alineación** (nuevo) | — | El bit 0 de la dirección de un acceso de palabra o de un salto genera una excepción | accesos de palabra y saltos |
| Unidad de control | 4 bits de opcode | 5 bits de opcode, unos 10 estados nuevos (sección 3) y un contador de 5 bits | — |

## 3. Secuencia de control: de dónde salen los ciclos del modelo

Las dos primeras etapas son iguales para todas las instrucciones:

- **IF:** `MAR ← PC`, `PC ← PC + 2`, `IR ← M[MAR]`. Si el PC es impar, excepción de alineación.
- **ID:** se decodifica el opcode, se leen SR1 y SR2 (o DR, en `LDBH`) y se extiende el signo del offset.

| Clase | Ciclos | Etapas después de IF e ID | Qué hace cada etapa |
|---|---:|---|---|
| Saltos: `BR`, `BRR`, `BRX`, `JMP`, `RET` | **3** | EX | El sumador de direcciones calcula el destino mientras se evalúa la condición: N Z P en `BR`, el detector de signo/cero en `BRR`, C, V y Z en `BRX`. Si se cumple, `PC ← destino` |
| ALU, corrimientos, `LEA`, `JSR`, `JSRR` | **4** | EX, WB | EX: ALU o desplazador (los dos son combinacionales). WB: escribe DR y las banderas |
| `DBP` | **4** | EX, WB | EX: la ALU calcula R − 1 y el sumador de direcciones, el destino. WB: escribe R y, si el resultado es positivo (detector), `PC ← destino` |
| Guardado: `ST`, `STR`, `STB`, `STBH` | **4** | EX, MEM | EX: dirección. MEM: escribe la palabra, o un solo banco en las de byte |
| Carga: `LD`, `LDR`, `LDB`, `LDBH` | **5** | EX, MEM, WB | EX: dirección. MEM: lee. WB: escribe DR; en las de byte pasa antes por la selección de byte |
| `PUSH` / `POP` de k registros | **3 + k** | k × MEM, WB | Cada MEM guarda o carga un registro (el que indica el codificador de prioridad) en R6 − 2i o R6 + 2i. WB: `R6 ← R6 ∓ 2k` |
| `TRAP` / `RTI` | **6** | 4 etapas | `TRAP`: cambia a la pila del supervisor, apila el PSR y el PC (2 MEM) y lee el vector (MEM). `RTI`: desapila el PC y el PSR (2 MEM), ajusta R6 y vuelve a la pila del usuario si corresponde |
| `MUL`, `MULH`, `MULHU` | **19** | 16 × EX, WB | Una iteración por bit del multiplicador: suma (o resta) en el sumador de la ALU y corrimiento de A:Q. `MUL` y `MULH` usan Booth de base 2, que trata el signo sin corrección; `MULHU`, suma y corrimiento sin signo (por eso A tiene 17 bits). WB: escribe Q (`MUL`) o A (`MULH`, `MULHU`); en `MUL`, V = 1 si A no es la extensión de signo de Q |
| `DIV`, `REM`, `DIVU`, `REMU` | **20** | 17 × EX, WB | Primer EX: detecta la división por cero y −32 768 / −1 y, si hay signo, toma los valores absolutos. Luego 16 iteraciones de división con restauración: resta de prueba en el sumador de la ALU y corrimiento de A:Q. WB: escribe el cociente (Q) o el resto (A), corrigiendo el signo a través de la ALU (0 − x) |

Los números de la columna **Ciclos** son exactamente los de `modelo_ciclos.py`.

**Estados nuevos de la unidad de control** (unos 10):
- desplazamiento;
- preparación de la división, iteración de MUL/DIV (se repite con el contador) y escritura de MUL/DIV;
- evaluación de `BRR`, de `BRX` y escritura con salto de `DBP`;
- iteración de `PUSH`, iteración de `POP` y ajuste final de R6.

Las instrucciones nuevas de la ALU (`SUB`, `ADC`, `ADDX`, `OR`, `XOR`) y las de byte usan los mismos
estados que `ADD`, `LDR` y `STR`: solo cambian las señales de control de la ALU o de la memoria.

## 4. Costo en hardware

Estimación por bloques. Como referencia, la LC-3 tiene unos **200 flip-flops** en el procesador:
8 registros de 16 bits, PC, IR, MAR y MDR de 16 bits, el PSR y el estado de la máquina de control.

| Bloque nuevo o ampliado | Elementos de memoria | Lógica combinacional (aprox.) |
|---|---:|---|
| Unidad MUL/DIV | A (17) + Q (16) + contador (5) = **38 flip-flops** | Multiplexores de carga y corrimiento de A:Q; **reusa el sumador de la ALU**. El multiplicando y el divisor no se copian: se siguen leyendo de SR2, que no cambia hasta WB |
| Desplazador de barril | — | 5 niveles × 17 bits = **85 multiplexores 2:1**, más la lógica que elige el bit que entra (0, signo o C) |
| Banderas C y V | **2 flip-flops** | Acarreo de salida y desborde de la ALU, más multiplexores para cargarlas desde la ALU o el desplazador |
| ALU ampliada | — | 16 XOR (invertir B en `SUB`), multiplexor del acarreo de entrada (0, 1 o C), 16 multiplexores (B o 2B en `ADDX`), 16 OR y 16 XOR, y un multiplexor de salida más ancho |
| `PUSH`/`POP` | Máscara pendiente: **8 flip-flops** | Codificador de prioridad de 8 a 3 |
| `BRR`, `DBP` | — | NOR de 16 entradas y comparación con n z p |
| `BRX` | — | Multiplexor de 8 entradas sobre C, V y Z |
| Memoria por byte | — | Selección de byte, extensión de signo y combinación de `LDBH` (unos 24 multiplexores) y dos habilitaciones de escritura |
| Alineación | — | Una compuerta sobre el bit 0 de la dirección |
| Decodificador | — | Opcode de 5 bits en lugar de 4 |

En total, unos **48 flip-flops nuevos (+24 %)** y lógica combinacional del orden de **300 compuertas o
multiplexores**, sin agregar sumadores: la única suma sigue siendo la de la ALU (más el sumador de
direcciones, que ya existía).

**El período del reloj no cambia.** El camino más lento sigue siendo la suma de 16 bits. El desplazador
tiene 5 niveles de multiplexores, menos retardo que el acarreo que recorre 16 bits. Una iteración de MUL o DIV
es una suma más un corrimiento (cableado), igual que un `ADD`.

**Por qué MUL y DIV secuenciales y no combinacionales.** Un multiplicador combinacional de 16 × 16
necesita unas 256 compuertas AND y unos 240 sumadores completos, y su retardo alargaría el período de
**todas** las instrucciones. El secuencial cuesta 38 flip-flops y lo paga solo quien multiplica: 19 ciclos.
Aun si `MUL` y `DIV` fueran el doble de lentas, la ISA LOVELACE sigue siendo **11,28 veces más rápida**
(`modelo_ciclos.py`).

## 5. ¿Se justifica? Hardware contra aporte medido

Aporte medido con `estudio_aporte.py`: instrucciones de más si se quita esa optimización, con la misma
salida. En total, la ISA LOVELACE ejecuta 339 600 instrucciones menos que la LC-3 (357 505 → 17 905).

| Hardware agregado | Costo | Aporte medido en el benchmark |
|---|---|---|
| Unidad MUL/DIV | 38 flip-flops, reusa el sumador | Seno por Taylor del G21: **+201 132**; `TODEC`: **+45 995** (también usa `ADC` y `SUB`); Booth del G18: +4208; EXP del G6: +3082; `OUTVAL` del G27: +2882; SQRT del G9: +2840; LOG del G14: +1704; LOG del G11: +1115. Además hace los corrimientos de cantidad variable (x >> k = parte alta de x·2^(16−k)). Es el bloque que más aporta: las rutinas que lo usan suman unas **263 000 instrucciones** (aproximado, porque los aportes se superponen) |
| Desplazador de barril | 85 multiplexores | CORDIC del G19: +3766; en SQRT del G9, LOG del G14 y DIV Newton del G12 (+697) reemplaza lazos que corrían de a un bit. El `PUTS` del sistema operativo lo usa para separar los dos caracteres de cada palabra |
| C, V y `ADC` | 2 flip-flops y un multiplexor | `SUMOVER` del G27 ejecutaba **49 625** instrucciones; con `ADD` + `ADC` cada suma de 32 bits bajó de 39 a 5 instrucciones, y la nueva `TODEC` ya no la llama |
| `BRR` y `DBP` | NOR de 16 entradas y estados de control | Solo con la mirilla, sin tocar el código: **+794** (`BRR` +573, `DBP` +221). `BRR` es la instrucción nueva más ejecutada (778 veces); `DBP`, 317 |
| `PUSH`/`POP` | 8 flip-flops y un codificador de prioridad | Guardar k registros cuesta 3 + k ciclos en lugar de 4k (k instrucciones `ST`) y ocupa una sola palabra de memoria |
| Memoria por byte | Dos bancos y unos 24 multiplexores | **Obligatoria** según la consigna; el benchmark no la usa (sección 9 de la especificación) |

**Conclusión.** Con unos 48 flip-flops y unas 300 compuertas más (+24 % de elementos de memoria y sin
nuevos sumadores), el benchmark ejecuta **19,97 veces menos instrucciones** y es **14,26 veces más rápido**
en ciclos, con el mismo período de reloj. Más del 75 % del ahorro (unas 263 000 de 339 600 instrucciones)
viene de la unidad MUL/DIV, que es también el bloque más barato en relación con lo que aporta, porque reusa
el sumador de la ALU.

Los aportes de la tabla no se suman exactamente, porque algunas optimizaciones se superponen (por
ejemplo, `TODEC` usa a la vez `DIVU`, `MUL` y `ADC`).
