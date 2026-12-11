# LOVELACE — Especificación de la ISA (versión 0.3)

**LOVELACE** es una ISA de 16 bits derivada de la LC-3, diseñada por el Grupo 23 para la
calculadora de punto fijo del Laboratorio 3c. Esta versión cumple toda la
funcionalidad **obligatoria** de la consigna e incorpora las instrucciones de
mejora justificadas con el perfil del benchmark, incluidas multiplicación y
división por hardware (autorizadas por el Ing. Carballo el 15/11/2026; la
consigna solo prohíbe por hardware raíz, potencia, exponencial, logaritmo,
trigonométricas y factorial).

El nombre es un homenaje a **Ada Lovelace**, que en 1843 escribió el primer algoritmo pensado para
ejecutarse en una máquina. (Las carpetas y los archivos conservan el prefijo `g23`, por el número del grupo.)

## 1. Modelo de programación

| Elemento | Descripción |
|---|---|
| Palabra | 16 bits |
| Memoria | 2¹⁶ direcciones de **byte** (64 KiB), *little-endian*: el byte bajo de una palabra está en la dirección par |
| Instrucciones | 16 bits, **opcode fijo de 5 bits** (bits 15–11), siempre en direcciones pares |
| PC | Apunta a la instrucción siguiente: `PC ← PC + 2` al buscar cada instrucción |
| Registros | R0–R7 de 16 bits. Convención: R6 = puntero de pila, R7 = dirección de retorno |
| Banderas | **N, Z, P** (exactamente una activa) y además **C** (acarreo) y **V** (desborde) |
| PSR | bit 15 = privilegio (1 usuario, 0 supervisor), bit 4 = C, bit 3 = V, bits 2–0 = N Z P |
| Tipos de datos | Enteros con signo de 8 bits (`LDB` extiende el signo) y de 16 bits |
| E/S mapeada en memoria | KBSR xFE00, KBDR xFE02, DSR xFE04, DDR xFE06, MCR xFFFE |
| Pila del supervisor | Empieza en x3000 y crece hacia direcciones menores |

### Reglas generales
- **Desplazamientos relativos al PC y de `LDR`/`STR`: en palabras.** El hardware
  los multiplica por 2. Así se conserva el alcance de la LC-3 (±256 palabras)
  aunque la memoria sea direccionable por byte. Destino = `PC + 2·SEXT(offset)`.
- **Desplazamientos de las instrucciones de byte: en bytes** (`LDB`, `LDBH`, `STB`, `STBH`).
- **Alineación.** Un acceso de palabra (`LD`, `ST`, `LDR`, `STR`, `PUSH`, `POP`)
  a una dirección impar, o un salto a una dirección impar, produce una
  **excepción** y el simulador termina con un mensaje.
- **Instrucciones inválidas.** La función reservada de `MUL` (f = 11), las
  condiciones reservadas de `BRX` y `PUSH`/`POP` con R6 en la máscara producen
  una excepción de instrucción inválida.
- **Banderas N/Z/P.** Las actualiza toda instrucción que escribe un registro
  general, salvo `LEA`, `JSR`/`JSRR` (R7) y `POP` (igual criterio que la LC-3, 3.ª ed.).
- **Banderas C/V.** Solo las modifican `ADDI`, `ADD`, `SUB`, `ADC` y `ADDX` (C y V) y
  los corrimientos (C = último bit que sale). Las demás instrucciones las conservan.
  En `SUB`, C = 1 significa "no hubo préstamo" (Rs1 ≥ Rs2 sin signo).

## 2. Mapa de opcodes

Las instrucciones que necesitan un desplazamiento de 9 bits (6 en `LDR`/`STR`)
ocupan **dos códigos consecutivos**: el bit 11 forma parte del campo y
conservan exactamente el formato de bits de la LC-3. Las demás usan un solo
código y sus campos van en los bits 10–0.

| Código | Instrucción | | Código | Instrucción |
|---|---|---|---|---|
| 00000–00001 | `BR` | | 10000 | `RTI` |
| 00010 | `ADDI` | | 10001 | `LSL` / `LSR` |
| 00011 | `ADD` / `SUB` / `ADC` / `ADDX` | | 10010 | `ASR` / `RLC` |
| 00100–00101 | `LD` | | 10011 | `LDB` |
| 00110–00111 | `ST` | | 10100 | `LDBH` |
| 01000 | `BRR` | | 10101 | `STB` |
| 01001 | `JSR` | | 10110 | `STBH` |
| 01010 | `ANDI` | | 10111 | `DBP` |
| 01011 | `AND` / `OR` / `XOR` / `NOT` | | 11000 | `JMP` / `RET` / `JSRR` |
| 01100–01101 | `LDR` | | 11001 | `BRX` |
| 01110–01111 | `STR` | | 11010 | `PUSH` / `POP` |
| | | | 11011 | `MUL` / `MULH` / `MULHU` |
| | | | 11100–11101 | `LEA` |
| | | | 11110 | `DIV` / `REM` / `DIVU` / `REMU` |
| | | | 11111 | `TRAP` |

Total: 32 códigos, todos usados (dentro de `MUL` queda reservada la función 11).

## 3. Codificación bit a bit y semántica

Notación: `SEXT(x)` extensión de signo a 16 bits; `M[a]` palabra en la
dirección `a`; `Mb[a]` byte en la dirección `a`; `setcc(r)` actualiza N/Z/P
según `r`.

### 3.1 Aritmética y lógica

| Instrucción | 15–11 | 10–8 | 7–5 | 4–2 | 1–0 | Operación | Banderas |
|---|---|---|---|---|---|---|---|
| `ADDI DR, SR1, #imm5` (`ADD` con inmediato) | 00010 | DR | SR1 | imm5 (4–0) | | `DR ← SR1 + SEXT(imm5)` | NZP C V |
| `ADD DR, SR1, SR2` | 00011 | DR | SR1 | SR2 | 00 | `DR ← SR1 + SR2` | NZP C V |
| `SUB DR, SR1, SR2` | 00011 | DR | SR1 | SR2 | 01 | `DR ← SR1 − SR2` (C = no hubo préstamo) | NZP C V |
| `ADC DR, SR1, SR2` | 00011 | DR | SR1 | SR2 | 10 | `DR ← SR1 + SR2 + C` | NZP C V |
| `ADDX DR, SR1, SR2` | 00011 | DR | SR1 | SR2 | 11 | `DR ← SR1 + 2·SR2` (puntero + índice en palabras) | NZP C V |
| `ANDI DR, SR1, #imm5` (`AND` con inmediato) | 01010 | DR | SR1 | imm5 (4–0) | | `DR ← SR1 AND SEXT(imm5)` | NZP |
| `AND DR, SR1, SR2` | 01011 | DR | SR1 | SR2 | 00 | `DR ← SR1 AND SR2` | NZP |
| `OR DR, SR1, SR2` | 01011 | DR | SR1 | SR2 | 01 | `DR ← SR1 OR SR2` | NZP |
| `XOR DR, SR1, SR2` | 01011 | DR | SR1 | SR2 | 10 | `DR ← SR1 XOR SR2` | NZP |
| `NOT DR, SR1` | 01011 | DR | SR1 | 000 | 11 | `DR ← NOT SR1` | NZP |

### 3.1.1 Multiplicación y división

| Instrucción | 15–11 | 10–8 | 7–5 | 4–2 | 1–0 | Operación | Banderas |
|---|---|---|---|---|---|---|---|
| `MUL DR, SR1, SR2` | 11011 | DR | SR1 | SR2 | 00 | `DR ← (SR1 × SR2)[15:0]` (con signo) | NZP, V = 1 si el producto no entra en 16 bits con signo |
| `MULH DR, SR1, SR2` | 11011 | DR | SR1 | SR2 | 01 | `DR ← (SR1 × SR2)[31:16]` con signo | NZP |
| `MULHU DR, SR1, SR2` | 11011 | DR | SR1 | SR2 | 10 | `DR ← (SR1 × SR2)[31:16]` sin signo | NZP |
| `DIV DR, SR1, SR2` | 11110 | DR | SR1 | SR2 | 00 | `DR ← SR1 / SR2` con signo, cociente truncado hacia cero | NZP, V |
| `REM DR, SR1, SR2` | 11110 | DR | SR1 | SR2 | 01 | `DR ← SR1 − (SR1 / SR2)·SR2` (resto con el signo del dividendo) | NZP, V |
| `DIVU DR, SR1, SR2` | 11110 | DR | SR1 | SR2 | 10 | `DR ← SR1 / SR2` sin signo | NZP, V |
| `REMU DR, SR1, SR2` | 11110 | DR | SR1 | SR2 | 11 | `DR ← SR1 mod SR2` sin signo | NZP, V |

- Producto de 32 bits: `MUL Rbaja, A, B` y `MULH Ralta, A, B` (2 instrucciones).
- División por cero: no hay excepción; V = 1, el cociente vale xFFFF y el resto
  vale el dividendo (misma convención que RISC-V). En `DIV`/`REM`, −32768 / −1
  también pone V = 1 (cociente x8000, resto 0). En los demás casos V = 0.
- C no se modifica.

### 3.2 Corrimientos (n = amt + 1, de 1 a 16 lugares)

| Instrucción | 15–11 | 10–8 | 7–5 | 4 | 3–0 | Operación | Banderas |
|---|---|---|---|---|---|---|---|
| `LSL DR, SR, #n` | 10001 | DR | SR | 0 | n−1 | `DR ← SR << n` | NZP, C = último bit que sale |
| `LSR DR, SR, #n` | 10001 | DR | SR | 1 | n−1 | `DR ← SR >> n` (entran ceros) | NZP, C |
| `ASR DR, SR, #n` | 10010 | DR | SR | 0 | n−1 | `DR ← SR >> n` (copia el signo) | NZP, C |
| `RLC DR, SR, #n` | 10010 | DR | SR | 1 | n−1 | rotación de 17 bits `C:SR` hacia la izquierda, n lugares | NZP, C |

Corrimiento de 32 bits `[Ralta:Rbaja] << 1`: `LSL Rbaja,Rbaja,#1` y luego
`RLC Ralta,Ralta,#1` (el bit que sale de la parte baja entra en la alta).

### 3.3 Memoria

| Instrucción | 15–11 | 10–8 | 7–5 | 4–0 | Operación | Banderas |
|---|---|---|---|---|---|---|
| `LD DR, etiqueta` | 0010 · bit 11 | DR (11–9) | PCoffset9 (8–0) | | `DR ← M[PC + 2·SEXT(off9)]` | NZP |
| `ST SR, etiqueta` | 0011 · bit 11 | SR (11–9) | PCoffset9 (8–0) | | `M[PC + 2·SEXT(off9)] ← SR` | — |
| `LDR DR, BaseR, #off6` | 0110 · bit 11 | DR (11–9) | BaseR (8–6) | off6 (5–0) | `DR ← M[BaseR + 2·SEXT(off6)]` | NZP |
| `STR SR, BaseR, #off6` | 0111 · bit 11 | SR (11–9) | BaseR (8–6) | off6 (5–0) | `M[BaseR + 2·SEXT(off6)] ← SR` | — |
| `LEA DR, etiqueta` | 1110 · bit 11 | DR (11–9) | PCoffset9 (8–0) | | `DR ← PC + 2·SEXT(off9)` | — |
| `LDB DR, BaseR, #off5` | 10011 | DR | BaseR | off5 | `DR ← SEXT(Mb[BaseR + SEXT(off5)])` | NZP |
| `LDBH DR, BaseR, #off5` | 10100 | DR | BaseR | off5 | `DR[15:8] ← Mb[BaseR + SEXT(off5)]` (conserva `DR[7:0]`) | NZP |
| `STB SR, BaseR, #off5` | 10101 | SR | BaseR | off5 | `Mb[BaseR + SEXT(off5)] ← SR[7:0]` | — |
| `STBH SR, BaseR, #off5` | 10110 | SR | BaseR | off5 | `Mb[BaseR + SEXT(off5)] ← SR[15:8]` | — |

En `LD`, `ST`, `LDR`, `STR` y `LEA` el registro va en los bits 11–9 (formato de
la LC-3, por eso ocupan dos códigos).

### 3.4 Control de flujo

| Instrucción | 15–11 | Campos | Operación | Banderas |
|---|---|---|---|---|
| `BR{n}{z}{p} etiqueta` | 0000 · bit 11 | n (11) z (10) p (9) · PCoffset9 (8–0) | si alguna condición pedida coincide con N/Z/P: `PC ← PC + 2·SEXT(off9)` | — |
| `BRR{n}{z}{p} R, etiqueta` | 01000 | R (10–8) · n z p (7–5) · PCoffset5 (4–0) | si el **signo de R** (negativo, cero, positivo) coincide: `PC ← PC + 2·SEXT(off5)` | no las usa ni las cambia |
| `DBP R, etiqueta` | 10111 | R (10–8) · PCoffset8 (7–0) | `R ← R − 1`; si `R > 0`: `PC ← PC + 2·SEXT(off8)` | NZP según R |
| `BRX{cond} etiqueta` | 11001 | cond (10–8) · PCoffset8 (7–0) | salta si: 000 `BRC` C=1 · 001 `BRNC` C=0 · 010 `BRV` V=1 · 011 `BRNV` V=0 · 100 `BRHI` C=1 y Z=0 · 101 `BRLS` C=0 o Z=1 · 110 y 111 reservadas (excepción) | — |
| `JSR etiqueta` | 01001 | PCoffset11 (10–0) | `R7 ← PC`; `PC ← PC + 2·SEXT(off11)` | — |
| `JMP BaseR` | 11000 | 0 · 00 · BaseR (7–5) · 00000 | `PC ← BaseR` | — |
| `RET` | 11000 | 0 · 00 · 111 · 00000 | `PC ← R7` | — |
| `JSRR BaseR` | 11000 | 1 · 00 · BaseR (7–5) · 00000 | `t ← BaseR; R7 ← PC; PC ← t` | — |
| `PUSH lista` | 11010 | 0 · 00 · máscara (7–0) | para r de 7 a 0 en la máscara: `R6 ← R6 − 2; M[R6] ← Rr` | — |
| `POP lista` | 11010 | 1 · 00 · máscara (7–0) | para r de 0 a 7 en la máscara: `Rr ← M[R6]; R6 ← R6 + 2` | — |
| `TRAP x##` | 11111 | 000 · trapvect8 (7–0) | modo supervisor; apila PSR y PC en la pila del supervisor; `PC ← M[2·trapvect8]` | — |
| `RTI` | 10000 | 00000000000 | desapila PC y PSR (solo en modo supervisor) | restaura las del PSR |

`PUSH`/`POP` no aceptan R6 en la lista: el bit 6 de la máscara está reservado
(instrucción inválida). Con `PUSH R1, R2` el valor de R1 queda en el tope de la pila.

### 3.5 Alias del ensamblador

| Alias | Equivale a |
|---|---|
| `ADD DR, SR1, #imm` / `AND DR, SR1, #imm` | `ADDI` / `ANDI` |
| `GETC`, `OUT`, `PUTS`, `IN`, `PUTSP`, `HALT` | `TRAP x20` … `TRAP x25` |
| `NOP` | `BR` sin condiciones (palabra x0000) |

## 4. Sistema operativo y servicios TRAP

`so_g23.asm` (se carga en x0000). La tabla de vectores ocupa x0000–x01FF (256
palabras); el vector `v` está en la dirección `2·v`.

| Vector | Servicio | Descripción |
|---|---|---|
| x20 | `GETC` | Lee un carácter del teclado en R0 |
| x21 | `OUT` | Escribe el carácter de R0 |
| x22 | `PUTS` | Escribe la cadena apuntada por R0, terminada en una palabra 0. De cada palabra escribe el byte bajo y, si no es 0, el alto: sirve para `.STRINGZ` (un carácter por palabra) y para `.STRINGP` (dos por palabra) |
| x23 | `IN` | Muestra un mensaje, lee un carácter y lo muestra |
| x24 | `PUTSP` | Escribe una cadena empaquetada (dos caracteres por palabra) |
| x25 | `HALT` | Escribe "HALT" y detiene el reloj (MCR bit 15 = 0) sin modificar R0–R5 ni R7 |

Los servicios vuelven con `RTI`, que restaura el PSR: un `TRAP` no modifica las
banderas del programa.

## 5. Compatibilidad con la LC-3

- **Sintaxis.** El ensamblador acepta los mnemónicos de la LC-3. Un mnemónico
  nuevo (por ejemplo `ASR`) usado como nombre de etiqueta en código de otros
  grupos se reconoce como etiqueta si está solo en la línea o seguido de otra
  instrucción.
- **`LDI` y `STI` se eliminaron** (la consigna lo permite; el benchmark no las usa).
- **Direcciones en bytes.** Al portar código de la LC-3 solo cambia la
  aritmética de punteros: `ADD Rp,Rp,#k` pasa a `#2k` y `ADD Rp,Rp,Ri` (puntero
  + índice) pasa a `ADDX Rp,Rp,Ri`.
- **Cadenas.** `.STRINGZ` guarda un carácter por palabra, igual que la LC-3, para
  que `PUTS` y el código existente funcionen sin cambios. `.STRINGB` guarda un
  carácter por byte. `.STRINGP` guarda dos caracteres por palabra (el primero en
  el byte bajo) y termina con una palabra 0; `PUTS` la imprime igual que una
  `.STRINGZ`, por eso una cadena que solo se imprime puede empaquetarse sin
  cambiar el código que la usa (opción `-S` del ensamblador).

## 6. Ensamblador

- **Directivas:** `.ORIG`, `.FILL`, `.BLKW n` (n palabras), `.STRINGZ`, `.STRINGB`,
  `.STRINGP`, `.BYTE`, `.ALIGN`, `.END`, `.EXTERNAL MODULO-ETIQUETA`.
- **Alineación:** toda instrucción y todo dato de palabra empieza en una
  dirección par. Si un dato de bytes deja la posición impar, se inserta un byte
  de relleno (NOP de 8 bits).
- **`.EXTERNAL`:** mismas reglas que el simulador web del Grupo 8. El nombre de
  módulo no distingue mayúsculas, dentro de un grupo se puede omitir el prefijo
  `gN_` y el `.ORIG` de los módulos se ignora (cada uno va a continuación del anterior).
- **Optimización de mirilla (`-O`):** `ADD Rx,Rx,#-1` + `BRp` → `DBP`, y
  `ADD Rx,Rx,#0` + `BR` → `BRR` cuando es seguro (ver README).
- **Eliminación de código muerto (`-D`)** y **cadenas empaquetadas (`-S lista.json`)**:
  ver README.
- **Salidas:** `.hex` (texto), `.bin` (binario), `.sym` (símbolos) y `.map` (mapa de enlace).

## 7. Formato de la imagen ejecutable

```
byte 0-1 : direccion de origen (big-endian, por ejemplo 30 00 para x3000)
byte 2.. : bytes del programa en orden de memoria (little-endian por palabra)
```

En `.hex` cada byte se escribe como dos dígitos hexadecimales separados por
espacios (16 por línea). El simulador acepta `.hex` o `.bin` y no acepta assembly.

## 8. Justificación de las instrucciones nuevas (perfil del benchmark en LC-3)

| Instrucción | Patrón que reemplaza | Peso en la LC-3 |
|---|---|---|
| `MUL`/`MULH`, `DIV`/`REM` | Multiplicación por sumas sucesivas y división por restas sucesivas (seno por Taylor del G21, impresión decimal) | > 60 % |
| `ADC`, banderas C/V | Suma de 32 bits por software (`g27_sumover`) | 13,9 % |
| `LSL`/`LSR`/`ASR`/`RLC` | Corrimientos bit a bit (`ADD r,r,r`, `g27_circlsh`, lazos de 16 vueltas) | 2,8 % + 1,8 % |
| `DBP` | `ADD r,r,#-1` + `BR` (contador de lazo) | 11,5 % |
| `BRR` | `ADD r,r,#0` + `BR` (prueba de un registro) | 8,2 % |
| `PUSH`/`POP` | Resguardo de registros con `ST`/`LD` | 3,7 % |
| `SUB`, `OR`, `XOR` | `NOT` + `ADD #1` + `ADD`; combinaciones de `AND`/`NOT` | menor |
| `ADDX` | Puntero + índice al pasar a direcciones de byte | necesaria para el porte |
| `LDB`, `LDBH`, `STB`, `STBH` | Direccionamiento por byte | **obligatoria** |

## 9. Uso real de las instrucciones nuevas (benchmark final)

Veces que se ejecuta cada instrucción nueva en la versión final (`-O -D -S`, con la segunda etapa de
optimización del 27/11/2026). «Sitios» son las direcciones distintas del programa donde aparece y se
ejecuta. Los guiones de teclado son los 5 de `isa_g23/pruebas/interactivo/` del repositorio completo (menús, lectura de números y
casos borde que el modo automático no recorre).

| Instrucción | Benchmark: programa | Sitios | Benchmark: SO | Guiones de teclado: programa |
|---|---:|---:|---:|---:|
| `BRR` | 778 | 66 | — | 7722 |
| `DIVU` | 354 | 11 | — | 1138 |
| `REMU` | 345 | 6 | — | 1102 |
| `MUL` | 321 | 23 | — | 1643 |
| `DBP` | 317 | 17 | — | 2086 |
| `ADDX` | 310 | 19 | — | 1765 |
| `ADC` | 305 | 12 | — | 3377 |
| `LSR` | 264 | 22 | 993 | 1204 |
| `SUB` | 208 | 12 | — | 782 |
| `MULHU` | 203 | 18 | — | 1373 |
| `BRNC` (`BRX`) | 187 | 6 | — | 644 |
| `PUSH` / `POP` | 149 / 149 | 7 / 7 | 211 / 211 | 894 / 894 |
| `LSL` | 140 | 18 | — | 775 |
| `OR` | 61 | 13 | — | 923 |
| `MULH` | 39 | 2 | — | 89 |
| `RLC` | 26 | 2 | — | 286 |
| `ASR` | 16 | 2 | — | 46 |
| `XOR`, `DIV`, `REM` | 0 | 0 | 0 | 0 |
| `BRC`, `BRV`, `BRNV`, `BRHI`, `BRLS` (`BRX`) | 0 | 0 | 0 | 0 |
| `LDB`, `LDBH`, `STB`, `STBH` | 0 | 0 | 0 | 0 |

En el benchmark, **4172 de las 17 905 instrucciones ejecutadas (23,3 %) son nuevas**: casi una de cada
cuatro. Hay menos que en la versión del 26/11 (6280 de 25 233) porque la segunda etapa reemplazó lazos
enteros (corrimientos de a un bit con `LSR`/`DBP`/`RLC`) por una sola multiplicación o un corrimiento.

`MULH` (producto con signo, 16 bits altos) se ejecuta en dos sitios: en Booth del G18 y en la conversión
de punto fijo que `OUTVAL` hace en línea (con p = 2^(16−n), la parte alta del producto con signo v·p es
v >> n). Comparte todo el multiplicador con `MUL` y `MULHU`; solo cambia qué mitad del producto se escribe.

### Instrucciones que el benchmark no usa

- **`LDB`, `LDBH`, `STB`, `STBH`: obligatorias.** La consigna exige memoria direccionable por byte y el
  tipo de dato entero de 8 bits. El benchmark viene de la LC-3, que no tiene datos de 8 bits, así que
  nunca los necesita. Están verificadas en `test_isa.py` (extensión de signo, orden de bytes, excepciones).
- **`DIV` y `REM` con signo.** Todas las divisiones del benchmark son de números sin signo (dígitos,
  potencias de 10, constantes de la serie de Taylor), por eso se usan `DIVU` y `REMU`. Las versiones con
  signo usan el mismo divisor secuencial: solo agregan tomar el valor absoluto de los operandos al
  comenzar y corregir el signo al final, sin registros nuevos.
- **`XOR`.** Ninguna rutina optimizada la necesitó. Ocupa una función libre de un opcode que ya existía
  (`01011`) y cuesta una compuerta por bit en la unidad lógica. Se podría quitar sin cambiar ningún
  resultado; se conservó porque completa las operaciones lógicas básicas.
- **Las otras condiciones de `BRX`.** Solo se usa `BRNC`. Las seis condiciones salen del mismo
  multiplexor de 8 entradas sobre C, V y Z, así que una vez que existe `BRX` las demás no cuestan hardware.

El costo en hardware de cada bloque y el aporte medido de cada uno están en `MICROARQUITECTURA.md`.
