# Lab3C — ISA Nativa de 16 bits, Extensión M, IDE y Benchmark Matemático

Proyecto del Laboratorio N° 3C de **Arquitectura de Computadoras** (Universidad Nacional de Misiones).

---

### Integrantes
- Borges Nogueira, Elías Martin (`@martinbng`)
- Gregorchuk, Franco Aimar

## 1. Resumen ejecutivo

- **ISA nativa Lab3C:** arquitectura de 16 bits *byte-addressable* (65.536 bytes, *Little Endian*) con instrucciones alineadas a dirección par (`PC += 2`) y **32 *opcodes*** de 5 bits:
  - **26 instrucciones base:** aritmética y lógica (`ADD`, `SUB`, `AND`, `OR`, `XOR`, `NOT`, `CMP`), desplazamientos (`SHL`, `SHR`, `SAR`), accesos a byte y palabra (`LDBL`, `LDBH`, `LDW`, `STBL`, `STBH`, `STW`, `LDI`, `STI`, `LEA`), control de flujo (`BR`, `JSR`, `JMP`, `JSRR`) y sistema (`TRAP`, `HALT`, `NOP`).
  - **6 instrucciones de Extensión M:** multiplicación y división entera por hardware (`MUL`, `MULH`, `MULHU`, `DIV`, `DIVU`, `MODU`). Especificación en [docs/EXTENSION_M.md](docs/EXTENSION_M.md) y [docs/ISA.md](docs/ISA.md).
- **Cadena de herramientas separada:** ensamblador nativo ([assembler/](assembler/)) que genera `.bin` con cabecera de origen (`.ORIG`) y simulador funcional en Python ([simulator/](simulator/)) que ejecuta el binario sin importar el ensamblador.
- **IDE de escritorio:** **Lab3C Studio** ([ide/](ide/)), basada en PySide6, con soporte para ensamblar y ejecutar tanto la ISA nativa como el subsistema LC-3 independiente ([lc3/](lc3/)).
- **Benchmark matemático de 23 operaciones:** traducción completa (`23/23`) del recorrido automático de `MAIN_MENU` (`main_grupo27.asm`) en [benchmark_nativo/](benchmark_nativo/), con soporte para ambos modos oficiales frente a la **LC-3 Original**:
  - **Modo Verboso (`verbosidad=1`):** **16.171 instrucciones** (`8.686 B` en `benchmark_auto.bin`, `1.617 B` de salida, `sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`) — reducción de **−95,5 %** (**22,1×**) frente a las `357.503` instrucciones de LC-3 Original.
  - **Modo Silencioso (`verbosidad=0`):** **6.347 instrucciones** (`879` driver + `5.468` rutinas matemáticas, `0` impresión de menú, `44 B` de salida idénticos a LC-3) — reducción de **−97,5 %** (**39,9×**) frente a las `253.493` instrucciones de LC-3 Original.

---

## 2. Dónde concentrarse: Benchmark de 23 operaciones (Modos Verboso y Silencioso)

> **Punto de entrada principal:** todo el flujo del benchmark nativo optimizado se concentra en la carpeta **`benchmark_nativo/`**:
> - **`benchmark_nativo/__main__.py`**: CLI ejecutable (`python -m benchmark_nativo`) para correr el benchmark en **Modo Verboso (`16.171` instr.)**, **Modo Silencioso (`6.347` instr.)** o reconstruyendo desde `.asm`.
> - **`benchmark_nativo/benchmark_auto.bin`** (`8.686 B`): imagen binaria precompilada con las 23 operaciones matemáticas en **Modo Verboso (`verbosidad=1`)**.
> - **`benchmark_nativo/driver_auto.py`**: orquestador del recorrido automático (`MENU_AUTO`) para ejecutar y comparar ambos modos frente a la LC-3 Original.
> - **`benchmark_nativo/construir.py`**: constructor/enlazador modular que ensambla `benchmark_nativo/programas/*.asm` con sus contratos ABI y genera la imagen binaria final.

### Requisitos de entorno (Windows / PowerShell)

El núcleo (`assembler/`, `simulator/`, `lc3/`, `benchmark_nativo/`, `benchmark_comparativo/`, `tests/`) usa únicamente la biblioteca estándar de Python. PySide6 es opcional para la IDE (`requirements-gui.txt`).

```powershell
# Si aún no existe .venv en la raíz del proyecto:
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-gui.txt
.venv\Scripts\python.exe -m ide --check
```

### 2.1 Ejecución en un solo paso (`python -m benchmark_nativo`)

```powershell
# Modo Verboso por defecto (16.171 instrucciones, 8.686 B, 1.617 B de salida)
.venv\Scripts\python.exe -m benchmark_nativo

# Modo Silencioso (6.347 instrucciones, 44 B de salida; también acepta --modo silencioso)
.venv\Scripts\python.exe -m benchmark_nativo --silencioso

# Reensamblar en memoria desde benchmark_nativo/programas/*.asm y verificar equivalencia exacta
.venv\Scripts\python.exe -m benchmark_nativo --reconstruir

# Imprimir además el texto de salida generado por las 23 operaciones
.venv\Scripts\python.exe -m benchmark_nativo --mostrar-salida
```

Salidas esperadas:

```text
--- Benchmark Nativo Lab3C (23 operaciones) ---
Modo:              verboso (verbosidad=1)
Origen:            benchmark_nativo/benchmark_auto.bin
Estado:            HALTED (HALT)
Instrucciones:     16171
Tamaño binario:    8686 B
Salida estándar:   1617 B
SHA-256 salida:    7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7
```

```text
--- Benchmark Nativo Lab3C (23 operaciones) ---
Modo:              silencioso (verbosidad=0)
Origen:            benchmark_nativo/benchmark_auto.bin
Estado:            HALTED (HALT)
Instrucciones:     6347
Tamaño binario:    8686 B
Salida estándar:   44 B
SHA-256 salida:    31132ab59812f8a983446469288bf43156a78a981d474f6d5a270fa76f10677b
```

### 2.2 Modo Verboso (`16.171` instrucciones) — comandos directos (`simulator` / `driver_auto`)

Imprime los encabezados, operandos y resultados de las 23 operaciones usando `benchmark_nativo/benchmark_auto.bin` (precompilado con `verbosidad=1`).

```powershell
# Simulación directa con simulator.runner.run_program (sin LC3_BENCHMARK_DIR)
.venv\Scripts\python.exe -c "import hashlib, os; from simulator.loader import read_binary; from simulator.runner import run_program; res = run_program(read_binary('benchmark_nativo/benchmark_auto.bin')); raw = res.output.encode('utf-8'); print(res.status, res.instruction_count, os.path.getsize('benchmark_nativo/benchmark_auto.bin'), len(raw), hashlib.sha256(raw).hexdigest())"

# CLI del simulador nativo (salida a stdout, resumen a stderr; CRLF en Windows produce 1.742 B en consola)
.venv\Scripts\python.exe -m simulator benchmark_nativo/benchmark_auto.bin

# Orquestador driver_auto y comparación contra LC-3 Original (verbosidad=1)
$env:LC3_BENCHMARK_DIR = "$PWD\benchmark_actual"
.venv\Scripts\python.exe -c "from benchmark_nativo import driver_auto as D; c = D.carpeta_benchmark(); _, ops = D.bloque_real(c); print(D.comparar_driver(ops, c, verbosidad=1).informe())"
```

### 2.3 Modo Silencioso (`6.347` instrucciones) — comandos directos (`driver_auto` / `simulator`)

Ejecuta las 23 operaciones omitiendo la cadena de impresión del menú (`verbosidad=0`; únicamente las operaciones 6 y 7 imprimen `44` bytes idénticos a LC-3). No existe un `.bin` separado en disco: `benchmark_auto.bin` lleva `verbosidad=1` en la primera palabra de `BLOQUE` (offset `18` / `0x3012`), por lo que el modo silencioso se ejecuta con `--silencioso`, vía `driver_auto.ejecutar_nativo(0, ...)` o fijando esa palabra a `0` en memoria.

```powershell
# Autocontenido vía driver_auto.ejecutar_nativo(0, ops) sin LC3_BENCHMARK_DIR
.venv\Scripts\python.exe -c "from benchmark_nativo import driver_auto as D; from simulator.loader import read_binary; prog = read_binary('benchmark_nativo/benchmark_auto.bin'); ops = [tuple(int.from_bytes(prog.data[20+10*k+2*j:20+10*k+2*j+2], 'little') for j in range(3)) for k in range(23)]; est = D.ejecutar_nativo(0, ops); print('HALTED:', est.halted, 'instr:', est.cpu.instruction_count, 'out_bytes:', len(est.salida.encode('utf-8')), 'salida:', repr(est.salida))"

# Comparación frente a la LC-3 Original (6.347 vs. 253.493 instrucciones, -97,50 %, 44 B idénticos)
$env:LC3_BENCHMARK_DIR = "$PWD\benchmark_actual"
.venv\Scripts\python.exe -c "from benchmark_nativo import driver_auto as D; c = D.carpeta_benchmark(); _, ops = D.bloque_real(c); print(D.comparar_driver(ops, c, verbosidad=0).informe())"
```

### 2.4 Reconstrucción y pruebas unitarias

```powershell
# Suites rápidas de benchmark_nativo (sin LC3_BENCHMARK_DIR se omiten las comparativas contra LC-3)
.venv\Scripts\python.exe -m unittest benchmark_nativo.test_impresion benchmark_nativo.test_driver_auto

# Con comparación en benchmark_actual/
$env:LC3_BENCHMARK_DIR = "$PWD\benchmark_actual"
.venv\Scripts\python.exe -m unittest benchmark_nativo.test_construir benchmark_nativo.test_impresion

# Núcleo ISA, Extensión M, decodificador, CPU y programas de demostración
.venv\Scripts\python.exe -m unittest tests.test_programs tests.test_ext_m tests.test_isa tests.test_decoder tests.test_cpu
```

---

## 3. Cómo programar, ensamblar y simular en la ISA nativa Lab3C

### 3.1 Ejemplo mínimo funcional (`mi_programa.asm`)

```asm
        .ORIG 0x3000
        ADD R1, R0, #5      ; R1 = 5 (inmediato imm4: #-8..#7)
        SHL R1, R1, #2      ; R1 = 20 (desplazamiento 0..15)
        ADD R2, R0, #3      ; R2 = 3
        MUL R3, R1, R2      ; R3 = 60 (Extensión M)
        DIVU R4, R3, #4     ; R4 = 15 (Extensión M)
        SUB R4, R4, #5      ; R4 = 10
        LEA R0, MSG
        TRAP x22            ; PUTS: imprime la cadena terminada en 0
        HALT
MSG:    .STRINGZ "OK Lab3C\n"
        .END
```

**Flujo en 2 pasos (ensamblador + simulador) e IDE:**

```powershell
# 1. Ensamblar (.asm -> mi_programa.bin)
.venv\Scripts\python.exe -m assembler mi_programa.asm

# 2. Simular (.bin -> salida en stdout + resumen en stderr)
.venv\Scripts\python.exe -m simulator mi_programa.bin
```

Salida esperada al simular: `OK Lab3C`, `Estado: HALTED (HALT)`, `Instrucciones: 9`, registros `R1..R4 = (20, 3, 60, 10)`.

Para editar, ensamblar y ejecutar visualmente en **Lab3C Studio** (`ide/`):

```powershell
.venv\Scripts\python.exe -m ide mi_programa.asm
.venv\Scripts\python.exe -m ide demos_ide/demo_lc3.asm demos_ide/demo_nativo.asm
```

- Los 7 pares de demostración de la raíz (`01_aritmetica_logica.asm` … `insertion_sort.asm`) se abren en modo solo lectura en la IDE; para modificarlos se guarda una copia (*Guardar como*). Los archivos en `demos_ide/` son editables directamente.
- Subsistema LC-3 por CLI: `.venv\Scripts\python.exe -m lc3 --help` y `.venv\Scripts\python.exe -m lc3 benchmark_comparativo/validacion_e1/lc3_basico.asm`.

### 3.2 Reglas clave de la ISA nativa

- **Registros:** 8 registros de 16 bits (`R0`–`R7`). Por convención ABI de `benchmark_nativo/`, `R6` es el puntero de pila (crece hacia direcciones menores) y `R7` recibe la dirección de retorno en `JSR`/`JSRR` (`JMP R7` para volver).
- **Memoria y alineación:** 64 KiB (`0x0000`–`0xFFFF`) direccionable por **byte** en *Little Endian*. Las instrucciones miden 16 bits y deben residir en direcciones **pares** (`PC += 2`; saltar a una dirección impar lanza `MisalignedAddressError`).
- **Unidades de *offset* (diferencia crítica respecto a LC-3):**
  - **En bytes:** `LDW`, `STW`, `LDBL`, `LDBH`, `STBL`, `STBH`, `LDI`, `STI` (`OFFSET5`: `-16..15` bytes) y `LEA` (`-128..127` bytes). En `LDW`, la segunda palabra de un arreglo está en `#2`, no en `#1`.
  - **En palabras (`PC + 2·offset`):** `BR` (`-128..127` palabras) y `JSR` (`-1024..1023` palabras).
- **Inmediatos:**
  - 4 bits con signo (`#-8..#7`) en instrucciones ALU (`ADD`, `SUB`, `AND`, `OR`, `XOR`, `CMP`) y Extensión M (`MUL`, `MULH`, `MULHU`, `DIV`, `DIVU`, `MODU`).
  - 4 bits sin signo (`#0..#15`) en desplazamientos (`SHL`, `SHR`, `SAR`).
- **Directivas y `TRAP`:** `.ORIG`, `.END`, `.FILL`, `.BLKW`, `.STRINGZ` y `.EXTERNAL` (enlazado estático vía `--external NOMBRE=DIR`). Los servicios `TRAP` (`x20` `GETC`, `x21` `OUT`, `x22` `PUTS`, `x25` `HALT`) los resuelve el simulador sin modificar `R7` ni banderas `NZP`; además existen `HALT` y `NOP` (`xB800`, distinto de `x0000` que es `ADD R0, R0, R0`) como instrucciones propias.
- **Referencia completa:** [docs/ISA.md](docs/ISA.md), [docs/EXTENSION_M.md](docs/EXTENSION_M.md) y [docs/ENSAMBLADOR.md](docs/ENSAMBLADOR.md).

---

## 4. Evolución del benchmark (23 operaciones)

Comparación de ejecución dinámica del bloque real (`programa_del_menu_completo` de `main_grupo27.asm`, 23 operaciones matemáticas) frente a la **LC-3 Original**:

| Hito / Rama | Arquitectura / Estrategia | Modo Verboso (`v=1`) | Modo Silencioso (`v=0`) | Tamaño `.bin` | Reducción vs. LC-3 Original |
|---|---|---:|---:|---:|---|
| **LC-3 Original** (`benchmark_actual/`) | LC-3 2.ª edición (`lc3/` + `lib/`) | 357.503 | 253.493 | — | Línea base |
| ISA Nativa Base (`desarrollo-ide`) | 26 *opcodes* base sin optimización | 286.572 | — | 10.400 B | −19,8 % (`1,25×`) verboso |
| ISA Nativa + Opt. Software (`optimizacion-benchmark`) | Algoritmos binarios, `todec` en limbs, *inline* | 51.306 | — | 10.346 B | −85,6 % (`6,97×`) verboso |
| **ISA Nativa + Extensión M (`main` / `v-isa-ext-m-final`)** | **32 *opcodes* (`MUL`/`MULH`/`MULHU`/`DIV`/`DIVU`/`MODU`) + opt.** | **16.171** | **6.347** | **8.686 B** | **−95,5 % (`22,1×`)** verboso / **−97,5 % (`39,9×`)** silencioso |

- **Salida estándar (Modo Verboso `v=1`):** `1.617` bytes (`sha256: 7b54e323b6993d8de6204ec0b32eae2fa9e7d3f0e60c760f532d76743ad6afd7`).
- **Salida estándar (Modo Silencioso `v=0`):** `44` bytes (`Hexadecimal: 053E\nBinario: 1111101111001010\n`), idénticos byte a byte a la LC-3 Original (`6.347` instr. = `879` driver + `5.468` rutinas, frente a `253.493` = `5.132` driver + `248.361` rutinas).
- **Corrección de precisión (Operación 14 — `MULTIPLICACION (BASIC)`):** en `g3_MultiplicacionSHIFTandADD.asm` (LC-3 Original), un falso acarreo produce `-101.09185791` (`0xFF9A, 0xE87C`), mientras que la implementación nativa (`E4a` + adaptador) produce el resultado exacto **`-100.09185791`** (`0xFF9B, 0xE87C`). Las otras 22 operaciones coinciden byte a byte.

---

## 5. Mapa completo del repositorio (`main`)

### 5.1 Carpetas principales

| Ruta | Contenido principal | Rol | Clasificación |
|---|---|---|---|
| [assembler/](assembler/) | `assembler.py`, `encoder.py`, `parser.py`, `symbols.py`, `writer.py`, `__main__.py` | Ensamblador de la ISA nativa (`.asm` → `.bin`) con soporte `.EXTERNAL` | **Esencial** |
| [simulator/](simulator/) | `cpu.py`, `decoder.py`, `isa.py`, `loader.py`, `memory.py`, `registers.py`, `runner.py`, `traps.py`, `__main__.py` | Simulador funcional de 16 bits y especificación de los 32 *opcodes* | **Esencial** |
| [ide/](ide/) | `__main__.py`, `core/` (`build.py`, `documents.py`, `files.py`, `project.py`, `run.py`, `syntax.py`, `toolchains.py`), `ui/` (`main_window.py`, `editor/`, etc.) | IDE **Lab3C Studio** (PySide6) para ISA nativa y LC-3 | **Esencial** |
| [benchmark_nativo/](benchmark_nativo/) | `__main__.py`, `benchmark_auto.bin`, `driver_auto.py`, `construir.py`, `arnes.py`, `impresion.py`, `piloto.py`, `programas/*.asm` (32 módulos), `test_*.py` | CLI, traducción y ejecución del benchmark de 23 operaciones en ISA nativa | **Esencial** |
| [tests/](tests/) | 52 archivos `test_*.py` (ISA nativa, Extensión M, LC-3, IDE, demos y programas) | Suite unitaria principal del repositorio | **Esencial** |
| [docs/](docs/) | `ARQUITECTURA.md`, `ISA.md`, `EXTENSION_M.md`, `ENSAMBLADOR.md`, `SIMULADOR.md`, `PROGRAMAS.md`, `LC3.md`, `LC3_BENCHMARK.md`, `IDE.md`, `PRUEBAS.md` | Documentación técnica detallada de diseño, ISA y pruebas | **Esencial** |
| [lc3/](lc3/) | `assembler/`, `linker/`, `simulator/`, `isa.py`, `toolchain.py`, `__main__.py` | Subsistema LC-3 independiente (ensamblador, enlazador y simulador) | **Esencial** (para referencia/IDE) |
| [demos_ide/](demos_ide/) | `README.md`, `demo_{lc3,nativo}.asm`, `booth_{lc3,nativo}.asm`, `seno_{lc3,nativo}.asm` | Pares de demostración lado a lado (LC-3 vs. nativa) para Lab3C Studio | **Esencial** (demos IDE) |
| [benchmark_actual/](benchmark_actual/) | `main_grupo27.asm` y `lib/` (37 módulos `.asm` de grupos LC-3) | Copia local de referencia del benchmark de la cátedra para validar contra LC-3 | **Referencia** |
| [benchmark_lc3/](benchmark_lc3/) | `run_benchmark.py`, `harness.py`, `manifest.json`, `casos_*.py`, `resultados/` | Evaluador de compatibilidad del subsistema LC-3 con `benchmark_actual/` | **Referencia histórica** |
| [benchmark_comparativo/](benchmark_comparativo/) | `README.md`, `medicion.py`, experimentos E1–E11 y S1 (`*.py`, `test_*.py`, `programas/{lc3,nativo}/`) | Experimentos aislados comparando subrutinas puntuales entre LC-3 e ISA nativa | **Referencia histórica** |

### 5.2 Archivos en la raíz del proyecto

| Archivo | Qué es | Clasificación |
|---|---|---|
| `01_aritmetica_logica.{asm,bin}` | Programa demo de aritmética, lógica y banderas NZP | **Esencial** (protegido por IDE y `tests/`) |
| `02_desplazamientos.{asm,bin}` | Programa demo de `SHL`, `SHR` y `SAR` | **Esencial** (protegido por IDE y `tests/`) |
| `03_comparaciones_saltos.{asm,bin}` | Programa demo de `CMP` y saltos condicionales `BR` | **Esencial** (protegido por IDE y `tests/`) |
| `04_memoria.{asm,bin}` | Programa demo de `LDW`/`STW`/`LDBL`/`LDBH`/`STBL`/`STBH`/`LDI`/`STI` | **Esencial** (protegido por IDE y `tests/`) |
| `05_subrutinas.{asm,bin}` | Programa demo de `JSR`, `JSRR`, `JMP` y pila | **Esencial** (protegido por IDE y `tests/`) |
| `06_booth.{asm,bin}` | Multiplicación de Booth Q7.8 autoverificada (18 casos) | **Esencial** (protegido por IDE y `tests/`) |
| `insertion_sort.{asm,bin}` | Ordenamiento *Insertion Sort* autoverificado (10 casos) | **Esencial** (protegido por IDE y `tests/test_programs.py`) |
| [README.md](README.md) | Guía de entrada, ejecución del benchmark y mapa del repositorio | **Esencial** |
| [requirements-gui.txt](requirements-gui.txt) | Dependencia opcional de interfaz gráfica (`PySide6>=6.5,!=6.12.0`) | **Esencial** |
| [OPTIMIZACION_BENCHMARK.md](OPTIMIZACION_BENCHMARK.md) | Bitácora técnica de iteraciones de optimización (`286.572` → `16.171` instr.) | **Bitácora técnica** |
| [VERIFICACION_FINAL.md](VERIFICACION_FINAL.md) | Registro de validación completa `23/23` operaciones y suite `benchmark_nativo` | **Bitácora técnica** |
| [CORRIDA_BENCHMARK.md](CORRIDA_BENCHMARK.md) | Registro de corrida de benchmark | **Bitácora técnica** |
| [PROGRESO.md](PROGRESO.md) | Registro histórico de avances del proyecto | **Bitácora técnica** |
| [GEMINI.md](GEMINI.md), `.gitignore`, `.antigravityignore` | Configuración del repositorio y reglas locales de asistencia | **Configuración** |

---

## 6. Documentación técnica relacionada

- **Arquitectura e ISA:** [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md), [docs/ISA.md](docs/ISA.md), [docs/EXTENSION_M.md](docs/EXTENSION_M.md).
- **Herramientas nativas:** [docs/ENSAMBLADOR.md](docs/ENSAMBLADOR.md), [docs/SIMULADOR.md](docs/SIMULADOR.md), [docs/PROGRAMAS.md](docs/PROGRAMAS.md), [docs/IDE.md](docs/IDE.md).
- **Subsistema LC-3 y pruebas:** [docs/LC3.md](docs/LC3.md), [docs/LC3_BENCHMARK.md](docs/LC3_BENCHMARK.md), [docs/PRUEBAS.md](docs/PRUEBAS.md).
- **Benchmarks:** [benchmark_nativo/README.md](benchmark_nativo/README.md), [benchmark_comparativo/README.md](benchmark_comparativo/README.md), [OPTIMIZACION_BENCHMARK.md](OPTIMIZACION_BENCHMARK.md), [VERIFICACION_FINAL.md](VERIFICACION_FINAL.md).
