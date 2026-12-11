# Laboratorio N° 3c: ISA Skynet (16 Bits) — Grupo 30
**IC221 - Arquitectura de Computadoras | Facultad de Ingeniería (FIO-UNaM)**

Simulador funcional, ensamblador de dos pasadas, depurador interactivo, interfaz gráfica de usuario y suite completa de pruebas unitarias implementados en estricto cumplimiento bit a bit con la especificación definitiva de la **ISA Skynet de 16 bits**.

**Grupo:** 30  
**Integrantes:**  
- Meretz, Eliana Marife  
- Meretz, Mariana Belén  
- Batista Da Silva, Dante Samuel  

---

## Resultados Finales

| Componente | LC-3 (Referencia) | **ISA Skynet — Grupo 30 (`benchmark_opt`)** | Diferencia | Reducción | Speedup |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Instrucciones de Usuario (sin OS)** | 357,505 *(94.18%)* | **16,485** *(58.72%)* | -341,020 | **-95.39%** | **21.69x** |
| **Instrucciones del OS (`TRAP`)** | 22,074 *(5.82%)* | **11,590** *(41.28%)* | -10,484 | **-47.49%** | **1.90x** |
| **TOTAL (Usuario + OS)** | **379,579** | **28,075** | **-351,504** | **-92.60%** | **13.52x** |
| **Espacio de memoria de usuario (sin contar el OS)** | 13,332 B *(línea base)* | **9,246 B** *(4,623 pal. — 14.11% de 64 KB: 9,202 B prog. + 44 B pila/datos)* | -4,086 B | **-30.65%** | — |
| *ROM del OS (aparte, fuera de usuario)* | — | *292 B (146 pal.)* | — | — | — |

---

## 1. Arquitectura del Repositorio

La implementación respeta una separación estricta en capas:

| Módulo / Documento | Descripción |
|---|---|
| [`gui.py`](gui.py) | **Interfaz Gráfica de Usuario (GUI)**: editor assembly con ensamblado multi-archivo automático (`.EXTERNAL` + `lib/`), carga directa de `.hex`/`.bin` (`Ctrl+B`) con detección de etiquetas incrustadas, consola TRAP, registros R0–R7, banderas NZP, mapa de memoria navegable de 64 KB con encabezados de subrutina y barra de contexto, breakpoints por función/grupo o dirección, métricas de espacio de memoria de usuario (sin OS), opción **`Contar OS`** (`contar_os=False` por defecto) y ejecución en vivo o paso a paso. |
| [`debugger.py`](debugger.py) | **Depurador interactivo**: control de pasos, breakpoints, resolución de símbolos por función/grupo o dirección, navegación por cortes de los 64 KB, soporte de modo OS opcional (`contar_os=False` por defecto) y desensamblado en tiempo de ejecución. |
| [`isa.py`](isa.py) | Los 32 opcodes de 5 bits, formatos de instrucción, codificadores, decodificadores, desensamblador y utilidades numéricas. |
| [`core.py`](core.py) | **Núcleo de ejecución**: clase `Memory` (64 KB Little-Endian con métricas de lecturas, escrituras, búsquedas de instrucción y direcciones tocadas) y procesador `CPU` desacoplado con callbacks `output_fn`/`input_fn`, métricas de espacio de memoria de usuario (`memoria_programa_bytes` y `memoria_usuario_bytes`, excluyendo el OS) y flag opcional `contar_os=False` (por defecto `1 TRAP = 1 instrucción`; con `True` ejecuta `os_rutinas.asm` con desglose Usuario vs. OS). |
| [`os_rutinas.asm`](os_rutinas.asm) | **Rutinas del Sistema Operativo (ISA 16-bit)**: implementación ensamblable de la Tabla de Vectores de TRAP (`x0040..x004C`) y los servicios `GETC` (`x20`), `OUT` (`x21`), `PUTS` (`x22`), `IN` (`x23`), `HALT` (`x25`, incluyendo `"\nHALT\n"`) y `PUTI` (`x26`) usando MMIO (`xFE00..xFFFF`), cargadas únicamente cuando `contar_os=True`. |
| [`assembler.py`](assembler.py) | **Ensamblador independiente de dos pasadas**: soporta múltiples archivos `.asm`, directiva `.EXTERNAL`, alineación par automática con inserción de `0x00`, expansión de inmediatos largos sin registros temporales y salida en `.hex` (con etiquetas `; @SYM xADDR MODULO-SUBRUTINA` incrustadas) y/o `.bin` (con los primeros 2 bytes = `.ORIG` en Little-Endian). |
| [`sim.py`](sim.py) | **CLI del simulador funcional**: carga únicamente imágenes binarias o hexadecimales (`.hex` o `.bin`), soporta `load_hex_symbols()` y el flag opcional `--contar-os` (desactivado por defecto) y reporta salida de consola, instrucciones ejecutadas (con desglose Usuario vs. OS cuando se activa) y métricas de acceso y espacio de memoria de usuario. |
| [`test_core.py`](test_core.py) | **Suite de pruebas de ejecución**: valida todos los casos límite de ejecución (división por cero, saturación, alineación y accesos por byte) y las 32 instrucciones de la ISA. |
| [`test_isa.py`](test_isa.py) | **Suite de pruebas unitarias**: valida codificación/decodificación bit a bit, desensamblador, directivas del ensamblador, validaciones de rango y round-trip integral `.asm` -> `.hex` -> `sim.py`. |
| [`test_os.py`](test_os.py) | **Suite de pruebas del modo OS (`contar_os`)**: valida la no-regresión con `contar_os=False`, las 6 rutinas ensambladas en `os_rutinas.asm` (incluyendo casos límite como `-32768` en `PUTI`), preservación de registros/`NZP`, integración en `Debugger`/`sim.py` y los benchmarks completos en ambos modos. |
| [`benchmark_base/`](benchmark_base/) | **Benchmark Línea Base (migrado a ISA 16-bit)**: migración fiel del benchmark completo de la cátedra (`main_grupo27.asm` + 37 subrutinas, 23 operaciones) con adaptaciones mínimas de offsets, byte/palabra y pila. Incluye `benchmark.hex` y [`benchmark_base/README.md`](benchmark_base/README.md). |
| [`benchmark_opt/`](benchmark_opt/) | **Benchmark Optimizado (ISA 16-bit)**: versión optimizada aprovechando `MULQ`, `DIVQ`, `MULL/MULH`, `DIV/REM`, `SHL/ASR/LSR`, `SUB/CMP/NEG/ABS`, `ADDI/MOVI` y `PUSHM/POPM` sin alterar la esencia matemática de ningún algoritmo. Incluye `benchmark.hex` y guía de pruebas en [`benchmark_opt/README.md`](benchmark_opt/README.md). |
| [`examples/`](examples/) | Programas de demostración y pruebas en assembly. |
| [`Informe - ISA nueva - Grupo 30.pdf`](Informe%20-%20ISA%20nueva%20-%20Grupo%2030.pdf) | **Informe de diseño de la ISA**: especificación bit a bit de los 32 opcodes, justificación de ingeniería, independencia de formato `Qm.n` y compromisos microarquitectónicos. |
| [`Informe - Simulador Funcional. Ensamblador e Interfaz Gráfica.pdf`](Informe%20-%20Simulador%20Funcional.%20Ensamblador%20e%20Interfaz%20Gr%C3%A1fica.pdf) | **Informe de implementación y guía de uso**: arquitectura del repositorio, servicios `TRAP`, directivas del ensamblador, interfaz gráfica y validación de las 48 pruebas unitarias. |
| [`Informe de Migración y Optimización del Benchmark Completo.pdf`](Informe%20de%20Migraci%C3%B3n%20y%20Optimizaci%C3%B3n%20del%20Benchmark%20Completo.pdf) | **Informe de migración y optimización del benchmark**: tabla comparativa global Base vs. Optimizada (instrucciones, reducción, speedup, tamaño y métricas de memoria), desglose de las 23 operaciones, resumen por archivo y salida validada. |
| [`Bitácora de Trabajo - Laboratorio 3c - Grupo 30.pdf`](Bit%C3%A1cora%20de%20Trabajo%20-%20Laboratorio%203c%20-%20Grupo%2030.pdf) | **Bitácora de investigación**: registro cronológico por sesión (09/11/2026 – 26/11/2026) y balance sobre el uso de IA generativa (fuente en [`BITACORA.md`](BITACORA.md)). |

---

## 2. Cómo Ejecutar y Usar la Interfaz Gráfica (GUI)

La forma recomendada y más intuitiva para interactuar con el procesador y probar programas es a través de la **Interfaz Gráfica**.

### 2.1. Abrir la Interfaz Gráfica

Abrí una terminal (PowerShell, CMD o Git Bash) y ejecutá:

```powershell
python gui.py
```

*(O para iniciar la interfaz cargando directamente un programa `.asm` o un binario ya ensamblado `.hex`/`.bin`, como el benchmark optimizado):*
```powershell
python gui.py tu_programa.asm
python gui.py benchmark_opt/benchmark.hex
```

### 2.2. Guía de Uso Paso a Paso en la Interfaz

1. **Abrir código `.asm` o cargar una imagen `.hex`/`.bin`:**
   - Podés escribir o editar assembly directamente en el editor del panel izquierdo (al abrir sin archivo carga una plantilla de bienvenida del Grupo 30 lista para ensamblar), o hacer clic en **`Abrir .asm`** (`Ctrl + O`) — incluso sobre proyectos multi-archivo como `benchmark_opt/main_grupo27.asm` o `benchmark_base/main_grupo27.asm`.
   - Para ejecutar programas ya ensamblados (como `benchmark_opt/benchmark.hex` o `benchmark_base/benchmark.hex`), hacé clic en **`Cargar .hex/.bin`** (`Ctrl + B`) y pasá directo al paso 3 (`F9` / `F10`); la GUI lee automáticamente las etiquetas `; @SYM` incrustadas en el `.hex`.
2. **Ensamblar y Cargar en la CPU (solo para `.asm`):**
   - Hacé clic en el botón **`Ensamblar y Cargar (F5)`** (o presioná `F5`).
   - Si el archivo usa directivas `.EXTERNAL`, la GUI detecta y enlaza automáticamente las bibliotecas de la carpeta hermana `lib/*.asm` (por ejemplo, los 38 archivos de `benchmark_opt/`).
   - Si hay algún error de sintaxis o rango de datos, te indicará el archivo y número de línea exacto. Si es correcto, el programa se cargará en la memoria en la dirección `.ORIG` (por defecto `x3000`).
3. **Ejecutar el programa:**
   - **Paso a paso:** Hacé clic en **`Paso a paso (F10)`** (o tecla `F10`) para ejecutar una sola instrucción a la vez. Verás cómo cambia el `PC`, se iluminan las banderas `[N] [Z] [P]` y los registros modificados se destacan en amarillo.
   - **Ejecución continua:** Hacé clic en **`Ejecutar (F9)`** (o tecla `F9`) para correr el programa a velocidad continua hasta terminar (`HALT`).
   - **Pausar:** Hacé clic en **`Pausa`** para detener la ejecución en cualquier momento.
   - **Reiniciar:** Hacé clic en **`Reiniciar (F8)`** (o tecla `F8`) para resetear la CPU a la dirección inicial con la pila limpia (`R6 = xFE00`).
4. **Mapa de Memoria Navegable (64 KB), Encabezados de Subrutina y Breakpoints:**
   - La vista de memoria del panel derecho muestra una tabla de 4 columnas (`BP | Dir | Código | Instrucción / Subrutina`) con **encabezados visuales de sección** (`▸ MODULO :: SUBRUTINA` en azul para código de usuario y ámbar para rutinas del OS) intercalados al inicio de cada subrutina, junto con una **barra de contexto superior** (`Subrutina: MODULO :: SUBRUTINA +offset`) que se actualiza al seleccionar una fila o avanzar paso a paso.
   - Las etiquetas se obtienen tanto al ensamblar desde `.asm` como al cargar un `.hex` generado por `assembler.py` (que incrusta metadatos `; @SYM xADDR MODULO-SUBRUTINA` sin alterar los bytes ejecutables).
   - Podés recorrer los **64 KB completos** con el scroll, los botones `◀ -256`, `▲ PC`, `+256 ▶`, o escribiendo cualquier dirección (`x3000`, `xFD80`) o nombre de función/grupo (`G18_BOOTH-MULT_BOOTH`, `TAYLOR`, `G30`) en el selector **`Función/Dir`** + **`Ir`**.
   - Podés poner o quitar un breakpoint (`●`, fila resaltada en rojo suave) con **doble clic** en cualquier instrucción o con el botón **`● BP`** sobre una función/dirección del selector, y limpiarlos todos con **`Limpiar BPs`**.
5. **Consola de Salida, Métricas de Espacio de Memoria y Servicios TRAP:**
   - La pantalla negra inferior izquierda muestra en vivo la salida de los servicios del sistema `TRAP` (`OUT`, `PUTS`, `PUTI` y eco de `IN`).
   - El panel de métricas muestra las instrucciones ejecutadas, lecturas/escrituras y el **espacio de memoria de usuario ocupado** (`Memoria programa` + `Espacio total usuario` con pila/datos, **sin contar el OS**).
6. **Modo de Conteo de Rutinas del OS (`Contar OS`, desactivado por defecto):**
   - Por defecto (`contar_os=False`), cada `TRAP` se ejecuta de forma directa contabilizando `1 TRAP = 1 instrucción`.
   - Marcando la casilla **`Contar OS`** en la barra superior (o iniciando con `python gui.py --contar-os [archivo]`), se cargan y ejecutan las rutinas ensambladas en [`os_rutinas.asm`](os_rutinas.asm), mostrando el desglose `Total (Usr + OS)` en el panel de métricas y el mensaje `"\nHALT\n"` al finalizar.

---

## 3. Especificación de la ISA Skynet (32 Opcodes)

- **Instrucciones:** 16 bits fijos `[15:0]`, alineadas a dirección par (`PC <- PC + 2`; lanza `OddPCException` si `PC` es impar).
- **Opcode:** 5 bits en `[15:11]` (`00000` a `11111`).
- **Registros:** `R0`–`R7` de 16 bits. Al hacer `reset()`, `R6 = 0xFE00` (SP). `R7` es el registro de enlace (`PC + 2`).
- **Memoria:** 65.536 bytes (`2^16`), direccionable por byte, Little-Endian.
- **Banderas:** `N`, `Z`, `P` (Complemento a 2). `NOP = 0x0000`, `RET = JMP R7 = 0x60E0`.

### Mapa de Opcodes
- **Bloque A (0 a 15):**
  - `00000 (0) BR / NOP`: Salto condicional `nzp` o NOP (`0x0000`).
  - `00001 (1) ADD`: Suma modular 16b (registro o `#imm4` de `-8..+7`).
  - `00010 (2) LD`: Carga palabra de 16b desde `PC+2 + 2*off8`.
  - `00011 (3) ST`: Guarda palabra de 16b en `PC+2 + 2*off8`.
  - `00100 (4) JSR / JSRR`: Salto a subrutina (`bit[10]=1` JSR, `bit[10]=0` JSRR; guarda `R7 = PC+2`).
  - `00101 (5) AND`: Conjunción lógica bit a bit (registro o `#imm4`).
  - `00110 (6) LDR`: Carga palabra de 16b desde `BaseR + 2*off5` (bit 0 forzado a 0).
  - `00111 (7) STR`: Guarda palabra de 16b en `BaseR + 2*off5` (bit 0 forzado a 0).
  - `01000 (8) LDB`: Carga 1 byte con **sign-extend** a 16b desde `BaseR + off5`.
  - `01001 (9) NOT`: Inversión bit a bit (`~SR1`).
  - `01010 (10) LDH`: Carga byte en `DR[15:8]` **conservando `DR[7:0]`**; NZP sobre el DR completo.
  - `01011 (11) STH`: Guarda `SR[15:8]` en `BaseR + off5`.
  - `01100 (12) JMP / RET`: Salto incondicional a `BaseR` (`RET` usa `BaseR = 7`).
  - `01101 (13) STB`: Guarda `SR[7:0]` en `BaseR + off5`.
  - `01110 (14) LEA`: Carga dirección efectiva `PC+2 + 2*off8` (**no modifica NZP**).
  - `01111 (15) TRAP`: Llamada al sistema con vector de 7 bits (`R7 = PC+2`; **no modifica NZP**).
- **Bloque B (16 a 31):**
  - `10000 (16) SUB`: Resta modular 16b (registro o `#imm4`).
  - `10001 (17) OR`: Disyunción inclusiva bit a bit (registro o `#imm4`).
  - `10010 (18) XOR`: Disyunción exclusiva bit a bit (registro o `#imm4`).
  - `10011 (19) CMP`: Comparación en **17 bits exactos** solo actualiza NZP (sin modificar registros).
  - `10100 (20) ADDI / MOVI`: Inmediato largo de 7 bits (`-64..+63`). `M=0` suma, `M=1` carga directa.
  - `10101 (21) SHL`: Desplazamiento lógico a la izquierda (registro `SR2 & 0xF` o `#uimm4` de `0..15`).
  - `10110 (22) ASR`: Desplazamiento aritmético a la derecha con extensión de signo.
  - `10111 (23) LSR`: Desplazamiento lógico a la derecha con relleno de ceros.
  - `11000 (24) MULL / MULH`: Multiplicación entera 32b con signo (`x=0` MULL [15:0], `x=1` MULH [31:16]).
  - `11001 (25) DIV / REM`: División entera truncada hacia cero (`x=0` DIV, `x=1` REM resto con signo de dividendo).
  - `11010 (26) MULQ`: Multiplicación en punto fijo `(Rd * Rs)` en 32b, redondeo simétrico (`+2^(n-1)` si `n>0`), saturación a `[-32768, +32767]`.
  - `11011 (27) DIVQ`: División en punto fijo `(Rd << n) / Rs` en 32b (`n ∈ [0, 16]`), redondeo simétrico (`2*|r| >= |Rs| -> +1`), saturación.
  - `11100 (28) PUSHM / POPM`: Apilado (`D=0`, `R7..R0`) y desapilado (`D=1`, `R0..R7`) múltiple sobre R6. **Bit 6 ignorado**. No modifican NZP.
  - `11101 (29) NEG`: Negación `DR = -SR1`, satura `-32768 -> +32767`.
  - `11110 (30) ABS`: Valor absoluto `DR = |SR1|`, satura `-32768 -> +32767`.
  - `11111 (31) LDBU`: Carga 1 byte sin signo (**zero-extend**, `DR[15:8] = 0`).

### Servicios del Sistema (`TRAP`) y Modo OS Opcional (`contar_os`)
- **`GETC` (`x20`)**: Lee un carácter sin eco y guarda su byte ASCII en `R0`.
- **`OUT` (`x21`)**: Imprime el carácter ASCII correspondiente a `R0 & 0xFF`.
- **`PUTS` (`x22`)**: Imprime una cadena empaquetada (1 byte/carácter) desde la dirección en `R0` hasta `\0`.
- **`IN` (`x23`)**: Solicita un carácter (`"Input a character: "`), lo guarda en `R0` y lo imprime con eco.
- **`HALT` (`x25`)**: Detiene la ejecución del procesador (en modo `contar_os=True` imprime `"\nHALT\n"` y detiene vía `MCR`).
- **`PUTI` (`x26`)**: Imprime el valor de `R0` como entero decimal con signo de 16 bits.

> **Mapa de memoria del modo `contar_os=True` (`os_rutinas.asm`, desactivado por defecto):**
> - `x0000–x00FF`: Tabla de Vectores de TRAP (`vec * 2`, con `x20..x26` en `x0040..x004C`).
> - `x0400–x0523`: Código y slots locales de las rutinas OS (292 bytes, con `PUTS` optimizado por polling directo `DSR`/`DDR` en bucle rotado; sin colisión con usuario en `x3000+` ni pila en `<= xFDFF`).
> - `xFE00–xFFFF`: Registros MMIO (`KBSR=xFE00`, `KBDR=xFE02`, `DSR=xFE04`, `DDR=xFE06`, `MCR=xFFFE`).

---

## 4. Uso por Línea de Comandos (CLI)

### Ensamblar programa manualmente
```bash
python assembler.py tu_programa.asm -o tu_programa.hex --bin tu_programa.bin
```

### Ejecutar en el simulador por consola
```bash
# Modo estándar por defecto (contar_os=False: 1 TRAP = 1 instrucción)
python sim.py tu_programa.hex --dump-regs

# Modo con rutinas OS reales (contar_os=True: desglose usuario vs. OS)
python sim.py tu_programa.hex --contar-os
```

### Ejecutar la suite de pruebas completa (48 tests)
```bash
python -m unittest discover -v
```
O individualmente:
```bash
python -m unittest test_isa
python -m unittest test_core
python -m unittest test_os
```
