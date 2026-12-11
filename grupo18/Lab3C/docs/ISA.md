# ISA de Lab3C

Especificación de la arquitectura tal como está implementada. La fuente única de opcodes,
formatos y campos de bits es [`simulator/isa.py`](../simulator/isa.py); la semántica de cada
instrucción está en [`simulator/cpu.py`](../simulator/cpu.py).

## 1. Características generales

| Característica | Valor |
|---|---|
| Instrucción | 16 bits, tamaño fijo |
| Opcode | 5 bits fijos (bits 15..11): 26 instrucciones; opcodes `11010`–`11111` reservados |
| Registros generales | `R0`–`R7`, de 16 bits |
| Registros internos | `PC` e `IR`, de 16 bits |
| Banderas | `N`, `Z`, `P`; siempre exactamente una activa (al iniciar, `Z`) |
| Memoria | 65 536 bytes (`x0000`–`xFFFF`), direccionable por **byte** |
| Endianness | Little Endian |
| Avance del PC | `PC ← PC + 2` |
| Datos | Enteros de 16 bits en complemento a dos; bytes con signo mediante las cargas con extensión de signo |
| Sin instrucciones de | Multiplicación, división ni conteo de ceros iniciales (`CLZ`): se programan con sumas, restas y desplazamientos |

## 2. Registros y convenciones

- `R6` es el puntero de pila **solo por convención**; el ensamblador acepta `SP` como alias.
- `R7` es el registro de enlace: `JSR` y `JSRR` guardan ahí la dirección de retorno. Alias
  `LR`. Se retorna con `JMP R7`.
- No hay pila por hardware: una subrutina que llama a otra debe guardar `R7` antes.

## 3. Memoria, endianness y alineación

- Una palabra ocupa los bytes `A` (byte bajo) y `A+1` (byte alto). Escribir `x807F` en `A`
  deja `x7F` en `A` y `x80` en `A+1`.
- Las **instrucciones** deben comenzar en dirección par: el fetch y los saltos verifican la
  paridad y fallan con `MisalignedAddressError`.
- Los **datos** pueden estar en cualquier dirección: `LDW` en una dirección impar funciona.
- La dirección efectiva `EA` se calcula módulo 2¹⁶, pero `EA + 1` no: un acceso de palabra, o
  `LDBH`/`STBH`, con `EA = xFFFF` falla con `MemoryAccessError`. Lo mismo vale para el puntero
  de `LDI`/`STI`.

## 4. Formatos de instrucción

Bit 15 es el más significativo. Estos son los mismos campos que usan el decodificador y el
codificador.

```
A         15   11 10  8 7   5 4  3    0      ADD SUB AND OR XOR NOT SHL SHR SAR CMP
         [OPCODE][ DR ][ SR1 ][M][ OP2 ]     M=0: OP2 = [0][SR2]   M=1: OP2 = imm4
            5      3     3    1    4

B        [OPCODE][ REG ][ BASE ][ OFFSET5 ]  LDW STW LDBL LDBH STBL STBH LDI STI
            5       3      3        5

C        [OPCODE][ NZP ][ PCOFFSET8 ]        BR
            5       3         8

JSR      [OPCODE][     PCOFFSET11     ]      JSR
            5              11

JUMP_REG [OPCODE][ BASE ][ 00000000 ]        JMP JSRR
            5       3         8

LEA      [OPCODE][ DR ][ PCOFFSET8 ]         LEA
            5      3         8

TRAP     [OPCODE][ VECTOR8 ][ 000 ]          TRAP
            5         8        3

NO_OPERANDS
         [OPCODE][   00000000000   ]         NOP HALT
            5            11
```

Reglas de cada formato:
- **A:**
  - `SHL`, `SHR` y `SAR` solo admiten `M = 1`, con una cantidad sin signo `0..15`.
  - `NOT` exige `M = 0` y `OP2 = 0`.
  - `CMP` no tiene destino: su campo `DR` debe ser 0 y el primer operando va en `SR1`.
  - Con `M = 0`, el bit 3 de `OP2` debe ser 0.
- **B:** en las cargas `REG` es el destino; en los almacenamientos, la fuente.
- **C:** `NZP` es una máscara (bit 10 = N, 9 = Z, 8 = P). El decodificador acepta `000` (un
  salto que nunca se toma), aunque el ensamblador no tiene sintaxis para generarlo.
- **Decodificación:** un campo reservado distinto de cero produce `ReservedFieldError`, un
  opcode reservado produce `ReservedOpcodeError` y un desplazamiento con `M = 0` produce
  `InvalidInstructionError`.

## 5. Los 26 opcodes

En las fórmulas, `PC` es el valor ya incrementado (dirección de la instrucción + 2) y toda
dirección se calcula módulo 2¹⁶.

| Mnemónico | Opcode | Formato | Operación | Flags |
|---|---|---|---|---|
| `ADD`  | `00000` | A | `DR ← SR1 + op2` | sí |
| `SUB`  | `00001` | A | `DR ← SR1 − op2` | sí |
| `AND`  | `00010` | A | `DR ← SR1 AND op2` | sí |
| `OR`   | `00011` | A | `DR ← SR1 OR op2` | sí |
| `XOR`  | `00100` | A | `DR ← SR1 XOR op2` | sí |
| `NOT`  | `00101` | A | `DR ← NOT SR1` | sí |
| `SHL`  | `00110` | A | `DR ← SR1 << n` | sí |
| `SHR`  | `00111` | A | `DR ← SR1 >> n` (lógico: entra 0) | sí |
| `SAR`  | `01000` | A | `DR ← SR1 >> n` (aritmético: replica el signo) | sí |
| `CMP`  | `01001` | A | compara `SR1` con `op2`, con signo; no guarda resultado | sí |
| `LDW`  | `01010` | B | `R ← mem16[EA]` | sí |
| `STW`  | `01011` | B | `mem16[EA] ← R` | no |
| `LDBL` | `01100` | B | `R ← sext(mem8[EA])` | sí |
| `LDBH` | `01101` | B | `R ← sext(mem8[EA+1])` | sí |
| `STBL` | `01110` | B | `mem8[EA] ← R[7:0]` | no |
| `STBH` | `01111` | B | `mem8[EA+1] ← R[7:0]` | no |
| `BR`   | `10000` | C | si coincide `NZP`: `PC ← PC + 2·off8` | no |
| `JSR`  | `10001` | JSR | `R7 ← PC; PC ← PC + 2·off11` | no |
| `JMP`  | `10010` | JUMP_REG | `PC ← BASE` | no |
| `LEA`  | `10011` | LEA | `DR ← PC + off8` (en bytes) | **no** |
| `LDI`  | `10100` | B | `R ← mem16[mem16[EA]]` | sí |
| `STI`  | `10101` | B | `mem16[mem16[EA]] ← R` | no |
| `TRAP` | `10110` | TRAP | servicio `vector` (sección 9) | no |
| `NOP`  | `10111` | NO_OPERANDS | sin efecto (`xB800`) | no |
| `HALT` | `11000` | NO_OPERANDS | detiene la CPU (`xC000`) | no |
| `JSRR` | `11001` | JUMP_REG | `R7 ← PC; PC ← BASE` | no |

En el formato B, `EA = BASE + OFFSET5`. `LDBH` y `STBH` acceden al byte alto de la palabra
que empieza en `EA`, es decir, a `EA + 1`.

## 6. Modos de direccionamiento y rangos de operandos

| Modo | Instrucciones | Operando |
|---|---|---|
| Registro | formato A con `M = 0` | `SR2` |
| Inmediato con signo | `ADD SUB AND OR XOR CMP` | `imm4`: `-8..7`, extendido en signo a 16 bits |
| Cantidad de desplazamiento | `SHL SHR SAR` | `0..15`, sin signo |
| Base + offset | `LDW STW LDBL LDBH STBL STBH` | `OFFSET5`: `-16..15` **bytes** |
| Indirecto | `LDI STI` | Como base + offset, y luego un puntero de 16 bits |
| Relativo al PC, en palabras | `BR` (`-128..127` palabras), `JSR` (`-1024..1023` palabras) | Destino `PC + 2·offset`; siempre par |
| Relativo al PC, en bytes | `LEA` (`-128..127` bytes) | Destino `PC + offset`; puede ser impar (es un dato) |
| Por registro | `JMP JSRR` | `BASE`; debe ser par |

La unidad de cada offset es clave. En `LDW`, la segunda palabra de una tabla está en `#2` y no
en `#1`. En `BR` y `JSR`, el offset cuenta instrucciones.

**Enteros de 8 y 16 bits.** La ALU opera siempre en 16 bits. Un entero de 8 bits con signo se
lleva a un registro con `LDBL` o `LDBH`, que extienden su signo, y se guarda con `STBL` o
`STBH`. No hay carga de byte sin signo: se obtiene con `AND` y una máscara.

## 7. Banderas NZP

- **Qué actualiza N/Z/P:** el resultado de `ADD SUB AND OR XOR NOT SHL SHR SAR`, el valor
  cargado por `LDW LDBL LDBH LDI` y la comparación de `CMP`. Las demás instrucciones no las
  modifican.
- **Cómo compara `CMP a, b`:**
  - pone N si `a < b`, Z si `a = b` y P si `a > b`, interpretando ambos operandos con signo;
  - no calcula `a − b` en 16 bits, así que no tiene desborde: `CMP x8000, #1` da N.
- No hay banderas V ni C, ni comparación sin signo.

## 8. PC, saltos y subrutinas

**Fetch:**
1. Se verifica que `PC` sea par.
2. Se lee la palabra en `PC` y se copia en `IR`.
3. `PC ← PC + 2` (módulo 2¹⁶).
4. Se decodifica y se ejecuta la instrucción.

**Saltos:**
- `BR` se toma si alguna bandera seleccionada por la máscara está activa. `BR` sin sufijo
  equivale a `BRnzp`, que se toma siempre.
- `JSR` y `JSRR` guardan en `R7` el `PC` ya incrementado, es decir, la dirección de la
  instrucción siguiente (dirección del `JSR` + 2 bytes).
- `JSRR` lee `BASE` antes de escribir `R7`, por lo que `JSRR R7` funciona.
- `JMP` salta sin guardar nada. Con `R7` funciona como retorno.
- `BR` y `JSR` no pueden generar un destino impar, porque el offset se multiplica por 2. Un
  destino impar solo puede venir de `JMP` o `JSRR`, y la CPU lo rechaza con
  `MisalignedAddressError`.

## 9. TRAP, HALT y NOP

Los servicios TRAP los resuelve directamente el simulador: no hay tabla de vectores en memoria
y `TRAP` no modifica `R7` ni las banderas.

| Vector | Servicio | Efecto |
|---|---|---|
| `x20` | GETC | Lee un carácter y lo deja en `R0`. Con fin de entrada, `R0 = xFFFF` |
| `x21` | OUT | Escribe el carácter de `R0[7:0]` |
| `x22` | PUTS | Escribe la cadena que empieza en `R0`, un carácter por byte, hasta un byte 0 |
| `x25` | HALT | Detiene la CPU |

- Un vector no definido produce `UnknownTrapError`.
- No hay un servicio para imprimir números.
- `HALT` (opcode `11000`) detiene la CPU igual que `TRAP x25`.
- `NOP` es la palabra `xB800`. La palabra `x0000` **no** es un NOP: decodifica como
  `ADD R0, R0, R0`, que modifica NZP.
- El `NOP` de la ISA ocupa 16 bits. No tiene relación con el relleno de alineación de un byte
  que inserta el ensamblador (ver [ENSAMBLADOR.md](ENSAMBLADOR.md#4-alineación-y-relleno)).

## 10. Diferencias con LC-3

La consigna no exige compatibilidad binaria con LC-3, sino lograr su funcionalidad.

| LC-3 | ISA nativa de Lab3C |
|---|---|
| Memoria por palabra, `PC + 1` | Memoria por byte, `PC + 2`, instrucciones en direcciones pares |
| Opcode de 4 bits | Opcode de 5 bits, 26 instrucciones |
| `LD` y `ST` relativos al PC | No existen: se usa `LEA` + `LDW`/`STW` |
| `LDR` y `STR` (base + offset en palabras) | `LDW` y `STW` (base + offset en **bytes**) y accesos a byte `LDBL LDBH STBL STBH` |
| `LDI` y `STI` relativos al PC | `LDI` y `STI` con base + offset |
| Solo `ADD AND NOT` | Además `SUB OR XOR SHL SHR SAR CMP` |
| Inmediato de 5 bits | Inmediato de 4 bits |
| Offset de `BR` y `LEA` de 9 bits | 8 bits (`BR` en palabras, `LEA` en bytes) |
| TRAP salta a una rutina en memoria y guarda `R7` | TRAP resuelto por el simulador, sin tocar `R7` |
| `RTI`, interrupciones y modo supervisor | No implementados |
| Servicios `IN` y `PUTSP` | No implementados |
| `HALT` es `TRAP x25` | `HALT` es instrucción propia; `TRAP x25` también detiene |

El subsistema `lc3/` ejecuta programas LC-3 sin portarlos a esta ISA; ver [LC3.md](LC3.md).

## 11. Ejemplos de codificación

Palabras obtenidas con el ensamblador del proyecto, con `.ORIG x3000`. En el archivo binario
cada palabra aparece con el byte bajo primero.

| Assembly | Palabra | Campos | Bytes |
|---|---|---|---|
| `ADD R1, R2, R3` | `x0143` | `00000 001 010 0 0011` | `43 01` |
| `ADD R1, R2, #-1` | `x015F` | `00000 001 010 1 1111` | `5F 01` |
| `CMP R1, #-1` | `x483F` | `01001 000 001 1 1111` | `3F 48` |
| `LDW R1, R6, #-2` | `x51DE` | `01010 001 110 11110` | `DE 51` |
| `JMP R7` | `x9700` | `10010 111 00000000` | `00 97` |
| `JSRR R2` | `xCA00` | `11001 010 00000000` | `00 CA` |
| `TRAP x22` | `xB110` | `10110 00100010 000` | `10 B1` |
| `NOP` | `xB800` | `10111 00000000000` | `00 B8` |
| `HALT` | `xC000` | `11000 00000000000` | `00 C0` |
