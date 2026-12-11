# Subsistema LC-3

El paquete `lc3/` es un toolchain LC-3 completo e independiente del sistema nativo:
ensamblador, linker con bibliotecas, CPU y línea de comandos. Se usa para ejecutar
programas LC-3, como el benchmark de la cátedra, sin portarlos a la ISA nativa. El IDE
lo usa cuando el selector está en LC-3 ([IDE.md](IDE.md)).

Este documento es una visión general. El detalle de implementación está en:

- [lc3/linker/README.md](../lc3/linker/README.md): API del linker, distribución de memoria,
  relocalizaciones y errores;
- [lc3/simulator/README.md](../lc3/simulator/README.md): CPU, ciclo de ejecución,
  contrato de `step()`/`run()`, memoria y TRAP;
- [LC3_BENCHMARK.md](LC3_BENCHMARK.md): validación con los 38 archivos del benchmark.

## 1. Diferencias con la ISA nativa

| Aspecto | Nativo (Lab3C) | LC-3 (`lc3/`) |
|---|---|---|
| Memoria | 65 536 bytes, direccionable por byte, Little Endian | 65 536 palabras de 16 bits, direccionable por palabra |
| PC | avanza de a 2; instrucciones en direcciones pares | avanza de a 1 |
| Instrucciones | 26 opcodes propios de 5 bits ([ISA.md](ISA.md)) | los 15 opcodes de LC-3 (16 instrucciones: `JSR` y `JSRR` comparten opcode), incluida `RTI`; el opcode `1101` está reservado |
| Programa | un archivo `.asm` → un `.bin` | un módulo raíz más los módulos de biblioteca que use, enlazados en memoria |
| `.EXTERNAL` | asigna direcciones fijas con `--external NOMBRE=DIR`; no hay enlazador | `.EXTERNAL MODULO-ETIQUETA` se resuelve con el linker ([§4](#4-bibliotecas-y-alias)) |
| TRAP | GETC, OUT, PUTS, HALT | GETC, OUT, PUTS, IN, PUTSP, HALT |
| `GETC` sin entrada | devuelve `xFFFF` (fin de entrada) | detiene la ejecución esperando entrada ([§6](#6-trap-y-consola)) |
| Límite por defecto | 100 000 instrucciones | 2 000 000 instrucciones |
| Archivos generados | `.bin` | ninguno: todo se construye en memoria |
| CLI | `python3 -m assembler` y `python3 -m simulator` | `python3 -m lc3` (ensambla, enlaza y ejecuta) |

Los dos sistemas no se importan entre sí; las reglas están en
[ARQUITECTURA.md §4](ARQUITECTURA.md#4-dependencias-entre-componentes).

## 2. Perfil implementado

- **LC-3 de 2.ª edición** (`lc3.isa.LC3_PROFILE`): `LEA` fija N/Z/P y `TRAP` guarda el
  retorno en `R7`. Se eligió porque el benchmark da por hecho que `TRAP` pisa `R7`. No se
  emula la 3.ª edición: `LEA` sin N/Z/P, y `TRAP` que pasa a modo supervisor, apila PC y
  PSR y vuelve con `RTI`.
- Sin modo supervisor, interrupciones ni PSR: `RTI` produce un error de privilegio.
- Región de dispositivos `xFE00`–`xFFFF`: por defecto, acceder a ella es un error de
  ejecución.
- Estado inicial: PC en el comienzo del módulo raíz; `R6 = xFE00` (tope de la pila de
  usuario); `R0`–`R5` y `R7` en 0; condición Z.
- Opcode `1101` (reservado): error de ejecución.

## 3. Flujo de construcción y ejecución

```
texto del módulo raíz
   │  lc3/assembler: lexer → parser → símbolos → codificación
   ▼
ObjectModule (raíz) ──► búsqueda bajo demanda en las carpetas de biblioteca
   │                     (cada módulo necesario se ensambla una vez)
   ▼
lc3/linker: Linker.link ──► LinkedImage (memoria contigua, todo resuelto)
   │
   ▼
lc3/simulator: run_image / create_cpu ──► LC3CPU ──► ExecutionResult
```

`lc3/toolchain.py` coordina estas piezas (`build`, `build_file`, `run`) y es la **única**
función de construcción: la usan `python3 -m lc3` y, a través de
`ide/core/toolchains.py`, el IDE. Con el mismo texto y las mismas carpetas de biblioteca,
los dos obtienen el mismo resultado. Los diagnósticos indican etapa (`lectura`,
`ensamblado`, `biblioteca` o `enlace`), severidad, archivo y línea; si hay errores no se
ejecuta nada.

## 4. Bibliotecas y alias

- **Carpetas de biblioteca:** por defecto, la carpeta `lib/` junto al programa raíz, si
  existe. Con `--lib DIR` (repetible) se indican las carpetas de biblioteca que se usarán
  en lugar de la predeterminada; se examinan en el orden indicado, pero ese orden no
  establece prioridad: si un mismo nombre de módulo aparece en dos carpetas, se informa
  una ambigüedad. `--no-lib` no usa ninguna. No se recorren subcarpetas.
- **Nombre de módulo:** el nombre del archivo sin extensión (`lib/g27_todec.asm` →
  `g27_todec`).
- **Carga bajo demanda:** solo se ensamblan los módulos que el programa usa (directa o
  transitivamente); un error en un archivo que nadie usa no afecta. Una declaración
  `.EXTERNAL` sin usar no carga nada.
- **Resolución de `MODULO-ETIQUETA`:** el módulo se busca por nombre completo sin
  distinguir mayúsculas y, si no aparece, por el nombre sin el prefijo `gNN_`
  (`TODEC-...` encuentra `g27_todec`). La etiqueta distingue mayúsculas.
- **Ambigüedades:** si un nombre corresponde a dos archivos o un alias a más de un
  módulo, se informa el conflicto y no se enlaza; nunca se elige uno en silencio.
- El archivo raíz se excluye de las bibliotecas; otro archivo con el mismo nombre queda
  tapado por la raíz (advertencia).
- **Memoria:** la raíz va en su `.ORIG` (o en `x3000` si no tiene); los demás módulos, a
  continuación y sin huecos. El `.ORIG` de un módulo de biblioteca se ignora con una
  advertencia.

## 5. Sintaxis y directivas

- Una línea: `[etiqueta[:]] [instrucción | directiva] [; comentario]`.
- Operandos separados por comas, espacios o ambos.
- Mnemónicos, registros y directivas no distinguen mayúsculas; las etiquetas sí.
- Números: `#decimal` (`#10`, `#-5`) o hexadecimal `x`/`X` (`x3000`). Un número sin `#`
  ni `x` se rechaza.
- Alias: `RET` (`JMP R7`) y `GETC`, `OUT`, `PUTS`, `IN`, `PUTSP`, `HALT` (`TRAP x20`…`x25`).
  `BR` sin sufijo equivale a `BRnzp`.
- Directivas: `.ORIG n`, `.END`, `.FILL valor`, `.BLKW n`, `.STRINGZ "texto"` (escapes
  `\n \t \r \\ \"`) y `.EXTERNAL MODULO-ETIQUETA`. Una referencia externa solo puede
  usarse en `.FILL` (dirección absoluta), no como desplazamiento relativo al PC.
- El texto después de `.END` se ignora con una advertencia.

## 6. TRAP y consola

| Vector | Servicio | Efecto |
|---|---|---|
| x20 | GETC | `R0 ←` un carácter, sin eco |
| x21 | OUT | escribe `R0[7:0]` |
| x22 | PUTS | una palabra por carácter desde `R0` hasta `x0000` |
| x23 | IN | lee un carácter y después escribe `"\nInput a character> "` y el eco |
| x24 | PUTSP | dos caracteres por palabra hasta `x0000` |
| x25 | HALT | detiene la CPU (sin leyenda) |

- Los servicios se resuelven en Python: cada TRAP cuenta como una instrucción y no
  modifica N/Z/P. Un vector sin servicio es un error de ejecución.
- La entrada llega a una consola en memoria (`BufferedConsole`). `GETC` e `IN` leen
  **un carácter por vez**; lo que sobra queda para las lecturas siguientes.
- Sin entrada disponible, la CPU se detiene con el PC en el TRAP (`INPUT_EXHAUSTED`) y se
  puede reanudar al agregar entrada. La CLI termina con el código 7; el IDE espera la
  entrada del usuario ([IDE.md §5.2](IDE.md#52-ejecución-lc-3)).

## 7. Línea de comandos

```bash
python3 -m lc3 PROGRAMA.asm [--lib DIR]... [--no-lib]
               [--input TEXTO | --input-file ARCHIVO] [--max-steps N]
```

| Opción | Efecto |
|---|---|
| `--lib DIR` | carpeta de biblioteca (repetible; por defecto, `lib/` junto al programa) |
| `--no-lib` | no usar carpetas de biblioteca |
| `--input TEXTO` | entrada para `GETC`/`IN`, tal cual (en bash: `--input $'512\n768\n'`) |
| `--input-file ARCHIVO` | entrada leída de un archivo UTF-8; `-` lee la entrada estándar |
| `--max-steps N` | límite de instrucciones (por defecto, 2 000 000) |

- `stdout` recibe solo lo que escribe el programa; `stderr`, los diagnósticos
  (`archivo:línea: etapa: severidad: mensaje`) y un resumen final.

| Código | Significado |
|---|---|
| 0 | el programa terminó con `HALT` |
| 2 | uso inválido: argumentos, carpeta de biblioteca inexistente |
| 3 | no se pudo leer el programa o el archivo de entrada |
| 4 | la construcción falló (ensamblado, biblioteca o enlace) |
| 5 | error de ejecución (opcode reservado, acceso a dispositivos, …) |
| 6 | se alcanzó el límite de instrucciones |
| 7 | el programa pidió entrada (`GETC`/`IN`) y no había más |

Ejemplos (los archivos del benchmark no forman parte del repositorio):

```bash
python3 -m lc3 programa.asm --input $'512\n768\n'     # con entrada para GETC/IN
python3 -m lc3 /ruta/al/benchmark/main_grupo27.asm     # usa /ruta/al/benchmark/lib
```

## 8. Limitaciones

- Perfil fijo de 2.ª edición; sin sistema operativo en memoria, modo supervisor ni
  dispositivos.
- El texto de `IN` y la ausencia de leyenda en `HALT` pueden diferir del simulador de la
  cátedra.
- No escribe archivos objeto (`.obj`, `.sym`).
- La convención de alias `gNN_` se infirió del benchmark.
- La compatibilidad completa con el benchmark no está declarada: ver
  [LC3_BENCHMARK.md](LC3_BENCHMARK.md).
