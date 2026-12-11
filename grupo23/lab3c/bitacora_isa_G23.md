# Bitácora de Investigación - Grupo 23 (Lab 3c: diseño de la ISA y simulador funcional)

> **Nota sobre los horarios.** Las primeras sesiones se registraron en `bitacora_3c.md`, sin los horarios
> completos. Los horarios de esta versión se completaron después, a partir de las fechas de los commits.

## Sesión 1
- *Fecha y hora:* 14/11/2026 - 15:30 hs a 20 hs
- *Objetivo del día:* Medir el benchmark en la LC-3 original, identificar dónde se gastan las instrucciones y armar la base de la ISA nueva (ensamblador y simulador funcional).
- *Actividades realizadas:*
  - Lectura de la consigna del Lab 3c y de las indicaciones del Ing. Carballo en el grupo de la materia (entrega el 27/11, repositorio propio mientras se desarrolla, la ISA debe mejorar la ejecución del benchmark de todas las subrutinas).
  - Descarga del benchmark completo desde el simulador del Grupo 8 (main del Grupo 27 en modo automático, 23 operaciones, 38 módulos).
  - Medición en el simulador web: 134 536 instrucciones y 8035 palabras (x3000–x4F62).
  - Desarrollo de un simulador LC-3 de referencia en Python (`lc3_ref/lc3_ref.py`) con enlazador `.EXTERNAL` y perfilado. Reproduce exactamente las métricas y la salida del simulador web.
  - Perfil del benchmark por módulo, por lazo y por patrón de instrucciones (`benchmark_lc3/perfil_lc3.md`).
  - Análisis dinámico de punteros (`lc3_ref/rastrear_punteros.py`) para saber qué instrucciones cambian al pasar a direccionamiento por byte: 74 sitios en 10 módulos.
  - Especificación de la ISA G23 v0.1 (`isa_g23/ESPECIFICACION_ISA.md`), ensamblador, simulador funcional, sistema operativo mínimo y prueba básica de las instrucciones nuevas.
  - Porte automático del benchmark a la ISA G23 (`isa_g23/portar.py`): salida idéntica a la LC-3 con 134 607 instrucciones y 16 078 bytes.
- *Observaciones y hallazgos:*
  - Cuatro módulos concentran el 75 % de las instrucciones: seno por Taylor del Grupo 21 (36,8 %, multiplica y divide por sumas y restas sucesivas), `todec` (17,6 %), `sumover` (15,9 %, suma de 32 bits por software) y `circlsh` (4,7 %), estos tres del Grupo 27.
  - Patrones frecuentes: contador de lazo `ADD r,r,#-1` + `BR` (11,2 %), `ADD r,r,#0` solo para fijar las banderas (9,3 %), corrimientos con `ADD r,r,r` (6,1 %) y resguardo de registros con `ST`/`LD` (5,3 %).
  - El contador del simulador web cuenta un TRAP como una instrucción y no cuenta el código del sistema operativo.
  - Con opcode de 5 bits quedan 11 bits por instrucción: `LD`, `ST`, `LEA` y `BR` necesitan desplazamientos de 9 bits (hay accesos a ±256 palabras), por eso ocupan dos códigos y conservan el formato de la LC-3.
- *Dificultades u obstáculos:*
  
  - El Grupo 11 usa una subrutina llamada `ASR`, que en nuestra ISA es un mnemónico: se ajustó el ensamblador para reconocerlo como etiqueta.
  - Queda pendiente saber si se pueden cambiar los algoritmos de otros grupos (por ejemplo, multiplicación por sumas sucesivas por una instrucción `MUL`). Se consultó a la tutora.
- *Plan para la siguiente sesión:* Usar las instrucciones nuevas  en los módulos más costosos y medir la mejora; definir `MUL`/`DIV` según la respuesta de la tutora.

## Sesión 2
- *Fecha y hora:* 14/11/2026 - 20:45 hs a 23:45 hs
- *Objetivo del día:* Aplicar las instrucciones nuevas a las subrutinas del Grupo 27 que más instrucciones consumen, sin cambiar sus algoritmos.
- *Actividades realizadas:*
  - Reescritura de `SUMOVER` con `ADD` + `ADC`, de `CIRCLSH` con `RLC`, `DBP` y `PUSH`/`POP`, y de la parte decimal de `TODEC` con los valores en registros y suma de 32 bits con `ADD`/`ADC`.
  - Prueba diferencial (`isa_g23/pruebas/diferencial.py`): cada subrutina se ejecuta con las mismas entradas en la LC-3 original y en la ISA G23, y se comparan los resultados (1223 casos).
  - Búsqueda estática de aritmética de punteros en código que el benchmark no ejecuta (`lc3_ref/buscar_punteros_estatico.py`): 13 sitios más, revisados a mano y agregados al porte (`benchmark_lc3/sitios_manuales.json`).
  - Script `construir.py` que regenera, ensambla, ejecuta y verifica todo el benchmark desde las fuentes LC-3.
- *Observaciones y hallazgos:*
  - El benchmark pasó de 134 536 a 100 574 instrucciones (−25,2 %) y de 16 070 a 15 924 bytes, con la misma salida.
  - `SUMOVER` bajó de 39 a 5 instrucciones por llamada; la rotación de `CIRCLSH`, de 13 a 4 instrucciones por bit.
- *Dificultades u obstáculos:*
  - La prueba diferencial de `TODEC` produjo una excepción por escritura en dirección impar: los formatos con signo `+` y con ceros a la derecha avanzaban el cursor de a 1. Esos caminos no se ejecutan en el benchmark, por eso el análisis dinámico no los había detectado. Se resolvió con la búsqueda estática, que encontró además sitios en `g22_Tabla_SIN_y_COS` y `g27_getline`.
  - Hay un falso positivo de la búsqueda estática en `g11_CORDICLog` (línea 74): es la negación de un valor de la tabla, no un puntero. Se descartó al revisarlo.
  - Optimización de mirilla en el ensamblador (opción `-O`, `isa_g23/optimizador.py`): fusiona `ADD Rx,Rx,#-1` + `BRp` en `DBP` y `ADD Rx,Rx,#0` + `BR` en `BRR`. Para `BRR` se agregó un análisis de banderas vivas, porque `BRR` no modifica N/Z/P y no se puede usar si alguna instrucción posterior lee esas banderas. Resultado: 127 `BRR` y 40 `DBP`; el benchmark bajó a 89 948 instrucciones (−33,1 % respecto de la LC-3) y 15 590 bytes, con la misma salida.
- *Plan para la siguiente sesión:* El seno por Taylor del Grupo 21 ya es el 48,7 % del total y lo que queda de `TODEC` es la extracción de dígitos por restas sucesivas: las dos cosas dependen de poder usar `MUL`/`DIV`. Definirlo cuando responda la tutora.

## Sesión 3
- *Fecha y hora:* 15/11/2026 - 8:30 hs a 10 hs
- *Objetivo del día:* Verificar que la calculadora funcione en la ISA G23 también en modo interactivo (menú por teclado), que el benchmark automático no recorre.
- *Actividades realizadas:*
  - Programa de entrada en modo interactivo y guiones de teclado que recorren las 23 funciones del menú con valores normales y bordes (`isa_g23/pruebas/interactivo/`).
  - Comparación de la consola completa entre la LC-3 original y la ISA G23 para cada guion (`isa_g23/pruebas/interactivo.py`).
  - Rastreo dinámico de punteros también en modo interactivo; revisión manual de los casos especiales.
- *Observaciones y hallazgos:*
  - Con el porte anterior el modo interactivo fallaba enseguida (lectura de palabra en dirección impar): la lectura de números (`g27_fromdec`, `g27_fromhex`), el buffer de entrada (`g27_getline`), el filtro de teclas y tres lugares del menú tenían aritmética de punteros que el modo automático no ejecuta.
  - Después de la corrección, los 5 guiones dan exactamente la misma salida que en la LC-3, con entre 15 % y 37 % menos instrucciones.
- *Dificultades u obstáculos:*
  - En `g27_getline` el rastreo clasificó una comparación (`cursor - (fin - 1)`) como "puntero + índice". Al revisarla a mano se vio que no debía pasar a `ADDX`, y que la constante del fin del buffer pasa de `#2` a `#3` (en bytes el último lugar útil es fin − 2), no a `#4`. Se agregaron dos tipos al porte: reemplazo manual y "sin cambio".
- *Plan para la siguiente sesión:* Reescribir nuestro módulo `SQRT_NR` con las instrucciones nuevas y aplicar corrimientos en Booth (G18), EXP (G6), SQRT Newton (G9) y LOG CORDIC (G11).

## Sesión 4
- *Fecha y hora:* 15/11/2026 - 10 hs a 12:15 hs
- *Objetivo del día:* Usar los corrimientos y las demás instrucciones nuevas en los módulos que siguen en costo, sin cambiar algoritmos.
- *Actividades realizadas:*
  - Perfil por etiqueta en el simulador (`--etiquetas`), para ubicar los lazos más costosos dentro de cada módulo.
  - Reescritura de `SQRT_NR` (nuestro), de `SHR1`/`ASR1` del Booth (G18), de `SQ9_MULQ` del SQRT Newton (G9) y de `ASR` del LOG CORDIC (G11).
  - Ampliación de la prueba diferencial a las 7 subrutinas reescritas (3401 casos), comparando también los registros que deben conservarse.
- *Observaciones y hallazgos:*
  - El benchmark bajó a 84 084 instrucciones (−37,5 % respecto de la LC-3) y 15 492 bytes, con la misma salida en modo automático e interactivo.
  - Los corrimientos de 1 bit a la derecha costaban un lazo de 16 vueltas en la LC-3 (unas 100 instrucciones): el Booth bajó de 5468 a 771 instrucciones.
  - Se dejó para más adelante `REDONDEA` del EXP (G6): trabaja con un número de 45 bits guardado en palabras de 15 bits y la ganancia (unas 2000 instrucciones) no justifica el riesgo por ahora.
- *Dificultades u obstáculos:*
  - `BRR` solo alcanza ±16 instrucciones: en `SQRT_NR` la salida de error quedaba lejos. Se resolvió poniendo la salida de error al principio, que además ahorra una instrucción en el caso normal.
  - El arnés de la prueba diferencial usaba R5 para llamar a la subrutina, pero `ASR` del G11 recibe un dato en R5: se cambió a R7.
- *Plan para la siguiente sesión:* Definir `MUL`/`DIV` con la respuesta de la tutora (el seno por Taylor del G21 es ahora el 52 % del total).

## Sesión 5
- *Fecha y hora:* 15/11/2026 - 12:45 hs a 13:45 hs
- *Objetivo del día:* Armar una batería de pruebas automáticas que verifique cada instrucción de la ISA contra la especificación.
- *Actividades realizadas:*
  - `isa_g23/pruebas/test_isa.py`: 65 pruebas de aritmética, lógica, corrimientos, memoria por palabra y por byte, saltos, subrutinas, pila, `TRAP`, codificación de cada instrucción y ensamblador.
  - Puntos de parada en el simulador: las pruebas se detienen justo antes del `HALT` para leer los registros y las banderas del programa.
  - La batería se agregó a `construir.py`.
- *Observaciones y hallazgos:*
  - Las pruebas encontraron dos errores, ya corregidos:
    1. En el sistema operativo, `HALT` detenía el reloj sin restaurar R0 y R1 del usuario. El SO del simulador web lo hace con `STI`, que nuestra ISA eliminó. Se resolvió escribiendo en MCR solo con R6, que en modo supervisor está libre: con R6 = 2, `STR R6,R6,#-2` escribe 2 (bit 15 = 0) en la dirección 2 − 4 = xFFFE.
    2. En el ensamblador, una línea con solo `NOP` se tomaba como etiqueta (por la regla que permite usar mnemónicos nuevos como `ASR` como nombre de etiqueta en el código LC-3). Se excluyeron las instrucciones sin operandos.
- *Dificultades u obstáculos:* Al principio las banderas leídas después del `HALT` eran las del sistema operativo y no las del programa; se resolvió con los puntos de parada.
- *Plan para la siguiente sesión:* Completar la especificación con la tabla de codificación bit a bit y agregar al simulador un desensamblador y un modo de depuración paso a paso.

## Sesión 6
- *Fecha y hora:* 15/11/2026 - 13:45 hs a 15:40 hs
- *Objetivo del día:* Cerrar la especificación de la ISA y agregar herramientas de depuración al simulador.
- *Actividades realizadas:*
  - Especificación v0.2 (`isa_g23/ESPECIFICACION_ISA.md`): codificación bit a bit, semántica de cada instrucción (registros, memoria y banderas), sistema operativo, ensamblador y formato de la imagen.
  - Desensamblador (`isa.desensamblar`), y en el simulador los modos `--desensamblar`, `--traza N` y `--depurar` (paso a paso, puntos de parada por dirección o etiqueta, registros, memoria).
  - Prueba de ida y vuelta: las 65 536 palabras posibles se desensamblan y se vuelven a ensamblar.
  - Creación del repositorio privado del Lab 3c en GitHub y primera subida (15/11, 15:34): ISA G23, ensamblador, simulador, benchmark portado y esta bitácora.
- *Observaciones y hallazgos:*
  - Con el depurador se puede seguir nuestro `SQRT_NR` dentro del benchmark iteración por iteración, como en el simulador web.
  - La prueba de ida y vuelta mostró tres codificaciones sin definir en la especificación: las condiciones 110 y 111 de `BRX`, `PUSH`/`POP` con R6 en la máscara y `BRR` sin condiciones. Las dos primeras quedaron como reservadas (excepción de instrucción inválida); la tercera es una instrucción que nunca salta y el desensamblador la muestra como dato.
- *Dificultades u obstáculos:* La entrada redirigida desde PowerShell agregaba un carácter invisible (BOM) antes del primer comando del depurador; se filtró.
- *Plan para la siguiente sesión:* Incorporar `MUL`/`DIV` según la respuesta del Ing. Carballo sobre esas instrucciones y sobre modificar subrutinas de otros grupos (consultado el 15/11 a las 13:32).

## Sesión 7
- *Fecha y hora:* 16/11/2026 - 9 hs a 11:30 hs
- *Objetivo del día:* Incorporar multiplicación y división a la ISA y aplicarlas al seno por Taylor del Grupo 21, la subrutina más costosa del benchmark.
- *Actividades realizadas:*
  - Respuesta del Ing. Carballo (15/11): se pueden modificar las subrutinas de otros grupos, cambiar algoritmos y usar `MUL` y `DIV`, salvo reemplazar por completo las funciones que la consigna prohíbe hacer por hardware (raíz, potencia, exponencial, logaritmo, trigonométricas y factorial). La memoria se mide en bytes.
  - `MUL`, `MULH`, `MULHU`, `DIV`, `REM`, `DIVU` y `REMU` en los dos códigos que estaban reservados: especificación v0.3, ensamblador, simulador, desensamblador y 9 pruebas nuevas.
  - Reescritura del cálculo de términos de `CALCULAR_SENO` (G21) con estas instrucciones, conservando la serie de Taylor.
- *Observaciones y hallazgos:*
  - El seno pasó de 49 470 a 106 instrucciones en el benchmark; en la prueba diferencial (421 ángulos), de 77,9 millones a 48 191 instrucciones, con los mismos resultados.
  - El benchmark bajó a 40 360 instrucciones (−70,0 % respecto de la LC-3) y 15 218 bytes, con la misma salida en modo automático e interactivo.
  - Ahora la impresión decimal (`TODEC`) es el 38 % de lo que queda.
- *Dificultades u obstáculos:*
  - La conversión a radianes, ⌊r·12868/1800⌋, tiene un producto que no entra en 16 bits y `DIVU` divide números de 16 bits. Como 12868 = 7·1800 + 268 y 268/1800 = 67/450, se calcula como 7r + ⌊67r/450⌋, que da exactamente lo mismo.
  - La prueba diferencial del seno superaba el límite de pasos del simulador de referencia por la lentitud de la versión original: se tomó un ángulo de cada 9 más los bordes.
- *Plan para la siguiente sesión:* Reescribir la extracción de dígitos de `TODEC` con `MUL`/`DIV` y verificarla con la prueba diferencial.

## Sesión 8
- *Fecha y hora:* 16/11/2026 - 14 hs a 16:30 hs
- *Objetivo del día:* Reducir el costo de `TODEC` (impresión decimal, 38 % de lo que quedaba).
- *Actividades realizadas:*
  - Reescritura del inicio de `TODEC`: resguardo con `PUSH`/`POP`, signo y cursor en registros, y cada dígito de la parte entera con `DIVU` + `REMU`.
  - Verificación con la prueba diferencial (444 casos, los 8 formatos) y con los guiones de teclado.
- *Observaciones y hallazgos:*
  - `TODEC` pasó de 15 336 a 12 104 instrucciones y el benchmark a 37 128 (−72,4 % respecto de la LC-3) y 15 138 bytes, con la misma salida.
  - Lo que queda de `TODEC` es casi todo la extracción de los 9 dígitos decimales de un número de 32 bits; como `DIVU` divide números de 16 bits, reescribirla requiere aritmética en varios pasos para una ganancia de alrededor del 4 %.
- *Dificultades u obstáculos:*
  - La prueba diferencial falló con la entrada −32768 y formato 7: se había supuesto que la original no imprimía dígitos para x8000, pero en la LC-3 la resta x8000 − 10000 da la vuelta y el valor se comporta como 32768 sin signo (imprime "-32768"). Como `DIVU` divide sin signo, alcanzó con quitar el caso especial.
- *Plan para la siguiente sesión:* Decidir si seguir optimizando (EXP del G6, tabla del G22, dígitos decimales de `TODEC`) o no.

## Sesión 9
- *Fecha y hora:* 16/11/2026 - 17:30 hs a 21:30 hs
- *Objetivo del día:* Seguir optimizando sin riesgo de empeorar: cada cambio se verifica con todas las entradas posibles de la rutina.
- *Actividades realizadas:*
  - Nuevo método para los 9 dígitos decimales de `TODEC`: F = a·10⁶ + b·10³ + c con `MULHU`, `SUB`/`ADC` y `DIVU`, y cada grupo de 3 dígitos con `DIVU`/`REMU`. Antes de escribir el assembly se validó la aritmética con un modelo de registros de 16 bits (`isa_g23/pruebas/modelo_digitos_todec.py`) para todos los F posibles y 200 000 valores al azar.
  - Prueba exhaustiva (`isa_g23/pruebas/exhaustivo_todec.py`): un modelo del `TODEC` original validado contra la LC-3 y la versión G23 comparada con él en las 65 536 fracciones.
  - Limpieza de datos que ya no se usaban (tabla de potencias de 32 bits y variables), lo que también baja la memoria.
- *Observaciones y hallazgos:*
  - `TODEC` bajó a 7712 instrucciones; el benchmark, a 32 736 (−75,7 % respecto de la LC-3) y 15 154 bytes, con la misma salida.
- *Dificultades u obstáculos:*
  - En el primer intento del arnés exhaustivo todas las salidas venían vacías en los dos simuladores: faltaba cargar en R2 la dirección del buffer.
  - La prueba diferencial de 444 casos detectó que, al escribir los 9 dígitos y retroceder sobre los ceros finales, quedaban caracteres '0' después del fin de la cadena. No se ven al imprimir, pero la memoria no quedaba igual que con la original: ahora el retroceso borra cada cero.
- *Plan para la siguiente sesión:* Paso 2 del plan: EXP del Grupo 6 (13 % de lo que queda), con prueba exhaustiva de sus 65 536 entradas.

## Sesión 10
- *Fecha y hora:* 17/11/2026 - 8:30 hs a 10:45 hs
- *Objetivo del día:* Optimizar el EXP del Grupo 6 manteniendo resultados idénticos en todas sus entradas.
- *Actividades realizadas:*
  - Perfil por etiqueta: `REDONDEA` (división por 2ⁿ con redondeo de un número de 45 bits en tres palabras de 15 bits) consumía unas 2650 de las 4366 instrucciones del módulo.
  - Arnés de prueba exhaustiva (`isa_g23/pruebas/exhaustivo_exp.py`), validado primero con la versión sin optimizar.
  - Tres cambios, cada uno verificado antes del siguiente: `REDONDEA` con corrimientos variables hechos con multiplicaciones por potencias de 2 (x >> s = MULHU(2x, 2¹⁵⁻ˢ)); producto E·d con `MUL`/`MULHU`; búsqueda binaria del dígito en la tabla.
- *Observaciones y hallazgos:*
  - EXP pasó de 3916 a 1165 instrucciones por llamada (−70 %), con 0 diferencias en las 65 536 entradas: resultado, variables de estado y registros.
  - El benchmark bajó a 29 721 instrucciones (−77,9 % respecto de la LC-3). La memoria subió de 15 154 a 15 240 bytes por la tabla de potencias de 2 y el código nuevo: es un intercambio de 86 bytes por unas 3000 instrucciones menos.
  - Como la ISA tiene corrimientos solo con cantidad fija, la multiplicación por 2ˢ resulta una forma práctica de hacer corrimientos variables en una sola instrucción.
- *Dificultades u obstáculos:*
  - En la primera validación del arnés todas las entradas parecían distintas por R7: el simulador de referencia de la LC-3 emula `HALT` como en la 2.ª edición y pisa R7. Se compara R7 solo en la ISA G23.
  - La prueba completa tarda varios minutos (la versión original ejecuta unos 257 millones de instrucciones): se corrió aparte y en `construir.py` queda una muestra.
- *Plan para la siguiente sesión:* Paso 3: tabla SIN/COS del G22 y corrimientos variables de `CIRCLSH` (ahora con la técnica de multiplicar por 2ˢ).

## Sesión 11
- *Fecha y hora:* 17/11/2026 - 10:45 hs a 12:15 hs
- *Objetivo del día:* Bajar la memoria sin perder ninguna instrucción ganada: eliminación de código y datos muertos.
- *Actividades realizadas:*
  - Análisis de alcanzabilidad del programa enlazado (`isa_g23/buscar_muerto.py`) y revisión a mano de los candidatos: programas principales de prueba que quedaron en los módulos (G19, G21), subrutinas que el menú no llama (`LOG_BORCHARDT_Q8_7` y `CALC_LOG_BASE_Q8_7` del G14, `GUARDAR_ANGULO` del G22, `NULL_SUBRUTINE` del G27), código inalcanzable después de un salto incondicional y constantes sin uso.
  - Nueva opción `-D` del ensamblador (`isa_g23/eliminar_muerto.py`), equivalente al `--gc-sections` de un enlazador: conserva solo el código alcanzable desde la entrada y los datos que se nombran desde lo que se conserva (cálculo de punto fijo, así lo que solo usaba código muerto también se elimina). No se modifica ningún archivo fuente.
  - Prueba nueva en `test_isa.py` (78 pruebas) y modo interactivo ensamblado también con `-D`.
- *Observaciones y hallazgos:*
  - Se eliminan 13 bloques (1080 bytes): la memoria baja de 15 240 a **14 178 bytes** (−11,8 % respecto de la LC-3) y las instrucciones siguen en **29 721**, con la misma salida en el benchmark, los 5 guiones de teclado, la prueba diferencial y las exhaustivas.
  - El análisis encontró falsos candidatos: en el G21, `GUARDADO_R2..R7` y `SIGNO_CUADRANTE` no se nombran nunca, pero se acceden con desplazamientos desde `GUARDADO_R1` (`STR Rx, R3, #k`). Por eso la regla es conservadora: si alguna etiqueta de una racha de datos tiene su dirección tomada (`LEA`, `.FILL` o referencia desde otro módulo), la racha se conserva entera.
- *Dificultades u obstáculos:*
  - La primera versión de la prueba unitaria esperaba que se borrara una cadena que estaba en la misma racha que una tabla con la dirección tomada: el error era de la prueba, la herramienta hacía bien en conservarla.
- *Plan para la siguiente sesión:* Evaluar empaquetar las cadenas de texto (4494 bytes de `.STRINGZ`, 4020 del menú) a un carácter por byte; después, paso 3 del plan de instrucciones (tabla SIN/COS del G22 y `CIRCLSH`).

## Sesión 12
- *Fecha y hora:* 17/11/2026 - 13 hs a 14:45 hs
- *Objetivo del día:* Bajar la memoria empaquetando las cadenas de texto y estimar el tiempo de ejecución con un modelo de ciclos (agregados propuestos más allá de la consigna).
- *Actividades realizadas:*
  - Medición: las cadenas `.STRINGZ` ocupaban 4082 bytes de la imagen (un carácter por palabra, como en la LC-3).
  - `PUTS` del sistema operativo ahora imprime de cada palabra el byte bajo y, si no es 0, el alto: sirve para las cadenas de siempre y para las empaquetadas. Nueva directiva `.STRINGP` (dos caracteres por palabra y una palabra 0 al final) y opción `-S` del ensamblador.
  - Herramienta `isa_g23/buscar_cadenas.py`: decide qué cadenas se pueden empaquetar. Solo se empaqueta una cadena que alguna ejecución imprime con `PUTS` desde su comienzo, que ningún código del programa lee ni escribe (benchmark y 5 guiones de teclado) y cuya etiqueta solo se usa en `LEA` o `.FILL`.
  - Tres pruebas nuevas en `test_isa.py` (81 en total).
  - Modelo de ciclos (`isa_g23/modelo_ciclos.py`): mismo procesador multiciclo para la LC-3 y la ISA G23, con `MUL` y `DIV` secuenciales (19 y 20 ciclos).
- *Observaciones y hallazgos:*
  - Se empaquetan 53 de las 95 cadenas: la memoria baja de 14 178 a **12 646 bytes** (−21,3 % respecto de la LC-3) con las mismas 29 721 instrucciones y la misma salida.
  - Los "filtros" de teclas del menú del Grupo 27 son cadenas que el programa recorre carácter por carácter: la herramienta las detectó y quedaron sin empaquetar.
  - 34 cadenas (mensajes de formatos Q que ningún menú usa) no se imprimen en ninguna ejecución: quedan sin empaquetar por precaución.
  - Modelo de ciclos: la LC-3 necesita 509 972 ciclos (CPI 3,79) y la ISA G23 133 335 (CPI 4,49): **3,82 veces más rápida** en tiempo estimado. Con `MUL` y `DIV` el doble de lentas, 3,33 veces. El CPI sube porque cada instrucción de la ISA G23 hace más trabajo, pero el total de ciclos baja mucho.
- *Dificultades u obstáculos:*
  - La primera idea era cambiar algunos `PUTS` por `PUTSP`, pero el menú imprime sus textos a través de tablas de punteros y `TODEC` usa `PUTS` con buffers de un carácter por palabra: por eso se cambió `PUTS` para que acepte los dos formatos.
- *Plan para la siguiente sesión:* Estudio de aporte de cada instrucción e integración continua; consultar a los tutores por el camino de datos.

## Sesión 13
- *Fecha y hora:* 17/11/2026 - 14:45 hs a 15:45 hs
- *Objetivo del día:* Justificar con mediciones cada instrucción nueva y automatizar la verificación en GitHub.
- *Actividades realizadas:*
  - La optimización de mirilla ahora permite apagar por separado las fusiones en `DBP` y en `BRR`.
  - Herramienta `isa_g23/estudio_aporte.py` ("dejar uno afuera"): arma el benchmark sin una de las optimizaciones (subrutinas reescritas, `DBP`, `BRR`, `-D`, `-S`), lo ejecuta, verifica la salida y mide instrucciones, ciclos y bytes. Detecta además qué instrucciones nuevas usa cada subrutina, con el analizador del ensamblador.
  - Integración continua: `.github/workflows/pruebas.yml` ejecuta `construir.py` en GitHub Actions en cada subida.
- *Observaciones y hallazgos:*
  - Las 13 variantes dan la salida de referencia.
  - El seno del Grupo 21 con `MUL`, `MULHU` y `DIVU` aporta 43 724 instrucciones (y 152 721 ciclos), más que todas las demás optimizaciones juntas. Le siguen `TODEC` (19 671), Booth (3209) y EXP (3015). `BRR` y `DBP` aportan 1116 y 830 solo con la mirilla.
  - Quitar `SUMOVER` no cambia las instrucciones porque la nueva `TODEC` ya no la llama: los aportes se superponen y no se pueden sumar.
  - EXP es la única optimización que aumenta la memoria (86 bytes).
- *Dificultades u obstáculos:*
  - La primera versión detectaba las instrucciones nuevas buscando palabras en el texto y confundía etiquetas (por ejemplo `SQ9_MULQ`) con instrucciones; se cambió por el analizador del ensamblador.
- *Plan para la siguiente sesión:* Subir los cambios y verificar que GitHub Actions quede en verde; el camino de datos queda para cuando respondan los tutores.

## Sesión 14
- *Fecha y hora:* 17/11/2026 - 15:45 hs a 18 hs
- *Objetivo del día:* Bajar más las instrucciones (`TODEC`, `CIRCLSH`, tabla del G22).
- *Actividades realizadas:*
  - `TODEC`, segunda etapa: la parte entera cuenta los dígitos con comparaciones sin signo y los saca de derecha a izquierda con `DIVU`/`REMU`; los bits 7 a 15 de la fracción suman exactamente H·1 953 125 y se calculan con una multiplicación. Nueva parte C de `exhaustivo_todec.py` (`--enteros`): todas las partes enteras en los 8 formatos.
  - `CIRCLSH`: con n ≥ 8 la rotación de 32 bits se hace de una sola vez multiplicando por 2ˢ (`MUL` da x << s y `MULHU` da x >> (16 − s)); con n chico se mantiene el lazo, que es más barato en ciclos.
  - Tabla de seno y coseno del Grupo 22: producto por 58671 con `MUL`/`MULHU` y separación del índice con corrimientos. Prueba exhaustiva nueva (`isa_g23/pruebas/exhaustivo_g22.py`).
- *Observaciones y hallazgos:*
  - El benchmark bajó a **24 805 instrucciones** (−81,6 % respecto de la LC-3) y **12 636 bytes** (−21,4 %), con la misma salida; en ciclos, 4,55 veces más rápido que la LC-3.
  - `TODEC`: de 303 a 230 instrucciones por llamada; 0 diferencias en las 65 536 fracciones y en 524 288 casos de partes enteras.
  - G22: de 2812 a 1378 instrucciones; 0 diferencias en las 65 536 entradas.
- *Dificultades u obstáculos:*
  - La prueba exhaustiva del G22 encontró tres detalles: la suma original pierde un acarreo cuando la referencia es ≥ 32 768 (se repite esa aritmética en ese caso); el lazo que separa el índice sigue restando con grados entre 32 768 y 33 023 (se repite su primera resta); y con ángulos fuera de rango la rutina original lee fuera de su tabla de 91 valores, también en el porte sin optimizar, por lo que ahí la prueba compara los valores intermedios contra el porte.
  - `BRR` no alcanzaba la salida en `CIRCLSH`: se reordenó la rutina.
- *Plan para la siguiente sesión:* Ir preparando las diapositivas para la defensa y la documentación.

## Sesión 15
- *Fecha y hora:* 17/11/2026 - 18 hs a 21 hs
- *Objetivo del día:* Pasar el laboratorio al benchmark oficial de la cátedra y validar la línea base con las herramientas de la cátedra.
- *Actividades realizadas:*
  - El Ing. Carballo indicó (16/11) que el benchmark se mide con su programa principal (`main_grupo27.asm`, con otros valores de prueba) y con los módulos que subió en un zip al aula virtual. Se reemplazaron `benchmark_lc3/fuente/main_benchmark.asm` y `benchmark_lc3/fuente/lib` por esos archivos.
  - Validación de la línea base con el ensamblador y el simulador de la LC-3 que el Ing. Carballo publicó en el aula virtual: se agregaron sin cambios en `referencia_catedra/`, con un script (`medir_linea_base.py`) que mide el benchmark con ellos y lo compara con `lc3_ref`. Se subió al repositorio la parte 1 (benchmark oficial, perfil, especificación y referencia de la cátedra, 18:59).
  - Se compararon los 37 módulos del zip con los usados hasta ahora (comparación ya informada al Ing. Carballo el 16/11): 36 son idénticos; el único distinto es el nuestro (`g23_modulo_sqrt_nr.asm`), que en el zip está en una versión anterior (guarda registros con `ST`/`LD` en lugar de la pila). Se usa el zip tal cual; la versión optimizada para la ISA G23 se renombró a `g23_modulo_sqrt_nr.asm` en la capa de optimizaciones y se quitaron de las listas de punteros los dos sitios de pila de la versión anterior.
  - Se regeneraron la salida de referencia, el perfil de la LC-3, el modelo de ciclos y el estudio de aporte, y se actualizaron el README, la especificación y el informe.
- *Observaciones y hallazgos:*
  - LC-3: **359 758 instrucciones y 8058 palabras**, exactamente las cifras de la cátedra, también con sus herramientas (con nuestra versión final del módulo de raíz serían 359 757 y 8053; el Ing. Carballo indicó que la diferencia está bien).
  - ISA G23: **30 550 instrucciones (−91,5 %, 11,78 veces menos)** y **12 672 bytes (−21,4 %)**, con la misma salida en las cuatro versiones; en ciclos, **9,41 veces más rápida** (8,01 con `MUL` y `DIV` el doble de lentas; 5,84 contando el sistema operativo).
  - No hubo que cambiar ninguna rutina: las optimizaciones dan la misma salida con los valores nuevos y pasan todas las pruebas.
  - Con los valores nuevos el seno por Taylor del G21 es el 61,5 % del benchmark en la LC-3; su versión con `MUL`/`MULHU`/`DIVU` aporta 201 132 instrucciones.
- *Dificultades u obstáculos:*
  - Las cifras anteriores (134 536 en la LC-3) salían de otra versión del programa principal; la cátedra medía 359 758. Se resolvió consultando al Ing. Carballo.
- *Plan para la siguiente sesión:* Pasar el laboratorio al benchmark definitivo, que la cátedra publicó esa noche (17/11, 20:53: «no se aceptan más cambios en las subrutinas»), y presentar los avances a la tutora en la clase del miércoles 18/11.

## Sesión 16
- *Fecha y hora:* 18/11/2026 - 14 hs a 18 hs
- *Objetivo del día:* Pasar el laboratorio al benchmark definitivo y volver a validar la línea base con las herramientas de la cátedra.
- *Actividades realizadas:*
  - El 17/11 a la noche la cátedra publicó el **benchmark definitivo** («no se aceptan más cambios en las subrutinas»). Respecto del anterior cambian tres módulos: la tabla de seno y coseno del G22 (reescrita por el grupo, versión V3), el seno por Taylor del G21 (se agrega una lectura por teclado que el menú no ejecuta; el cálculo es el mismo) y nuestro `g23_modulo_sqrt_nr.asm` (ahora la versión final, con la pila R6).
  - Se reemplazaron esos módulos en `benchmark_lc3/fuente/lib`, se volvieron a rastrear los punteros (automático y con los guiones de teclado), se repitió la búsqueda estática y se quitaron de `sitios_manuales.json` los sitios de la versión anterior del G22.
  - Se regeneraron el perfil de la LC-3, el modelo de ciclos y el estudio de aporte, y se actualizaron el README, la especificación y `referencia_web.md`.
- *Observaciones y hallazgos:*
  - LC-3: **357 505 instrucciones y 7896 palabras**, las cifras de la cátedra; las herramientas de la cátedra y `lc3_ref` dan lo mismo y la salida es idéntica a la del benchmark anterior.
  - ISA G23: **29 818 instrucciones (−91,7 %, 11,99 veces menos)** y **12 440 bytes (−21,2 %)**, con la misma salida en todas las versiones; en ciclos, **9,55 veces más rápida** (8,11 con `MUL` y `DIV` el doble de lentas; 5,87 contando el sistema operativo).
  - El seno por Taylor del G21 pasa a ser el 61,9 % del benchmark en la LC-3; los patrones que justifican `DBP` (11,5 %) y `BRR` (8,2 %) no cambian.
  - Sitios de punteros: 67 en el rastreo automático (32 en el G22 nuevo y los 2 de pila de nuestro SQRT), 15 más con los guiones de teclado, 4 de la búsqueda estática y 3 casos especiales.
- *Dificultades u obstáculos:*
  - La prueba por teclado encontró una diferencia en el seno del G22 (0,479431 en la LC-3 contra 0,479370 en la G23): nuestra versión optimizada reproducía la rutina anterior, y la nueva es más precisa. Como la versión V3 del grupo ya ejecuta solo 668 instrucciones en el benchmark (menos que nuestra versión optimizada de la anterior, 1396), se quitó de la capa de optimizaciones y se usa portada. La prueba exhaustiva del G22 se reescribió para la versión nueva: 0 diferencias en las 65 536 entradas.
- *Plan para la siguiente sesión:* Presentar los avances a la tutora en la clase y subir al repositorio la parte 1 y el porte con el benchmark definitivo.

## Sesión 17
- *Fecha y hora:* 18/11/2026 - 18 hs a 20:15 hs (clase en la sala de informática)
- *Objetivo del día:* Presentar a la tutora los avances del laboratorio 3c.
- *Actividades realizadas:*
  - Se presentaron los avances a la tutora: el diseño de la ISA G23 (opcode de 5 bits, memoria por bytes, banderas C y V, instrucciones nuevas y su justificación con el perfil del benchmark), el ensamblador, el simulador funcional, el porte del benchmark a direcciones de byte y las optimizaciones, con la verificación de que la salida es idéntica a la de la LC-3.
- *Observaciones y hallazgos:*
  - La tutora **aprobó los avances** presentados.
  - Durante la clase, después de la presentación, se subieron al repositorio la parte 1 con el benchmark definitivo (19:52) y los sitios de punteros del porte (20:00).
- *Dificultades u obstáculos:*
  - Ninguna.
- *Plan para la siguiente sesión:* Subir el resto del laboratorio por partes al repositorio que revisan los docentes y verificar que todo funcione también ahí.

## Sesión 18
- *Fecha y hora:* 24/11/2026 - 15 hs a 20 hs
- *Objetivo del día:* Dejar el laboratorio completo en el repositorio que revisan los docentes y revisar que cumpla todas las consignas.
- *Actividades realizadas:*
  - Se completó la subida del laboratorio al repositorio, por partes. Ya estaban la parte 1 (benchmark definitivo, perfil, especificación de la ISA y referencia de la cátedra) y el porte de punteros, subidos el 18/11; ahora se subieron el resto de la parte 2 (ensamblador, simulador, sistema operativo y optimizaciones `-O`, `-D` y `-S`) y la parte 3 (subrutinas optimizadas, modelo de ciclos, estudio de aporte, pruebas exhaustivas y verificación automática). Antes de cada subida se probó, sobre una copia del repositorio, que `construir.py` funcionara con lo que se iba a subir.
  - Se revisó el laboratorio contra las consignas del Lab 3 y del Lab 3c y contra las indicaciones de la cátedra en el grupo de la materia.
  - Se enviaron consultas al Ing. Carballo sobre la forma de entrega, sobre reemplazar subrutinas de multiplicación o división completas por `MUL`/`DIV` y sobre si incluir la imagen ensamblada del benchmark.
- *Observaciones y hallazgos:*
  - La verificación automática de GitHub (Actions) reconstruyó todo en una máquina con Linux y pasó en verde, con las mismas cifras: 357 505 → 29 818 instrucciones (11,99 veces menos) y 9,55 veces más rápida en ciclos.
  - En el grupo de la materia (24/11) la cátedra informó que el coloquio será el martes 1/12 o el miércoles 2/12: 15 minutos de presentación y 15 de preguntas, frente a toda la clase. La entrega sigue siendo el viernes 27/11, por el repositorio de docentes.
  - El sistema operativo de la G23 ejecutaba un 5,5 % más que el de la LC-3 (23 287 contra 22 074 instrucciones): `PUTS` llamaba a `OUT` por cada carácter (un TRAP dentro de otro) y separaba los dos bytes de cada palabra. Se reescribieron `PUTS` y `OUT` para escribir directamente en el display (el DDR muestra solo el byte bajo, así que la palabra se escribe tal cual) y `PUTSP` pasó a usar la misma rutina. El sistema operativo bajó a **12 077 instrucciones** (−48 %; un 45 % menos que el de la LC-3) y a 47 912 ciclos; contando el sistema operativo, la G23 pasa de 5,87 a **7,65 veces** más rápida. El benchmark no cambia por esto (misma salida) y pasan todas las pruebas.
  - Multiplicación CORDIC del Grupo 19 (era el 15,1 % de lo que quedaba): se reescribieron sus subrutinas auxiliares con las instrucciones de la ISA G23, sin tocar el algoritmo (mismas 15 iteraciones y misma tabla). El corrimiento de 1 bit, que copiaba el número bit por bit en un lazo de 15 vueltas, pasó a ser `LSR`/`ASR`; la suma y la resta de 32 bits usan `ADD` + `ADC` y `SUB` + `ADC`; el escalado y el redondeo, `LSL`/`LSR`. La rutina bajó de 4504 a **738 instrucciones** y el benchmark de 29 818 a **26 052** (−92,7 %, 13,72 veces menos; 10,68 veces más rápida en ciclos), con **12 232 bytes** (−22,5 %) y la misma salida. Se agregó a la prueba diferencial (961 casos, 0 diferencias) y al estudio de aporte (+3766 instrucciones).
  - Se agregó al repositorio la imagen final del benchmark ya ensamblada (`benchmark_g23/bench_optimizado_ODS.hex`, `.bin`, `.map` y `.sym`), para que se pueda ejecutar el simulador sin reconstruir.
- *Dificultades u obstáculos:*
  - Al subir la parte 1 sola (18/11), `construir.py` fallaba en el repositorio porque las listas de punteros del G22 nuevo son de la parte 2; por eso el porte se subió inmediatamente después.
  - La primera versión optimizada del G19 guardaba registros con `PUSH`/`POP`, pero `CORDIC_MUL` usa R6 como puntero a su tabla y no como puntero de pila: se escribía sobre la tabla y el simulador detuvo el programa con una excepción. Se volvió a guardar los registros en memoria, como la rutina original.
- *Plan para la siguiente sesión:* Aplicar las respuestas de la cátedra sobre el conteo del sistema operativo y sobre reemplazar subrutinas de multiplicación y división.

## Sesión 19
- *Fecha y hora:* 25/11/2026 - 13 hs a 18 hs (la versión se subió al repositorio el 26/11, de 17:41 a 17:45)
- *Objetivo del día:* Aplicar las nuevas indicaciones de la cátedra.
- *Actividades realizadas:*
  - En el grupo de la materia, el 24/11 por la tarde, el Ing. Carballo informó que el Grupo 8 actualizó el contador del simulador web para incluir las instrucciones del sistema operativo (357 505 del programa + 22 074 del SO = 379 579) y pidió que los simuladores también las cuenten. El simulador de la ISA G23 ya las contaba aparte; ahora informa el total primero, con el mismo formato que `lc3_ref` («Instrucciones ejecutadas: 37310 (programa 25233, SO 12077)»), y `construir.py` agrega la comparación con el sistema operativo incluido.
  - Por privado (24/11), el Ing. Carballo respondió que se pueden reemplazar completas las subrutinas que solo multiplican o dividen, y que una de las de multiplicación da resultados distintos a las otras. Se estudiaron las candidatas:
    - **Booth (G18):** un modelo en Python del algoritmo original dio el producto exacto en 824 513 casos (incluidos todos los operandos contra los valores borde), así que se reemplazó completo por `MUL` y `MULH`, armando `P >> 8` y la bandera de desborde como el original. Bajó de 837 a **18 instrucciones**; la prueba diferencial (444 casos) da 0 diferencias.
    - **Shift and add (G3):** al reemplazarla por `MUL` la salida del benchmark cambió. Se comparó con la rutina original en la LC-3: para 13,828125 × −7,23828125 la original devuelve la parte alta `FF9A` en lugar de `FF9B` (el producto exacto), por un error en el acarreo de su suma de 32 bits; la calculadora muestra −101,09… en lugar de −100,09…. Es probablemente la subrutina que «da distinto» que mencionó el ingeniero. Se dejó la original para mantener la misma salida que la LC-3.
    - **División larga (G10):** divide un dividendo de 24 bits y `DIV` es de 16 bits; reemplazarla exigiría armar una división de 32 bits para ganar unas 100 instrucciones, así que se dejó.
  - Se agregó a la especificación la tabla de uso real de cada instrucción nueva (sección 9) y se escribió `isa_g23/MICROARQUITECTURA.md`: camino de datos a nivel de bloques, propuesto sobre el de la LC-3 del apunte de la cátedra, secuencia de control de cada clase de instrucción (de donde salen los ciclos del modelo), costo en hardware y aporte de cada bloque.
- *Observaciones y hallazgos:*
  - ISA G23: **25 233 instrucciones (−92,9 %, 14,17 veces menos)** y **12 068 bytes (−23,6 %)**, con la misma salida; en ciclos, **10,96 veces más rápida** (9,10 con `MUL` y `DIV` el doble de lentas; 8,46 contando el sistema operativo).
  - Contando el sistema operativo, como el contador actualizado del simulador web: LC-3 **379 579** → ISA G23 **37 310** (−90,2 %, 10,17 veces menos). Optimizar `PUTS` el día anterior fue clave: con el sistema operativo anterior el total habría sido unas 11 000 instrucciones mayor.
  - En el benchmark, 6280 de las 25 233 instrucciones ejecutadas (24,9 %) son nuevas. Nunca se ejecutan `XOR`, `DIV`, `REM`, cinco de las seis condiciones de `BRX` y las cuatro de byte (obligatorias por la consigna); `MULH` se ejecuta una vez. Se justificó cada caso en la especificación.
  - Hardware estimado: unos 48 flip-flops nuevos (+24 % sobre los ~200 de la LC-3) y unas 300 compuertas o multiplexores, sin sumadores nuevos (la unidad MUL/DIV es secuencial y reusa el sumador de la ALU). La unidad MUL/DIV aporta más del 75 % del ahorro.
- *Dificultades u obstáculos:*
  - El reemplazo del G3 no dio la misma salida por el error de la rutina original; se detectó al comparar la salida completa del benchmark con la de la LC-3.
- *Plan para la siguiente sesión:* Actualizar el informe y el README, preparar las diapositivas del coloquio y entregar en el repositorio de docentes el viernes 27/11.

## Sesión 20
- *Fecha y hora:* 27/11/2026 - 8:30 hs a 23:59 hs (el repositorio privado se terminó de actualizar el 28/11, a las 0:49 y 1:17)
- *Objetivo del día:* Entregar en el repositorio de docentes lo pedido para el 27/11 y mejorar el simulador y las métricas antes del cierre (23:59).
- *Actividades realizadas:*
  - Se armó la carpeta de entrega (`grupo23/lab3c/`) con lo que pidió la cátedra: el simulador funcional, el benchmark ensamblado y funcionando (`.hex` y `.bin`), los `.asm` usados para ensamblarlo y el instructivo, sin la documentación que detalla la ISA. Se probó desde una copia limpia: el `.asm` reensambla exactamente la misma imagen.
  - Interfaz gráfica del simulador (`isa_g23/interfaz.py`, opcional según la consigna), con el mismo núcleo y las mismas cifras que `simulador.py`: ejecución continua o paso a paso, puntos de parada, «ejecutar hasta» una etiqueta, registros, memoria con las escrituras de la última instrucción resaltadas, consola con teclado, ciclos y etapas de cada instrucción con el modelo de ciclos, y verificación de la salida contra la LC-3 operación por operación (23 de 23). Se agregaron dos ejemplos para probar el teclado: la calculadora por menú y un eco.
  - Con el perfil por etiqueta se buscó código del benchmark que todavía hiciera «a mano» lo que la ISA ya resuelve en una instrucción, y se hizo una segunda etapa de optimización **sin agregar instrucciones** (la ISA sigue siendo la v0.3, con el mismo hardware), siempre con la misma salida:
    - `FROM_QM_N` (G27): con n de 2 a 15, el entero y la fracción son las dos mitades del producto v·2^(16−n) (`MULH` y `MUL`), en lugar de dos llamadas a `CIRCLSH`; después la conversión se hizo directamente dentro de `OUTVAL`, que además guarda los registros con `PUSH`/`POP`.
    - SQRT Newton (G9): `SQ9_MULQ` con `MUL` + `MULHU`, y una división por 2 que se hacía con un lazo de 8 pasos, con `LSL` + `LSR`.
    - DIV Newton (G12) y LOG CORDIC (G11): corrimientos de a un bit en lazos reemplazados por `LSR` o por la parte alta de x·2^(16−k) (`MULHU`), con una tabla de potencias de 2 compartida.
    - LOG Borchardt (G14): corrimiento, multiplicación y división por software reemplazados por `LSR`, `MUL` y `DIVU`.
    - Seno Chebyshev-Padé (G30): las multiplicaciones de 15 bits con redondeo, con `MUL`/`MULHU` y `ADD` + `ADC`.
    - `TODEC`: el recorte de ceros finales con la prueba al final del lazo.
    - Sistema operativo: `PUTS` prueba el fin de cadena al final del lazo y usa R0 como puntero.
  - Cada cambio se verificó con `construir.py` y se agregaron a la prueba diferencial contra la LC-3 las rutinas nuevas (`FROM_QM_N`, la raíz Q8 completa en sus 3073 entradas válidas, `DIV_NEWTON`, las tres subrutinas del G14 y las dos multiplicaciones del G30): 0 diferencias.
  - El Ing. Carballo indicó que el PR debía ir desde el `main` del fork del grupo hacia `ingetiti:main`. Se actualizó el fork, se subió la carpeta y se abrió el PR #83 (solo cambios en `grupo23/`), que la cátedra integró.
- *Observaciones y hallazgos:*
  - Programa: **25 233 → 17 905 instrucciones** (−95,0 % frente a la LC-3, 19,97 veces menos). Sistema operativo: **12 077 → 10 950**. Total: **28 855** (13,15 veces menos que las 379 579 de la LC-3). Memoria: **12 068 → 11 980 bytes**. Ciclos del programa: **121 638 → 93 454** (14,26 veces menos).
  - Casi todas las mejoras salieron de rutinas del benchmark que hacían «a mano» lo que la ISA ya resuelve en una instrucción (corrimientos de a un bit, multiplicaciones y divisiones por sumas y restas).
  - Ahora `MULH` se ejecuta en dos sitios (Booth y `OUTVAL`), y 4172 de las 17 905 instrucciones ejecutadas (23,3 %) son nuevas.
- *Dificultades u obstáculos:*
  - Guardar registros con `PUSH`/`POP` en la multiplicación CORDIC del G19 rompió el programa: ese módulo usa R6 como registro común. La construcción lo detectó y se volvió a la versión anterior.
  - La división del G14 compara con signo: solo da el cociente sin signo exacto con divisores de 1 a x3FFF, así que `DIVU` se usa en ese rango y el resto sigue por el código original. Por algo parecido no se reemplazó la multiplicación del G12 (`MULT_MODULO`), cuyo acarreo no es exacto con operandos grandes.
  - Mantener el código original para las entradas fuera de rango del G30 subió la memoria; se compensó compartiendo una sola tabla de potencias de 2 y resolviendo `FROM_QM_N` dentro de `OUTVAL`.
  - El ensamblador tomó una comilla de un comentario como un carácter, y un `BRR` quedó fuera de su alcance (5 bits); se corrigieron.
- *Plan para la siguiente sesión:* Actualizar el informe y la documentación con las cifras finales, preparar la defensa (1/12 o 2/12) y consultar a la cátedra si se aceptan mejoras posteriores (la mayor parte de lo que queda está en `TODEC`).
