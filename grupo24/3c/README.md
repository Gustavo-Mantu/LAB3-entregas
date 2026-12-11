# ISA, Ensamblador y Simulador - Laboratorio 3

## Contenido

- `ISA_SPEC.md`: especificacion de la ISA de 16 bits.
- `assembler.py`: ensamblador y enlazador basico.
- `simulator.py`: nucleo fetch/decode/execute y metricas.
- `lib/`: benchmark original LC-3 conservado como referencia, con ajustes minimos de compatibilidad en `g24_conversor_lc3_max.asm`.
- `benchmark/`: archivos migrados y resultados de pruebas.
- `test_assembler.py` y `test_simulator.py`: pruebas automatizadas.
- `BENCHMARK_RESULTS.md`: resultados y metricas observadas.
- `ISA_OPTIMIZATION.md`: comparativa antes/después de la optimización de ISA.

## Requisitos

- Python 3.10 o superior.
- No requiere paquetes externos.

## Interfaz gráfica

En un entorno Linux con escritorio disponible:

```bash
python3 gui.py
```

Permite abrir, editar y guardar `.asm`, ensamblar en HEX o BIN, ejecutar, inspeccionar registros, PC, instrucciones, memoria observada, pico de memoria, bytes de imagen/código/datos, flags y memoria hexadecimal. Las pestañas **BENCHMARKS** y **REPORTES** ejecutan y muestran los 31 benchmarks reales, los 7 benchmarks migrados, el cierre científico y los reportes Markdown. El interruptor **Comparar optimización** muestra `ISA_OPTIMIZATION.md`.

Atajos: `Ctrl+O` abre un archivo y `F5` ensambla y ejecuta.

## Uso

Ensamblar un programa hexadecimal:

```powershell
python assembler.py benchmark/migrated_easy.asm -o benchmark/migrated_easy.hex --format hex
```

Si un fuente no declara `.ORIG` antes de su primera línea efectiva, el ensamblador usa `x3000` como origen implícito; los `.ORIG` posteriores se respetan.

Activar el peephole opcional (fusiona `MOV+SHL` en `LI16` sin cambiar direcciones):

```bash
python3 assembler.py lib/g24_conversor_lc3_max.asm -o g24.hex --format hex --peephole
```

Ensamblar un programa binario:

```powershell
python assembler.py benchmark/migrated_core_v2.asm -o benchmark/migrated_core_v2.bin --format bin
```

Ejecutar una imagen hexadecimal:

```powershell
python simulator.py benchmark/migrated_easy.hex --format hex --batch --max-instructions 10000
```

Ejecutar una imagen binaria:

```powershell
python simulator.py benchmark/migrated_core_v2.bin --format bin --batch --max-instructions 10000
```

Ejecutar todas las pruebas:

```powershell
python -m unittest -v test_assembler.py test_simulator.py
```

Generar resultados y metricas automaticas:

```powershell
python benchmark_metrics.py -o BENCHMARK_METRICS.md
```

## Ejecución interactiva

Ejecutar sin `--batch` permite que los TRAP GETC/IN usen stdin:

```powershell
python simulator.py program.hex --format hex
```

## Formato hexadecimal

Los archivos `.hex` contienen bytes separados por espacios. Los primeros dos bytes representan la direccion `.ORIG` en little-endian.

## Formato binario

Los archivos `.bin` contienen:

```text
[byte bajo del origen][byte alto del origen][imagen desde el origen]
```

## Formato decimal

Los archivos `.dec` contienen, separados por espacios, los bytes de la imagen: los primeros dos bytes representan el origen `.ORIG` en little-endian y los restantes contienen código y datos.

## Metricas

Al finalizar con HALT, el simulador imprime:

- instrucciones ejecutadas;
- bytes ocupados por el programa y datos escritos;
- pico de memoria ocupada;
- PC final;
- contenido de R0-R7.

## Alcance actual

El repositorio contiene:

- una especificacion formal de ISA;
- ensamblador de dos pasadas;
- enlace basico con `.EXTERNAL` y `.GLOBAL`;
- simulador funcional con memoria byte-addressable;
- benchmarks representativos migrados;
- pruebas automatizadas de ensamblado, ejecucion y alineacion.

Los modulos originales de `lib/` se conservan como referencia para la migracion individual de los algoritmos legacy; `g24_conversor_lc3_max.asm` fue adaptado a la codificacion RI corregida. El alcance exacto pendiente esta documentado en `MIGRATION_STATUS.md`.

## Benchmark real y cierre científico de las 31 interfaces

```bash
python3 real_benchmark.py
python3 scientific_closure.py
python3 integrated_benchmark.py --max-instructions 2000000
python3 -m unittest -v test_assembler.py test_simulator.py test_integrated.py
```

`real_benchmark.py` genera un `.asm` ejecutable por interfaz desde `benchmark/real_routines.asm`, ensambla cada fuente, carga los operandos en `0x5000`, llama a la rutina mediante `LEA16`/`JSRR`, escribe los resultados en `0x4000` y los compara contra una referencia Python independiente para generar `REAL_BENCHMARK.md`. `scientific_closure.py` reutiliza esa ejecución real y genera `SCIENTIFIC_CLOSURE.md`. `integrated_benchmark.py` ensambla y enlaza `main_grupo27.asm` en modo automatico, ejecuta las 23 operaciones hasta `HALT` y genera `INTEGRATED_BENCHMARK.md` comparando contra la referencia del Grupo 8. Al ensamblar `main_grupo27.asm` en la GUI, si aparecen símbolos externos no resueltos se reintenta automáticamente con enlace integrado y se informa en el panel de estado.

Desde la GUI:

1. Abrir `gui.py`.
2. En **BENCHMARKS**, pulsar **Reales 31**, **Migrados 7**, **Integrado** o **Cierre**.
3. La tabla muestra estado `PASS`/`FAIL`, entradas, esperado, ejecutado, instrucciones, bytes imagen/datos, pico de memoria y error por caso.
4. En **REPORTES**, usar **Cargar .md** para ver un reporte existente o **Regenerar todo** para recrear los cuatro archivos Markdown.

También hay una verificación no interactiva:

```bash
python3 gui.py --smoke-benchmarks
```

Debe imprimir `filas=31; migrados=7`.

Estado final verificado: la suite completa ejecuta 55 pruebas y todas pasan. El benchmark real verifica 31 interfaces con 7812 instrucciones dinámicas globales y error absoluto máximo 0; el cierre científico confirma las mismas 31 interfaces y cifras. El benchmark integrado ejecuta las 23 operaciones reales y obtiene 7433 instrucciones dinámicas totales frente a las 379579 de referencia G8 (357505 usuario y 22074 SO), una reducción total observada de 98.04%. Las cifras son trabajo dinámico, no frecuencia física de CPU. La salida usa los formatos exactos Q3.12, Q1.14, Q7.8, Q6.9, Q15.16, Q0.15, Q8.7, int, hexadecimal y binario. Los detalles están en `INTEGRATED_BENCHMARK.md`, `ISA_OPTIMIZATION.md`, `ISA_SPEC.md` y `resultados de la ejecución del benchmark original.txt`.

## Ejemplo con entrada del usuario

Archivo: `benchmark/ejemplo_entrada.asm`

Desde terminal:

```bash
python3 assembler.py benchmark/ejemplo_entrada.asm -o benchmark/ejemplo_entrada.hex --format hex
python3 simulator.py benchmark/ejemplo_entrada.hex --format hex --batch --input 42
```

Desde la GUI:

1. Abrir `benchmark/ejemplo_entrada.asm`.
2. Escribir `42` en el campo **Entrada**.
3. Pulsar **Ejecutar**.
4. Abrir la pestaña **Memoria** y consultar `4000`.

El resultado esperado en `R0` y en `0x4000` es `0x002A`.

## Reporte de resultados

Para mostrar resultados arbitrarios, use `--results BASE COUNT`; por ejemplo, `--results 0x4000 6` muestra seis palabras desde `0x4000`.
