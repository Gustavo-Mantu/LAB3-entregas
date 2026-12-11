# Referencias de la cátedra

**Estado al cerrar la fase 6: esta carpeta no contiene ninguna salida de la cátedra.**
Ningún resultado del informe se comparó contra el simulador de la cátedra. Los N5 en OK
se validaron contra el **contrato escrito en cada módulo** (ver `docs/LC3_BENCHMARK.md`).

## Cómo se usan

`run_benchmark.py` busca `catedra/<id>.txt`: la salida de consola **completa** del
simulador de la cátedra para el escenario `<id>`. Si existe, la compara carácter por
carácter con la de Lab3C. La única normalización es quitar la leyenda final `\nHALT\n`
que escribe el simulador de LC-3-FIO al detenerse (el HALT de Lab3C no escribe nada).

| id | Escenario | Qué desbloquea |
|---|---|---|
| `MAIN` | `main_grupo27.asm` tal cual, sin entrada | N5 de `main_grupo27` y del menú |
| `C6-01` … `C6-23` | una operación del bloque automático (driver en `resultados/drivers/C6-XX.asm`) | N5 de la operación y, si era la única pendiente, del módulo |
| `R-g19-1`, `R-g19-2`, `R-g19-3` | g19 como raíz con entrada `512\n768\n`, `32767\n512\n`, `-640\n832\n` | comparación de la raíz g19 |
| `R-g21-1`, `R-g21-2`, `R-g21-3` | g21 como raíz con entrada `60\n`, `90.0\n`, `45.5\n` | comparación de la raíz g21 |

Si un archivo difiere, el escenario pasa a ERROR, el runner termina con código 1 y el
informe muestra el primer carácter distinto.

## Herramienta de la cátedra identificada

La consigna (`Lab3 2026_c.pdf`, sección del núcleo de ejecución) remite al repositorio
`https://github.com/robertocarballo/LC-3-FIO`, rama `main`. En el commit `91b7b34`
(16/11/2026), que es el que se revisó, hay:

- `assembler`: ensamblador con `ProjectLinker`, que resuelve `.EXTERNAL MODULO-SIMBOLO`
  (busca `lib/` junto al archivo raíz y prueba también el prefijo `g27_`);
- `simuladorfuncional`: simulador de archivos `.obj`.

Lo **leí pero no lo ejecuté**: el entorno donde trabajé bloqueó la ejecución de código
descargado. Diferencias con Lab3C que encontré leyendo su código (no medidas con su
simulador):

| Tema | LC-3-FIO | Lab3C | Efecto medido en Lab3C |
|---|---|---|---|
| R6 inicial y memoria | 0, memoria plana | xFE00, región de dispositivos protegida | ninguno: `main` con R6 = 0 y memoria plana da la misma salida y el mismo bloque (informe → main → variante R6 = 0) |
| N/Z/P después de GETC/OUT/PUTS/IN | se fijan según **R1** | no cambian | ninguno: ningún BR del benchmark lee N/Z/P fijados antes de un TRAP (0 lecturas en `main`) |
| HALT | escribe `\nHALT\n` | no escribe nada | se quita al comparar |
| Entrada agotada | error "No hay más caracteres" | `INPUT_EXHAUSTED` | equivalente (el escenario no termina en HALT) |
| Ubicación de los módulos | orden de descubrimiento (BFS) | raíz y después orden alfabético | no debería cambiar la salida (ninguna dirección se imprime); a confirmar |

## Cómo generar las referencias (en un equipo local)

Su CLI escribe el `.obj` **junto al fuente**: se trabaja sobre una copia del benchmark
para no tocar los originales.

```bash
git clone https://github.com/robertocarballo/LC-3-FIO.git /tmp/LC-3-FIO
git -C /tmp/LC-3-FIO checkout 91b7b34          # o el commit que indique la cátedra
BENCH=/ruta/al/benchmark                 # carpeta con main_grupo27.asm y lib/
P=/ruta/al/proyecto/Lab3C
rm -rf /tmp/bench_ref && cp -r "$BENCH" /tmp/bench_ref
mkdir -p "$P/benchmark_lc3/referencias/catedra"
cd /tmp/LC-3-FIO

# MAIN
python3 assembler /tmp/bench_ref/main_grupo27.asm --format obj
python3 simuladorfuncional /tmp/bench_ref/main_grupo27.obj --input "" --max-steps 2000000 \
    > "$P/benchmark_lc3/referencias/catedra/MAIN.txt"

# C6: un driver por operación (generados por run_benchmark en resultados/drivers)
for f in "$P"/benchmark_lc3/resultados/drivers/C6-*.asm; do
    id=$(basename "$f" .asm)
    cp "$f" /tmp/bench_ref/"$id".asm
    python3 assembler /tmp/bench_ref/"$id".asm --format obj --link-dir /tmp/bench_ref/lib
    python3 simuladorfuncional /tmp/bench_ref/"$id".obj --input "" --max-steps 2000000 \
        > "$P/benchmark_lc3/referencias/catedra/$id.txt"
done

# Raíces independientes
python3 assembler /tmp/bench_ref/lib/g19_cordic_multiplicacion.asm --format obj --link-dir /tmp/bench_ref/lib
python3 simuladorfuncional /tmp/bench_ref/lib/g19_cordic_multiplicacion.obj --input $'512\n768\n' \
    > "$P/benchmark_lc3/referencias/catedra/R-g19-1.txt"
# ... igual para R-g19-2 ($'32767\n512\n'), R-g19-3 ($'-640\n832\n'),
#     y g21_senotaylor_subrutina con $'60\n', $'90.0\n', $'45.5\n' (R-g21-1..3)

cd "$P" && python3 -m benchmark_lc3.run_benchmark
```

Comprobar que ningún `.txt` empiece con `ERROR:`: eso indica que su ensamblador o su
simulador rechazó el programa, y no es una salida de referencia. Si la cátedra usa otro
simulador (por ejemplo, el entorno web con el ensamblador del grupo 8), sirve igual:
lo único que se necesita es la salida de consola completa de cada escenario.

## Qué falta conseguir (lista exacta)

1. **Salida de consola de `main_grupo27.asm`** sin modificar (bloque
   `programa_del_menu_completo`, verbosidad 1), del simulador oficial de la cátedra. Si
   es posible, también: cantidad de instrucciones ejecutadas y las palabras x3018-x308C
   (el bloque de resultados) al terminar.
2. **El resultado esperado de las 10 operaciones C6 sin contrato exacto** (salida
   `C6-XX.txt` o el valor de R0/R1), o la precisión que garantiza cada grupo:
   op. 1 Reducción de argumento (g20, a = x25B3), op. 2 Seno Taylor (g21, a = 600),
   op. 3 Seno tabla y op. 5 Coseno tabla (g22, a = x10C1), op. 4 Seno Chebyshev-Padé (g30,
   a = x10C1), op. 9 Raíz Newton-Raphson DQ16 (g9, x0004:x5B63), op. 13 Multiplicación
   CORDIC (g19, x0DD4 × xF8C3), op. 17 División Newton-Raphson (g12, x065E / x033C),
   op. 19 Logaritmo Borchardt (g14, x0100 como Q8.7), op. 20 Logaritmo CORDIC (g11, x2000).
3. **Contratos que faltan en los fuentes**: `DIV_NEWTON` (g12, sin encabezado),
   `LN_GENERAL_Q8_7` (g14), `CALCULAR_SENO` (g21: unidad de entrada confirmada y
   precisión), precisión de `SENO_TABLA`/`COSENO_TABLA` (g22), de `CORDIC_LOG_BASE` (g11),
   de `SQRT_NR_Q8` y `SQRT_NR_DQ16` (g9) y error máximo de `SEN_CHEB_PADE` (g30).
4. **Confirmación del defecto de g3** (`MULTIPLICARSHIFTANDADD`) por el grupo 3 o la
   cátedra: ¿se informa al grupo o se espera reproducir el valor erróneo?
5. **Decisiones de la cátedra** que siguen abiertas, aunque ya se midió que no cambian
   este benchmark: edición de LC-3 de referencia (LEA fija N/Z/P; TRAP escribe R7), R6
   inicial, qué devuelve GETC sin entrada.
