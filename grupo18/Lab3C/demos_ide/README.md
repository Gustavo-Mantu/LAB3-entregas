# Programas de demostración de la IDE

Programas cortos para mostrar Lab3C Studio en clase. Vienen de a pares, uno por
arquitectura, con el mismo algoritmo en los dos: así se puede abrir cada par en dos pestañas,
ejecutar las dos versiones y comparar el resultado y las instrucciones que usa cada ISA.

| Par | Archivos | Qué calcula | Sección |
|---|---|---|---|
| Introductorio | `demo_lc3.asm`, `demo_nativo.asm` | 5 × 3 por sumas sucesivas | [§1](#1-demo-introductorio-5--3) |
| Booth | `booth_lc3.asm`, `booth_nativo.asm` | Siete productos con el algoritmo de Booth | [§2](#2-multiplicación-de-booth) |
| Seno | `seno_lc3.asm`, `seno_nativo.asm` | sen(30°) ≈ x − x³/6, en Q8.8 | [§3](#3-seno-por-serie-de-taylor) |

Todos se abren desde la raíz del proyecto (requiere PySide6; ver el
[README](../README.md#5-instalación)), no necesitan archivos externos ni entrada, e imprimen
`OK: …` o `ERROR`. El **selector de arquitectura** de la barra de herramientas vale para todas
las pestañas y empieza en **Nativo (Lab3C)**: hay que cambiarlo al pasar de un archivo LC-3 a
uno nativo. Las pruebas están en [tests/test_demos_ide.py](../tests/test_demos_ide.py) (§1) y
[tests/test_demos_algoritmos.py](../tests/test_demos_algoritmos.py) (§2 y §3); las cantidades
de instrucciones de este documento son las que esas pruebas exigen.

## 1. Demo introductorio: 5 × 3

Los dos programas hacen el mismo cálculo:

1. Multiplican A = 5 por B = 3 con sumas sucesivas.
2. Guardan el producto en la variable `RES` de memoria.
3. Lo vuelven a cargar en `R3` y lo comparan con 15.
4. Imprimen `OK: 5 x 3 = 15` o, si no da 15, `ERROR`.

| Archivo | Arquitectura | Qué muestra | Instrucciones ejecutadas (B = 3 / B = 4) |
|---|---|---|---:|
| `demo_lc3.asm` | LC-3 | `LD`/`ST` relativos al PC, bucle con `BRp`, comparación con `NOT` y `ADD` (sin `CMP`), `LEA`, `PUTS`, `HALT`; el PC avanza de a 1 | 22 / 25 |
| `demo_nativo.asm` | Nativo (Lab3C) | `LEA` + `LDW`/`STW` con desplazamientos en bytes, `CMP`, inmediatos de 4 bits (−8..7), `TRAP x22` (PUTS); el PC avanza de a 2 | 24 / 27 |

### Abrirlos

```bash
python3 -m ide demos_ide/demo_lc3.asm demos_ide/demo_nativo.asm
```

El **selector de arquitectura** de la barra de herramientas vale para todas las pestañas y
empieza en **Nativo (Lab3C)**: hay que cambiarlo al pasar de un programa al otro. La IDE no
deduce la arquitectura del archivo.

### LC-3: `demo_lc3.asm`

1. Activar la pestaña `demo_lc3.asm` y poner el selector en **LC-3**.
2. **Ensamblar** (Ctrl+B). La Consola muestra la imagen: x3000-x302B (44 palabras).
3. **Paso** (F10). La sesión queda pausada en la primera instrucción, sin ejecutarla.
4. Seguir con **Paso** y mirar la barra de estado, «Último paso»: muestra la instrucción
   ejecutada, el PC siguiente, `R0`–`R7` y las banderas. El cursor del editor marca la próxima
   instrucción.
5. **Continuar** (F5) ejecuta hasta el final: la Consola muestra `OK: 5 x 3 = 15`.

Qué observar con Paso:

| Pasos | Instrucción | Qué cambia |
|---|---|---|
| 1–3 | `LD R1, A`, `LD R0, B`, `AND R2, R2, #0` | `R1` = x0005, `R0` = x0003, `R2` = x0000; PC x3001, x3002, x3003 |
| 4–12 | el bucle (`ADD`, `ADD`, `BRp`) | `R2` = x0005, x000A, x000F; `R0` baja hasta x0000 y la bandera pasa a Z |
| 13–14 | `ST R2, RES`, `LD R3, RES` | `R3` = x000F: el valor volvió de memoria (`RES` está en x3015) |
| 15–18 | `LD R4, ESPERADO`, `NOT`, `ADD #1`, `ADD R4, R3, R4` | `R4` = x000F, xFFF0, xFFF1 y x0000 (bandera Z: son iguales) |
| 20–22 | `LEA`, `PUTS`, `HALT` | `R0` = x3017 (el mensaje); `PUTS` y `HALT` son TRAP y cambian `R7` |

La IDE no tiene vista de memoria: que `RES` guardó 15 se ve porque `R3` lo vuelve a leer.

### Nativo: `demo_nativo.asm`

1. Activar la pestaña `demo_nativo.asm` y poner el selector en **Nativo (Lab3C)**.
2. **Ensamblar** (Ctrl+B). La Consola muestra el origen, 0x3000, y el tamaño, 69 bytes.
3. **Ejecutar** (F5). El programa corre de una vez y la Consola muestra
   `OK: 5 x 3 = 15` y el resumen: 24 instrucciones ejecutadas y PC final x3024.

En la ISA propia la IDE **no** tiene Paso, Pausar ni Detener, y no muestra los registros: lo
que se puede observar es la salida y el resumen. Para explicar el código conviene recorrer el
fuente:

- `LEA R5, A` deja en `R5` la dirección de los datos (x302A); `A`, `B` y `RES` se leen como
  `R5 + 0`, `R5 + 2` y `R5 + 4` **bytes**, porque cada palabra ocupa 2 bytes.
- 15 no entra en un inmediato de 4 bits, así que se arma con tres `ADD` (7 + 7 + 1).
- `CMP R3, R4` compara directamente; LC-3 necesita `NOT`, `ADD #1` y otra suma.
- Las instrucciones están en direcciones pares: el PC avanza de a 2.

Desde la terminal, el mismo programa se puede ensamblar y ejecutar con las herramientas
nativas; el ensamblador escribe `demos_ide/demo_nativo.bin`, que no se versiona:

```bash
python3 -m assembler demos_ide/demo_nativo.asm
python3 -m simulator demos_ide/demo_nativo.bin
```

### Provocar el caso de error

En cualquiera de los dos programas, cambiar la línea de `B` de `#3` a `#4`:

```asm
B         .FILL #4        ; demo_lc3.asm
```

```asm
B:
    .FILL #4              ; demo_nativo.asm
```

Al volver a ejecutar, el producto es 20 y el programa imprime `ERROR`. El bucle da una vuelta
más (3 instrucciones), así que se ejecutan 25 instrucciones en LC-3 y 27 en la nativa.

Los dos programas no son demostraciones protegidas: se pueden editar y guardar. Para dejarlos
como estaban, restaurar `#3`.

## 2. Multiplicación de Booth

**Objetivo.** Mostrar el algoritmo de Booth con números pequeños y ver por qué LC-3 necesita
muchas más instrucciones: no tiene desplazamiento a la derecha y lo tiene que emular.

**El algoritmo.** Trabaja sobre tres registros pegados, A:Q:Q₋₁ (16 + 16 + 1 bits):
M = X (multiplicando), Q = Y (multiplicador), A = 0 y Q₋₁ = 0. En cada una de las 16 vueltas
mira el par (Q₀, Q₋₁):

| Par (Q₀, Q₋₁) | Acción sobre A |
|---|---|
| 01 | A = A + M |
| 10 | A = A − M |
| 00 o 11 | nada |

Después desplaza A:Q:Q₋₁ un bit a la derecha, de forma **aritmética**: Q₋₁ recibe Q₀, Q recibe
A₀ en su bit 15 y A conserva su bit de signo. Al terminar, A:Q es el producto de 32 bits
(A = mitad alta, PH; Q = mitad baja, PL).

**Contrato de `BOOTH`** (el mismo en las dos versiones):

- Entrada: `R0` = X, `R1` = Y, enteros con signo en [−128, 127]. Con |X| ≤ 128, A + M y A − M
  nunca desbordan 16 bits, así que el bit 15 de A es siempre su signo.
- Salida: `R4` = A (PH), `R5` = Q (PL).
- Destruye `R0`–`R3`; en LC-3 también `R7` (lo guarda para poder volver, porque llama a
  `DESPL_DER`). No usa `R6`: el driver lo usa para recorrer la tabla. Después de la llamada, el
  driver solo confía en `R4`, `R5` y `R6`.

**Los siete casos.** Cada fila de la tabla `CASOS` tiene X, Y, PH y PL esperados, y dos lugares
donde el programa escribe PH y PL obtenidos. Los dos programas usan la misma tabla.

| X | Y | Producto | PH | PL |
|---:|---:|---:|---:|---:|
| 3 | 5 | 15 | x0000 | x000F |
| −3 | 5 | −15 | xFFFF | xFFF1 |
| 7 | −4 | −28 | xFFFF | xFFE4 |
| −8 | −8 | 64 | x0000 | x0040 |
| 0 | 9 | 0 | x0000 | x0000 |
| 127 | −128 | −16256 | xFFFF | xC080 |
| −128 | −128 | 16384 | x0000 | x4000 |

Si los siete productos coinciden, imprime `OK: 7 productos correctos`. Para ver `ERROR`, basta
cambiar un operando o un resultado esperado de la tabla.

**Abrirlos:**

```bash
python3 -m ide demos_ide/booth_lc3.asm demos_ide/booth_nativo.asm
```

**LC-3 (`booth_lc3.asm`, selector en LC-3).** Con Paso (F10), el primer caso (3 × 5) muestra:

- `R0` = x0003 y `R1` = x0005 al cargar la fila; `JSR BOOTH` deja en `R7` la dirección de
  vuelta.
- En la primera vuelta el par es 10 (Q = 0101, Q₋₁ = 0): `R4` (A) pasa a xFFFD = −3.
- `JSR DESPL_DER` emula el desplazamiento: `R2` empieza en 1 y avanza como una marca (x0002,
  x0004, x0008…) mientras los bits del valor se copian detrás de ella. Son 15 vueltas por cada
  desplazamiento, dos desplazamientos por vuelta de Booth.
- Al terminar la primera vuelta, Q = x8002 y A = xFFFE (−3 desplazado con su signo).

Recorrer una vuelta completa lleva unos 230 pasos: conviene mostrar la primera resta y unas
vueltas de `DESPL_DER`, y después **Continuar** (F5).

**Nativo (`booth_nativo.asm`, selector en Nativo).** **Ejecutar** (F5) muestra
`OK: 7 productos correctos` y el resumen. El desplazamiento de A:Q son cinco instrucciones en
línea: `AND`/`SHL` para llevar A₀ al bit 15, `SHR` y `OR` para Q y `SAR` para A.

| Instrucciones ejecutadas | LC-3 | Nativo |
|---|---:|---:|
| Programa completo | 25 907 | 1 459 |
| Las siete llamadas a `BOOTH` | 25 761 (unas 3680 por producto) | 1 326 (unas 189 por producto) |
| Driver (recorrer la tabla y comparar) | 146 | 133 |

| | LC-3 | Nativo |
|---|---|---|
| Restar M | `MENOS_M` = `NOT` + `ADD #1`, guardado en memoria | `SUB` |
| Q₋₁ − Q₀ | `NOT`, `ADD #1`, `ADD` | `SUB` |
| Desplazar A:Q | subrutina `DESPL_DER`, dos llamadas de unas 100 instrucciones cada una | `SHL`, `SHR`, `OR`, `SAR` |
| Variables de la rutina | `M`, `MENOS_M`, `Q_1`, `CONTADOR` en memoria (`LD`/`ST`) | todas en registros |
| Tabla | `LDR`/`STR` con desplazamiento en palabras (fila de 6) | `LDW`/`STW` con desplazamiento en bytes (fila de 12) |
| Contador de 16 | `ADD #-16` (inmediato de 5 bits) | dos `ADD #-8` (inmediato de 4 bits) |

## 3. Seno por serie de Taylor

**Objetivo.** Calcular un seno en punto fijo con las mismas operaciones en las dos
arquitecturas, sin instrucciones de multiplicación ni de división en ninguna de las dos.

Es una **demostración didáctica simplificada**: usa solo los dos primeros términos de la serie
y un ángulo fijo. **No es el experimento S1** del benchmark comparativo, no usa sus rutinas ni
reproduce sus resultados (S1 usa Q3.12 y la serie hasta x⁷).

**La aproximación.** sen(x) ≈ x − x³/6, con x en radianes. Para 30°, x = π/6 ≈ 0,5236.

**Q8.8.** Cada valor es un entero de 16 bits que representa ese entero dividido por 256: 256
representa 1,0 y 128 representa 0,5. Al multiplicar dos valores Q8.8, el producto tiene 16 bits
fraccionarios y hay que dividirlo por 256 para volver a Q8.8; esa división trunca.

| Paso | Cálculo entero | Resultado | Valor real | Valor exacto |
|---|---|---:|---:|---:|
| x | π/6 · 256 = 134,04, redondeado | 134 = x0086 | 0,5234 | 0,5236 |
| x² | 134 · 134 / 256 = 17956 / 256 | 70 | 0,2734 | 0,2742 |
| x³ | 70 · 134 / 256 = 9380 / 256 | 36 | 0,1406 | 0,1436 |
| x³/6 | 36 / 6 | 6 | 0,0234 | 0,0239 |
| sen ≈ x − x³/6 | 134 − 6 | **128 = x0080** | **0,5** | 0,4997 (serie) |

Los truncamientos se compensan y el resultado es exactamente 0,5; con otros ángulos no tiene por
qué pasar. Los productos (17956 y 9380) entran en 16 bits con signo.

**Qué hacen los dos programas.** Calculan x², x³, x³/6 y el seno, y guardan cada uno en
memoria (`CUADRADO`, `CUBO`, `TERMINO`, `SENO`). Vuelven a leer `SENO`, lo comparan con
`ESPERADO` = x0080 e imprimen `OK: sen(30 grados) = x0080 = 0.5 en Q8.8` o `ERROR`. Para ver
`ERROR`, cambiar `ESPERADO`.

**Abrirlos:**

```bash
python3 -m ide demos_ide/seno_lc3.asm demos_ide/seno_nativo.asm
```

En los dos, **Ejecutar** (F5) con el selector en la arquitectura del archivo. En LC-3 se puede
seguir con Paso: `R3` muestra los resultados a medida que se calculan: x4624 (17956) y x0046
(70), x24A4 (9380) y x0024 (36), x0006 y, al final, x0080.

**Mismas operaciones, distintas instrucciones.** Ninguna de las dos ISA tiene multiplicación
ni división: las dos usan la subrutina `MULT` (sumas sucesivas) y `DIVIDIR` (restas
sucesivas).

| Operación | LC-3 | Nativo |
|---|---|---|
| Multiplicar | `MULT`: sumas sucesivas (134 vueltas cada vez) | `MULT`: sumas sucesivas (134 vueltas cada vez) |
| Dividir por 256 | `DIVIDIR` con restas sucesivas (70 y 36 vueltas) | `SHR R3, R3, #8`: una instrucción, el mismo cociente para valores positivos |
| Dividir por 6 | `DIVIDIR`, restas sucesivas | `DIVIDIR`, restas sucesivas, con `SUB` |
| x − x³/6 | `NOT`, `ADD #1`, `ADD` | `SUB` |
| Datos | `LD`/`ST` relativos al PC | `LEA R5, X` y `LDW`/`STW` con desplazamientos de 0 a 10 bytes |

| Instrucciones ejecutadas | LC-3 | Nativo |
|---|---:|---:|
| Programa completo | 1 311 | 866 |

Las dos versiones dejan los mismos valores en memoria: las pruebas lo comprueban. El demo
nativo usa menos del 1 % del límite de 100 000 instrucciones de la IDE.

## 4. Comparación de los tres pares

| Par | Algoritmo | Instrucciones clave en LC-3 | Instrucciones clave en Nativo | Instrucciones ejecutadas (LC-3 / Nativo) | Resultado |
|---|---|---|---|---:|---|
| Introductorio | 5 × 3 por sumas sucesivas | `LD`/`ST` relativos al PC, `NOT` + `ADD` para comparar | `LEA` + `LDW`/`STW`, `CMP` | 22 / 24 | `OK: 5 x 3 = 15` en las dos |
| Booth | Booth de base 2, 16 vueltas, 7 productos | subrutina de desplazamiento, `NOT` + `ADD #1` para restar | `SUB`, `SHL`, `SHR`, `OR`, `SAR` | 25 907 / 1 459 | `OK: 7 productos correctos` en las dos |
| Seno | x − x³/6 en Q8.8, con sumas y restas sucesivas | restas sucesivas para dividir por 256, `NOT` + `ADD` para restar | `SHR 8` para dividir por 256, `SUB` | 1 311 / 866 | x0080 = 0,5; `OK` en las dos |

Las cantidades son **instrucciones dinámicas** (instrucciones ejecutadas), no tiempo. No miden
ciclos de reloj ni tiempo real, y una diferencia de instrucciones no implica un factor de
velocidad equivalente: cada instrucción puede costar distinto en una implementación real.

- **Introductorio:** la nativa ejecuta 2 instrucciones más: necesita `LEA` antes de leer los
  datos y tres `ADD` para armar 15, y ahorra con `CMP`.
- **Booth:** la mayor diferencia viene del desplazamiento a la derecha, que la ISA propia tiene
  y LC-3 emula con un bucle. Es el mismo efecto que mide el experimento E9 del benchmark
  comparativo, aunque con otra rutina y otros casos.
- **Seno:** las multiplicaciones por sumas sucesivas cuestan lo mismo en las dos; la diferencia
  está en dividir por 256, que LC-3 hace con restas y la ISA propia con un desplazamiento.

## 5. Diferencias de la IDE que hay que tener presentes

| | LC-3 | Nativo (Lab3C) |
|---|---|---|
| Ejecutar | por tramos; la salida aparece mientras corre | de una vez; la salida aparece al terminar |
| Paso, Pausar, Continuar, Detener | sí | no |
| Registros | en «Último paso», después de cada Paso | no se muestran |
| Memoria | no hay vista de memoria | no hay vista de memoria |
| Resumen final | estado, instrucciones y PC | estado, instrucciones y PC |

Más detalle en [docs/IDE.md](../docs/IDE.md).
