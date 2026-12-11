# Arquitectura del repositorio

Cómo está organizado el proyecto y cómo se conectan sus partes. La especificación de la
máquina nativa está en [ISA.md](ISA.md); el subsistema LC-3, en [LC3.md](LC3.md); el uso
del IDE, en [IDE.md](IDE.md).

## 1. Componentes

| Componente | Qué es | Dónde está |
|---|---|---|
| ISA nativa | La especificación: registros, memoria, formatos, opcodes, semántica | `simulator/isa.py` (definiciones) y `simulator/cpu.py` (semántica) |
| Ensamblador nativo | Traduce Assembly a un archivo binario | `assembler/` |
| Simulador nativo | Ejecuta ese binario. **No interpreta Assembly** | `simulator/` |
| Subsistema LC-3 | Ensamblador, linker, CPU y CLI de LC-3, independiente del sistema nativo | `lc3/` |
| IDE (Lab3C Studio) | Editor, ensamblado y ejecución con cualquiera de las dos arquitecturas | `ide/` |
| Validación del benchmark | Valida `lc3/` con los 38 archivos del benchmark de la cátedra | `benchmark_lc3/` |
| Benchmark comparativo | Experimentos propios E1–E11 y S1: rutinas escritas por separado para la ISA nativa y para LC-3, y medidas en instrucciones dinámicas. No traduce ni porta programas entre las dos ISA | `benchmark_comparativo/` |
| Benchmark nativo | Traducción a la ISA nativa del recorrido automático del menú de la cátedra (14 de 23 operaciones) y comparación con el original LC-3 | `benchmark_nativo/` |
| Demos de la IDE | Tres pares de programas LC-3 y nativos con el mismo algoritmo | `demos_ide/` |
| Pruebas | Suite `unittest` de todo el proyecto | `tests/`, y los `test_*.py` de `benchmark_comparativo/` y `benchmark_nativo/` |

## 2. Flujo del sistema nativo

```
programa.asm
   │  python3 -m assembler programa.asm
   ▼
parser ──► symbols (1.ª pasada) ──► encoder (2.ª pasada) ──► writer
   │
   ▼
programa.bin = [origen, 2 bytes LE][imagen de memoria]
   │  python3 -m simulator programa.bin
   ▼
loader ──► runner ──► CPU (fetch ─► decode ─► execute) ──► salida del programa + resumen
```

El **archivo binario** es el único contrato entre el ensamblador y el simulador nativos.
Su formato está en [ENSAMBLADOR.md](ENSAMBLADOR.md#7-archivo-binario). El flujo LC-3
(ensamblador → linker → imagen en memoria → CPU) está en
[LC3.md §3](LC3.md#3-flujo-de-construcción-y-ejecución).

## 3. Directorios y módulos

```
Lab3C/
├── assembler/                    Ensamblador nativo
├── simulator/                    Simulador nativo y definición de la ISA
├── lc3/                          Subsistema LC-3 (ensamblador, linker, CPU, CLI)
├── ide/                          IDE Lab3C Studio (núcleo sin Qt + interfaz PySide6)
├── benchmark_lc3/                Validación del subsistema LC-3 con el benchmark
├── benchmark_comparativo/        Benchmark comparativo E1–E11 y S1 (ISA nativa frente a LC-3)
├── benchmark_nativo/             Recorrido automático del menú de la cátedra en la ISA nativa
├── demos_ide/                    Pares de programas LC-3 y nativos para mostrar la IDE
├── tests/                        Suite unittest (61 archivos de prueba y 3 de apoyo)
├── docs/                         Esta documentación
├── 01_aritmetica_logica.asm      ┐
├── 02_desplazamientos.asm        │ Programas de demostración de la ISA nativa
├── 03_comparaciones_saltos.asm   │
├── 04_memoria.asm                │
├── 05_subrutinas.asm             ┘
├── 06_booth.asm                  Multiplicación Booth Q7.8
├── insertion_sort.asm            Insertion Sort
├── *.bin                         Binarios de los siete programas (versionados; ver §10)
├── requirements-gui.txt          Dependencia opcional del IDE (PySide6)
├── .gitignore
└── README.md
```

Los 38 archivos del benchmark LC-3 **no** están en el repositorio: se leen de una carpeta
externa (ver [PRUEBAS.md §5](PRUEBAS.md#5-benchmark-lc-3)).

### Ensamblador nativo (`assembler/`)

| Módulo | Responsabilidad |
|---|---|
| `parser.py` | Texto → `Program`, un árbol inmutable. Valida la sintaxis, los operandos y sus rangos contra `isa.py`. Acumula todos los errores |
| `symbols.py` | Primera pasada: asigna direcciones, arma la tabla de etiquetas, inserta el relleno de alineación y valida `.ORIG` y los límites de memoria |
| `encoder.py` | Segunda pasada: codifica las instrucciones y directivas y resuelve los offsets relativos al PC y los símbolos externos |
| `assembler.py` | `assemble(texto, external_symbols=None)`: encadena las tres etapas |
| `writer.py` | Escribe el archivo binario |
| `__main__.py` | Interfaz de línea de comandos |

### Simulador nativo (`simulator/`)

| Módulo | Responsabilidad |
|---|---|
| `isa.py` | Constantes, formatos, campos de bits, tabla de las 26 instrucciones y vectores TRAP. Solo definiciones |
| `decoder.py` | Palabra de 16 bits → `DecodedInstruction`. No ejecuta |
| `registers.py` | `R0`–`R7`, `PC`, `IR` y `N/Z/P` |
| `memory.py` | 64 KiB, acceso por byte y por palabra, registro de direcciones escritas |
| `traps.py` | Servicios GETC, OUT, PUTS y HALT |
| `cpu.py` | Ciclo de ejecución y semántica de cada instrucción |
| `loader.py` | Archivo binario → `LoadedProgram` |
| `runner.py` | Ejecuta un programa en una CPU nueva y devuelve un `RunResult` |
| `__main__.py` | Interfaz de línea de comandos |

## 4. Dependencias entre componentes

**Sistema nativo**

- El simulador **nunca** importa el paquete `assembler`: los dos programas son
  independientes, como pide la consigna.
- El ensamblador importa solamente `simulator/isa.py`, para no duplicar la tabla de
  instrucciones ni la posición de los campos. Ese módulo contiene solo definiciones: no
  ejecuta nada ni importa otros módulos del proyecto.
- Dentro del simulador:
  - `__main__` usa `loader` y `runner`;
  - `runner` usa `cpu`, `loader` (`LoadedProgram`), `registers` y `traps`;
  - `cpu` usa `isa`, `decoder`, `registers`, `memory` y `traps`;
  - `loader`, `decoder` y `traps` usan `isa`;
  - `memory` y `registers` no importan otros módulos del proyecto.

  `loader` no depende de la CPU: solo lee y valida el archivo.

**Separación entre el sistema nativo, LC-3 y el IDE.** Reglas verificadas por
`tests/test_ide_structure.py` y `tests/test_lc3_structure.py`:

| Regla | Prueba que la verifica |
|---|---|
| `assembler/` y `simulator/` no importan `ide` | `test_ide_structure` |
| `assembler/`, `simulator/` e `ide/` no importan `lc3`, salvo `ide/core/toolchains.py` | `test_lc3_structure` y `test_ide_structure` |
| `lc3/` no importa `ide`, `assembler` ni `simulator` | `test_ide_structure` |
| `lc3/` solo depende de la biblioteca estándar y del propio proyecto | `test_lc3_structure` |
| `ide/core/` no importa Qt ni `ide.ui`; solo la biblioteca estándar, `assembler`, `simulator` y (solo `toolchains.py`) `lc3` | `test_ide_structure` |
| Solo `ide/ui/` importa PySide6 | `test_ide_structure` |
| `python3 -m ide --check` funciona sin PySide6 | `test_ide_structure` |

`test_lc3_structure.py` conserva una política histórica que permitiría importar
`Registers` y `to_signed16` de `simulator.registers`; `test_ide_structure.py` la deja sin
efecto, porque prohíbe cualquier import de `simulator` desde `lc3/`. El código actual no
la usa.

**Dependencias externas:** el sistema nativo, el subsistema LC-3, la validación del
benchmark, los benchmarks comparativo y nativo y las pruebas no gráficas usan solo la
biblioteca estándar de Python. La única dependencia externa es PySide6, opcional, para la interfaz del
IDE (`requirements-gui.txt`).

## 5. Subsistema LC-3 (`lc3/`)

| Módulo | Responsabilidad |
|---|---|
| `isa.py`, `bits.py`, `errors.py` | Definición única de la ISA LC-3 y su perfil (2.ª edición), utilidades de bits y excepciones |
| `object_module.py` | `ObjectModule`: contrato entre el ensamblador y el linker |
| `assembler/` | Ensamblador por módulo: `lexer`, `parser`, `symbols` (1.ª pasada), `encoder` (2.ª pasada), `assembler` (orquestador) |
| `linker/` | `resolver` (nombres, alias, dependencias), `layout` (distribución de memoria), `linker`, `image` (`LinkedImage`), `errors`. Ver [lc3/linker/README.md](../lc3/linker/README.md) |
| `simulator/` | `memory`, `decoder`, `registers`, `cpu`, `traps`, `console`, `result`, `errors`, `runner`. Ver [lc3/simulator/README.md](../lc3/simulator/README.md) |
| `toolchain.py` | Construcción con bibliotecas bajo demanda y ejecución: la única función de construcción, usada por la CLI y el IDE |
| `__main__.py` | `python3 -m lc3` |

## 6. IDE (Lab3C Studio)

El IDE tiene dos capas: un **núcleo** en Python puro (`ide/core/`) y la **interfaz** Qt
(`ide/ui/`). La lógica que no necesita Qt vive en módulos sin Qt, que se prueban sin
PySide6.

```
Qt:       main_window ─ tabs, explorer, bottom_panel, dialogs, editor/
             │
             ├── RunDriver (QTimer, LC-3) ─┐
             ├── NativeRunDriver (QThread) ┤
sin Qt:      ├── assembly.py ──────────────┤
             └── execution.py ─────────────┤   (ExecutionController)
                                           ▼
núcleo:   ide/core/toolchains.py ──► lc3.toolchain, lc3.simulator (sesiones)   (LC-3)
                                 └─► ide/core/build.py, run.py ──► assembler / simulator
```

`toolchains.py` usa además `simulator.runner` (estados de la ejecución nativa).

**Núcleo (`ide/core/`, sin Qt)**

| Módulo | Responsabilidad |
|---|---|
| `build.py`, `run.py` | Ensamblado y ejecución nativos, equivalentes a `python3 -m assembler` y `python3 -m simulator` |
| `toolchains.py` | Capa común de las dos arquitecturas: `NativeToolchain` y `LC3Toolchain`, resultados normalizados (`BuildReport`, `RunReport`) y sesiones de ejecución (`RunSession`) con capacidades declaradas. Única puerta de entrada a `lc3/` desde el IDE |
| `documents.py`, `files.py`, `project.py` | Carga y guardado de documentos (formato original, guardado atómico, cambios externos), lectura de archivos y programas protegidos |
| `syntax.py` | Análisis léxico de una línea para el resaltado |

**Interfaz (`ide/ui/`)**

| Módulo | Responsabilidad |
|---|---|
| `assembly.py` (sin Qt) | Acción Ensamblar: arquitectura activa, filas de Problemas, resumen |
| `execution.py` (sin Qt) | `ExecutionController`: una sola sesión, estados, acciones habilitadas, entrada, paso, pausa y detención (solo en sesiones LC-3, según las capacidades declaradas), ubicación y textos |
| `run_driver.py` | `RunDriver`: tramos LC-3 con un `QTimer` en el hilo de la interfaz. `NativeRunDriver`: ejecución nativa en un `QThread` (worker que solo recibe el trabajo; resultado por señales; registro de hilos) |
| `main_window.py` | Ventana: menús, acciones y su habilitación, conexión de las piezas, cierre |
| `bottom_panel.py` | Consola (con estilos y campo de entrada) y panel Problemas |
| `tabs.py`, `explorer.py`, `editor/` | Pestañas, explorador y editor con resaltado |
| `prompts.py`, `dialogs.py` | Preguntas al usuario (interfaz reemplazable en las pruebas) y su implementación Qt |
| `app.py`, `styles.py` | Arranque de la aplicación y estilos del editor |

`ide/__main__.py` es el punto de entrada (`python3 -m ide`): no importa PySide6 al
cargarse, para que `--check` funcione sin él.

## 7. Validación del benchmark (`benchmark_lc3/`)

| Módulo | Responsabilidad |
|---|---|
| `run_benchmark.py` | Línea de comandos (`python3 -m benchmark_lc3.run_benchmark`) |
| `harness.py` | Carga, niveles N1–N3, ejecución con cobertura, drivers |
| `casos_c5.py`, `casos_c6.py`, `casos_raices.py` | Casos por función pública, las 23 operaciones del menú y las raíces independientes |
| `escenarios.py`, `validacion.py`, `informe.py` | Ejecución de los escenarios, matriz N1–N5 e informes |
| `manifest.json` | Los 38 módulos, sus `sha256`, la configuración y las diferencias conocidas |
| `referencias/`, `adaptaciones/` | Salidas de la cátedra (todavía ninguna) y adaptaciones (ninguna) |
| `resultados/` | Generado por `run_benchmark` |

Depende solo de `lc3/`. Ver [LC3_BENCHMARK.md](LC3_BENCHMARK.md).

## 8. Benchmark comparativo (`benchmark_comparativo/`)

Mide cuántas instrucciones dinámicas necesita cada arquitectura para resolver el mismo
problema. Cada experimento tiene una rutina escrita a mano para cada ISA
(`programas/lc3/` y `programas/nativo/`), un módulo Python que arma los drivers, los casos y
las tablas, y su archivo de pruebas.

| Pieza | Responsabilidad |
|---|---|
| `medicion.py` | Construye y ejecuta en memoria, instrucción por instrucción, con las API de `lc3.toolchain`, `assembler` y `simulator`; cuenta instrucciones, saltos, accesos a datos y TRAP dentro y fuera de una ventana |
| `mcd.py`, `desplazamientos.py`, `multiplicacion.py`, `multiplicacion_n2.py`, `division.py`, `raiz_nonrestoring.py`, `fromhex.py`, `sumover.py`, `booth.py`, `exp_rapida.py`, `potencia_q8.py` | Un módulo por experimento (E2–E11) |
| `seno_taylor.py` | S1: seno de Taylor de g21 en cuatro variantes (LC-3 y nativa, con división por 4096 por restas o directa) |
| `test_*.py`, `validacion_e1/` | Pruebas de la medición y de cada experimento |

- Es distinto de `benchmark_lc3/`: no valida el subsistema LC-3 ni porta los 38 programas de
  la cátedra. Algunos experimentos reescriben, para las dos ISA, rutinas seleccionadas de esos
  programas, y pueden enlazar el módulo original desde `LC3_BENCHMARK_DIR` solo como referencia
  informativa (nivel 3).
- No modifica `lc3/`, `assembler/`, `simulator/`, `ide/` ni `benchmark_lc3/`.
- Metodología, comandos, síntesis y resultados: [benchmark_comparativo/README.md](../benchmark_comparativo/README.md).

## 9. Benchmark nativo (`benchmark_nativo/`)

Traduce a la ISA nativa el recorrido automático de `MAIN_MENU` (las operaciones del bloque
`programa_del_menu_completo` de `main_grupo27.asm`) y lo compara con el original LC-3. Como el
ensamblador nativo no tiene enlazador, arma las imágenes con un constructor propio.

| Pieza | Responsabilidad |
|---|---|
| `construir.py` | Constructor de imágenes nativas a partir de módulos (ensambla cada uno por separado con `assembler` y une los bytes); ABI de rutinas exportadas y `llamar()` |
| `arnes.py` | Construye y ejecuta el programa LC-3 (`lc3.toolchain`) y el nativo (`simulator`), y compara estado final y salida byte a byte |
| `impresion.py` | Cadena de impresión nativa del menú (`OUTVAL`, `TODEC`, `SUMOVER`, …) |
| `piloto.py` | Piloto con g4 `EXP_RAPIDA` y g21 seno de Taylor |
| `driver_auto.py` | Tabla de las 23 operaciones, bloque real, comparación y desglose de instrucciones |
| `programas/` | `menu_auto.asm` (el menú vigente), traducciones y adaptadores |
| `test_*.py` | Pruebas de cada pieza |

- Usa `assembler/`, `simulator/` y `lc3/` solo a través de sus API, y reutiliza de
  `benchmark_comparativo/` la medición (`medicion.py`), los generadores de S1 y E10 y rutinas
  nativas de `programas/nativo/`. No los modifica.
- Lee el benchmark de la cátedra desde `LC3_BENCHMARK_DIR`, sin modificarlo.
- Operaciones integradas, comparación, resultados y limitaciones:
  [benchmark_nativo/README.md](../benchmark_nativo/README.md).

## 10. Archivos auxiliares de la copia de trabajo

**Los siete `.bin` de demostración son parte del proyecto**, no auxiliares: se versionan junto
con sus fuentes. La IDE los protege como a los `.asm` (`ide/core/project.py`), y
`tests/test_ide_build.py` y `tests/test_ide_run.py` los leen y los comparan con lo que genera
el ensamblador actual; si faltan, esas pruebas fallan. `.gitignore` excluye cualquier otro
`.bin` (`*.bin`) y hace una excepción para estos siete. Se regeneran con los comandos de
[PROGRAMAS.md](PROGRAMAS.md#cómo-ejecutarlos) y deben coincidir byte a byte con los
versionados.

Además, la copia de trabajo del autor contiene archivos que **no forman parte del producto** y
no se versionan. Ninguno es importado por el código ni lo usan las pruebas.

| Archivo o carpeta | Qué es | ¿Lo excluye `.gitignore`? |
|---|---|---|
| `06_booth.asm.save` | Versión antigua de Booth, con otro contrato. Ensamblada y ejecutada, imprime `ERROR BOOTH: PH`: no pasa su propio harness | Sí (`*.asm.save`) |
| `06_booth_B1_validado.asm` | Versión intermedia de Booth: la rutina `BOOTH` devuelve solo `PH:PL` y el harness calcula `RES` y `OVF`. Pasa sus 18 casos, pero la reemplaza `06_booth.asm` | Sí (por nombre) |
| `insertion_sort.asm.orig` | Versión original de Insertion Sort, con el defecto de comparar direcciones con signo (`CMP R3, R0` / `BRn`) | Sí (`*.asm.orig`) |
| `06_booth_copia.asm` | Archivo personal: copia idéntica de `06_booth.asm` | No: es personal y no se versiona |
| `prueba_externa.asm` | Archivo personal: programa de dos instrucciones con comentarios agregados | No: es personal y no se versiona |
| `lab3c_sync/` | Copias de `assembler/assembler.py`, `assembler/writer.py` y `tests/test_writer.py` con sus SHA-256 y un verificador | Sí |
| `test_assembler_recovery/` | Copia de `tests/test_assembler.py` con su SHA-256 | Sí |
| `benchmark_nativo/menu_auto.asm` | Copia obsoleta del menú nativo, de una etapa anterior; el código usa `benchmark_nativo/programas/menu_auto.asm` | No |
| `Lab3 2026_c.pdf` | Consigna del laboratorio, como referencia | Sí |
| `.venv/` | Entorno virtual local para PySide6 | Sí |
| `__pycache__/` | Bytecode que genera Python al importar los módulos | Sí |
