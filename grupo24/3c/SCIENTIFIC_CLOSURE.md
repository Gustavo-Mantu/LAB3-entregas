# Cierre científico con benchmarks reales

Las 31 interfaces se ejecutan desde fuentes .asm reales mediante el simulador; los valores esperados se calculan en Python de forma independiente.

| # | Interfaz | Formato | Esperado | Ejecutado | Error absoluto |
|---:|---|---|---:|---:|---:|
| 1 | CORDIC_DIV | Q0.15 | 0x2DB7 | 0x2DB7 | 0 |
| 2 | MULT_SHIFT_ADD | Q15.16 | 0xFF9B | 0xFF9B | 0 |
| 3 | POTENCIA | entero | 0xFFE0 | 0xFFE0 | 0 |
| 4 | POW_MULT_SUCESIVA | Q7.8 | 0xE000 | 0xE000 | 0 |
| 5 | EXP | Q7.8 | 0x02B8 | 0x02B8 | 0 |
| 6 | MCM | entero | 0x0130 | 0x0130 | 0 |
| 7 | MCD | entero | 0x0006 | 0x0006 | 0 |
| 8 | DIVISION_LARGA | Q7.8 | 0x01F7 | 0x01F7 | 0 |
| 9 | RAIZ_DQ16 | Q15.16 | 0x0002 | 0x0002 | 0 |
| 10 | CORDIC_LOG | Q3.12 | 0x0B18 | 0x0B18 | 0 |
| 11 | DIV_NEWTON | Q7.8 | 0x01F8 | 0x01F8 | 0 |
| 12 | LN_BORCHARDT | Q8.7 | 0x0059 | 0x0059 | 0 |
| 13 | CONVERSION_Q312_Q78 | Q3.12->Q7.8 | 0x055D | 0x055D | 0 |
| 14 | MULT_BOOTH | Q7.8 | 0x9BE8 | 0x9BE8 | 0 |
| 15 | MULT_CORDIC | Q7.8 | 0x9BE8 | 0x9BE8 | 0 |
| 16 | REDUCCION_ARGUMENTO | Q3.12 | 0xF370 | 0xF370 | 0 |
| 17 | SENO_TAYLOR | Q3.12 | 0x0DDB | 0x0DDB | 0 |
| 18 | TABLA_SENO | Q1.14 | 0x376D | 0x376D | 0 |
| 19 | TABLA_COSENO | Q1.14 | 0x2001 | 0x2001 | 0 |
| 20 | RAIZ_NON_RESTORING | Q6.9 | 0x042D | 0x042D | 0 |
| 21 | CONVERSION_HEX | texto | 0x053E | 0x053E | 0 |
| 22 | CONVERSION_BIN | texto | 0xFBCA | 0xFBCA | 0 |
| 23 | CIRCLE_SHIFT | 16 bits | 0x0080 | 0x0080 | 0 |
| 24 | FROM_QM_N | Qm.n | 0x0204 | 0x0204 | 0 |
| 25 | TO_QM_N | Qm.n | 0x0204 | 0x0204 | 0 |
| 26 | FROMDEC | texto | 0x002A | 0x002A | 0 |
| 27 | TODEC | texto | 0x002A | 0x002A | 0 |
| 28 | GETC_GETLINE_OUTVAL | I/O | 0x0000 | 0x0000 | 0 |
| 29 | SENO_CHEBYSHEV_PADE | Q1.14 | 0x376C | 0x376C | 0 |
| 30 | MATH_HELPERS_DQ16 | Q15.16 | 0x0004 | 0x0004 | 0 |
| 31 | SQRT_NR_Q8 | Q7.8 | 0x0200 | 0x0200 | 0 |

## Métricas

- Instrucciones dinámicas globales: 7812
- Bytes observados en memoria: 84708
- Pico de memoria ocupada: 84708
- Bytes de imagen acumulados: 84558
- HALT en todas las interfaces: sí
- Error absoluto máximo: 0

# Benchmark real de la calculadora

Cada interfaz se ejecuta en un programa ensamblado propio que carga sus operandos desde 0x5000, llama a una rutina ISA real y escribe los resultados en 0x4000.

| # | Interfaz | Formato | Entrada | Esperado | Ejecutado | Instrucciones | Bytes imagen | Bytes datos | Pico memoria | Error | Estado |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | CORDIC_DIV | Q0.15 | 0x2000 0x599A | 0x2DB7 | 0x2DB7 | 187 | 2730 | 6 | 2736 | 0 | PASS |
| 2 | MULT_SHIFT_ADD | Q15.16 | 0x0DD4 0xF8C3 | 0xFF9B | 0xFF9B | 12 | 2734 | 8 | 2742 | 0 | PASS |
| 3 | POTENCIA | entero | 0xFFFE 0x0005 | 0xFFE0 | 0xFFE0 | 50 | 2730 | 6 | 2736 | 0 | PASS |
| 4 | POW_MULT_SUCESIVA | Q7.8 | 0xFE00 0x0005 | 0xE000 | 0xE000 | 181 | 2730 | 6 | 2736 | 0 | PASS |
| 5 | EXP | Q7.8 | 0x1000 | 0x02B8 | 0x02B8 | 254 | 2726 | 4 | 2730 | 0 | PASS |
| 6 | MCM | entero | 0x0010 0x0026 | 0x0130 | 0x0130 | 56 | 2730 | 6 | 2736 | 0 | PASS |
| 7 | MCD | entero | 0x0030 0x0012 | 0x0006 | 0x0006 | 27 | 2730 | 6 | 2736 | 0 | PASS |
| 8 | DIVISION_LARGA | Q7.8 | 0x065E 0x033C | 0x01F7 | 0x01F7 | 128 | 2730 | 6 | 2736 | 0 | PASS |
| 9 | RAIZ_DQ16 | Q15.16 | 0x0004 0x5B63 | 0x0002 | 0x0002 | 331 | 2734 | 8 | 2742 | 0 | PASS |
| 10 | CORDIC_LOG | Q3.12 | 0x2000 | 0x0B18 | 0x0B18 | 2623 | 2726 | 4 | 2730 | 0 | PASS |
| 11 | DIV_NEWTON | Q7.8 | 0x065E 0x033C | 0x01F8 | 0x01F8 | 135 | 2730 | 6 | 2736 | 0 | PASS |
| 12 | LN_BORCHARDT | Q8.7 | 0x0100 | 0x0059 | 0x0059 | 2632 | 2726 | 4 | 2730 | 0 | PASS |
| 13 | CONVERSION_Q312_Q78 | Q3.12->Q7.8 | 0x55DC | 0x055D | 0x055D | 7 | 2726 | 4 | 2730 | 0 | PASS |
| 14 | MULT_BOOTH | Q7.8 | 0x0DD4 0xF8C3 | 0x9BE8 | 0x9BE8 | 34 | 2730 | 6 | 2736 | 0 | PASS |
| 15 | MULT_CORDIC | Q7.8 | 0x0DD4 0xF8C3 | 0x9BE8 | 0x9BE8 | 34 | 2730 | 6 | 2736 | 0 | PASS |
| 16 | REDUCCION_ARGUMENTO | Q3.12 | 0x25B3 | 0xF370 | 0xF370 | 24 | 2726 | 4 | 2730 | 0 | PASS |
| 17 | SENO_TAYLOR | Q3.12 | 0x0258 | 0x0DDB | 0x0DDB | 59 | 2726 | 4 | 2730 | 0 | PASS |
| 18 | TABLA_SENO | Q1.14 | 0x10C1 | 0x376D | 0x376D | 36 | 2726 | 4 | 2730 | 0 | PASS |
| 19 | TABLA_COSENO | Q1.14 | 0x10C1 | 0x2001 | 0x2001 | 40 | 2726 | 4 | 2730 | 0 | PASS |
| 20 | RAIZ_NON_RESTORING | Q6.9 | 0x045B | 0x042D | 0x042D | 311 | 2726 | 4 | 2730 | 0 | PASS |
| 21 | CONVERSION_HEX | texto | 0x053E | 0x053E | 0x053E | 71 | 2726 | 4 | 2730 | 0 | PASS |
| 22 | CONVERSION_BIN | texto | 0xFBCA | 0xFBCA | 0xFBCA | 154 | 2726 | 4 | 2730 | 0 | PASS |
| 23 | CIRCLE_SHIFT | 16 bits | 0x0001 | 0x0080 | 0x0080 | 12 | 2726 | 4 | 2730 | 0 | PASS |
| 24 | FROM_QM_N | Qm.n | 0x0204 | 0x0204 | 0x0204 | 6 | 2726 | 4 | 2730 | 0 | PASS |
| 25 | TO_QM_N | Qm.n | 0x0204 | 0x0204 | 0x0204 | 6 | 2726 | 4 | 2730 | 0 | PASS |
| 26 | FROMDEC | texto | 0x002A | 0x002A | 0x002A | 6 | 2726 | 4 | 2730 | 0 | PASS |
| 27 | TODEC | texto | 0x002A | 0x002A | 0x002A | 6 | 2726 | 4 | 2730 | 0 | PASS |
| 28 | GETC_GETLINE_OUTVAL | I/O | 0x0000 | 0x0000 | 0x0000 | 7 | 2726 | 4 | 2730 | 0 | PASS |
| 29 | SENO_CHEBYSHEV_PADE | Q1.14 | 0x10C1 | 0x376C | 0x376C | 36 | 2726 | 4 | 2730 | 0 | PASS |
| 30 | MATH_HELPERS_DQ16 | Q15.16 | 0x0010 | 0x0004 | 0x0004 | 52 | 2726 | 4 | 2730 | 0 | PASS |
| 31 | SQRT_NR_Q8 | Q7.8 | 0x0400 | 0x0200 | 0x0200 | 295 | 2726 | 4 | 2730 | 0 | PASS |

## Totales

- Instrucciones globales: 7812
- Minimo por interfaz: 6
- Maximo por interfaz: 2632
- Promedio por interfaz: 252.00
- Bytes de imagen acumulados: 84558
- Bytes de codigo acumulados: 84558
- Bytes de datos acumulados: 150
- Bytes observados acumulados: 84708
- Pico de memoria acumulado: 84708
- Pico maximo por interfaz: 2742
- Error absoluto maximo: 0
- HALT en todas las interfaces: si
