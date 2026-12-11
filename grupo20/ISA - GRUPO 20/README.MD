# Ensamblador y simulador Custom LC-3 (v1.3)

Este proyecto contiene un ensamblador y un simulador para la ISA Custom LC-3, junto con el benchmark de testeo del Grupo 20.

## Archivos principales

- `ensamblador.cpp`: ensambla programas `.asm`.
- `simulador.cpp`: ejecuta programas en hexadecimal.
- `Benchmark_ISA_G20.asm`: benchmark de testeo completo (punto fijo, trigonometría, raíces, logaritmos, exponenciación, multiplicación, división, MCD/MCM y conversiones).
- `test.txt`: código hexadecimal ensamblado correspondiente a `Benchmark_ISA_G20.asm`.
- `ISA_Custom_LC3_Lab3c.xlsx`: especificación de la ISA Custom LC-3.
- `bin/`: ejecutables compilados (`ensamblador.exe` y `simulador.exe`).
- `tests/`: archivos de prueba y resultados verificados (`div_zero.asm`, `div_zero.txt`, `salida_*.txt`, `prueba_*.txt`).

## Compilar

Desde CMD o PowerShell, ubicado en la carpeta `grupo20/ISA - GRUPO 20`:

```cmd
g++ -std=c++17 -Wall -Wextra -Wpedantic ensamblador.cpp -o bin\ensamblador.exe
g++ -std=c++17 -Wall -Wextra -Wpedantic simulador.cpp -o bin\simulador.exe
```

## Uso interactivo

```cmd
bin\ensamblador.exe
bin\simulador.exe
```

El ensamblador solicita el programa de entrada y el archivo hexadecimal de salida.
El simulador solicita el archivo hexadecimal que desea ejecutar.

## Uso por argumentos

```cmd
bin\ensamblador.exe programa.asm salida.txt
bin\simulador.exe salida.txt
```

## Benchmark incluido

```cmd
bin\ensamblador.exe Benchmark_ISA_G20.asm test.txt
bin\simulador.exe test.txt
```

El benchmark ejecuta la suite completa de rutinas (`23` bloques de prueba) y finaliza con `TRAP x25` (`14757` instrucciones ejecutadas y `10664` bytes de uso de memoria).

## Validaciones incluidas

- Archivos de entrada y salida distintos.
- `.ORIG` presente, par y dentro de memoria.
- Direcciones, registros, inmediatos y offsets dentro de rango.
- Etiquetas inexistentes y mnemonicos invalidos detectados.
- Declaraciones `.EXTERNAL` validadas; el proyecto no realiza enlace entre archivos.
- Accesos fuera de memoria y PC impar rechazados por el simulador.
- Division por cero y bucles que superan diez millones de instrucciones detectados.
