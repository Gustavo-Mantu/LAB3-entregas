# Simulador

Ejecuta el archivo binario que genera el ensamblador. No interpreta Assembly. La semántica de
cada instrucción está en [ISA.md](ISA.md); este documento describe cómo la implementa el
simulador.

## 1. Estructura interna

```
__main__ ─► loader.read_binary ─► LoadedProgram(origin, data)
         └► runner.run_program ─► CPU nueva ─► RunResult
                                   ├── Registers  (R0–R7, PC, IR, N/Z/P)
                                   ├── Memory     (64 KiB)
                                   ├── decode()   (decoder.py)
                                   └── TrapServices (traps.py)
```

- Cada llamada a `run_program` crea CPU, memoria y registros **nuevos**, así que ninguna
  ejecución afecta a la siguiente.
- La entrada de `GETC` y la salida de `OUT`/`PUTS` se manejan con flujos en memoria:
  - la entrada completa se prepara **antes** de ejecutar, así que la ejecución no es
    interactiva;
  - la salida se acumula y la CLI la muestra **cuando termina** la ejecución.
- `RunResult` incluye los valores finales de `R0`–`R7`, pero la CLI no los muestra.

## 2. Carga del programa

`loader.read_binary` lee el archivo. El formato está en
[ENSAMBLADOR.md](ENSAMBLADOR.md#7-archivo-binario). El cargador rechaza con `LoadError`:
- un archivo vacío;
- un origen incompleto (archivo de 1 byte) o impar;
- un archivo de más de 65 538 bytes;
- un programa que no entra en memoria desde su origen.

Los errores del sistema de archivos (no existe, es un directorio, permisos) se informan
aparte. En la CLI, ambos casos terminan con el código 3.

El formato no tiene firma, así que el simulador no puede distinguir un binario de otro
archivo. Si se le pasa un `.asm`, sus dos primeros caracteres se toman como origen y el texto
como código máquina. Por ejemplo, `01_aritmetica_logica.asm` se carga en `x4F2E` y falla en la
primera instrucción con `ReservedFieldError` (código 4).

Después, `CPU.load_program` copia los bytes a memoria y pone `PC = origen`. Al iniciar, los
registros valen 0 y la bandera activa es `Z`.

## 3. Ciclo de ejecución (`CPU.step`)

1. **Fetch:** verifica que `PC` sea par, lee la palabra en `PC` y la copia en `IR`.
2. `PC ← PC + 2`, módulo 2¹⁶ (después de `xFFFE` sigue `x0000`).
3. **Decode:** `decode(IR)` devuelve los campos ya interpretados (con signo y en sus unidades).
4. **Execute:** el manejador de la instrucción actualiza registros, memoria y banderas.
5. Se incrementa el contador de instrucciones; `HALT` también cuenta.

`CPU.run(max_steps)` repite `step()` hasta que la CPU se detiene, y lanza `ExecutionLimitError`
si llega al límite (100 000 por defecto).

**Excepciones precisas.** Si una instrucción falla:
- el `PC` vuelve a apuntar a ella;
- no se cuenta como ejecutada;
- `R0`–`R7`, `N/Z/P` y la memoria quedan como estaban, porque cada instrucción calcula
  direcciones y valida los accesos antes de escribir;
- `IR` conserva la palabra de la instrucción que falló si el fetch llegó a leerla (todos los
  casos salvo un fetch en dirección impar).

## 4. Registros, flags y memoria

- **Enmascarado:** todo valor escrito en un registro o en `PC` se recorta a 16 bits.
- **Flags:**
  - las actualizan `Registers.update_nzp`, a partir del resultado, y `update_compare`, en `CMP`;
  - qué instrucciones las modifican está en [ISA.md](ISA.md#7-banderas-nzp).
- **Memoria:**
  - es un `bytearray` de 65 536 bytes, inicializado en cero;
  - un acceso fuera de `x0000`–`xFFFF` lanza `MemoryAccessError`;
  - `write_word` valida los dos bytes antes de escribir, así que nunca deja una palabra a
    medias.
- **Medición de memoria:** el simulador cuenta las direcciones **distintas** que recibieron al
  menos una escritura, incluida la imagen que escribe el cargador. Ese valor es el que la CLI
  muestra como "Memoria escrita". Las lecturas no se cuentan.

## 5. Decodificación y errores de ejecución

| Error | Causa |
|---|---|
| `ReservedOpcodeError` | Opcode `11010`–`11111` |
| `ReservedFieldError` | Campo reservado distinto de cero |
| `InvalidInstructionError` | Por ejemplo, un desplazamiento con `M = 0` |
| `MisalignedAddressError` | Fetch o salto (`JMP`, `JSRR`) a una dirección impar |
| `MemoryAccessError` | Acceso fuera de memoria (incluido `EA + 1 = x10000`) |
| `UnknownTrapError` | Vector TRAP no definido |

**Programas que no ejecutan `HALT`.** El simulador no detecta el final del programa: sigue
ejecutando lo que haya a continuación en memoria.
- Si llega a memoria en cero, cada palabra `x0000` se ejecuta como `ADD R0, R0, R0`, y la
  ejecución continúa hasta el límite de instrucciones (`INSTRUCTION_LIMIT`).
- Si llega a datos (cadenas, tablas), esos bytes se decodifican como instrucciones: pueden
  ejecutarse o producir cualquiera de los errores de la tabla.

## 6. TRAP y HALT

- `TrapServices.handle` ejecuta el servicio que corresponde al vector. Los servicios están en
  [ISA.md](ISA.md#9-trap-halt-y-nop).
- `PUTS` lee toda la cadena antes de escribirla: si falta el terminador y se llega al final de
  la memoria, falla sin dejar salida parcial.
- En `GETC`, un carácter de código mayor que `xFF` se reemplaza por `?`.
- `HALT` y `TRAP x25` detienen la CPU. El motivo queda registrado como `'HALT'` o
  `'TRAP x25'`.

## 7. Estados de finalización

| `RunStatus` | Causa | Código de la CLI |
|---|---|---|
| `HALTED` | `HALT` o `TRAP x25` | 0 |
| `ERROR` | Cualquier error de la sección 5 | 4 |
| `INSTRUCTION_LIMIT` | Se agotó el límite de instrucciones | 5 |

La salida que el programa emitió antes de un error o del límite se conserva y se muestra.

## 8. Uso desde la terminal

```bash
python3 -m simulator PROGRAMA.bin [--max-steps N] [--input-file ARCHIVO]
```

- `stdout`: solo lo que escribe el programa con `OUT` y `PUTS`, sin agregados.
- `stderr`: el resumen (estado, instrucciones, memoria escrita, PC final) y los errores. Los
  valores finales de los registros **no** se muestran.
- `--max-steps N`: entero ≥ 1.
- `--input-file ARCHIVO`: texto UTF-8 que lee `GETC`; con `-` se lee el `stdin` real hasta su
  fin, antes de ejecutar. Sin esta opción, `GETC` recibe fin de entrada.
- Códigos de salida:
  - 0: `HALTED`;
  - 2: argumentos inválidos;
  - 3: error de archivo o de carga (del programa o de `--input-file`);
  - 4: error de ejecución;
  - 5: límite de instrucciones.

## 9. Ejemplos de ejecución

La salida de una ejecución normal se muestra en el [README](../README.md#ejecutar).

**Con entrada.** `eco.asm` repite cada carácter leído hasta el fin de la entrada:

```asm
.ORIG x3000
LOOP:
    TRAP x20        ; GETC -> R0
    CMP R0, #-1     ; fin de entrada
    BRz FIN
    TRAP x21        ; OUT
    BRnzp LOOP
FIN:
    HALT
.END
```

```bash
python3 -m assembler eco.asm
printf 'hola\n' | python3 -m simulator eco.bin --input-file -
```

Salida del simulador:

```
hola
--- Resumen de la simulación ---
Estado:            HALTED (HALT)
Instrucciones:     29
Memoria escrita:   12 de 65536 bytes
PC final:          0x300C
```

**Error de ejecución** (salto a una dirección impar, código 4):

```asm
.ORIG x3000
    LEA R1, #5      ; R1 = x3002 + 5 = x3007
    JMP R1
    HALT
.END
```

```
--- Resumen de la simulación ---
Estado:            ERROR
Instrucciones:     1
Memoria escrita:   6 de 65536 bytes
PC final:          0x3002
error de ejecución: MisalignedAddressError: Salto en dirección impar 0x3007: las instrucciones deben comenzar en direcciones pares
```

`PC final` apunta al `JMP` que falló, y solo se cuenta el `LEA`.

**Límite alcanzado** (código 5):

```
$ python3 -m simulator 06_booth.bin --max-steps 100
--- Resumen de la simulación ---
Estado:            INSTRUCTION_LIMIT
Instrucciones:     100
Memoria escrita:   508 de 65536 bytes
PC final:          0x30EC
aviso: se alcanzó el límite de instrucciones antes de que el programa terminara
       (¿bucle infinito, programa largo o falta HALT?). Use --max-steps para ampliarlo.
```
