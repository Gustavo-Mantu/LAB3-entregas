# Benchmark Optimizado (`benchmark_opt/`)

## ¿Qué contiene esta carpeta?

Esta carpeta contiene la **versión optimizada** del benchmark completo de la cátedra (`main_grupo27.asm` + 37 subrutinas en `lib/`, con 23 operaciones matemáticas en modo automático) para nuestra **ISA Skynet de 16 bits**.

Parte directamente de `benchmark_base/` y aprovecha las instrucciones nuevas de la ISA **sin alterar la esencia matemática de ningún algoritmo** (se preservan Taylor, Booth, CORDIC, Borchardt, Newton-Raphson, Non-Restoring, tabla + interpolación lineal, Chebyshev-Padé, base 16, exponenciación binaria, multiplicaciones sucesivas, división larga y Euclides).

La salida producida en `sim.py` y en `gui.py` es **100% idéntica carácter por carácter** a la de `benchmark_base/benchmark.hex`.

---

## Instrucciones de la ISA aprovechadas

- **Punto fijo nativo (`MULQ`, `DIVQ`):** núcleo racional Chebyshev-Padé (`g30_seno_cheb_pade.asm`) y núcleo AGM de Borchardt (`g14_log_borchardt_q8_7.asm`).
- **Multiplicación y división entera (`MULL`, `MULH`, `DIV`, `REM`):** serie de Taylor (`g21_senotaylor_subrutina.asm`), Newton-Raphson (`g9_sqrt_nr_q8.asm`, `g12_subrutina_grupo_12.asm`), exponenciación base 16 (`g6_EXP.asm`), potencias (`g4_potencia.asm`, `g5_Mul_Sucesiva_POW.asm`), interpolación lineal (`g22_Tabla_SIN_y_COS.asm`), Euclides/MCM (`g7_mcd.asm`, `g7_mcm.asm`) y formateo decimal (`g27_todec.asm`).
- **Desplazamientos hardware (`SHL`, `ASR`, `LSR`):** reemplazo de bucles de corrimiento bit a bit en Booth (`g18_booth.asm`), CORDIC (`g19_cordic_multiplicacion.asm`, `g11_CORDICLog.asm`, `g1_cordic_division.asm`), conversión de formatos Q (`g15_G15_Q312_Q78.asm`, `g27_from_qm_n.asm`, `g27_to_qm_n.asm`, `g27_circlsh.asm`) y conversor HEX/BIN (`g24_conversor_lc3_max.asm`).
- **ALU extendida y pila (`SUB`, `CMP`, `NEG`, `ABS`, `OR`, `XOR`, `ADDI`, `MOVI`, `PUSHM`, `POPM`):** simplificación de prólogos/epílogos, comparaciones, aritmética de signos y carga de constantes inmediatas en todas las subrutinas y el menú.

---

## Comparativa vs. Línea Base (`sim.py` / `gui.py`)

### Modo estándar (`contar_os=False`, por defecto: `1 TRAP = 1 instrucción`)

| Métrica | Línea Base (`benchmark_base`) | Optimizada (`benchmark_opt`) | Reducción | Speedup |
| :--- | ---: | ---: | ---: | ---: |
| **Tamaño del programa (`memoria_programa_bytes`)** | 13,290 B | **9,202 B** | **-30.76%** | — |
| **Espacio total usuario (`memoria_usuario_bytes`, sin OS)** | 13,332 B | **9,246 B** | **-30.65%** | — |
| **Instrucciones ejecutadas (Total)** | 356,815 | **16,485** | **-95.38%** | **21.64x** |
| **Instrucciones (Solo 23 operaciones)** | 251,791 | **4,783** | **-98.10%** | **52.64x** |
| **Palabras buscadas (*fetches*)** | 356,815 | **16,485** | -95.38% | — |
| **Bytes leídos (datos)** | 59,336 | **9,304** | -84.32% | — |
| **Bytes escritos (datos)** | 26,545 | **4,237** | -84.04% | — |
| **Direcciones de memoria tocadas** | 8,026 | **5,050** | -37.08% | — |

### Modo con rutinas OS reales (`--contar-os`, `os_rutinas.asm`)

Al activar `--contar-os` (o la casilla **`Contar OS`** en `gui.py`), cada `TRAP` ejecuta las rutinas ensambladas en `os_rutinas.asm` (`76` llamadas `OUT`, `133` llamadas `PUTS` sobre `1,541` caracteres con polling directo `DSR`/`DDR` en bucle rotado de 6 instr./carácter y `1` llamada `HALT` con `"\nHALT\n"`), lo que aporta exactamente **11,590 instrucciones de OS** en ambas versiones (un **-51.09%** respecto a la versión inicial con `OUT` anidado de `23,698` instr., a cambio de solo `+12 B` en el OS):

| Métrica (`contar_os=True`) | Línea Base (`benchmark_base`) | Optimizada (`benchmark_opt`) | Reducción | Speedup |
| :--- | ---: | ---: | ---: | ---: |
| **Instrucciones totales (Usr + OS)** | 368,405 | **28,075** | **-92.38%** | **13.12x** |
| **Instrucciones de usuario** | 356,815 | **16,485** | **-95.38%** | **21.64x** |
| **Instrucciones en rutinas OS** | 11,590 (3.15%) | **11,590 (41.28%)** | 0.00% | — |
| **Espacio total usuario (`memoria_usuario_bytes`, sin OS)** | 13,332 B | **9,246 B** | **-30.65%** | — |
| **Palabras buscadas (*fetches*)** | 368,405 | **28,075** | -92.38% | — |
| **Bytes leídos (datos)** | 64,821 | **14,789** | -77.18% | — |
| **Bytes escritos (datos)** | 31,177 | **8,869** | -71.55% | — |
| **Direcciones de memoria tocadas** | 8,157 | **5,181** | -36.48% | — |

---

## Guía de Prueba y Verificación

Todos los comandos se ejecutan desde la raíz del repositorio (`Laboratorio_3c/`).

### 1. Prueba por Interfaz Gráfica (`gui.py`) — Recomendada

La interfaz gráfica permite tanto **cargar directamente `.hex`/`.bin`** (detectando automáticamente las etiquetas `; @SYM` incrustadas por `assembler.py`) como **abrir `benchmark_opt/main_grupo27.asm` y presionar `F5`** (enlazando automáticamente los 37 archivos `.asm` de `benchmark_opt/lib/`). Muestra en vivo las 23 operaciones, los registros `R0..R7`, la pila `R6`, las banderas `NZP`, el mapa de memoria navegable de 64 KB con encabezados de subrutina y barra de contexto, breakpoints por función/grupo o dirección y las métricas de instrucciones y espacio de memoria de usuario.

**Opción A — Abrir directamente el benchmark optimizado (`.hex` o `.asm`):**
```powershell
python gui.py benchmark_opt/benchmark.hex
# O abriendo el ensamblador multi-archivo directamente (y luego presionar F5):
python gui.py benchmark_opt/main_grupo27.asm
```

**Opción B — Abrir la interfaz y seleccionar el archivo desde los botones:**
```powershell
python gui.py
```
1. Hacé clic en **`Cargar .hex/.bin`** (o presioná **`Ctrl+B`**) y seleccioná **`benchmark_opt/benchmark.hex`** (o abrí **`benchmark_opt/main_grupo27.asm`** con **`Abrir .asm`** y presioná **`F5`**).
   - Se inicializa `PC = x3000`, `R6 (SP) = xFE00`, estadísticas en `0`, y el panel derecho muestra el desensamblado con encabezados `▸ MODULO :: SUBRUTINA` y la barra superior `Subrutina: ...`.
2. *(Opcional — Breakpoints y exploración de 64 KB)* Elegí cualquier función/grupo en el selector **`Función/Dir`** (por ejemplo `G18_BOOTH-MULT_BOOTH` o `G30_SENO_CHEB_PADE-SIN_CHEB_PADE`) o escribí una dirección (`x3000`, `xFD80`): usá **`Ir`** para saltar a ella, **`● BP`** (o **doble clic** en una fila) para poner/quitar un breakpoint (`●`), **`◀ -256` / `▲ PC` / `+256 ▶`** para recorrer los 64 KB y **`Limpiar BPs`** para borrarlos. Presioná **`F10`** para paso a paso y **`F8`** (*Reiniciar*) para volver a `x3000`.
3. Presioná **`F9`** (*Ejecutar*) para correr el benchmark completo en vivo:
   - En la consola inferior aparecen las **23 operaciones** evaluadas con sus entradas y resultados.
   - Al finalizar (`HALT`), el panel inferior derecho **Métricas de Ejecución y Memoria (Usuario, sin OS)** muestra exactamente:
     - `Instrucciones: 16,485  |  Fetches: 16,485`
     - `Lecturas: 9,304 B  |  Escrituras: 4,237 B  |  Dir. tocadas: 5,050`
     - `Programa cargado: 9,202 B (4,601 pal.)  |  Pila / datos: 44 B`
     - `Espacio total usuario (sin OS): 9,246 B  (14.11% de 64 KB)`
4. Para comparar visualmente contra la línea base, hacé clic en **`Cargar .hex/.bin`**, elegí **`benchmark_base/benchmark.hex`** y presioná **`F9`**:
   - Imprime los mismos 23 resultados pero ejecutando **356,815 instrucciones** (`Lecturas: 59,336 B | Escrituras: 26,545 B | Dir. tocadas: 8,026 | Programa cargado: 13,290 B | Espacio total usuario (sin OS): 13,332 B`). Durante la ejecución podés presionar **`Pausa`** y retomar con **`F9`**.

---

### 2. Prueba por Consola (`assembler.py` + `sim.py`)

El ensamblador (`assembler.py`) y el simulador (`sim.py`) funcionan como módulos completamente separados (`sim.py` solo acepta `.hex` o `.bin`, nunca assembly directo).

```powershell
# Re-ensamblar benchmark optimizado (38 archivos .asm -> benchmark.hex con etiquetas ; @SYM)
python assembler.py benchmark_opt/main_grupo27.asm (Get-ChildItem benchmark_opt/lib/*.asm | Sort-Object Name) -o benchmark_opt/benchmark.hex

# Ejecutar en el simulador CLI
python sim.py benchmark_opt/benchmark.hex
```

**Salida esperada al final de `sim.py`:**
```text
--- Resultados ---
  instrucciones: 16485
  palabras_buscadas: 16485
  bytes_leidos: 9304
  bytes_escritos: 4237
  direcciones_tocadas: 5050
  direcciones_leidas: 2008
  direcciones_escritas: 262
  memoria_programa_bytes: 9202
  memoria_pila_datos_bytes: 44
  memoria_usuario_bytes: 9246
```

Para comparar por consola contra la línea base:
```powershell
python sim.py benchmark_base/benchmark.hex
```
*(Resultado esperado: `instrucciones: 356815`, `bytes_leidos: 59336`, `bytes_escritos: 26545`, `direcciones_tocadas: 8026`, `memoria_programa_bytes: 13290`, `memoria_usuario_bytes: 13332`.)*

Para ejecutar ambos benchmarks contabilizando las rutinas reales del OS (`contar_os=True`):
```powershell
python sim.py benchmark_opt/benchmark.hex --contar-os
python sim.py benchmark_base/benchmark.hex --contar-os
```
*(Resultados esperados: `benchmark_opt` -> `instrucciones: 28075` = `16485` usuario + `11590` OS; `benchmark_base` -> `instrucciones: 368405` = `356815` usuario + `11590` OS.)*

---

### 3. Verificación automática de equivalencia exacta y tests unitarios

**Comprobar que las 23 salidas de `benchmark_base` y `benchmark_opt` son 100% idénticas:**
```powershell
python -c "import subprocess, sys; a = subprocess.check_output([sys.executable, 'sim.py', 'benchmark_base/benchmark.hex'], text=True).split('--- Resultados ---')[0]; b = subprocess.check_output([sys.executable, 'sim.py', 'benchmark_opt/benchmark.hex'], text=True).split('--- Resultados ---')[0]; print('SALIDA IDENTICA:', a == b)"
```
*(Debe imprimir `SALIDA IDENTICA: True`.)*

**Ejecutar la suite de 48 pruebas unitarias de la ISA, CPU, Ensamblador y modo OS:**
```powershell
python -m unittest test_isa.py test_core.py test_os.py -v
```
*(Debe finalizar con `Ran 48 tests ... OK`.)*
