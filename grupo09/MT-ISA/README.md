# Lab 3c · Grupo 9

Ensamblador, simulador funcional y benchmark optimizado de una ISA derivada de LC-3. El Grupo 9 desarrolló la ISA, el ensamblador, el simulador y el port optimizado. El benchmark original de la calculadora fue desarrollado e integrado por el Grupo 27 con aportes de otros grupos. Se requiere Python 3.10 o superior. El proyecto usa la biblioteca estándar.

## Ejecutar

Desde esta carpeta:

```sh
python -m unittest -v
python benchmark.py
python benchmark.py --short --out-dir build/short
```

El bloque completo ejecuta 23 casos y el corto ejecuta tres. El benchmark ensambla y ejecuta cuatro variantes con las mismas entradas (LC-3 original, Lab 3c base, Lab 3c optimizada y Lab 3c v2), compara las dos palabras de resultado de cada operación y la consola completa, y mide las instrucciones ejecutadas por rutina. Escribe los binarios, sus mapas de símbolos, el texto de consola, `metrics.json` y `REPORT.md` en el directorio indicado. El informe también mide bytes de imagen, bytes de datos distintos y tráfico de datos. La precisión de cada caso se compara con una referencia matemática a partir de los operandos codificados, en unidades del bit menos significativo (LSB) del formato de salida.

Para ejecutar únicamente la versión optimizada con las instrucciones de v2.

```sh
python assembler.py ported/main_grupo27.asm --target lab3c-v2 -I optimized_v2 -I optimized -I ported -o calculadora.bin
python simulator.py calculadora.bin --target lab3c-v2 --metrics metricas.json
```

El ensamblador y el simulador admiten `--target lc3` para ensamblar y ejecutar `original/main_grupo27.asm`. El simulador acepta `--input-file`, `--interactive` y `--max-steps`. Para usar el menú interactivo hay que cambiar el punto de entrada para pasar R0=0 y ensamblar de nuevo. Los archivos en `original/` son los adjuntos del benchmark. `python port.py` regenera `ported/` y el menú optimizado. Las variantes optimizadas con las instrucciones originales de Lab 3c viven en `optimized/`. Los módulos que usan las instrucciones nuevas viven en `optimized_v2/` y tienen prioridad durante el enlace de v2.

## Conteo de rutinas de TRAP

Usá `--count-os` para ejecutar los manejadores de consola como instrucciones de la ISA simulada. El simulador ensambla sus rutinas en el primer uso de cada ISA y las carga en `x0800`. El modelo supone una pantalla siempre lista y conserva las banderas del programa al volver del servicio. `GETC` e `IN` dejan N/Z/P según el carácter recibido.

```sh
python simulator.py build/complete/v2.bin --target lab3c-v2 --count-os --metrics metricas_con_so.json
```

En este modo, `instructions` es el total, `program_instructions` incluye las llamadas `TRAP` del programa y `os_instructions` contiene los pasos ejecutados dentro de los manejadores incluidos. `os_instructions_by_trap` desglosa estos pasos por vector. El tráfico de datos incluye los accesos de esas rutinas. `image_bytes` mide el binario de entrada. Si la imagen se superpone con el área de las rutinas, sus vectores o los puertos de consola, el simulador informa el conflicto.

El benchmark completo Lab 3c v2 registra 11.567 instrucciones del programa y 9.000 de los manejadores, para un total de 20.567. En el modo predeterminado los servicios estándar se resuelven directamente en Python y el conteo es de 11.567 instrucciones.

## Conversor entre ensamblador y binario

`converter.py` reúne las dos conversiones. Estos comandos ensamblan, desensamblan y vuelven a ensamblar la calculadora optimizada.

```sh
python converter.py ensamblar ported/main_grupo27.asm --target lab3c-v2 -I optimized_v2 -I optimized -I ported -o calculadora.bin --map calculadora.json
python converter.py desensamblar calculadora.bin -o calculadora_desensamblada.asm --map calculadora.json
python converter.py ensamblar calculadora_desensamblada.asm --target lab3c-v2 -o calculadora_rearmada.bin
```

El mapa es opcional y registra qué direcciones corresponden a instrucciones. Con el mapa, el desensamblador conserva las tablas y cadenas como datos. El ASM generado contiene la imagen enlazada en un solo archivo. Las referencias relativas se expresan como desplazamientos y las direcciones guardadas se conservan como valores. El binario por sí solo no conserva los comentarios, los nombres originales ni la separación en archivos.

Si solo tenés el binario, omití `--map`. En ese modo, las palabras se interpretan como instrucciones cuando su codificación es válida y se emite `.FILL` para conservar las demás. Una palabra de datos también puede coincidir con el patrón de una instrucción, así que usá el mapa cuando necesites distinguirlas.

El destino predeterminado del conversor es `lab3c`. Usá `--target lc3` para la LC-3 de 4 bits o `--target lab3c-v2` para los programas que usan las instrucciones nuevas. Al desensamblar con mapa se toma la ISA indicada por ese mapa. Los dos destinos conservan el encabezado de origen big-endian de dos bytes.

## Demostración gráfica

Desde la carpeta descomprimida, abrí una terminal y ejecutá:

```sh
python demo_gui.py
```

En Windows también podés usar `py demo_gui.py`. La ventana de escritorio requiere Python con Tkinter. Al iniciar se carga el benchmark completo optimizado para Lab 3c v2 y el simulador queda pausado en el origen del programa.

El panel izquierdo muestra el **PC** y las **banderas** arriba, con la **próxima instrucción** en la fila siguiente. **Registros** y **Memoria** se agrupan en la parte inferior.

- **Tamaño de métricas** empieza al 200 %. Usá los botones `+` y `-` para ajustar las cuatro tarjetas entre 100 % y 200 %. Si el ancho resulta insuficiente, se organizan en dos filas.
- **Contar rutinas TRAP (reinicia)** activa el conteo de los manejadores de consola y reinicia el binario cargado. La tarjeta de instrucciones muestra el total. El desglose entre **Programa** y **SO** aparece debajo del mnemónico y comparte el zoom de **Registros** con los demás indicadores. También podés iniciar con este modo activado mediante `python demo_gui.py --count-os`.
- **Detalle de instrucciones** abre el desglose del total por origen y por familia. El detalle por servicio muestra las llamadas `TRAP` y las instrucciones ejecutadas dentro de sus manejadores. Con el conteo de rutinas activo, el benchmark completo de v2 suma 11.357 instrucciones del programa, 210 llamadas `TRAP` y 9.000 instrucciones de consola.
- **Registros** empieza al 200 %. Usá los botones `+` y `-` junto al título para ajustar entre 100 % y 200 % el tamaño de R0–R7, el PC, las banderas y la próxima instrucción.
- **Memoria** muestra ocho filas por página al 125 %. Usá **Ant.** y **Sig.** para recorrerlas de a ocho, **Ir** para buscar una dirección o **Seguir PC** para abrir la página que contiene el contador de programa.
- **Paso** ejecuta una instrucción. Observá cómo cambian el PC, los registros R0–R7 y las condiciones N/Z/P y C. La vista muestra la palabra, el opcode binario y el mnemónico de la próxima instrucción según la ISA del binario cargado.
- **Ejecutar** avanza en lotes y actualiza la memoria, la salida y los contadores. Usá **Pausar** para inspeccionar un estado intermedio y **Reiniciar** para volver al origen.
- El selector carga desde el origen la variante `lc3` (original), `lab3c` (optimizada con la primera ISA) o `lab3c-v2` (con las instrucciones nuevas). Con un binario propio, el selector indica el formato que se usará en la próxima carga.
- Para abrir una imagen concreta, indicá su ruta con `python demo_gui.py build/short/v2.bin --target lab3c-v2`. Para una imagen LC-3 original usá `python demo_gui.py build/short/lc3.bin --target lc3`. Si el binario lee caracteres con GETC o IN, podés pasar un archivo de texto con `--input-file entrada.txt`.

Para medir y generar informes comparativos, ejecutá `python benchmark.py` en la terminal. La ventana reutiliza el mismo núcleo funcional.

## ISA

La máquina tiene ocho registros de 16 bits, 64 KiB direccionables por byte y orden de bytes big-endian. Cada instrucción empieza en una dirección par y usa los bits 15:11 para el opcode. El PC avanza dos bytes al buscar una instrucción. JSR, JSRR y TRAP guardan ese PC en R7. JSR/JSRR y los saltos tomados validan la alineación. Un acceso a palabra también exige dirección par. R6 comienza en `xF000`.

| Opcode decimal | Opcode binario (5 bits) | Operación | Formato en los 11 bits restantes |
|---:|:---:|---|---|
| 0 | `00000` | BR (forma corta) | Máscara N/Z/P y desplazamiento PC-relativo con signo de 8 bits |
| 0 | `00000` | NOP | Máscara N/Z/P y desplazamiento en cero |
| 1 | `00001` | ADD inmediato | Rd, Ra e inmediato con signo de 5 bits |
| 2 | `00010` | LD (forma corta) | Rd y desplazamiento PC-relativo con signo de 8 bits |
| 3 | `00011` | ST (forma corta) | Registro fuente y desplazamiento PC-relativo con signo de 8 bits |
| 4 | `00100` | JSR | Bit 10 = 1 y desplazamiento PC-relativo con signo de 10 bits |
| 4 | `00100` | JSRR | Bit 10 = 0 y registro base en bits 7:5 |
| 5 | `00101` | AND inmediato | Rd, Ra e inmediato con signo de 5 bits |
| 6 | `00110` | LDR | Rd, registro base y desplazamiento con signo de 5 bits |
| 7 | `00111` | STR | Registro fuente, registro base y desplazamiento con signo de 5 bits |
| 8 | `01000` | RTI | Sin operandos. Usa la pila de supervisor |
| 9 | `01001` | NOT | Rd y Ra. Los bits 4:0 se codifican como `11111` |
| 10 | `01010` | LDI | Rd y desplazamiento PC-relativo con signo de 8 bits hacia el puntero |
| 11 | `01011` | STI | Registro fuente y desplazamiento PC-relativo con signo de 8 bits hacia el puntero |
| 12 | `01100` | JMP | Registro base en bits 7:5 |
| 12 | `01100` | RET | Registro base R7 en bits 7:5 |
| 13 | `01101` | ADD entre registros | Rd, Ra, Rb y selector `00` en bits 1:0 |
| 13 | `01101` | AND entre registros | Rd, Ra, Rb y selector `01` en bits 1:0 |
| 13 | `01101` | SUB | Rd, Ra, Rb y selector `10` en bits 1:0 |
| 13 | `01101` | XOR | Rd, Ra, Rb y selector `11` en bits 1:0 |
| 14 | `01110` | LEA (forma corta) | Rd y desplazamiento PC-relativo con signo de 8 bits |
| 15 | `01111` | TRAP | Vector de 7 bits |
| 15 | `01111` | GETC | Alias de TRAP con vector `x20` |
| 15 | `01111` | OUT | Alias de TRAP con vector `x21` |
| 15 | `01111` | PUTS | Alias de TRAP con vector `x22` |
| 15 | `01111` | IN | Alias de TRAP con vector `x23` |
| 15 | `01111` | PUTSP | Alias de TRAP con vector `x24` |
| 15 | `01111` | HALT | Alias de TRAP con vector `x25` |
| 15 | `01111` | PUTSB | Alias de TRAP con vector `x26` |
| 16 | `10000` | SHL | Rd, Ra, modo y cantidad de desplazamiento |
| 17 | `10001` | LSR | Rd, Ra, modo y cantidad de desplazamiento |
| 18 | `10010` | ASR | Rd, Ra, modo y cantidad de desplazamiento |
| 19 | `10011` | SHLW | Par destino, par fuente, selector `00` en bits 6:5, modo y cantidad |
| 19 | `10011` | LSRW | Par destino, par fuente, selector `01` en bits 6:5, modo y cantidad |
| 19 | `10011` | ASRW | Par destino, par fuente, selector `10` en bits 6:5, modo y cantidad |
| 20 | `10100` | MULW | Par destino, Ra, Rb y bit 2 = 0 (con signo) |
| 20 | `10100` | MULUW | Par destino, Ra, Rb y bit 2 = 1 (sin signo) |
| 21 | `10101` | DIVW | Par destino, par numerador, registro divisor y bit 3 = 0 (con signo) |
| 21 | `10101` | DIVUW | Par destino, par numerador, registro divisor y bit 3 = 1 (sin signo) |
| 22 | `10110` | LDBL | Rd, registro base y desplazamiento en bytes con signo de 5 bits. Carga en el byte bajo |
| 23 | `10111` | LDBH | Rd, registro base y desplazamiento en bytes con signo de 5 bits. Carga en el byte alto |
| 24 | `11000` | STBL | Registro fuente, registro base y desplazamiento en bytes con signo de 5 bits. Guarda el byte bajo |
| 25 | `11001` | STBH | Registro fuente, registro base y desplazamiento en bytes con signo de 5 bits. Guarda el byte alto |
| 26 | `11010` | SEXT8 | Rd y Ra. Extiende el signo del byte bajo de Ra |
| 27 | `11011` | ADC | Rd, Ra, Rb y selector `00` en bits 1:0 |
| 27 | `11011` | SBC | Rd, Ra, Rb y selector `01` en bits 1:0 |
| 27 | `11011` | OR | Rd, Ra, Rb y selector `10` en bits 1:0 |
| 28 | `11100` | LD (forma extendida) | Rd y los 8 bits bajos del desplazamiento PC-relativo de 9 bits |
| 29 | `11101` | ST (forma extendida) | Registro fuente y los 8 bits bajos del desplazamiento PC-relativo de 9 bits |
| 30 | `11110` | LEA (forma extendida) | Rd y los 8 bits bajos del desplazamiento PC-relativo de 9 bits |
| 31 | `11111` | BR (forma extendida) | Máscara N/Z/P y los 8 bits bajos del desplazamiento PC-relativo de 9 bits |

En las operaciones de palabra, los desplazamientos de LDR/STR y los PC-relativos están en palabras. Se multiplican por dos al calcular la dirección. Los opcodes 28, 29, 30 y 31 extienden respectivamente LD, ST, LEA y BR hasta el rango original de −256 a +255 palabras. La forma extendida usa los mismos ocho bits de desplazamiento bajos y reconstruye el bit 8 como el inverso del bit 7. En ensamblador se escribe el mismo mnemónico para cada forma.

LDBL y LDBH colocan el byte leído en la mitad seleccionada de Rd y preservan la otra mitad. STBL y STBH escriben la mitad seleccionada del registro en la dirección efectiva. SEXT8 permite interpretar como entero con signo un byte previamente cargado.

Los pares anchos se seleccionan indicando R0, R2, R4 o R6. El registro indicado guarda la mitad baja y el siguiente la alta. En DIVW/DIVUW el par destino recibe cociente y resto en ese orden. La división con signo trunca hacia cero. Dividir por cero o producir un cociente fuera del rango de 16 bits causa una excepción. Las operaciones anchas leen los operandos antes de escribir sus resultados, por lo que pueden reutilizar el par fuente como destino.

Los desplazamientos aceptan inmediatos de 0–15 o un registro con la cantidad completa sin signo. Las variantes anchas permiten cualquier cantidad mediante registro. El simulador actualiza N/Z/P a partir del resultado de cada operación de registro (del cociente en DIVW/DIVUW). ADD/ADC dejan el acarreo, SUB/SBC dejan C=1 cuando no hay préstamo. Un desplazamiento de cantidad positiva deja en C el último bit expulsado. Los desplazamientos de cantidad cero preservan C. Lógica, cargas y otras operaciones preservan C. El simulador ofrece C a ADC/SBC y las ramas consultan N/Z/P.

GETC, OUT, PUTS, IN, PUTSP y HALT usan los servicios de consola x20–x25. TRAP x26 imprime una cadena de bytes. Otros vectores pueden saltar a un manejador cuya dirección esté guardada en la tabla de vectores. El núcleo inicia en modo usuario y funciona sin interrupciones. Cada TRAP cuenta como una instrucción invitada. El modo `--count-os` también ejecuta y cuenta los pasos de sus manejadores de consola.

### Revisión Lab 3c v2

Elegí `--target lab3c-v2` en el ensamblador, el simulador y el conversor para activar estas dos instrucciones. La revisión mantiene palabras de 16 bits y opcodes principales de 5 bits. Usa combinaciones antes reservadas en los campos de los opcodes 4 y 8. El encabezado de origen sigue ocupando dos bytes y el programa que carga el binario selecciona la revisión explícitamente.

| Opcode decimal | Opcode binario (5 bits) | Operación | Formato en los 11 bits restantes |
|---:|:---:|---|---|
| 4 | `00100` | LDRX | `01 ddd bbb iii`. Rd en bits 8:6, base en 5:3 e índice en 2:0 |
| 8 | `01000` | STR.POST | `01 sss bbb 001`. Registro fuente en bits 8:6 y base en 5:3 |

- `LDRX Rd, Rbase, Ríndice` lee una palabra en la dirección `Rbase + 2 × Ríndice` reducida a 16 bits. Actualiza N/Z/P a partir de la palabra cargada y conserva C.
- `STR.POST Rs, Rbase` guarda la palabra de Rs en la dirección original de Rbase y luego suma dos bytes a Rbase. Actualiza N/Z/P y C como `ADD Rbase, Rbase, #2`. Si Rs y Rbase son el mismo registro, guarda su valor anterior al incremento.

## Formato de archivo y enlace

Los primeros dos bytes son el origen big-endian. El resto es una imagen contigua de memoria. En `--target lc3` el origen identifica palabras y el contenido usa la codificación LC-3 de 4 bits de opcode. El ensamblador de dos pasadas admite `.ORIG`, `.FILL`, `.BLKW`, `.STRINGZ`, `.END`, `.EXTERNAL módulo-etiqueta` y, en la ISA nueva, `.BYTE`, `.ASCIZ` y `.ALIGN`. Las instrucciones y datos de palabra se alinean con un byte cero cuando corresponde. Cada archivo tiene un espacio local de etiquetas. Las dependencias se resuelven transitivamente y el orden de `-I` permite sustituir módulos. Se aceptan nombres lógicos sin prefijo de grupo cuando el sufijo identifica un solo archivo.

## Optimización y validación

El port base cambia aritmética de punteros, índices y pila para direccionamiento por byte. El port optimizado reutiliza las mismas entradas y algoritmos de la calculadora y usa primitivas genéricas en sus operaciones internas. Taylor, Chebyshev–Padé, Newton, CORDIC, Booth y la exponencial siguen en ensamblador. Las tablas, formatos Q y reglas de redondeo heredadas permiten verificar igualdad bit a bit contra LC-3. La conversión de texto usa divisiones y productos nativos, con una corrección para reproducir el truncamiento original de cada sumando fraccionario. Las cadenas de solo lectura del menú se empaquetan por byte.

Las métricas de rendimiento son instrucciones invitadas y uso de memoria. La razón de instrucciones no equivale a un factor de velocidad en ciclos, porque el simulador funcional no asigna latencias de hardware. La comparación matemática conserva y deja visibles las diferencias originales, entre ellas el error de una unidad en la multiplicación shift-and-add del caso completo y el resultado fuera de rango representable del caso corto de Booth.
