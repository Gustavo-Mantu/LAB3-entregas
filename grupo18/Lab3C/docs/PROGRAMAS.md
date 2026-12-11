# Programas de demostración

Los siete programas son **programas de autocontrol**:
- ejecutan las instrucciones que prueban;
- comparan cada resultado con el valor esperado mediante `CMP`/`BR`;
- imprimen un mensaje `OK` **solo** si todas las comparaciones pasan;
- ante la primera diferencia, imprimen un mensaje de error y se detienen con `HALT`.

Un mensaje de error del programa **no** es un error del simulador. En los dos casos, éxito o
falla de la prueba, el programa termina normalmente con `HALT`: el simulador informa
`Estado: HALTED (HALT)` y devuelve el código 0. El resultado de la prueba se lee **en el
mensaje**. El estado `ERROR` (código 4) aparece solo si la ejecución misma falla, por ejemplo
ante una instrucción inválida o un salto a una dirección impar (ver
[SIMULADOR.md](SIMULADOR.md#7-estados-de-finalización)).

Los programas no muestran los valores calculados: como el simulador no imprime registros ni
números, el único resultado visible es el mensaje.

Estos programas son distintos de la suite automatizada: se verifican a sí mismos al
ejecutarlos. La suite los usa en `test_programs.py` (Insertion Sort en detalle),
`test_ide_build.py` y `test_ide_run.py` (los siete y sus `.bin`); ver
[PRUEBAS.md](PRUEBAS.md).

Aparte de estos siete programas nativos, [demos_ide/](../demos_ide/README.md) tiene tres pares
de programas (uno LC-3 y uno nativo, con el mismo algoritmo) pensados para mostrar la IDE; son
demostraciones didácticas, no las rutinas de los benchmarks.

## Cómo ejecutarlos

Desde la raíz del proyecto:

```bash
python3 -m assembler 04_memoria.asm && python3 -m simulator 04_memoria.bin
```

Los siete juntos:

```bash
for p in 01_aritmetica_logica 02_desplazamientos 03_comparaciones_saltos \
         04_memoria 05_subrutinas 06_booth insertion_sort; do
    python3 -m assembler $p.asm && python3 -m simulator $p.bin
done
```

Resultados obtenidos con el ensamblador y el simulador del proyecto (todos terminan con
`HALTED (HALT)` y código 0):

| Programa | Mensaje | Instrucciones | Tamaño | Memoria escrita |
|---|---|---|---|---|
| `01_aritmetica_logica.asm` | `OK: ARITMETICA Y LOGICA` | 43 | 144 bytes | 144 bytes |
| `02_desplazamientos.asm` | `OK: DESPLAZAMIENTOS` | 34 | 129 bytes | 129 bytes |
| `03_comparaciones_saltos.asm` | `OK: CMP Y SALTOS` | 28 | 122 bytes | 122 bytes |
| `04_memoria.asm` | `OK: MEMORIA` | 51 | 159 bytes | 159 bytes |
| `05_subrutinas.asm` | `OK: SUBRUTINAS Y SALTOS` | 30 | 158 bytes | 158 bytes |
| `06_booth.asm` | `OK: BOOTH Q7.8 - 18 CASOS` | 5336 | 508 bytes | 508 bytes |
| `insertion_sort.asm` | `OK: INSERTION SORT - 10 CASOS` | 3057 | 638 bytes | 638 bytes |

En los siete, la memoria escrita es igual al tamaño del programa. Como la carga ya escribe
toda la imagen, eso significa que ninguno escribe fuera de ella.

**Qué no usan.** Ninguno de los siete programas usa `NOP`, `GETC`, `OUT`, `TRAP x25`,
`.BLKW` ni `.EXTERNAL`, y ninguno necesita relleno de alineación. Esos casos se verifican solo
con las pruebas automatizadas.

---

## 1. Aritmética y lógica (`01_aritmetica_logica.asm`)

- **Demuestra:** `ADD`, `SUB`, `AND`, `OR`, `XOR` y `NOT`.
- **Cómo:** con `R0 = 12` y `R1 = 10` comprueba:
  - `12 + 10 = 22` y `12 − 10 = 2`;
  - `12 AND 10 = 8`, `12 OR 10 = 14` y `12 XOR 10 = 6`;
  - `NOT(10) + 10 = −1`.
- **Si falla:** `ERROR: RESULTADO INCORRECTO`.
- **No prueba:** el overflow modular ni las operaciones `SUB`, `OR` y `XOR` con inmediato.

## 2. Desplazamientos (`02_desplazamientos.asm`)

- **Demuestra:** `SHL`, `SHR` (lógico) y `SAR` (aritmético).
- **Cómo:** comprueba:
  - `5 << 2 = 20` y `20 >> 2 = 5`;
  - `SHR(−16, 2) = x3FFC`;
  - `SAR(−16, 2) = −4` y `SAR(20, 2) = 5`.
- **Si falla:** `ERROR: DESPLAZAMIENTO INCORRECTO`.
- **Observación:** contiene una instrucción `SAR R2, R3, #2` cuyo resultado no se verifica.

## 3. Comparaciones y saltos (`03_comparaciones_saltos.asm`)

- **Demuestra:** `CMP` (con registro y con inmediato) y las siete variantes de `BR` con sufijo.
- **Cómo:** con `R0 = −2` y `R1 = 1`:
  - comprueba que cada variante **se toma** en un caso: `BRn` con N, `BRz` con Z, `BRp` con P,
    `BRnz` con N, `BRnp` con N, `BRzp` con P y `BRnzp` siempre;
  - comprueba que `BRnz`, `BRnp` y `BRzp` **no se toman** con P, Z y N respectivamente;
  - comprueba que `CMP R1, #-1` da P.
- **No prueba:** que `BRn`, `BRz` y `BRp` no se tomen, ni las combinaciones restantes (por
  ejemplo, `BRnz` con Z).
- **Si falla:** `ERROR: CMP O BR INCORRECTO`.

## 4. Acceso a memoria (`04_memoria.asm`)

- **Demuestra:** `LDW`, `STW`, `LDBL`, `LDBH`, `STBL`, `STBH`, `LDI` y `STI`, además del orden
  Little Endian y la extensión de signo.
- **Cómo:** sobre una palabra `x807F` comprueba:
  - `STW` seguido de `LDW` devuelve el mismo valor;
  - `LDBL = x007F` y `LDBH = xFF80`;
  - `STBL xAA` deja `x80AA` y `STBH xBB` deja `xBBAA`, modificando un solo byte;
  - `LDI` a través de un puntero devuelve `x5678`;
  - `STI x9ABC` escribe en el destino.
- **Si falla:** `ERROR: MEMORIA`.

## 5. Subrutinas (`05_subrutinas.asm`)

- **Demuestra:** `JSR`, `JSRR`, `JMP` y el retorno con `JMP R7`.
- **Cómo:**
  - cada subrutina deja un valor conocido en `R2`;
  - `JMP R5` salta por encima de una instrucción que llevaría al error.
- **Observación:** el valor de `R7` no se compara directamente; el retorno correcto se infiere
  de que el programa sigue en el punto esperado.
- **Si falla:** `ERROR: JSR O RETORNO`, `ERROR: JSRR O RETORNO` o `ERROR: JMP`.

---

## 6. Multiplicación Booth Q7.8 (`06_booth.asm`)

**Objetivo.** Mostrar un algoritmo no trivial escrito con la ISA. La ISA **no tiene instrucción
de multiplicación** y el simulador no le da a Booth ningún tratamiento especial: la rutina usa
solo `ADD`, `SUB`, `AND`, `OR`, `XOR`, `NOT`, `SHL`, `SHR`, `SAR`, `CMP`, `BR` y `JMP`.

**Representación Q7.8.**
- Un valor Q7.8 es un entero de 16 bits con signo cuyo valor real es `raw / 256`, de −128
  (`x8000`) a 127,996 (`x7FFF`). Por ejemplo, `x0180` = 1,5.
- El producto de dos Q7.8 tiene 16 bits fraccionarios: es un Q15.16 exacto de 32 bits, que se
  entrega en dos mitades, `PH` (bits 31..16) y `PL` (bits 15..0).
- `RES = P[23:8]`, que equivale a `P >> 8` aritmético, es el resultado en Q7.8. **Trunca hacia
  −∞; no redondea.**
- `OVF = 1` si `PH ∉ [−128, 127]`, es decir, si `P` no entra en 24 bits con signo y por lo
  tanto `RES` no puede representar el producto. En ese caso **no se satura**: `RES` conserva
  los 16 bits bajos de `P >> 8`.

### Contrato de la rutina `MUL_Q78`

| Entrada | Salida | Registros |
|---|---|---|
| `R0 = M`, `R1 = Q` | `R0 = PH`, `R1 = PL`, `R2 = RES`, `R3 = OVF` | `R0`–`R3` se reemplazan por los resultados. Destruye `R4` y `R5`. Conserva `R6`. No modifica `R7`; retorna con `JMP R7`. Al volver, los flags reflejan OVF: `Z` si es 0, `P` si es 1 |

```asm
    JSR MUL_Q78
    BRp HAY_OVERFLOW
```

El llamador escribe `R7` con `JSR`/`JSRR`: si necesita su propio `R7`, debe guardarlo antes.

### Cómo funciona

- **Algoritmo:** Booth radix-2 de 16 iteraciones.
  - En cada una, el par `(Q₀, Q₋₁)` decide si se hace `A ← A + M` (par `01`), `A ← A − M`
    (par `10`) o nada.
  - Después se desplaza `A:Q:Q₋₁` un lugar a la derecha, en forma aritmética.
  - Al terminar, `A:Q = P`.
- **M = −32768:**
  - Booth necesita un acumulador de 17 bits. Con 16, la resta `A − M` se desborda.
  - La rutina calcula el overflow `V` de cada suma o resta y, después del `SAR`, invierte el bit
    15 de `A` cuando `V = 1`. Eso equivale a un acumulador de 17 bits.
- **Epílogo:** calcula `RES = (PH << 8) | (PL >> 8)`. `OVF` vale 0 cuando `SAR(PH, 7)` da 0 o
  −1, y 1 en cualquier otro caso.
- **Tamaño y costo:** 55 instrucciones (110 bytes). En los 18 casos del harness ejecuta entre
  241 y 327 instrucciones por llamada (promedio 271,1), incluido el `JMP R7`.

**Harness.** Llama a `MUL_Q78` con 18 casos y compara las cuatro salidas con valores esperados
escritos en una tabla. Esos valores son el producto entero exacto `M·Q` de cada caso, no salen
del algoritmo. Los casos cubren:
- las cuatro combinaciones de signos;
- el cero, como `M` y como `Q`;
- valores pequeños (`±2⁻⁸`), incluido el truncamiento hacia −∞;
- los límites 127 y 128;
- M = −32768 y Q = −32768;
- overflow positivo y negativo.

Si una salida no coincide, imprime `ERROR BOOTH: PH`, `PL`, `RES` u `OVF`. El harness no
compara explícitamente los registros que la rutina promete conservar (`R6`, `R7`) ni los flags
de salida; solo los usa (`R6` como puntero al caso y `R7` para volver).

**Reutilización.** Para usar la rutina en otro programa hay que copiar el bloque
`MUL_Q78` … `JMP R7`, porque no hay inclusión de archivos. Al núcleo interno `BOOTH` se entra
siempre desde `MUL_Q78`, por continuación (no con `JSR`).

---

## 7. Insertion Sort (`insertion_sort.asm`)

### Contrato de la rutina `INSERTION_SORT`

| Entrada | Salida | Registros |
|---|---|---|
| `R0` = dirección del primer elemento, `R1 = n` (`0..32767`) | `a[0..n−1]` ordenado ascendente, con signo, en el lugar | Ver la tabla siguiente. Retorna con `JMP R7` |

Registros: qué promete el contrato, qué hace el código actual y qué lo comprueba.

| Registro | Contrato (comentario de la rutina) | Comportamiento actual (código) | Comprobado por |
|---|---|---|---|
| `R0` | Se conserva | No se escribe | `test_programs.py` y el control REGISTROS del harness |
| `R1` | Se destruye | Solo se lee: no se modifica | Nada (el contrato no lo garantiza) |
| `R2`–`R5` | Se destruyen | Temporales: key, puntero, `i` y `a[j−1]`. Con `n ≤ 1` no se tocan | — |
| `R6` | Se conserva | No se usa | `test_programs.py` |
| `R7` | No se modifica | No se escribe | `test_programs.py` (`R7` sigue valiendo la dirección de retorno) |
| `N/Z/P` | Indefinidos | Quedan con la última comparación | — |

- Con `n ≥ 32768`, `CMP R1, #1` interpreta `n` como negativo y la rutina retorna sin ordenar:
  por eso el contrato limita `n` a `0..32767`.
- El arreglo debe caber en memoria (`base + 2n ≤ x10000`). La rutina no lo verifica.
- La rutina solo escribe en `a[0..n−1]`, como comprueba
  [PRUEBAS.md](PRUEBAS.md#4-pruebas-de-los-programas-test_programspy).
- Solo lee `a[i]` y `a[j−1]` con `j ≥ 1`. Esto surge de inspeccionar el código: no hay una
  prueba que registre lecturas.

### Cómo funciona

```
para i = 1 .. n−1:
    key ← a[i]; j ← i
    mientras j > 0 y a[j−1] > key:  a[j] ← a[j−1]; j ← j − 1
    a[j] ← key
```

- **Punteros:** recorre el arreglo con punteros en bytes, `&a[i] = base + 2i`.
- **Comparación:** compara los elementos con `CMP`, que es con signo, así que ordena bien
  `−32768` y `32767`.
- **Estabilidad:** se detiene en `a[j−1] ≤ key`, así que los elementos iguales no se desplazan
  y el ordenamiento es estable.
- **Condición `j > 0`:** se comprueba como igualdad de direcciones (`BRz`), y no con "menor
  que". Como `CMP` es con signo, con el arreglo en `x8000` la dirección anterior (`x7FFE`)
  parecería mayor que la base. Una versión anterior de este programa tenía exactamente ese
  error: decidía `j > 0` con `CMP` y `BRn` sobre las direcciones.
- **Costo:** O(n) en el mejor caso y O(n²) en el peor. Con 16 elementos, la rutina ejecuta 185
  instrucciones si ya están ordenados y 1100 si están en orden inverso.

### Harness

Prueba 10 casos:
- datos mezclados;
- repetidos;
- ya ordenado;
- orden inverso;
- extremos de 16 bits;
- todos iguales;
- un elemento;
- dos elementos invertidos;
- arreglo vacío;
- 16 elementos.

En cada caso verifica cuatro cosas:
1. **ORDEN:** `a[k] ≤ a[k+1]`.
2. **CONTENIDO:** el resultado es igual a la tabla esperada (la entrada ordenada), lo que
   prueba que se conservaron todos los elementos.
3. **LÍMITES:** las palabras guarda `x5A5A`, a ambos lados del arreglo, siguen intactas.
4. **REGISTROS:** la rutina conservó `R0`. El comentario del harness menciona también `R6`,
   pero el código solo compara `R0`.

Si un control falla, imprime `ERROR SORT: ORDEN`, `CONTENIDO`, `LIMITES` o `REGISTROS`.
