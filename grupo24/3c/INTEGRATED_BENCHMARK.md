# Benchmark integrado Grupo 27

Fuente: `main_grupo27.asm`
Módulos enlazados: 1
Origen: 0x3000; imagen: 9520 bytes

| Métrica | Optimizado | Referencia G8 | Ahorro | Reducción |
|---|---:|---:|---:|---:|
| Instrucciones totales | 7433 | 379579 | 372146 | 98.04% |
| Instrucciones de usuario | 7433 | 357505 | 350072 | 97.92% |
| Instrucciones de SO | 0 | 22074 | 22074 | 100.00% |

La ejecución usa el modo automático de `main_grupo27.asm` y termina en HALT.
La partición usuario/SO se calcula por rangos de direcciones de código:
módulos G27 de interfaz, E/S y conversión se contabilizan como SO; el resto
de módulos y el programa principal se contabilizan como usuario.
La extensión `ADDC` reduce `SUMOVER` a una sola instrucción y el etiquetado
dinámico de punteros (`LEA16`) elimina los ajustes manuales de direcciones.
Las rutinas de seno usan `MUL`/`MULH`/`DIV`/`REM` y desplazamientos nativos en
lugar de bucles de suma/resta o bit a bit; la conversión decimal calcula la
fracción escalada con multiplicaciones nativas. El SO incluye la salida verbose
y las conversiones decimales de las 23 operaciones; por eso su costo no es
directamente comparable con la referencia.

## Salida de la calculadora

```text

==REDUCCION DE ARGUMENTO (CORDIC)==
(Q3.12) 2.356201171
(Q3.12) -0.78515625

==SENO TRIGONOMETRICO (TAYLOR)==
(int) 600
(Q3.12) 0.865966796

==SENO TRIGONOMETRICO (TABLE)==
(Q3.12) 1.04711914
(Q1.14) 0.866027832

==SENO TRIGONOMETRICO (CHEVYSHEV-PADE)==
(Q3.12) 1.04711914
(Q1.14) 0.865966796

==COSENO TRIGONOMETRICO (TABLE)==
(Q3.12) 1.04711914
(Q1.14) 0.500061035

==EXPRESION CON BASE (HEX)==
(int) 1342
Hexadecimal: 053E

==EXPRESION CON BASE (BIN)==
(int) -1078
Binario: 1111101111001010

==RAIZ CUADRADA (NON RESTORING)==
(Q7.8) 4.35546875
(Q6.9) 2.087890625

==RAIZ CUADRADA (NEWTON-RAPHSON)==
(Q15.16) 4.35697937
(Q15.16) 2.08984375

==EXPONENCIACION==
(Q3.12) 1
(Q7.8) 2.71875

==POTENCIACION (MULTIPLICACIONES SUCESIVAS)==
(Q7.8) -2
(int) 5
(Q7.8) -32

==POTENCIACION (EXPONENCIACION BINARIA)==
(int) -2
(int) 5
(int) -32

==MULTIPLICACION (CORDIC)==
(Q7.8) 13.828125
(Q7.8) -7.23828125
(Q7.8) -100.09375

==MULTIPLICACION (BASIC)==
(Q7.8) 13.828125
(Q7.8) -7.23828125
(Q15.16) -101.908142089

==MULTIPLICACION (BOOTH)==
(Q7.8) 13.828125
(Q7.8) -7.23828125
(Q7.8) -100.09375

==DIVISION (LONG DIVISION)==
(Q7.8) 6.3671875
(Q7.8) 3.234375
(Q7.8) 1.96484375

==DIVISION (NEWTON-RAPHSON)==
(Q7.8) 6.3671875
(Q7.8) 3.234375
(Q7.8) 1.96875

==DIVISION (CORDIC)==
(Q0.15) 0.25
(Q0.15) 0.700012207
(Q0.15) 0.357147216

==LOGARITMO (BORCHARDT)==
(Q8.7) 2
(Q8.7) 0.6953125

==LOGARITMO (CORDIC)==
(Q3.12) 2
(Q3.12) 0.693359375

==MAXIMO COMUN DIVISOR==
(int) 48
(int) 18
(int) 6

==MINIMO COMUN MULTIPLO==
(int) 16
(int) 38
(int) 304

==Q3.12 -> Q7.8==
(Q3.12) 5.366210937
(Q7.8) 5.36328125
```
