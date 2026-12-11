# Ejemplos — Laboratorio N° 3c (Grupo 30)

## Archivos incluidos
- **`benchmark_demo.asm`**: programa de demostración de la ISA Skynet de 16 bits. Calcula en punto fijo `Q1.14`:
  1. `(16384 * 8192) >> 14 = 8192` (`1.0 * 0.5 = 0.5` usando `MULQ`)
  2. `(8192 << 14) / 16384 = 8192` (`0.5 / 1.0 = 0.5` usando `DIVQ`)
  - Prueba subrutinas (`JSR`, `PUSHM`, `POPM`, `RET`) y servicios `TRAP` (`PUTS`, `PUTI`, `HALT`).
  - **Salida esperada:** `Test Q1.14: 8192`
- **`benchmark_demo.hex`**: código máquina en formato hexadecimal (cabecera `.ORIG` Little-Endian y etiquetas `; @SYM` incrustadas).
- **`benchmark_demo.bin`**: imagen binaria lista para cargar en el simulador (`52 B` de programa, `56 B` de espacio total de usuario incluyendo pila).

## Cómo probarlo (desde la raíz del repositorio)
- **Interfaz gráfica:**
  ```powershell
  python gui.py examples/benchmark_demo.asm
  ```
- **Simulador por consola (CLI):**
  ```powershell
  # Modo estándar (contar_os=False: 16 instrucciones)
  python sim.py examples/benchmark_demo.hex

  # Modo con rutinas OS reales (contar_os=True: 289 = 16 usuario + 273 OS)
  python sim.py examples/benchmark_demo.hex --contar-os
  ```
