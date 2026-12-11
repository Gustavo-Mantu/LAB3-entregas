# Pruebas automatizadas

La suite usa `unittest` de la biblioteca estándar. `tests/` cubre el sistema nativo, el
subsistema LC-3, el IDE y los programas de demostración de la IDE. El benchmark comparativo y
el benchmark nativo tienen suites propias, aparte (ver [§1](#1-cómo-ejecutarlas) y
[§9](#9-benchmark-nativo)). Las pruebas automatizadas (`tests/`) son
distintas de los [programas de demostración](PROGRAMAS.md). Los programas se verifican a
sí mismos al ejecutarlos. La suite los usa en `test_programs.py` (rutina `INSERTION_SORT`
y programa completo), `test_ide_build.py` (los siete se ensamblan y se comparan con sus
`.bin`) y `test_ide_run.py` (los siete `.bin` se ejecutan y se comparan mensaje,
instrucciones y memoria escrita).

## 1. Cómo ejecutarlas

Desde la raíz del proyecto:

```bash
python3 -m unittest discover -s tests -t . -v            # suite de tests/ (2228)
python3 -m unittest discover -v                          # desde la raíz: tests/, benchmark_comparativo/ y benchmark_nativo/
python3 -m unittest tests.test_cpu -v                    # un módulo
python3 -m unittest tests.test_programs.TestSignedAddressRegression -v   # una clase
```

Los dos primeros comandos **no** son equivalentes. `discover` sin `-s`, desde la raíz,
descubre también los paquetes `benchmark_comparativo/` (241 pruebas de E1–E11 y 29 de S1,
`test_seno_taylor`) y `benchmark_nativo/` (163). El total de descubrimiento es, entonces,
**2661** (2228 + 241 + 29 + 163). Los recuentos de este documento se obtuvieron **cargando**
las pruebas con `unittest`, sin ejecutarlas (el último, en la revisión de la documentación de
diciembre de 2026); las 2661 nunca se ejecutaron juntas. Antes de las pruebas de las demos de
la IDE y del benchmark nativo, el total era 2447 (2177 + 241 + 29). Salvo §9, este documento
describe la suite de `tests/`.

### Niveles de ejecución

Sin el benchmark nativo, ejecutar todo llevaba unos 50 minutos en el equipo de desarrollo: es
la suma de tres mediciones locales separadas de la tabla de abajo (72 s de `tests/`, 1478 s de
E1–E11 y 1462 s de S1), no una ejecución conjunta. El benchmark nativo agrega varios minutos
más (no hay una medición local registrada; ver la tabla). Casi todo el tiempo se va en unas
pocas pruebas de los benchmarks. Para el trabajo diario se separa en dos grupos que, juntos,
cubren toda la suite:

| Nivel | Qué incluye | Cuándo usarlo |
|---|---|---|
| **Rápida** | `tests/` completo; del comparativo, `test_medicion`, `test_mcd`, `test_desplazamientos`, `test_multiplicacion`, `test_multiplicacion_n2`, `test_sumover`, `test_fromhex` y `test_raiz_nonrestoring`; de S1, solo las clases `ModeloTest`, `DivisionDirectaTest` y `R7Test` | Durante el desarrollo |
| **Extendida** | Del comparativo, `test_division`, `test_booth`, `test_exp_rapida`, `test_potencia_q8` y `test_seno_taylor` completo; el benchmark nativo completo (cinco módulos) | Después de cambiar código compartido (`medicion.py`, los simuladores, los ensambladores, `lc3/`) o el benchmark nativo |
| **Completa** | Todo lo que descubre `unittest` desde la raíz | Es la referencia antes de cerrar una etapa o preparar la entrega |

Rápida + extendida cubren exactamente la suite completa. Lo único que se repite son las tres
clases rápidas de S1, que la extendida vuelve a ejecutar con el resto de `test_seno_taylor`.
Ningún grupo omite pruebas: la separación es solo una elección de comandos.

Comandos, desde la raíz del proyecto. `LC3_BENCHMARK_DIR` es la carpeta del benchmark de la
cátedra; en el equipo de desarrollo es `/home/gregor/Escritorio/benchmark_actual` (en otro
equipo, reemplazarla por la ruta correspondiente):

```bash
# Rápida (dos comandos)
LC3_BENCHMARK_DIR=/home/gregor/Escritorio/benchmark_actual python3 -B -m unittest discover -s tests -t .
LC3_BENCHMARK_DIR=/home/gregor/Escritorio/benchmark_actual python3 -B -m unittest \
  benchmark_comparativo.test_medicion benchmark_comparativo.test_mcd \
  benchmark_comparativo.test_desplazamientos benchmark_comparativo.test_multiplicacion \
  benchmark_comparativo.test_multiplicacion_n2 benchmark_comparativo.test_sumover \
  benchmark_comparativo.test_fromhex benchmark_comparativo.test_raiz_nonrestoring \
  benchmark_comparativo.test_seno_taylor.ModeloTest \
  benchmark_comparativo.test_seno_taylor.DivisionDirectaTest \
  benchmark_comparativo.test_seno_taylor.R7Test

# Extendida (dos comandos)
LC3_BENCHMARK_DIR=/home/gregor/Escritorio/benchmark_actual python3 -B -m unittest \
  benchmark_comparativo.test_division benchmark_comparativo.test_booth \
  benchmark_comparativo.test_exp_rapida benchmark_comparativo.test_potencia_q8 \
  benchmark_comparativo.test_seno_taylor
LC3_BENCHMARK_DIR=/home/gregor/Escritorio/benchmark_actual python3 -B -m unittest \
  benchmark_nativo.test_construir benchmark_nativo.test_arnes \
  benchmark_nativo.test_piloto benchmark_nativo.test_impresion \
  benchmark_nativo.test_driver_auto

# Completa
LC3_BENCHMARK_DIR=/home/gregor/Escritorio/benchmark_actual python3 -B -m unittest discover -v
```

Sin la carpeta del benchmark las pruebas que la necesitan se omiten (§2) y el resultado es
`OK (skipped=N)`: conviene mirar N antes de dar una ejecución por buena.

**Tiempos medidos.** Son mediciones de un entorno concreto, no garantías: dependen del equipo
y de la versión de Python.

| Prueba | Tests | Tiempo | Entorno |
|---|---:|---:|---|
| `tests/` completo, con la IDE gráfica | 2177 | 71,905 s, `OK`, sin pruebas omitidas | Linux Mint, Python 3.10.12 (equipo de desarrollo) |
| `test_raiz_nonrestoring` (E6, rápida) | 24 | 51,326 s | Linux Mint, Python 3.10.12 |
| `test_division` (E5, extendida) | 22 | 104,905 s | Linux Mint, Python 3.10.12 |
| `test_potencia_q8` (E11, extendida) | 24 | 518,858 s | Linux Mint, Python 3.10.12 |
| `test_seno_taylor` completo (S1, extendida) | 29 | 1461,887 s | Linux Mint, Python 3.10.12 |
| Regresión del comparativo, 12 módulos de E1–E11 | 241 | 1478,322 s | Linux Mint, Python 3.10.12 |
| `test_booth` (E9) y `test_exp_rapida` (E10) | 24 y 25 | 102,6 s y 336,5 s | Entorno de desarrollo del benchmark comparativo, Python 3.13 |
| `test_driver_auto.Operacion3y5Test` (benchmark nativo) | 7 | 419,7 s | Entorno aislado de desarrollo del benchmark nativo, Python 3.13 |
| `test_driver_auto`, `test_arnes`, `test_piloto` y `test_impresion` (benchmark nativo) | 140 | 766,951 s | Entorno aislado de desarrollo del benchmark nativo, Python 3.13 |

E6 queda en la rápida pese a sus 51 s; E5, en la extendida. Al ejecutar las pruebas gráficas,
Qt puede escribir `This plugin does not support propagateSizeHints()`: es una advertencia de
la plataforma, no un error.

**Total de `tests/`: 2228 pruebas** (recuento de `unittest`, por carga):

| Grupo | Archivos | Pruebas |
|---|---|---|
| Sistema nativo (`test_*.py` sin prefijo `ide`/`lc3`/`demos`) | 16 | 1173 |
| Subsistema LC-3 (`test_lc3_*.py`) | 23 | 493 |
| IDE (`test_ide_*.py`) | 20 | 511 |
| Demos de la IDE (`test_demos_*.py`) | 2 | 51 |
| **Total** | **61** | **2228** |

**Requisitos:**

- Todas las pruebas, salvo las gráficas, usan solo la biblioteca estándar.
- Las **pruebas gráficas** del IDE (217, en los nueve archivos `test_ide_ui_*.py` salvo
  `test_ide_ui_styles.py`) necesitan PySide6 (`pip install -r requirements-gui.txt`, ver
  el [README](../README.md#5-instalación)). Sin PySide6 se omiten y el resto
  de la suite pasa igual.
- Las pruebas del benchmark LC-3 necesitan la carpeta del benchmark (ver
  [§2](#2-pruebas-omitidas) y [§5](#5-benchmark-lc-3)).
- `test_ide_build.py` y `test_ide_run.py` usan los siete `.bin` de los programas de
  demostración, que se versionan junto con sus fuentes (`.gitignore` excluye los demás
  `.bin`, con una excepción para estos siete). Si faltan, esas pruebas fallan; se regeneran
  con los comandos de PROGRAMAS.md y deben coincidir byte a byte con los versionados.

`unittest` cuenta las pruebas omitidas dentro del total (`Ran N tests`) y las informa
aparte (`OK (skipped=K)`).

## 2. Pruebas omitidas

Algunas pruebas se omiten (`skipped`) cuando su condición no se cumple. No son fallas.

| Condición | Pruebas | Archivos |
|---|---|---|
| PySide6 no está instalado | 217 | `test_ide_ui_assembly`, `_debug`, `_editor`, `_execution`, `_input`, `_lifecycle`, `_native`, `_tabs`, `_window` |
| No se encuentra la carpeta del benchmark | 56 | `test_lc3_benchmark` (29), `test_lc3_linker_benchmark` (12), `test_lc3_assembler` (6), `test_lc3_cpu_benchmark` (4), `test_lc3_toolchain` (3), `test_lc3_cli` (2) |
| No existe `/home/gregor/Escritorio/benchmark_actual/main_grupo27.asm` | 1 | `test_ide_execution` (usa esa ruta fija, no `LC3_BENCHMARK_DIR`) |
| Windows o usuario `root` (los permisos POSIX no se aplican) | 6 | `test_assembler_cli` (3), `test_simulator_cli` (1), `test_writer` (1), `test_ide_documents` (1) |
| Windows (permisos POSIX) | 2 | `test_ide_documents` |
| No existe `/dev/full` (sistemas que no son Linux) | 1 | `test_assembler_cli` |
| Windows o no hay un shell `sh` | 1 | `test_assembler_cli` |
| El sistema no permite crear enlaces simbólicos o duros (se decide al ejecutar) | hasta 11 | `test_assembler_cli` (6 simbólicos, 1 duro), `test_ide_documents` (2), `test_ide_files` (1 simbólico, 1 duro), `test_ide_build` (1) |
| La plataforma gráfica no activó la ventana (atajos reales con `QTest`) | 1 | `test_ide_ui_debug` (`test_f5_key`) |

**Carpeta del benchmark.** Los 38 archivos originales no están en el repositorio. Las
pruebas los buscan en la carpeta indicada por la variable de entorno
`LC3_BENCHMARK_DIR` y, si no está definida, en `/home/gregor/Escritorio/benchmark_actual`
(la del equipo de desarrollo). En otro equipo:

```bash
LC3_BENCHMARK_DIR=/ruta/al/benchmark python3 -m unittest discover -s tests -t . -v
```

La carpeta debe contener `main_grupo27.asm` y `lib/` con los 37 módulos. Las pruebas
solo leen esos archivos. El benchmark comparativo usa la misma variable solo para sus
referencias de nivel 3; sin la carpeta, esas clases de prueba se omiten (ver su
[README](../benchmark_comparativo/README.md#guía-rápida)).

## 3. Organización

### Sistema nativo

| Archivo | Tests | Qué verifica |
|---|---|---|
| **ISA** | | |
| `test_isa.py` | 35 | Constantes, tabla de las 26 instrucciones, operandos, coherencia con los demás módulos y ausencia de dependencias circulares |
| `test_isa_fields.py` | 47 | Que cada formato cubra los 16 bits sin superposiciones, que el decodificador use esa tabla y que los rangos del parser quepan en los campos |
| **Simulador** | | |
| `test_registers.py` | 36 | Registros, PC, IR, N/Z/P, comparación con signo |
| `test_memory.py` | 19 | Rango, Little Endian, registro de escrituras |
| `test_decoder.py` | 55 | Cada formato, signo de los campos, campos y opcodes reservados |
| `test_cpu.py` | 107 | Semántica de cada instrucción, banderas, alineación, TRAP, límite de ejecución, contadores, excepciones precisas |
| `test_loader.py` | 56 | Formato binario, límites de memoria, ida y vuelta con el writer |
| `test_runner.py` | 91 | Estados de finalización, E/S, conteo, aislamiento entre ejecuciones |
| `test_simulator_cli.py` | 101 | Argumentos, separación stdout/stderr, entrada, códigos de salida, ejecución como proceso real |
| **Ensamblador** | | |
| `test_parser.py` | 99 | Léxico, etiquetas, registros, literales, rangos, variantes de BR, directivas |
| `test_symbols.py` | 145 | Direcciones, alineación y relleno, reglas de `.ORIG`, `.END` opcional, externos, límites de memoria |
| `test_encoder.py` | 94 | Palabras generadas, ida y vuelta con el decodificador, offsets relativos al PC, directivas, externos, ejecución en la CPU |
| `test_assembler.py` | 53 | `assemble()` de principio a fin, propagación de errores |
| `test_writer.py` | 53 | Formato del archivo, rutas, integridad ante errores |
| `test_assembler_cli.py` | 172 | Argumentos, ruta de salida, protección del fuente, `--external`, ejecución como proceso real |
| **Programas** | | |
| `test_programs.py` | 10 | Rutina `INSERTION_SORT` y programa `insertion_sort.asm` (sección 4) |
| **Total** | **1173** | |

Los recuentos son los métodos `test_*` de cada archivo.

### Subsistema LC-3

| Archivo | Pruebas | Qué verifica |
|---|---|---|
| `test_lc3_isa.py`, `test_lc3_bits.py`, `test_lc3_errors.py` | 34, 7, 6 | Definición de la ISA y del perfil, utilidades de bits, excepciones |
| `test_lc3_memory.py`, `test_lc3_decoder.py`, `test_lc3_registers.py` | 26, 21, 11 | Memoria y región de dispositivos; decodificación de las 65 536 palabras; registros |
| `test_lc3_lexer.py`, `test_lc3_parser.py`, `test_lc3_symbols.py`, `test_lc3_encoder.py` | 27, 35, 17, 26 | Las etapas del ensamblador |
| `test_lc3_object_module.py`, `test_lc3_assembler.py` | 6, 24 | Contrato con el linker; ensamblador completo y los 38 archivos del benchmark |
| `test_lc3_linker.py`, `test_lc3_linker_benchmark.py` | 51, 12 | Linker con módulos controlados y con el benchmark |
| `test_lc3_cpu.py`, `test_lc3_traps.py`, `test_lc3_runner.py` | 39, 21, 12 | Instrucciones, TRAP y consola, carga e integración |
| `test_lc3_cpu_contract.py`, `test_lc3_cpu_benchmark.py` | 21, 4 | Contrato de `step()`/`run()`/`result()`; CPU con el benchmark |
| `test_lc3_toolchain.py`, `test_lc3_cli.py` | 31, 17 | Construcción con bibliotecas bajo demanda; `python3 -m lc3` |
| `test_lc3_benchmark.py` | 38 | Validación integral de la fase 6 ([§5](#5-benchmark-lc-3)) |
| `test_lc3_structure.py` | 7 | Separación entre LC-3, el sistema nativo y el IDE |

### IDE

| Archivo | Pruebas | Qué verifica |
|---|---|---|
| `test_ide_build.py`, `test_ide_run.py`, `test_ide_files.py` | 27, 22, 18 | Núcleo nativo equivalente a las CLI: mismos bytes, misma salida, mismos errores |
| `test_ide_documents.py`, `test_ide_syntax.py`, `test_ide_compat.py` | 41, 24, 3 | Documentos y programas protegidos; análisis léxico del resaltado; compatibilidad con Python 3.10 |
| `test_ide_toolchains.py` | 33 | Capa común de los dos toolchains y sesiones de ejecución |
| `test_ide_assembly.py`, `test_ide_execution.py` | 20, 78 | Lógica de Ensamblar y controlador de ejecución, sin Qt |
| `test_ide_structure.py`, `test_ide_ui_styles.py` | 19, 9 | Separación de capas; estilos y contrato de los diálogos, sin Qt |
| `test_ide_ui_window.py`, `test_ide_ui_tabs.py`, `test_ide_ui_editor.py` | 22, 35, 15 | Ventana, explorador, pestañas y editor (gráficas) |
| `test_ide_ui_assembly.py` | 18 | Selector de arquitectura, Ensamblar y Problemas (gráficas) |
| `test_ide_ui_execution.py`, `test_ide_ui_input.py`, `test_ide_ui_debug.py` | 30, 27, 31 | Ejecución LC-3, entrada interactiva, Paso, Pausar y Continuar (gráficas) |
| `test_ide_ui_native.py`, `test_ide_ui_lifecycle.py` | 30, 9 | Ejecución nativa en `QThread` y ciclo de vida: cierres, cambios de arquitectura, recargas (gráficas) |

### Demos de la IDE

| Archivo | Pruebas | Qué verifica |
|---|---|---|
| `test_demos_ide.py` | 15 | Par introductorio (5 × 3) de `demos_ide/`: ensamblado y ejecución con las herramientas reales y con `ide.core.toolchains`, salida, memoria e instrucciones; variante con B = 4 |
| `test_demos_algoritmos.py` | 36 | Pares Booth y seno: productos contra la aritmética de Python, valores Q8.8 contra el mismo cálculo en Python e instrucciones; Booth usa la medición del benchmark comparativo |

Las cantidades de instrucciones que cita [demos_ide/README.md](../demos_ide/README.md) son las
que exigen estas pruebas.

### Tipos de prueba

- **Unitarias:** cada módulo por separado. `test_cpu.py` y `test_decoder.py` usan palabras de
  máquina escritas a mano, para no depender del ensamblador.
- **De integración:**
  - ida y vuelta encoder ↔ decoder y writer ↔ loader;
  - programas ensamblados que se ejecutan en la CPU (`test_encoder`);
  - loader + runner. `test_loader.py`, `test_runner.py` y `test_simulator_cli.py` usan el
    ensamblador para generar algunos de sus programas.
- **De proceso real:** las dos CLI se ejecutan como `python3 -m …` y se comprueban su salida y
  su código de retorno, incluida la tubería `assembler && simulator`.
- **De programas Assembly del repositorio:** `test_programs.py` (Insertion Sort en detalle)
  y `test_ide_build.py` / `test_ide_run.py` (los siete programas y sus `.bin`).
- **Del subsistema LC-3:** la mayoría usa Assembly LC-3 real que pasa por el ensamblador;
  las del benchmark leen los 38 originales sin modificarlos.
- **Del IDE sin Qt:** el núcleo se compara con las CLI reales; la lógica de Ensamblar y
  de ejecución se prueba con llamadas deterministas, sin temporizadores.
- **Gráficas del IDE:** usan la plataforma `offscreen` de Qt (sin ventanas en pantalla;
  se respeta `QT_QPA_PLATFORM` si ya está definida), de modo que corren sin monitor. Los
  diálogos se reemplazan por respuestas preparadas (`FakePrompter`): una pregunta no
  prevista hace fallar la prueba. Las esperas procesan eventos hasta que se cumple una
  condición, con un tiempo máximo; la ejecución nativa se sincroniza con
  `threading.Event`.

## 4. Pruebas de los programas (`test_programs.py`)

**Cómo prueba la rutina:**
- Extrae `INSERTION_SORT` del `insertion_sort.asm` real, no de una copia.
- La ensambla con un llamador mínimo y la ejecuta en la CPU del simulador.
- Usa una `Memory` que registra cada escritura.

**Qué ejecuta.** En total, 224 ejecuciones de la rutina:
- casos fijos y aleatorios, generados con semilla fija y por lo tanto reproducibles;
- en las bases `x4000`, `x7FF0`, `x7FFE`, `x8000`, `x8002` y `xFFE0`;
- y con arreglos que terminan justo en `xFFFF`.

**Qué verifica.** En 217 de esas ejecuciones se comprueba el contrato completo:
- el resultado es igual a `sorted()`;
- no hubo escrituras fuera del arreglo, y los 16 bytes de cada lado no cambiaron (menos si el
  arreglo está junto al final de la memoria);
- se conservaron `R0`, `R6` y `R7`, los registros que el contrato garantiza (ver la tabla de
  registros en [PROGRAMAS.md](PROGRAMAS.md#contrato-de-la-rutina-insertion_sort));
- la ejecución terminó en el `HALT` del llamador, sin errores.

Las 7 restantes solo miden el costo (3) o forman parte de la meta-prueba de regresión (4), que
comprueba el resultado y las escrituras, pero no los registros.

**Qué no verifica:**
- Se registran solo las **escrituras**, no las lecturas. Que la rutina no lea fuera del arreglo
  surge de inspeccionar el código, no de estos tests.
- No comprueba `R1`–`R5` ni las banderas, que el contrato no garantiza.

**Pruebas específicas:**
- **Regresión del error de comparar direcciones con signo**, con el arreglo en `x7FFE` y en
  `x8000`. Incluye una meta-prueba que reintroduce ese error en la rutina y verifica que la
  regresión lo detecta.
- **Igualdad y costo:** con elementos iguales, el costo es el mismo que con un arreglo
  ordenado, es decir, que no se desplazan. Además, el orden inverso cuesta más que el
  ordenado.
- **Programa completo:** debe imprimir exactamente `OK: INSERTION SORT - 10 CASOS`. Si se
  altera un valor esperado, debe imprimir `ERROR SORT: CONTENIDO`.

## 5. Benchmark LC-3

```bash
python3 -m benchmark_lc3.run_benchmark                              # carpeta por defecto
python3 -m benchmark_lc3.run_benchmark --benchmark /ruta/al/benchmark
LC3_BENCHMARK_DIR=/ruta/al/benchmark python3 -m benchmark_lc3.run_benchmark
```

Escribe el informe en `benchmark_lc3/resultados/` y termina con el código 0 si no hay
fallos reales, 1 si los hay y 2 si no encuentra la carpeta. La interpretación completa
(niveles N1–N5, drivers C5, operaciones C6, raíces independientes) está en
[LC3_BENCHMARK.md](LC3_BENCHMARK.md). En resumen:

| Estado | Significado |
|---|---|
| OK | el nivel o el caso se cumple |
| ERROR | no se cumple |
| BLOQUEADO | no se puede decidir: falta una referencia o un contrato (el informe dice cuál) |
| NO APLICA | el nivel no corresponde a ese archivo |

N5 se evalúa contra los contratos escritos de cada módulo, no contra salidas oficiales de
la cátedra, que todavía no existen; BLOQUEADO no equivale a aprobado. Las pruebas manuales
adicionales están en
[LC3_BENCHMARK.md §11](LC3_BENCHMARK.md#11-pruebas-manuales-adicionales).

**Diferencias conocidas, no regresiones.** El informe muestra ERROR en los casos
`C5-g3-1`, `C5-g3-2` y `C6-14`. Provienen de un defecto del propio benchmark: la rutina
`MULTIPLICARSHIFTANDADD` de `g3_MultiplicacionSHIFTandADD.asm` produce un acarreo
espurio (ver [LC3_BENCHMARK.md §8](LC3_BENCHMARK.md#8-diferencias-n5-encontradas)). Están
registradas en `manifest.json` (`diferencias_conocidas`) y no cuentan como fallos reales:
el código de salida sigue siendo 0. Son fallos reales (código 1): cualquier ERROR en
N1–N4, en los escenarios de integración o en las huellas; un ERROR de contrato que no esté
registrado; y una diferencia conocida que deje de reproducirse.

## 6. Casos límite cubiertos (sistema nativo)

| Componente | Casos |
|---|---|
| Ensamblador | Rangos de cada campo en sus extremos; alcance máximo de `BR`, `JSR` y `LEA` hacia adelante y hacia atrás; destinos impares; relleno tras cadenas; `.ORIG` impar o fuera de lugar; programa que llena la memoria; externos inválidos |
| Simulador | Overflow modular; `CMP` en los extremos; desplazamientos de 0 y 15; extensión de signo; accesos en `xFFFF`; fetch y saltos a direcciones impares; `JSRR R7`; opcodes y campos reservados; fin de entrada en `GETC`; `PUTS` sin terminador |
| Programas | Arreglos que cruzan `x8000` o terminan en `xFFFF`; `n = 0` y `n = 1`; elementos extremos y repetidos |

## 7. Sin cobertura automatizada

- `06_booth.asm` (`MUL_Q78`), incluido el caso M = −32768: no tiene pruebas propias de la
  rutina; se valida con su harness de 18 casos, cuyo mensaje `OK` comprueba
  `test_ide_run.py`.
- Los programas 01 a 05: solo se comprueban su mensaje `OK`, sus instrucciones y su memoria
  escrita (`test_ide_run.py`); no hay pruebas por rutina.

## 8. Resultados obtenidos

| Verificación | Entorno | Resultado |
|---|---|---|
| Suite de `tests/` (2177), con la IDE gráfica | Equipo local de desarrollo: Linux Mint, Python 3.10.12, PySide6 6.12.1 | 2177 tests `OK`, sin pruebas omitidas. Validada al cerrar la fase 7 y ejecutada de nuevo por el autor: 71,905 s |
| Benchmark LC-3 | Equipo local de desarrollo: Python 3.10.12 | código de salida 0, sin fallos reales |
| Benchmark comparativo, 12 módulos de prueba (241) | Equipo local de desarrollo: Linux Mint, Python 3.10.12 | 241 tests `OK` en 1478,322 s (ejecutada por el autor; comando en [benchmark_comparativo/README.md](../benchmark_comparativo/README.md#guía-rápida)) |
| S1, `test_seno_taylor` (29) | Equipo local de desarrollo: Linux Mint, Python 3.10.12 | 29 tests `OK` en 1461,887 s (ejecutada por el autor) |
| Benchmark nativo, etapa N12: `test_driver_auto`, `test_arnes`, `test_piloto`, `test_impresion` (131) | Equipo local de desarrollo: Linux Mint, Python 3.10.12 | 131 tests `OK` (informado por el autor) |
| Benchmark nativo, etapa N13 (5 de diciembre de 2026): los mismos cuatro módulos (140) y `Operacion3y5Test` (7) | Equipo local de desarrollo: Linux Mint, Python 3.10.12 | 140 y 7 tests `OK` (informado por el autor) |

La ejecución de `tests/` registrada (2177) es anterior a las 51 pruebas de las demos de la IDE;
para la suite actual de 2228 no hay un resultado local registrado en este documento.
`test_construir` (23 pruebas del benchmark nativo) tampoco tiene un resultado registrado aquí.

Resultados históricos de la suite nativa (1173 pruebas, antes de incorporar LC-3 y el
IDE):

| Verificación | Entorno | Resultado |
|---|---|---|
| Suite completa | Desarrollo: Linux Mint, Python 3.10.12 (según el autor; no se repitió en la revisión) | `Ran 1173 tests` … `OK` |
| Suite completa | Revisión externa de la documentación (no el equipo de desarrollo): Linux, Python 3.13.18, usuario `root` | `Ran 1173 tests` … `OK (skipped=5)`: 1168 aprobados, 0 fallidos, 0 errores; omitidos los 5 de permisos |
| Suite completa | Revisión externa de la documentación (no el equipo de desarrollo): Linux, Python 3.13.18, usuario sin privilegios | `Ran 1173 tests` … `OK`: 1173 aprobados, ninguno omitido |
| Suite completa con `-W error` | Revisión externa de la documentación (no el equipo de desarrollo): usuario `root` | `OK (skipped=5)`: no hay advertencias |
| Siete programas | Revisión externa de la documentación (no el equipo de desarrollo): Python 3.13.18 | Mensaje `OK` y `HALTED (HALT)`, con los valores de la tabla de [PROGRAMAS.md](PROGRAMAS.md#cómo-ejecutarlos). Los `.bin` regenerados son idénticos a los del repositorio |

## 9. Benchmark nativo

Pruebas de `benchmark_nativo/` (163 en total, recuento por carga):

| Módulo | Pruebas | Qué verifica |
|---|---:|---|
| `test_construir` | 23 | Constructor de imágenes nativas a partir de módulos y comprobación de la ABI con `llamar()` |
| `test_arnes` | 43 | Arnés de ejecución LC-3 y nativa: estados finales, contadores y comparación byte a byte |
| `test_piloto` | 17 | Piloto: g4 `EXP_RAPIDA` y g21 seno de Taylor contra los originales |
| `test_impresion` | 18 | Cadena de impresión nativa contra las rutinas LC-3 originales |
| `test_driver_auto` | 62 | Menú automático: bloque real, pendientes, ABI y cada operación integrada, con los barridos exhaustivos de las operaciones 1, 3, 5 y 23 |

- Necesitan la carpeta del benchmark de la cátedra (`LC3_BENCHMARK_DIR`); sin ella, las clases
  que la usan se omiten.
- `test_driver_auto` es costosa (ver los tiempos de §1); los barridos de 65 536 entradas
  ejecutan cientos de millones de instrucciones en los simuladores.
- Qué compara cada prueba y con qué criterio: [benchmark_nativo/README.md](../benchmark_nativo/README.md).
