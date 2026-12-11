# Lab3C Studio: manual breve del IDE

Lab3C Studio es la interfaz gráfica del proyecto. Permite editar programas Assembly,
ensamblarlos y ejecutarlos con cualquiera de las dos arquitecturas:

- **Nativo (Lab3C):** la ISA de 16 bits direccionable por byte del laboratorio
  ([ISA.md](ISA.md)), con el ensamblador y el simulador de `assembler/` y `simulator/`.
- **LC-3:** el subsistema `lc3/` ([LC3.md](LC3.md)): ensamblador, linker con bibliotecas y
  CPU LC-3.

La organización interna (capas, controlador de ejecución, drivers) está en
[ARQUITECTURA.md](ARQUITECTURA.md#6-ide-lab3c-studio). Para mostrarlo en clase hay tres pares
de programas LC-3 y nativos con el mismo algoritmo en
[demos_ide/](../demos_ide/README.md).

## 1. Inicio

Requiere PySide6 (ver [Requisitos e instalación](../README.md#requisitos-e-instalación)).
Desde la raíz del proyecto:

```bash
python3 -m ide                          # abre la ventana
python3 -m ide 04_memoria.asm otro.asm  # y además abre esos archivos
python3 -m ide --check                  # informa el entorno sin abrir ninguna ventana
```

`--check` muestra la versión de Python, si el núcleo del IDE está disponible y si
PySide6 está instalado (y su versión). No necesita PySide6 para funcionar.

| Código de salida | Significado |
|---|---|
| 0 | la ventana se cerró normalmente, o `--check` terminó |
| 2 | argumentos inválidos |
| 3 | PySide6 no está instalado: no se puede abrir la interfaz |

## 2. La ventana

| Zona | Contenido |
|---|---|
| Izquierda: **Explorador** | Árbol de la carpeta del proyecto, de solo lectura (no renombra, mueve ni borra). Oculta `__pycache__`. Doble clic en un `.asm` lo abre; los demás archivos no se abren. |
| Centro: **pestañas** | Un editor por documento, con resaltado de sintaxis. |
| Abajo: **Consola** y **Problemas** | Ver [§6](#6-consola-estados-y-último-paso) y [§4](#4-arquitectura-y-ensamblado). |
| Barra de herramientas | Nuevo, Abrir, Guardar; selector de arquitectura, Ensamblar, Ejecutar, Detener, Paso, Pausar y Continuar. |
| Barra de estado | Último paso, estado de la ejecución, arquitectura, modo (Solo lectura), codificación y saltos de línea, línea y columna del cursor. |

Menús: **Archivo** (Nuevo, Abrir…, Guardar, Guardar como…, Cerrar pestaña, Salir),
**Editar** (Deshacer, Rehacer, Cortar, Copiar, Pegar, Seleccionar todo), **Ver**
(mostrar u ocultar el Explorador y el panel inferior), **Programa** (ensamblado y
ejecución) y **Ayuda**.

## 3. Documentos

- **Nuevo** crea `sin_titulo_N.asm` con una plantilla mínima; se guarda con
  «Guardar como».
- Al guardar se conservan la codificación y los saltos de línea originales (LF, CRLF o
  CR, con o sin BOM); un archivo con saltos mezclados se guarda con el estilo más
  frecuente. El guardado es atómico (archivo temporal y reemplazo).
- **Programas de demostración de solo lectura:** los siete programas del repositorio
  (`01_aritmetica_logica.asm` … `insertion_sort.asm`) y sus `.bin` están protegidos. Se
  abren en modo «Solo lectura»; para trabajar sobre uno, «Guardar como» propone una
  copia con otro nombre.
- **Cambios externos:** cuando la aplicación vuelve a estar activa, se revisan los
  archivos abiertos. Si otro programa modificó uno, se pregunta si recargarlo (y se
  advierte si hay cambios sin guardar en el editor); si lo borró, se avisa y el
  contenido sigue en el editor. Guardar sobre un archivo modificado externamente pide
  confirmación.
- Cerrar una pestaña o la ventana con cambios sin guardar pregunta si guardarlos.

## 4. Arquitectura y ensamblado

El **selector de arquitectura** (barra de herramientas) elige con qué toolchain se
ensambla y se ejecuta: **Nativo (Lab3C)**, el valor inicial, o **LC-3**. La arquitectura
nunca se deduce de la extensión del archivo. Cambiarla no modifica los documentos.

**Ensamblar** (Ctrl+B) ensambla el **texto actual** del editor activo, aunque no esté
guardado. No guarda el documento ni escribe binarios.

- En LC-3, los módulos que el programa usa con `.EXTERNAL` se buscan en la carpeta
  `lib/` junto al documento ([LC3.md §4](LC3.md#4-bibliotecas-y-alias)). Un documento sin
  guardar no tiene carpeta de biblioteca.
- La Consola muestra un resumen (origen y tamaño en Nativo; módulos e imagen en LC-3).
- El panel **Problemas** lista los errores y advertencias del último ensamblado del
  documento activo, con las columnas Severidad, Etapa, Archivo, Línea y Mensaje. Cada
  pestaña conserva sus propios diagnósticos. Doble clic en una fila va a la línea; si el
  diagnóstico es de un archivo de biblioteca, lo abre.
- Etapas posibles: `ensamblado` (Nativo y LC-3) y `lectura`, `biblioteca`, `enlace`
  (solo LC-3).

## 5. Ejecución

Todas las acciones están en el menú **Programa**; todas salvo «Ejecutar con entrada…» están
también en la barra de herramientas.

| Acción | Atajo | Nativo | LC-3 |
|---|---|---|---|
| Ensamblar | Ctrl+B | sí | sí |
| Ejecutar | F5 | sí, sin entrada | sí |
| Ejecutar con entrada… | — | sí | no (la entrada es interactiva) |
| Detener | Shift+F5 | no | sí |
| Paso | F10 | no | sí |
| Pausar | F6 | no | sí |
| Continuar | F5 | no | sí |

Reglas comunes:

- **Ejecutar** vuelve a ensamblar el texto actual del editor y, si hay errores, no
  ejecuta (los errores quedan en Problemas).
- Hay **una sola ejecución a la vez**, asociada al documento que la inició. Mientras está
  activa no se puede iniciar otra.
- La ejecución usa el programa ensamblado **al iniciarla**: editar o recargar el
  documento durante una sesión no la cambia.
- Cambiar el selector durante una sesión no la afecta: las acciones siguen la
  arquitectura de la sesión.

### 5.1 Ejecución nativa

- **Ejecutar (F5)** ejecuta con la entrada vacía: `GETC` recibe `xFFFF` (fin de
  entrada), igual que `python3 -m simulator` sin `--input-file`.
- **Ejecutar con entrada…** pide primero, en un cuadro de texto de varias líneas, toda la
  entrada que leerá `GETC`. Se entrega exactamente el texto escrito. Cancelar no ejecuta
  nada.
- La ejecución ocurre en un hilo de trabajo: la ventana sigue respondiendo.
- La salida del programa aparece **completa al terminar**, seguida del resumen (estado,
  instrucciones, PC y error si lo hubo).
- Durante la ejecución están deshabilitados Ejecutar, Ejecutar con entrada, Detener,
  Paso, Pausar, Continuar, la entrada interactiva y el selector de arquitectura.
- **No se puede detener** una ejecución nativa en curso: termina sola por `HALT`, por un
  error o al llegar al límite de **100 000 instrucciones** (el mismo valor por defecto de
  `python3 -m simulator`).
- Si se cierra el documento, la ejecución continúa y su resultado se muestra en la
  Consola bajo su encabezado con «(documento cerrado)». Si se cierra la ventana, el
  cierre se completa cuando la ejecución termina.

### 5.2 Ejecución LC-3

- **Ejecutar (F5)** avanza el programa por tramos de 5 000 instrucciones; entre tramos la
  ventana procesa sus eventos. La salida aparece a medida que se produce.
- **Detener (Shift+F5)** termina la sesión entre dos tramos (estado «Detenido por el
  usuario»). Cerrar el documento o la ventana también la detiene.
- Límite: **2 000 000 instrucciones** en total por sesión (el mismo valor por defecto de
  `python3 -m lc3`). Mientras el programa espera entrada no se consumen instrucciones.

#### Entrada interactiva

Cuando `GETC` o `IN` no tienen datos, la sesión pasa a «Esperando entrada»: la ejecución
se detiene y se habilita el campo **Entrada**, en la esquina superior derecha del panel
inferior, con el aviso «El programa espera entrada:».

| Control | Entrega |
|---|---|
| Enter o **Enviar** | el texto exacto escrito, sin agregar nada |
| **Enviar línea** | el texto seguido de un salto de línea |

- `GETC` y `IN` leen **un carácter por vez**. Lo que sobra de un envío queda para las
  lecturas siguientes (por ejemplo, «ab» atiende dos `GETC`).
- `GETC` no hace eco. `IN` escribe su mensaje (`Input a character> `) y el eco del
  carácter **después** de leerlo, por eso el mensaje aparece al recibir la entrada.
- Lo enviado se muestra junto al campo («Enviado: «…»», con `⏎` para el salto de línea).
  La Consola nunca muestra un eco propio del IDE: solo lo que escribe el programa.
- El campo solo está habilitado mientras el programa espera entrada, y solo para esa
  sesión.

#### Paso, Pausar y Continuar

- **Paso (F10)** sin una ejecución activa ensambla el texto actual y crea la sesión
  **pausada en la primera instrucción, sin ejecutarla**. Cada Paso siguiente ejecuta
  exactamente una instrucción y nunca reanuda la ejecución automática.
- **Pausar (F6)** detiene la ejecución automática entre dos tramos, sin perder registros,
  memoria, salida ni entrada pendiente.
- **Continuar (F5)** reanuda la misma sesión desde donde quedó, sin volver a ensamblar.
  F5 es Ejecutar cuando no hay sesión y Continuar cuando hay una sesión pausada.
- Si una instrucción pide entrada durante un paso, la sesión pasa a «Esperando entrada»
  sin avanzar. Si la sesión estaba pausada, recibir la entrada **no** la reanuda.
- Después de cada paso, el cursor del editor va a la línea de la próxima instrucción si
  pertenece al documento que se ejecuta y ese documento es la pestaña activa (también
  después de guardarlo con otro nombre durante la sesión). Las instrucciones de un
  módulo de biblioteca no mueven el cursor: su ubicación aparece en la traza.

## 6. Consola, estados y último paso

**Consola.** Cada ejecución empieza con un encabezado
(`=== Ejecución de p.asm · LC-3 ===`) y termina con un resumen. Estilos:

| Texto | Estilo |
|---|---|
| Salida del programa | normal, exactamente como la escribe el programa |
| Mensajes del IDE (encabezados, resúmenes) | gris |
| Errores y límite de instrucciones | rojo |

**Estados** (barra de estado, junto con el documento y la arquitectura de la sesión):
Listo, Ejecutando, Pausado, Esperando entrada, Finalizado (HALT), Detenido por el
usuario, Límite de instrucciones alcanzado y Error de ejecución. En LC-3, el resumen de
un error indica la dirección y el archivo y la línea de la instrucción.

**Último paso** (barra de estado, solo LC-3): la traza del último Paso, con la
dirección y la línea fuente de la instrucción ejecutada, el PC siguiente, R0–R7 y N/Z/P.
Un paso que no ejecutó la instrucción (por falta de entrada o por un error) se indica
como «[sin avanzar]». Al iniciar con Paso muestra «Listo para el primer paso». La traza
no se escribe en la Consola.

## 7. Atajos de teclado

| Atajo | Acción |
|---|---|
| Ctrl+B | Ensamblar |
| F5 | Ejecutar (sin sesión) / Continuar (sesión LC-3 pausada) |
| Shift+F5 | Detener (LC-3) |
| F10 | Paso (LC-3) |
| F6 | Pausar (LC-3) |
| Enter (campo Entrada) | Enviar el texto exacto |

Las acciones de Archivo y Editar usan los atajos estándar del sistema (por ejemplo,
Ctrl+N, Ctrl+O, Ctrl+S, Ctrl+Z).

## 8. Limitaciones

**Nativo**

- Una ejecución en curso no se puede interrumpir (el simulador nativo no lo permite);
  termina por `HALT`, error o límite.
- La salida llega completa al final; no hay salida progresiva.
- No hay entrada interactiva: toda la entrada se da antes de ejecutar.
- No hay paso a paso, pausa ni continuación.
- El límite de 100 000 instrucciones no se puede cambiar desde la interfaz.

**LC-3**

- La ejecución corre en el hilo de la interfaz, por tramos: mientras ejecuta ocupa un
  núcleo del procesador.
- El límite de 2 000 000 instrucciones no se puede cambiar desde la interfaz.
- El mensaje de `IN` aparece después de leer el carácter.
- El cursor no se mueve dentro de los módulos de biblioteca.

**Generales**

- Una sola ejecución a la vez.
- La sesión usa el programa ensamblado al iniciarla.
- No hay panel de registros ni de memoria, puntos de parada ni depurador; la única vista
  del estado es la traza del Último paso.
- La Consola no tiene configurado un límite de líneas: conserva todo lo escrito durante la
  sesión, sujeto a la memoria disponible. No hay una acción para limpiarla.
- La interfaz se probó en Linux Mint (x86-64), con Python 3.10.12 y PySide6 6.12.1. No se
  ha verificado su funcionamiento en Windows ni en macOS.
