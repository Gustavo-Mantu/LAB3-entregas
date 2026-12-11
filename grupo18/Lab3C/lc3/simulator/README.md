# Simulador LC-3 (fase 5)

Ejecuta la imagen enlazada (`LinkedImage`, fase 4) en una CPU LC-3 con perfil de
2.ª edición (`lc3.isa.LC3_PROFILE`). Es independiente del simulador nativo de Lab3C:
no importa nada de `simulator/` ni de `assembler/`.

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `registers.py` | `LC3Registers`: R0–R7, PC y la condición N/Z/P (`Condition`) |
| `memory.py` (fase 2) | `LC3Memory`: 65.536 palabras de 16 bits, política de dispositivos |
| `decoder.py` (fase 2) | `decode(word)` → `DecodedInstruction` |
| `cpu.py` | `LC3CPU`: ciclo de instrucción, ejecución, `step`, `run`, `state`, `result` |
| `traps.py` | `TrapServices`: GETC, OUT, PUTS, IN, PUTSP, HALT |
| `console.py` | protocolo de E/S y `BufferedConsole` (entrada inyectable, salida capturada) |
| `result.py` | `CPUState`, `StopReason`, `ExecutionError`, `ExecutionResult` (inmutables) |
| `errors.py` | errores propios de la CPU |
| `runner.py` | `load_image`, `create_cpu`, `run_image` |

El núcleo no usa `input()` ni `print()`: toda la E/S pasa por la consola.

Contrato de la consola: `read_char()` devuelve **un** carácter (`str` de largo 1) o
`None` (fin de entrada); `write(text)` escribe texto. Si `read_char()` devuelve otra
cosa (un número, `b"A"`, `""`, `"AB"`) se lanza `ConsoleContractError`: es un defecto
de la consola, no del programa, así que no se convierte en `StopReason.ERROR` sino
que se propaga. Un carácter de más de 8 bits sigue siendo `InvalidInputError` (error
del programa). `BufferedConsole` usa internamente una `deque`.

## Registros y estado inicial

- R0–R7 de 16 bits sin signo (0..xFFFF). Escribir recorta a 16 bits: x7FFF + 1 = x8000.
  `to_signed` interpreta en complemento a dos.
- R6 es el puntero de pila y R7 el registro de enlace (JSR, JSRR y TRAP escriben el
  retorno en R7). No tienen otro comportamiento especial.
- PC de 16 bits, dirección de palabra.
- Condición: exactamente una de N, Z, P.

Estado inicial con `create_cpu` / `run_image`:

| Elemento | Valor |
|---|---|
| PC | `image.entry` (comienzo del módulo raíz) |
| R6 | `xFE00` (tope de la pila de usuario según el mapa de memoria; configurable con `stack_pointer`, `None` lo deja en 0) |
| R0–R5, R7 | 0 |
| N/Z/P | Z |
| Memoria | nueva, con la imagen cargada; el resto en 0 |

## Ciclo de ejecución

1. Búsqueda: `IR ← M[PC]`.
2. `PC ← PC + 1` (módulo 2^16).
3. Decodificación (opcode 1101 → `IllegalOpcodeError`).
4. Ejecución. Los desplazamientos PC-relativos se suman al PC **ya incrementado**;
   toda dirección efectiva es módulo 2^16.
5. La instrucción se cuenta solo si terminó bien.

### Atomicidad de `step()`

Si una instrucción no se completa (error del programa, falta de entrada o excepción
de la consola):

- el PC queda en la instrucción que falló;
- no se incrementan el contador de instrucciones ni el de TRAP;
- no quedan registros, condición ni memoria modificados (cada instrucción lee todo
  antes de escribir; un TRAP escribe R0/R7 solo después de que la consola aceptó su
  salida);
- `cpu.output` no registra una escritura que la consola rechazó.

**Límites (efectos externos que la CPU no controla y no revierte):** un carácter
que la consola ya entregó con `read_char()` (por ejemplo, IN leyó la tecla y falló
el eco), el texto que una consola externa haya emitido antes de fallar y cualquier
otro efecto propio de una implementación de `Console`.

### Contrato de `step()`, `run()` y `result()`

`result().stop_reason` describe siempre el **último** hecho de la CPU:

| Operación | Resultado registrado | ¿Propaga? |
|---|---|---|
| sin ejecutar nada | `PAUSED` | — |
| `step()` exitoso | `PAUSED` (o `HALTED` si fue HALT); borra el error anterior | — |
| `step()` con error del programa | `ERROR` + `ExecutionError` | sí |
| `step()` sin entrada | `INPUT_EXHAUSTED` | sí (`InputExhaustedError`) |
| `step()` con la CPU detenida | sigue `HALTED` | sí (`CPUHaltedError`) |
| `step()` con excepción de la consola | sin cambios (la CPU no avanzó) | sí |
| `run(n)` | `HALTED`, `STEP_LIMIT`, `INPUT_EXHAUSTED` o `ERROR` | solo excepciones de la consola |

Después de `INPUT_EXHAUSTED` se puede agregar entrada (`console.feed`) y seguir con
`step()` o `run()`. Después de `ERROR` el PC queda en la instrucción que falló:
volver a ejecutarla falla igual, salvo que se haya corregido el estado (memoria o
registros). Tras una operación exitosa el error anterior desaparece.

## Memoria

`LC3Memory` de la fase 2, sin cambios: 65.536 palabras, direccionamiento por palabra.
Con la política por defecto (`DevicePolicy.ERROR`) leer o escribir en xFE00–xFFFF
es un `DeviceAccessError` (también al buscar una instrucción); cargar una imagen que
toque esa región es un `ValueError`. `DevicePolicy.FLAT` la trata como memoria común.
No se emulan dispositivos.

## Instrucciones

| Instrucción | Efecto | N/Z/P |
|---|---|---|
| ADD, AND | `DR ← SR1 op (SR2 \| SEXT(imm5))` | sí |
| NOT | `DR ← ~SR` | sí |
| BR | si `nzp & condición`: `PC ← PC + SEXT(PCoffset9)` (nzp=000 nunca salta) | no |
| JMP / RET | `PC ← R[base]` | no |
| JSR | `R7 ← PC; PC ← PC + SEXT(PCoffset11)` | no |
| JSRR | `t ← R[base]; R7 ← PC; PC ← t` (JSRR R7 válido) | no |
| LD, LDI, LDR | carga directa PC-relativa, indirecta, base + SEXT(offset6) | sí |
| LEA | `DR ← PC + SEXT(PCoffset9)` | sí (2.ª edición) |
| ST, STI, STR | almacenamiento equivalente | no |
| TRAP | servicio; `R7 ← PC` (2.ª edición) | no |
| RTI | `PrivilegeViolationError` (el programa corre en modo usuario) | — |

## Servicios TRAP

| Vector | Servicio | Efecto |
|---|---|---|
| x20 | GETC | `R0 ← carácter` (bits 15..8 en 0), sin eco |
| x21 | OUT | escribe `R0[7:0]` |
| x22 | PUTS | una palabra por carácter (bits 7..0) desde `R0` hasta x0000 |
| x23 | IN | escribe el pedido (`"\nInput a character> "`, configurable), lee, hace eco, `R0 ← carácter` |
| x24 | PUTSP | dos caracteres por palabra (7..0 y luego 15..8) hasta x0000; un byte 0 no se escribe |
| x25 | HALT | detiene la CPU; el PC queda en la instrucción siguiente |

Diferencias deliberadas con un LC-3 con sistema operativo:

- Los servicios se resuelven en el anfitrión: cada TRAP cuenta como **una**
  instrucción del programa y `os_instructions` vale 0.
- Los servicios no modifican N/Z/P (la rutina real del sistema operativo sí podría).
- Vector sin servicio: `UnknownTrapError` (no se salta a la tabla de vectores).
- GETC/IN sin entrada: la ejecución se detiene con `INPUT_EXHAUSTED` y el PC en el
  TRAP; se puede agregar entrada (`console.feed`) y reanudar. Con `eof_value` se
  devuelve ese valor en lugar de detenerse.
- Un carácter de entrada que no cabe en 8 bits es `InvalidInputError`.
- HALT no escribe leyenda salvo que se pase `halt_message`.
- PUTS/PUTSP que no encuentran `x0000` antes de alcanzar la región de dispositivos
  producen `DeviceAccessError` con la política predeterminada. Con `DevicePolicy.FLAT`,
  si recorren las 65.536 palabras sin encontrar el terminador, producen
  `UnterminatedStringError`.
- IN lee antes de escribir el pedido (con una consola en memoria la salida es igual).

## API

```python
from lc3.assembler.assembler import assemble_file
from lc3.linker import Linker
from lc3.simulator.runner import create_cpu, run_image

image = Linker().link([assemble_file(p) for p in paths], root="main_grupo27")

result = run_image(image, input_text="", max_steps=2_000_000)
result.stop_reason        # HALTED / STEP_LIMIT / INPUT_EXHAUSTED / ERROR / PAUSED
result.registers, result.pc, result.condition, result.instruction_count
result.output, result.instruction_counts, result.trap_counts, result.error

cpu = create_cpu(image, input_text="12\n")   # paso a paso
cpu.step()                # una instrucción; devuelve la DecodedInstruction
cpu.run(100)              # hasta 100 instrucciones; devuelve el StopReason
cpu.state                 # CPUState inmutable (pc, registros, condición, ...)
cpu.memory.read(0x3000)
cpu.result()              # ExecutionResult actual
```

Opciones de `create_cpu` / `run_image`: `input_text`, `console`, `stack_pointer`,
`device_policy`, `in_prompt`, `halt_message`, `eof_value`; `run_image` agrega
`max_steps` (por defecto 2.000.000). Los fallos del programa quedan en
`result.error`; los errores de uso (argumentos inválidos) se lanzan.

Errores de uso: pasar `input_text` junto con `console`, o un `max_steps` menor que 1, da
`ValueError`. `ExecutionResult` incluye además `state`, `words_written` y `ok`.

- La CLI (`python3 -m lc3`) usa `run_image` en una sola pasada. Si falta entrada,
  termina con `INPUT_EXHAUSTED` (código 7) y no reanuda.
- El IDE crea la CPU con `create_cpu` y una `BufferedConsole`, ejecuta por tramos con
  `run(n)` o `step()` y, ante `INPUT_EXHAUSTED`, agrega entrada con `console.feed` y
  continúa.

## Pruebas

```bash
python3 -m unittest discover -v
python3 -m unittest tests.test_lc3_registers tests.test_lc3_cpu tests.test_lc3_traps \
    tests.test_lc3_runner tests.test_lc3_cpu_contract tests.test_lc3_cpu_benchmark -v
```

Las pruebas del benchmark leen los originales desde `LC3_BENCHMARK_DIR` o
`/home/gregor/Escritorio/benchmark_actual` y se omiten si la carpeta no existe.

## Limitaciones conocidas

- Perfil fijo de 2.ª edición; no se emula la 3.ª: `LEA` sin N/Z/P, y `TRAP` que pasa a
  modo supervisor, apila PC y PSR y vuelve con `RTI`.
- No hay modo supervisor, interrupciones, PSR ni dispositivos mapeados en memoria
  (acceder a `xFE00`–`xFFFF` es un error con la política predeterminada).
- No hay sistema operativo en memoria: los TRAP son servicios del anfitrión.
- El texto de IN y la falta de leyenda en HALT pueden diferir del simulador de la
  cátedra; falta comparar con su salida de referencia.
- Este paquete no tiene CLI ni interfaz gráfica propias: la línea de comandos es
  `python3 -m lc3` ([docs/LC3.md](../../docs/LC3.md)) y la interfaz gráfica es el IDE
  ([docs/IDE.md](../../docs/IDE.md)).
