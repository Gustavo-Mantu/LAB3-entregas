
# MT-ISA · Lab 3c · Grupo 9

Ensamblador, simulador funcional y benchmark optimizado de **MT-ISA v3**, la ISA derivada de LC-3 que desarrolló el Grupo 9. El paquete incluye **Lab 3c v2**, la versión entregada originalmente. El benchmark original de la calculadora fue desarrollado e integrado por el Grupo 27 con aportes de otros grupos. Se requiere Python 3.10 o superior. El proyecto usa la biblioteca estándar.

## Ejecutar

Desde esta carpeta:

```sh
python -m unittest -v
python benchmark.py
python benchmark.py --short --out-dir build/short
```

El bloque completo ejecuta 23 casos y el corto ejecuta tres. El benchmark ensambla y ejecuta cinco variantes con las mismas entradas (LC-3 original, Lab 3c base, Lab 3c optimizada, Lab 3c v2 y MT-ISA v3), compara las dos palabras de resultado de cada operación y la consola completa, y mide las instrucciones ejecutadas por rutina. Escribe los binarios, sus mapas de símbolos, el texto de consola, `metrics.json` y `REPORT.md` en el directorio indicado. El informe también mide bytes de imagen, bytes de datos distintos y tráfico de datos. La precisión de cada caso se compara con una referencia matemática a partir de los operandos codificados, en unidades del bit menos significativo (LSB) del formato de salida.

Usá `--target lab3c-v3` para ensamblar y ejecutar el benchmark en MT-ISA v3.

```sh
python assembler.py ported/main_grupo27.asm --target lab3c-v3 -I optimized_v3 -I optimized_v2 -I optimized -I ported -o calculadora_v3.bin
python simulator.py calculadora_v3.bin --target lab3c-v3 --metrics metricas.json
```

Para volver a ensamblar la versión entregada, usá `--target lab3c-v2` con sus módulos de `optimized_v2/`, `optimized/` y `ported/`.

```sh
python assembler.py ported/main_grupo27.asm --target lab3c-v2 -I optimized_v2 -I optimized -I ported -o calculadora_v2.bin
python simulator.py calculadora_v2.bin --target lab3c-v2 --metrics metricas_v2.json
```

El ensamblador y el simulador admiten `--target lc3` para ensamblar y ejecutar `original/main_grupo27.asm`. El simulador acepta `--input-file`, `--interactive` y `--max-steps`. Para usar el menú interactivo hay que cambiar el punto de entrada para pasar R0=0 y ensamblar de nuevo. Los archivos en `original/` son los adjuntos del benchmark. `python port.py` regenera `ported/` y el menú optimizado. Los módulos de `optimized_v3/` tienen prioridad al enlazar para MT-ISA v3.

## Conteo de rutinas de TRAP

Usá `--count-os` para ejecutar los manejadores de consola como instrucciones de la ISA simulada. El simulador ensambla sus rutinas en el primer uso de cada ISA y las carga en `x0800`. El modelo supone una pantalla siempre lista y conserva las banderas del programa al volver del servicio. `GETC` e `IN` dejan N/Z/P según el carácter recibido.

```sh
python simulator.py build/complete/v2.bin --target lab3c-v2 --count-os --metrics metricas_v2_con_so.json
python simulator.py build/complete/v3.bin --target lab3c-v3 --count-os --metrics metricas_v3_con_so.json
```

En este modo, `instructions` es el total, `program_instructions` incluye las llamadas `TRAP` del programa y `os_instructions` contiene los pasos ejecutados dentro de los manejadores incluidos. `os_instructions_by_trap` desglosa estos pasos por vector. El tráfico de datos incluye los accesos de esas rutinas. `image_bytes` mide el binario de entrada. Si la imagen se superpone con el área de las rutinas, sus vectores o los puertos de consola, el simulador informa el conflicto.

`benchmark.py` usa el modo predeterminado. En ese modo, el simulador resuelve los servicios estándar directamente en Python y cuenta las instrucciones del programa, incluidas las llamadas `TRAP`. Las mediciones de referencia del benchmark completo usaron `--count-os`.

| Variante | Programa | Dentro de rutinas `TRAP` | Total |
|---|---:|---:|---:|
| LC-3 original | 357.505 | 8.923 | 366.428 |
| Lab 3c v2 · Entrega original | 11.567 | 9.000 | 20.567 |
| Prototipo de v3 · bucles de `PUTS` y `PUTSB` | 11.567 | 7.459 | 19.026 |
| Prototipo de v3 · postincremento y `DBP` | 11.507 | 5.918 | 17.425 |
| MT-ISA v3 | 10.463 | 5.652 | **16.115** |

Las cargas con postincremento adelantan el puntero como parte de la lectura. Las transferencias de dos registros compactan el prólogo y el epílogo de `OUTVAL`, `PUTS` y `PUTSB`. Con ambas mejoras, `PUTS` ejecuta 1.587 pasos internos y `PUTSB`, 3.911. Las fusiones de saltos, la multiplicación con ajuste de la mitad alta y los bucles con `DBP` reducen el conteo del programa. El benchmark completo conserva los 23 resultados y la salida de consola.

## Conversor entre ensamblador y binario

`converter.py` reúne las dos conversiones. Estos comandos ensamblan, desensamblan y vuelven a ensamblar la calculadora optimizada.

```sh
python converter.py ensamblar ported/main_grupo27.asm --target lab3c-v3 -I optimized_v3 -I optimized_v2 -I optimized -I ported -o calculadora_v3.bin --map calculadora_v3.json
python converter.py desensamblar calculadora_v3.bin -o calculadora_desensamblada.asm --map calculadora_v3.json
python converter.py ensamblar calculadora_desensamblada.asm --target lab3c-v3 -o calculadora_rearmada.bin
```

El ensamblador y el conversor guardan automáticamente `nombre.map.json` junto a `nombre.bin`. El benchmark genera un mapa por variante. El JSON identifica la ISA, el origen y el SHA-256 del binario, y conserva las direcciones de instrucción, los símbolos y los rangos de los módulos. Los metadatos incluyen bloques con dirección inicial, tamaño, bytes originales, tipo de contenido, directiva u operación, argumentos, etiqueta, archivo y línea. Las entradas de rutina verificables se reconocen mediante referencias del enlazador y llamadas `JSR` simbólicas.

Con el mapa, el ASM conserva etiquetas y directivas para cadenas, reservas, constantes y tablas. Las etiquetas locales que se repiten entre módulos se califican con el nombre de su módulo en el archivo enlazado. Las instrucciones conservan los desplazamientos originales. Las series contiguas de `.FILL` bajo una etiqueta se muestran como tablas de palabras. Una escritura observada permite identificar una palabra de datos como variable durante esa ejecución. El ensamblador no puede deducir el significado de todas las palabras declaradas con `.FILL`.

El convertidor y la interfaz buscan el mapa junto al binario y comprueban su huella. Si la ruta es distinta, el conversor permite indicar `--map`. Al trabajar en la interfaz con un binario sin mapa, **Completo** solo desensambla palabras originales cuyo fetch coincida con lo observado durante la ejecución. Las demás se marcan como contenido desconocido y se conservan con `.FILL` o `.BYTE`. Un mapa previo que solo incluya direcciones de instrucciones sigue siendo compatible.

El destino predeterminado del conversor es `lab3c`. Usá `--target lc3` para la LC-3 de 4 bits, `--target lab3c-v2` para la versión entregada o `--target lab3c-v3` para MT-ISA v3. Al desensamblar con mapa se toma la ISA indicada por ese mapa. El encabezado de origen ocupa dos bytes en orden big-endian.

## Demostración gráfica

Desde la carpeta descomprimida, abrí una terminal y ejecutá:

```sh
python demo_gui.py --count-os
```

En Windows también podés usar `py demo_gui.py --count-os` o abrir la interfaz con el lanzador `.cmd` del paquete. La ventana de escritorio requiere Python con Tkinter. Al iniciar se carga el benchmark completo de MT-ISA v3 y el simulador queda pausado en el origen del programa. Para ver la versión entregada en la misma ventana, elegí `lab3c-v2` en el selector y ejecutá el benchmark desde el origen.

La pestaña **Registros y memoria** muestra el **PC**, las **banderas** y la **próxima instrucción**. **Ver assembly** ocupa toda la altura del panel izquierdo debajo de las métricas. **Registros** y **Memoria** se agrupan en la parte inferior.

- **Tamaño de métricas** empieza al 200 %. Usá los botones `+` y `-` para ajustar las cuatro tarjetas entre 100 % y 200 %. Si el ancho resulta insuficiente, se organizan en dos filas.
- **Temas**, junto a **Tamaño de métricas**, permite elegir **Oscuro**, **Claro**, **Alto contraste**, **El mas GRANDE**, **Medieval**, **NEON** o **Wasteland**. El simulador abre en **Oscuro** la primera vez. Guarda el último tema elegido y aplica los cambios al instante durante la sesión.
- **Contar rutinas TRAP (reinicia)** activa el conteo de los manejadores de consola y reinicia el binario cargado. La tarjeta de instrucciones muestra el total. El desglose entre **Programa** y **SO** aparece debajo del mnemónico y comparte el zoom de **Registros** con los demás indicadores. También podés iniciar con este modo activado mediante `python demo_gui.py --count-os`.
- **Detalle de instrucciones** aparece en el panel izquierdo, debajo del estado del procesador. Seleccioná una familia para ver sus mnemónicos o **Llamadas TRAP** para ver el detalle de servicios. **Mostrar resumen** despliega los contadores y `+` y `-` ajustan el zoom entre 100 % y 200 %. En ese mismo panel podés volver a **Registros y memoria**.
- **Registros** empieza al 200 %. Usá los botones `+` y `-` junto al título para ajustar entre 100 % y 200 % el tamaño de R0–R7, el PC, las banderas y la próxima instrucción.
- **Memoria** muestra ocho filas por página al 125 %. Usá **Ant.** y **Sig.** para recorrerlas de a ocho, **Ir** para buscar una dirección o **Seguir PC** para abrir la página que contiene el contador de programa.
- **Paso** ejecuta una instrucción. Observá cómo cambian el PC, los registros R0–R7 y las condiciones N/Z/P y C. La vista muestra la palabra, el opcode binario y el mnemónico de la próxima instrucción según la ISA del binario cargado.
- **Ver assembly** se abre automáticamente al llegar a `HALT`. La vista inicial es **Traza cronológica**, con **Assembly** y **Operación** visibles. El menú **Columnas** permite mostrar u ocultar cada columna. El zoom inicial es 150 %. Arrastrá el borde derecho de cualquier encabezado para ajustar el ancho de esa columna. Usá **Buscar** con una dirección (por ejemplo, `x3000`), etiqueta o mnemónico, y presioná Entrar. La tabla muestra el rango actual y el total de filas o eventos. Usá **Inicio lista**, **Anterior**, **Siguiente**, **Fin lista** o ingresá un número en **Ir a página**. La barra vertical recorre la página visible. **Ver todo** limpia la búsqueda y el filtro por operación y vuelve a incluir el SO. El filtro por operación y **Mostrar SO** también se aplican a las exportaciones de análisis.
- **Completo** combina el mapa del binario y las frecuencias observadas. **Guardar Assembly** exporta el binario completo como `.asm` reensamblable, independientemente de los filtros. Los manejadores de consola cargados aparte pueden aparecer en la vista y quedan fuera del archivo que reproduce la imagen cargada.
- **Ejecutado** agrupa por dirección y palabra obtenida durante el fetch. Si una dirección ejecutó distintas palabras por modificación del código, se muestra una fila por cada variante. **Guardar informe** exporta el listado filtrado como informe `.txt`.
- **Traza cronológica** muestra cada fetch en orden, con su número de secuencia original. Por ejemplo, el benchmark LC-3 con SO muestra 226.198 eventos al filtrar por **Seno Taylor**, distribuidos en 1.885 páginas de hasta 120 filas. Al seleccionar **Ver todo**, se pueden recorrer los 366.428 eventos de la ejecución. **Guardar traza** exporta el informe `.txt` con repeticiones. Los contadores muestran el total ejecutado y las direcciones únicas bajo los filtros de operación y SO.

- **Ejecutar** avanza en lotes y actualiza la memoria, la salida y los contadores. Usá **Pausar** para inspeccionar un estado intermedio y **Reiniciar** para volver al origen.
- El selector carga desde el origen la variante `lc3` (LC-3 original), `lab3c` (Lab 3c optimizada), `lab3c-v2` (versión entregada) o `lab3c-v3` (MT-ISA v3). Con un binario propio, el selector indica el formato que se usará en la próxima carga.
- Para abrir una imagen concreta, indicá su ruta con `python demo_gui.py build/short/v3.bin --target lab3c-v3`. Para la versión entregada usá `python demo_gui.py build/short/v2.bin --target lab3c-v2`. Si el binario lee caracteres con GETC o IN, podés pasar un archivo de texto con `--input-file entrada.txt`.

Para medir y generar informes comparativos, ejecutá `python benchmark.py` en la terminal. La ventana reutiliza el mismo núcleo funcional.

## Traza y atribución del benchmark

La traza guarda registros binarios compactos en un archivo temporal y los decodifica al consultar o exportar. En memoria conserva los agregados de frecuencia y una pila acotada de llamadas. Cada nueva carga o reinicio comienza una traza nueva. Al activar **Contar rutinas TRAP**, se incluyen los fetches reales de los manejadores de consola. En modo directo se registra la instrucción `TRAP` del programa y el servicio ejecutado en Python no agrega fetches.

Para el benchmark, la traza consulta el nodo seleccionado por el controlador y lo contrasta con los símbolos de las 23 operaciones. Las llamadas al formateador, rutinas auxiliares y servicios de consola heredan la operación activa hasta que el controlador vuelve al cambio de nodo. Las instrucciones de menú fuera de ese intervalo quedan sin operación. Los nombres de subrutinas proceden de símbolos verificados en llamadas observadas. Los manejadores internos se identifican por vector.

La terminal también permite guardar la traza completa:

```sh
python simulator.py build/complete/v3.bin --target lab3c-v3 --count-os --trace traza_v3.txt
```

Validación reproducible:

```sh
python -m unittest -v
python benchmark.py
python benchmark.py --short --out-dir build/short
```

Las pruebas cubren `NOP` y datos cero, directivas mixtas y etiquetas, binarios externos, exportaciones, bucles, llamadas, reinicio, atribución de las 23 operaciones, conteo de SO y reensamblado byte por byte de las cuatro imágenes disponibles en la interfaz.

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

### Instrucciones adicionales por versión

`LDRX` y `STR.POST` se incorporaron en Lab 3c v2 y también están disponibles en MT-ISA v3. Las demás instrucciones de esta tabla requieren `--target lab3c-v3`. Ambas versiones usan subformatos de los opcodes principales de cinco bits.

| Opcode decimal | Opcode binario (5 bits) | Operación | Formato en los 11 bits restantes |
|---:|:---:|---|---|
| 4 | `00100` | LDRX | `01 ddd bbb iii`. Rd en bits 8:6, base en 5:3 e índice en 2:0 |
| 8 | `01000` | STR.POST | `01 sss bbb 001`. Registro fuente en bits 8:6 y base en 5:3 |
| 8 | `01000` | BRRZP, BRRN, BRRNZ, BRRZ | `1 cc rrr ddddd`. Selector `00`, `01`, `10` o `11` en ese orden. Desplazamiento de 5 bits con signo |
| 9 | `01001` | LD2, ST2 | `m rrr dd 0 dddd`. Modo `0` para carga y `1` para escritura. Desplazamiento de 6 bits con signo |
| 15 | `01111` | BTZ, BTNZ | `1 c rrr bb dddd`. Modo `0` para cero y `1` para distinto de cero. Número de bit `bb` y desplazamiento de 4 bits con signo |
| 19 | `10011` | DBP | `rrr d 11 ddddd`. Registro en bits 10:8. El bit 5 del desplazamiento está en el bit 7 de la instrucción y los cinco restantes, en bits 4:0 |
| 20 | `10100` | MULUHIADD | `pp mmm bbb 001`. Par destino, registro multiplicador y registro con el ajuste de la mitad alta |
| 27 | `11011` | LDR.POST | `ddd bbb 000 11`. Rd en bits 10:8, base en 7:5, modo `000` en 4:2 y selector `11` en 1:0 |
| 27 | `11011` | LDBL.POST | `ddd bbb 001 11`. Rd en bits 10:8, base en 7:5, modo `001` en 4:2 y selector `11` en 1:0 |

- `LDRX Rd, Rbase, Ríndice` lee una palabra en la dirección `Rbase + 2 × Ríndice` reducida a 16 bits. Actualiza N/Z/P a partir de la palabra cargada y conserva C.
- `STR.POST Rs, Rbase` guarda la palabra de Rs en la dirección original de Rbase y luego suma dos bytes a Rbase. Actualiza N/Z/P y C como `ADD Rbase, Rbase, #2`. Si Rs y Rbase son el mismo registro, guarda su valor anterior al incremento.
- `LDR.POST Rd, Rbase` carga una palabra de la dirección original de Rbase y luego suma dos bytes a Rbase. `LDBL.POST Rd, Rbase` carga un byte en los ocho bits bajos de Rd, conserva los ocho altos y suma un byte a Rbase. Ambas requieren registros distintos para Rd y Rbase. Actualizan N/Z/P según el valor final de Rd y conservan C.
- `DBP Rn, etiqueta` decrementa Rn en 16 bits, actualiza N/Z/P y C como `ADD Rn, Rn, #-1` y salta si el resultado es positivo. El desplazamiento tiene seis bits con signo, de −32 a +31 palabras respecto del PC siguiente.
- `BRRZP`, `BRRN`, `BRRNZ` y `BRRZ` reciben un registro y un destino. Actualizan N/Z/P a partir del registro, dejan C en cero y saltan según el selector indicado por el mnemónico. El desplazamiento va de −16 a +15 palabras respecto del PC siguiente.
- `BTZ Rn, #bit, etiqueta` y `BTNZ Rn, #bit, etiqueta` consultan un bit del 0 al 3 y actualizan N/Z/P según el resultado. Preservan el registro y C. El desplazamiento va de −8 a +7 palabras respecto del PC siguiente.
- `LD2 Rn, etiqueta` y `ST2 Rn, etiqueta` transfieren dos palabras consecutivas entre memoria y Rn/Rn+1. Admiten R0 a R6 como primer registro y desplazamientos de −32 a +31 palabras respecto del PC siguiente. `LD2` actualiza N/Z/P según la segunda palabra y conserva C. `ST2` conserva las banderas.
- `MULUHIADD Rpar, Rm, Rb` multiplica la mitad baja del par por Rm, ambos sin signo. Guarda la mitad baja del producto en el primer registro y suma Rb a la mitad alta. Lee los operandos antes de escribir el par y actualiza las banderas según la suma final.

## Formato de archivo y enlace

Los primeros dos bytes son el origen big-endian. El resto es una imagen contigua de memoria. En `--target lc3` el origen identifica palabras y el contenido usa la codificación LC-3 de 4 bits de opcode. El ensamblador de dos pasadas admite `.ORIG`, `.FILL`, `.BLKW`, `.STRINGZ`, `.END`, `.EXTERNAL módulo-etiqueta` y, en la ISA nueva, `.BYTE`, `.ASCIZ` y `.ALIGN`. Las instrucciones y datos de palabra se alinean con un byte cero cuando corresponde. Cada archivo tiene un espacio local de etiquetas. Las dependencias se resuelven transitivamente y el orden de `-I` permite sustituir módulos. Se aceptan nombres lógicos sin prefijo de grupo cuando el sufijo identifica un solo archivo.

## Optimización y validación

El port base cambia aritmética de punteros, índices y pila para direccionamiento por byte. El port optimizado reutiliza las mismas entradas y algoritmos de la calculadora y usa primitivas genéricas en sus operaciones internas. Taylor, Chebyshev–Padé, Newton, CORDIC, Booth y la exponencial siguen en ensamblador. Las tablas, formatos Q y reglas de redondeo heredadas permiten verificar igualdad bit a bit contra LC-3. La conversión de texto usa divisiones y productos nativos, con una corrección para reproducir el truncamiento original de cada sumando fraccionario. Las cadenas de solo lectura del menú se empaquetan por byte.

Las métricas de rendimiento son instrucciones invitadas y uso de memoria. La razón de instrucciones no equivale a un factor de velocidad en ciclos, porque el simulador funcional no asigna latencias de hardware. La comparación matemática conserva y deja visibles las diferencias originales, entre ellas el error de una unidad en la multiplicación shift-and-add del caso completo y el resultado fuera de rango representable del caso corto de Booth.
