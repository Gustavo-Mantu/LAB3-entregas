# Ensamblador

Traduce un archivo Assembly a un archivo binario que ejecuta el simulador. Los formatos y los
opcodes que genera están en [ISA.md](ISA.md).

## 1. Proceso de ensamblado

```
texto ─► parser.parse_program ─► symbols.build_symbol_table ─► encoder.encode_program ─► writer
            (sintaxis)              (1.ª pasada: direcciones)     (2.ª pasada: bytes)     (archivo)
```

1. **Parser.**
   - Cada línea se divide en etiqueta, sentencia y comentario.
   - Se valida la cantidad, el tipo y el rango de cada operando.
   - Se detectan las etiquetas duplicadas, un segundo `.ORIG` y cualquier sentencia después de
     `.END`.
2. **Primera pasada.**
   - Un contador **en bytes** asigna una dirección a cada sentencia.
   - Se arma la tabla de etiquetas y se inserta el relleno de alineación.
   - Se verifica que `.ORIG` exista, sea par y aparezca antes de cualquier sentencia que ocupe
     memoria, que el programa entre en memoria y que toda etiqueta usada esté definida o
     declarada con `.EXTERNAL`.
3. **Segunda pasada.**
   - Se codifica cada instrucción en una palabra Little Endian.
   - Se calculan los offsets relativos al PC y se controla que estén al alcance.
   - Se exige que el destino de `BR` y `JSR` sea par.
   - Se resuelven los símbolos externos.
4. **Writer.** Arma el contenido completo del archivo y recién después lo escribe.

Cada etapa acumula **todos** sus errores y los informa juntos. Si una etapa falla, las
siguientes no se ejecutan: por ejemplo, con un error de sintaxis no se informan los errores de
la primera pasada. Si el ensamblado falla, no se escribe ningún archivo.

### Resolución de etiquetas

- Una etiqueta vale la dirección de la sentencia de su línea.
- Una etiqueta sola en su línea se asocia a la próxima sentencia que ocupe memoria. Si esa
  sentencia es una instrucción, la etiqueta toma la dirección ya alineada. Si antes aparece
  `.END` o termina el archivo, toma la primera dirección libre.
- Para `BR` y `JSR` el encoder calcula `offset = (destino − (dirección + 2)) / 2`, en palabras.
- Para `LEA` calcula la misma diferencia sin dividir, es decir, en bytes.
- En `.FILL etiqueta` se guarda la **dirección absoluta** de la etiqueta.
- `BR`, `JSR` y `LEA` también aceptan un offset numérico (`BR #-1`, `LEA R0, #4`), que se
  codifica tal cual, con el mismo control de rango.

## 2. Sintaxis

```
[etiqueta:] [instrucción | directiva] [; comentario]
```

| Elemento | Regla |
|---|---|
| Etiqueta | Letra o `_`, seguida de letras, dígitos o `_`. Distingue mayúsculas de minúsculas. **Requiere `:`**. No puede ser un nombre de registro (`R0`–`R7`, `SP`, `LR`, ni `R8`, `R12`…), un mnemónico (incluidas las variantes de `BR`) ni parecerse a un literal hexadecimal (`x25`). Una sola por línea |
| Mnemónicos y directivas | No distinguen mayúsculas de minúsculas |
| Registros | `R0`–`R7`, `SP` (= `R6`), `LR` (= `R7`) |
| Decimal | `#5`, `#-3`. Un número sin prefijo (`5`) es un error |
| Hexadecimal | `x25`, `0x25` (también `X25`, `0X25`), siempre sin signo. Tiene que entrar en el rango del operando: `ADD R1, R1, xF` es un error porque 15 > 7 |
| `BR` | `BR` (= `BRnzp`), `BRn`, `BRz`, `BRp`, `BRnz`, `BRnp`, `BRzp`, `BRnzp`, con las letras en ese orden |
| Cadenas | Entre comillas dobles; un `;` dentro de la cadena no inicia un comentario. Escapes `\n \t \r \\ \"`; cualquier otro (`\x41`) es un error. Cada carácter ocupa **un byte** con su propio código, que debe estar entre 1 y 255: `ñ` se guarda como `xF1`, no en UTF-8, y `€` es un error |
| Archivo fuente | UTF-8 (se tolera un BOM). Se aceptan finales de línea LF, CRLF y CR |

Los rangos de cada operando están en [ISA.md](ISA.md#6-modos-de-direccionamiento-y-rangos-de-operandos).
El offset de las instrucciones de memoria (formato B) tiene que ser un número; no admite
etiquetas.

## 3. Directivas

| Directiva | Bytes | Efecto |
|---|---|---|
| `.ORIG dir` | 0 | Origen. Obligatoria, una sola, par, antes de cualquier sentencia que ocupe memoria. No admite etiqueta |
| `.END` | 0 | Fin del programa. **Opcional**; después solo se admiten comentarios y líneas vacías |
| `.FILL v` | 2 | Una palabra: número en `-32768..65535` o etiqueta (su dirección) |
| `.BLKW n` | 2·n | `n ≥ 1` palabras en cero (`.BLKW #4`) |
| `.STRINGZ "s"` | len + 1 | Un byte por carácter y un terminador 0 |
| `.EXTERNAL nombre` | 0 | Declara un símbolo cuya dirección se indica al ensamblar. No admite etiqueta |

No hay una directiva para un byte suelto, ni alias como `RET`, `GETC`, `OUT` o `PUTS`: se
escriben `JMP R7`, `TRAP x20`, `TRAP x21` y `TRAP x22`.

## 4. Alineación y relleno

- Las instrucciones, `.FILL` y `.BLKW` ocupan una cantidad par de bytes, y `.ORIG` es par. Por eso, la única forma de que el contador quede en una dirección impar es una `.STRINGZ` con una cantidad par de caracteres (ocupa texto + 1 byte).
- Si con el contador impar viene una **instrucción**, el ensamblador inserta automáticamente un byte `x00` y la instrucción queda en la dirección par siguiente.
- Los datos no se alinean: pueden empezar en una dirección impar.

```asm
.ORIG x3000
MSG: .STRINGZ "AB"     ; 41 42 00 en x3000..x3002 -> el contador queda en x3003
     HALT               ; se inserta x00 en x3003 y HALT queda en x3004
.END
```

Archivo generado: `00 30 41 42 00 00 00 C0`.

**Relación con el relleno de 8 bits mencionado en la consigna.** La consigna pide que, si los datos intermedios rompen la paridad, el ensamblador introduzca automáticamente un relleno de 8 bits sin efecto de ejecución, para volver a una dirección par antes de la siguiente instrucción. Lab3C implementa este requisito mediante un byte `x00`:

- ocupa 8 bits, lo que permite recuperar la paridad; el `NOP` de la ISA (`xB800`) ocupa 16 bits y no serviría para corregir una desalineación de un byte;
- no se ejecuta: está ubicado en una dirección impar y el simulador exige que las instrucciones comiencen en direcciones pares;
- se registra en la tabla de símbolos (`SymbolTable.padding`) y se verifica mediante pruebas en `tests/test_symbols.py` y `tests/test_encoder.py`.

Ninguno de los siete programas de demostración necesita relleno: sus cadenas están al final.

## 5. Símbolos externos

```asm
.ORIG x3000
.EXTERNAL RUTINA
    JSR RUTINA
    HALT
.END
```

```bash
python3 -m assembler programa.asm --external RUTINA=x3100
```

Archivo generado: `00 30 7F 88 00 C0` (`JSR` con offset `x07F` palabras hasta `x3100`).

- La dirección se indica con un mapeo `nombre → dirección`: en la terminal con `--external`
  (repetible), o en Python con `assemble(src, {"RUTINA": 0x3100})`.
- El símbolo se puede usar en `.FILL`, `BR`, `JSR` y `LEA`, con los mismos controles de
  alcance y paridad que una etiqueta local.
- **No es un enlazador:** no combina archivos ni reubica código, y el simulador carga un solo
  binario. El código de la dirección externa tiene que cargarse por otro medio.
- **Errores que se detectan:**
  - un externo **usado** sin dirección (uno declarado pero no usado no la necesita);
  - una dirección para un nombre que no fue declarado;
  - un nombre que coincide con una etiqueta local;
  - una dirección fuera de `x0000`–`xFFFF`;
  - el mismo nombre repetido en `--external`.

## 6. Errores

Los errores de cada etapa se lanzan juntos (`ParseErrors`, `SymbolErrors`, `EncodeErrors`) e
incluyen la línea y el texto fuente. La CLI los muestra así:

```
programa.asm:2: error: referencia a un símbolo no definido: 'NOEXISTE' (defínalo con una etiqueta o decláralo con .EXTERNAL)
      2 | BR NOEXISTE
ensamblado fallido en la fase de mapa de memoria: 1 error; no se escribió ningún binario
```

## 7. Archivo binario

```
bytes 0-1 : dirección de origen, Little Endian
bytes 2.. : imagen exacta de la memoria desde el origen (instrucciones, datos y relleno)
```

- No tiene firma, encabezado ni campo de longitud: el tamaño del programa es el tamaño del
  archivo menos 2.
- El contenido puede tener longitud impar (por ejemplo, si termina en una `.STRINGZ`).
- Un archivo de 2 bytes (programa vacío) es válido.
- Ejemplo: `.ORIG x3000` / `HALT` produce `00 30 00 C0`.
- El cargador del simulador es el inverso exacto del writer; lo comprueban las pruebas de ida
  y vuelta de `tests/test_loader.py`.

## 8. Uso desde la terminal

```bash
python3 -m assembler FUENTE.asm [-o SALIDA.bin] [--external NOMBRE=DIR ...]
```

- Si se omite `-o`, la salida es el fuente con extensión `.bin`. Un binario existente se
  sobrescribe; el directorio de destino debe existir.
- La dirección de `--external` se escribe `x3100`, `0x3100` o en decimal. Ojo: `3100` sin
  prefijo es **decimal**.
- El archivo fuente nunca se sobrescribe, ni siquiera a través de enlaces simbólicos o duros.
- `stdout` queda vacío (salvo con `--help`); el resumen y los errores van a `stderr`.
- Si el ensamblado falla, un binario anterior queda intacto. Si falla la escritura (por
  ejemplo, disco lleno), el archivo de salida puede quedar incompleto.

| Código | Significado |
|---|---|
| 0 | Ensamblado correcto |
| 2 | Argumentos inválidos (incluidas una salida igual al fuente y un `--external` mal escrito o repetido) |
| 3 | No se pudo leer el fuente (no existe, permisos, no es UTF-8) |
| 4 | Error de ensamblado (sintaxis, mapa de memoria o codificación) |
| 5 | No se pudo escribir el binario |

Ejemplo:

```
$ python3 -m assembler 01_aritmetica_logica.asm
--- Resumen del ensamblado ---
Fuente:            01_aritmetica_logica.asm
Binario:           01_aritmetica_logica.bin
Origen:            0x3000
Tamaño:            144 bytes
Dirección final:   0x3090 (primera dirección libre)
```
