# Material adicional del Lab 3c

Material complementario a la entrega: no hace falta para ejecutar el simulador, pero permite **reproducir la
verificación** de LOVELACE contra la LC-3, ver **qué se cambió de cada grupo** y comprobar las cifras del informe.
Todos los comandos se ejecutan desde la carpeta `lab3c/` y usan el simulador y el ensamblador de `simulador/`.

| Carpeta / archivo | Qué es |
|---|---|
| [`verificacion.md`](verificacion.md) | Resumen de la verificación contra la LC-3, con los resultados de cada prueba |
| [`optimizaciones/`](optimizaciones/) | **Solo los módulos que se reescribieron** con las instrucciones de LOVELACE (14 archivos). El resto del benchmark es el código de cada grupo portado sin otros cambios |
| [`benchmark_sin_optimizar/`](benchmark_sin_optimizar/) | El benchmark portado a LOVELACE **sin optimizar**: el código de cada grupo con solo los cambios de aritmética de punteros, marcados con `[G23]` |
| [`benchmark_lc3/`](benchmark_lc3/) | El benchmark **original de la LC-3** (benchmark definitivo de la cátedra), contra el que se compara todo |
| [`lc3_ref/`](lc3_ref/) | Simulador de la LC-3 en Python que reproduce la salida y el contador de instrucciones del simulador web (programa y sistema operativo). Es la referencia de las pruebas |
| [`pruebas/`](pruebas/) | Pruebas automáticas (ver abajo) |
| [`modelo_ciclos.py`](modelo_ciclos.py) | Modelo de ciclos por instrucción: estima el tiempo de ejecución de la LC-3 y de LOVELACE con las mismas cantidades de ciclos por clase de instrucción |
| [`perfil_lc3.md`](perfil_lc3.md) | Perfil del benchmark en la LC-3: instrucciones por módulo, por opcode y por patrón. Es el dato con el que se eligió cada instrucción nueva |

## Pruebas

| Comando | Qué compara | Tiempo aprox. |
|---|---|---|
| `python adicionales/pruebas/test_isa.py` | 81 pruebas de cada instrucción, del ensamblador y del desensamblador | segundos |
| `python adicionales/pruebas/interactivo.py` | Los 5 guiones de teclado del menú: consola completa en la LC-3 y en LOVELACE | 1 minuto |
| `python adicionales/pruebas/diferencial.py` | Las 17 subrutinas reescritas contra la original en la LC-3: resultados y registros que deben conservarse | 2 minutos |
| `python adicionales/pruebas/exhaustivo_todec.py 1000` | `TODEC`: las 65 536 fracciones contra un modelo validado con la LC-3 (agregar `--enteros` para las 524 288 partes enteras) | 1 minuto |
| `python adicionales/pruebas/exhaustivo_exp.py 97` | EXP del G6 contra la LC-3 (una de cada 97 entradas; con `1`, las 65 536, varios minutos) | segundos |
| `python adicionales/pruebas/exhaustivo_g22.py 97` | Tabla de seno y coseno del G22 contra la LC-3 (con `1`, las 65 536) | segundos |
| `python adicionales/pruebas/modelo_digitos_todec.py` | Modelo en Python, con registros de 16 bits, del método de `TODEC` para los 9 dígitos decimales | segundos |

Cada prueba informa la cantidad de casos y de diferencias; los resultados esperados están en
[`verificacion.md`](verificacion.md).

## Modelo de ciclos

```
python adicionales/modelo_ciclos.py
```

Mide el benchmark en la LC-3 (con `lc3_ref`) y en LOVELACE (con la imagen de `benchmark/`) y suma los ciclos de
cada instrucción ejecutada: 1 333 071 ciclos en la LC-3 contra 93 454 en LOVELACE (14,26 veces menos). Las
cantidades de ciclos por clase se justifican en [`../isa/MICROARQUITECTURA.md`](../isa/MICROARQUITECTURA.md).

## Benchmark sin optimizar

Ya ensamblado:

```
python simulador/simulador.py adicionales/benchmark_sin_optimizar/benchmark_portado.hex
```

Da `Instrucciones ejecutadas: 371296  (programa 357576, SO 13720)` y 15 800 bytes, con la misma salida de la
calculadora que la LC-3. Para volver a ensamblarlo (genera exactamente la misma imagen):

```
python simulador/ensamblador.py adicionales/benchmark_sin_optimizar/main_benchmark.asm -L adicionales/benchmark_sin_optimizar/lib -o adicionales/benchmark_sin_optimizar/benchmark_portado
```

Para ver qué se cambió en un módulo, se puede comparar su versión en `benchmark_lc3/lib/` (original),
`benchmark_sin_optimizar/lib/` (portado) y `optimizaciones/` (reescrito), o directamente con `benchmark/lib/`, que
es la combinación de los dos últimos.

Lo único que queda en el repositorio completo del grupo es la parte que reconstruye todo desde las fuentes
(`construir.py`, el porte automático y el estudio de aporte de cada optimización).
