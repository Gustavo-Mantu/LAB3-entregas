# Extensión M — Aritmética entera de 16 bits (`isa-ext-m`)

Bitácora técnica de la **Etapa A (Núcleo ISA + Tests unitarios)** en la rama experimental `isa-ext-m`.

## 1. Tabla completa de los 32 opcodes (`00000`–`11111`)

Los bits `[15:11]` codifican el opcode de 5 bits (`OPCODE_BITS = 5`). Tras la incorporación de la extensión M quedan **0 opcodes reservados** (`RESERVED_OPCODES = frozenset()`).

| Opcode | Binario | Mnemónico | Formato | Operandos / Campos |
|---:|---|---|---|---|
| 0 | `00000` | `ADD` | `A` | `DR, SR1, SR2 \| imm4` (`-8..+7`) |
| 1 | `00001` | `SUB` | `A` | `DR, SR1, SR2 \| imm4` (`-8..+7`) |
| 2 | `00010` | `AND` | `A` | `DR, SR1, SR2 \| imm4` (`-8..+7`) |
| 3 | `00011` | `OR` | `A` | `DR, SR1, SR2 \| imm4` (`-8..+7`) |
| 4 | `00100` | `XOR` | `A` | `DR, SR1, SR2 \| imm4` (`-8..+7`) |
| 5 | `00101` | `NOT` | `A` | `DR, SR1` (`M=0, OP2=0000`) |
| 6 | `00110` | `SHL` | `A` | `DR, SR1, imm4` (`M=1, 0..15`) |
| 7 | `00111` | `SHR` | `A` | `DR, SR1, imm4` (`M=1, 0..15`) |
| 8 | `01000` | `SAR` | `A` | `DR, SR1, imm4` (`M=1, 0..15`) |
| 9 | `01001` | `CMP` | `A` | `SR1, SR2 \| imm4` (`DR=000`) |
| 10 | `01010` | `LDW` | `B` | `REG, BASE, offset5` (`-16..+15`) |
| 11 | `01011` | `STW` | `B` | `REG, BASE, offset5` (`-16..+15`) |
| 12 | `01100` | `LDBL` | `B` | `REG, BASE, offset5` (`-16..+15`) |
| 13 | `01101` | `LDBH` | `B` | `REG, BASE, offset5` (`-16..+15`) |
| 14 | `01110` | `STBL` | `B` | `REG, BASE, offset5` (`-16..+15`) |
| 15 | `01111` | `STBH` | `B` | `REG, BASE, offset5` (`-16..+15`) |
| 16 | `10000` | `BR` | `C` | `NZP, offset8` (palabras) |
| 17 | `10001` | `JSR` | `JSR` | `offset11` (palabras) |
| 18 | `10010` | `JMP` | `JUMP_REG` | `BASE` (`CEROS=0`) |
| 19 | `10011` | `LEA` | `LEA` | `DR, offset8` (bytes) |
| 20 | `10100` | `LDI` | `B` | `REG, BASE, offset5` (`-16..+15`) |
| 21 | `10101` | `STI` | `B` | `REG, BASE, offset5` (`-16..+15`) |
| 22 | `10110` | `TRAP` | `TRAP` | `vector8` (`CEROS=0`) |
| 23 | `10111` | `NOP` | `NO_OPERANDS` | `CEROS=0` |
| 24 | `11000` | `HALT` | `NO_OPERANDS` | `CEROS=0` |
| 25 | `11001` | `JSRR` | `JUMP_REG` | `BASE` (`CEROS=0`) |
| **26** | **`11010`** | **`MUL`** | `A` | `DR, SR1, SR2 \| imm4` (`-8..+7`) |
| **27** | **`11011`** | **`MULH`** | `A` | `DR, SR1, SR2 \| imm4` (`-8..+7`) |
| **28** | **`11100`** | **`MULHU`** | `A` | `DR, SR1, SR2 \| imm4` (`-8..+7`) |
| **29** | **`11101`** | **`DIV`** | `A` | `DR, SR1, SR2 \| imm4` (`-8..+7`) |
| **30** | **`11110`** | **`DIVU`** | `A` | `DR, SR1, SR2 \| imm4` (`-8..+7`) |
| **31** | **`11111`** | **`MODU`** | `A` | `DR, SR1, SR2 \| imm4` (`-8..+7`) |

## 2. Semántica exacta de la extensión M

Todas las instrucciones usan **Formato A** (`[OP:5][DR:3][SR1:3][M:1][OP2:4]`), admiten `SR2` (`M=0`, bit 3 de `OP2` reservado en `0`) o inmediato con signo de 4 bits (`M=1`, `-8..+7`), avanzan `PC += 2` y actualizan banderas `N/Z/P` según el resultado de 16 bits escrito en `DR`:

- **`MUL` (`11010`)**: `DR = (signed16(SR1) * signed16(op2)) & 0xFFFF` (16 bits bajos del producto).
- **`MULH` (`11011`)**: `DR = ((signed16(SR1) * signed16(op2)) >> 16) & 0xFFFF` (16 bits altos del producto con signo).
- **`MULHU` (`11100`)**: `DR = ((unsigned16(SR1) * unsigned16(op2)) >> 16) & 0xFFFF` (16 bits altos del producto sin signo).
- **`DIV` (`11101`)**: `DR = trunc(signed16(SR1) / signed16(op2)) & 0xFFFF`, truncando hacia cero (`-32768 / -1 -> 0x8000`).
- **`DIVU` (`11110`)**: `DR = (unsigned16(SR1) // unsigned16(op2)) & 0xFFFF`.
- **`MODU` (`11111`)**: `DR = (unsigned16(SR1) % unsigned16(op2)) & 0xFFFF`.

**División por cero:** en `DIV`, `DIVU` y `MODU`, si `op2 == 0` se lanza `DivisionByZeroError(CPUError)` (subclase incluida en `EXECUTION_ERRORS`). `CPU.step()` restaura el `PC` al de la instrucción fallida y no incrementa `instruction_count` ni modifica `DR` ni `N/Z/P`.

## 3. Verificación de la Etapa A

- **Núcleo modificado:** [isa.py](file:///c:/Users/marti/OneDrive/Escritorio/lab03_C/Lab3C/simulator/isa.py), [decoder.py](file:///c:/Users/marti/OneDrive/Escritorio/lab03_C/Lab3C/simulator/decoder.py), [cpu.py](file:///c:/Users/marti/OneDrive/Escritorio/lab03_C/Lab3C/simulator/cpu.py). (`assembler/parser.py`, `assembler/encoder.py` e `ide/ui/syntax.py` derivan automáticamente de `simulator.isa`).
- **Tests unitarios:** [test_ext_m.py](file:///c:/Users/marti/OneDrive/Escritorio/lab03_C/Lab3C/tests/test_ext_m.py) + actualización de los 9 archivos de test existentes (`test_isa.py`, `test_isa_fields.py`, `test_decoder.py`, `test_cpu.py`, `test_encoder.py`, `test_parser.py`, `test_runner.py`, `test_simulator_cli.py`, `test_ide_syntax.py`).
- **No-regresión del benchmark nativo:** [benchmark_auto.bin](file:///c:/Users/marti/OneDrive/Escritorio/lab03_C/Lab3C/benchmark_nativo/benchmark_auto.bin) sin cambios (**51.306** instrucciones, **1.617 B**, `sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`).

## 4. Cierre de optimización con extensión M (Etapa B: iteraciones `7a`–`7c`)

- **Instrucciones ejecutadas (23 operaciones):** **22.621** (desde **286.572** de línea base nativa: **-92,1%**, **12,7×** más rápido; desde **357.503** de LC-3: **-93,7%**, **15,8×** más rápido; desde **51.306** previo a la extensión M: **-55,9%**).
- **Tamaño de binario:** **9.082 B** en [benchmark_auto.bin](file:///c:/Users/marti/OneDrive/Escritorio/lab03_C/Lab3C/benchmark_nativo/benchmark_auto.bin) (desde **10.400 B** de línea base: **-12,7%**).
- **Salida estándar verificada:** **1.617 B** (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`), ejecución finalizada en `HALTED`.
