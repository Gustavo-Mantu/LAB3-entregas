# Lab 3c – Simulador, ensamblador y benchmark de la ISA-NZP (v1.6)

Instructivo para ensamblar y ejecutar el benchmark (la calculadora) en el
simulador funcional de la ISA del grupo. No incluye la descripción de la ISA
ni el informe del laboratorio (se entregan aparte).

Solo hace falta **Python 3.8 o superior**. No se usan librerías externas.

## 1. Contenido de la carpeta

| Ruta | Qué es |
|---|---|
| `isa.py` | Definición de la ISA-NZP (opcodes, codificación, desensamblador). |
| `ensamblador.py` | Ensamblador. Soporta `.EXTERNAL`, alineación a dirección par y modo clásico LC-3. |
| `isa_lc3.py` | Codificación de la LC-3 original (solo la usa el modo `clasico` del ensamblador y la verificación). |
| `simulador.py` | Simulador funcional (excepción ante salto/acceso a dirección impar, TRAP, etc.). |
| `interfaz.py` | Interfaz gráfica (Tkinter) en negro, rosa y naranja: editor, ensamblador, simulador, registros, desensamblado, memoria y consola (sección 7). |
| `bench.py` | Arnés de pruebas: ensambla y simula uno o varios programas y arma el reporte de uso de instrucciones. |
| `benchmark/` | **Entrega definitiva.** Los `.asm` del benchmark ya portados a la ISA-NZP (`main_grupo27.asm`, `main_interactivo.asm` y `lib/` con los 37 módulos); el módulo del seno de Taylor (`g21`) está reescrito para usar `MUL`, `DIV` y `SHF` de la ISA (ver sección 4). |
| `binario/` | El benchmark ya ensamblado (`.bin`, `.hex`, `.lst`, `.sym`). |
| `variantes/` | Variante opcional `B_seno_muldiv_sumover` (no es la entrega): lo mismo que `benchmark/` más `SUMOVER` reescrita; 110.169 instrucciones. Se corre igual, apuntando a su carpeta. |
| `verificacion/` | Herramientas para comprobar que el port da lo mismo que la LC-3 original (ver sección 5). Incluye `port_fiel/`, el port sin optimizar usado como punto de comparación. Opcional. |
| `CAMBIOS_PORTADO.md` | Resumen de lo que hubo que modificar en los `.asm` de la cátedra para la ISA. |

## 2. Ensamblar

Los módulos se enlazan solos: `main_*.asm` declara sus dependencias con
`.EXTERNAL archivo-etiqueta` y el ensamblador las busca en `lib/` (junto al
archivo principal) por nombre de archivo o por etiqueta.

```
python3 ensamblador.py benchmark/main_grupo27.asm -o binario/main_grupo27
python3 ensamblador.py benchmark/main_interactivo.asm -o binario/main_interactivo
```

Genera `<salida>.bin`, `.hex`, `.lst` (listado con direcciones) y `.sym`
(tabla de símbolos). Resultado esperado para `main_grupo27`:
`Origen: x3000   Tamaño: 13234 bytes   Símbolos: 1223`.

Los avisos `relleno de 1 byte ... para alinear a dirección par` y
`módulo enlazado: se ignora .ORIG x3000` son normales: el primero es el
ensamblador alineando instrucciones a direcciones pares (requisito de la ISA)
y el segundo, que los módulos se ubican a continuación del principal.

Otras opciones útiles: `--lib DIR` (carpeta extra para `.EXTERNAL`),
`--carpeta DIR` (ensamblar todos los `.asm` de una carpeta), `-h` (ayuda).

## 3. Ejecutar en el simulador

**Benchmark automático** (entradas fijas incluidas en el programa):

```
python3 simulador.py binario/main_grupo27.bin
```

Termina con `HALT` y muestra el resumen. Valores de referencia:

```
Motivo de parada        : HALT
Instrucciones ejecutadas: 136243
Memoria                 : imagen 13234 bytes (6617 palabras), escritos 714 bytes, pila máx 28 bytes
```

(En la LC-3 original: 357.505 instrucciones de usuario y 7896 palabras. El port
sin optimizar, `verificacion/port_fiel/`: 357.574 instrucciones y 6817 palabras.)

**Calculadora interactiva** (menú por teclado; escribir y pulsar Enter):

```
python3 simulador.py binario/main_interactivo.bin
```

También se puede pasar la entrada por parámetro (se interpreta `\n`):

```
python3 simulador.py binario/main_interactivo.bin --entrada "a48\n18\n d"
```

(opción `a` = MCD, operandos 48 y 18, una tecla para continuar y `d` para salir; imprime `(int) 6`).

Opciones del simulador: `--traza` (instrucción por instrucción), `--perfil`
(instrucciones por etiqueta), `--regs R0=5,R1=0x180`, `--volcar 0x3100:4`
(muestra palabras de memoria al terminar), `--max N` (límite de
instrucciones), `--silencioso` (no imprime la salida del programa),
`--pila 0xFE00` (valor inicial de R6).

**Ensamblar + simular + reporte de instrucciones en un paso:**

```
python3 bench.py benchmark/main_grupo27.asm --perfil
```

## 4. Resultado esperado

La salida del benchmark en la ISA-NZP es **idéntica, carácter por carácter,**
a la del benchmark original en la LC-3 de referencia
(`verificacion/referencia/salida_esperada_lc3.txt`).

### Versión definitiva del benchmark

| | Instrucciones | Palabras | Salida |
|---|---|---|---|
| LC-3 original | 357.505 | 7896 | (referencia) |
| Port fiel a la ISA-NZP (`verificacion/port_fiel/`) | 357.574 | 6817 | idéntica |
| **`benchmark/` (definitivo)** | **136.243** (−61,9 %) | **6617** | **idéntica** |

La diferencia está en un solo módulo, `g21_senotaylor_subrutina.asm` (seno por
serie de Taylor), que en el port fiel consumía 221.428 de las 357.574
instrucciones por sus bucles de multiplicación y división por sumas y restas
repetidas. Se reescribió usando `MUL`, `DIV` y `SHF` de la ISA; el cálculo (serie,
truncamientos, signo por cuadrante) es el mismo y el resultado es el mismo bit a
bit para todos los ángulos. Cada llamada pasaba de unas 150 a unas 640.000
instrucciones según el ángulo (221.428 con el ángulo que usa el benchmark) y ahora
toma entre 18 y 104. El detalle está en `CAMBIOS_PORTADO.md`.

## 5. Verificación (opcional)

Todo se ejecuta desde la raíz de esta carpeta:

```
python3 verificacion/probar.py                 # ensambla, simula y compara contra la salida de la LC-3
python3 verificacion/probar.py --perfil        # idem + instrucciones por etiqueta
python3 verificacion/probar.py --bin out.bin   # además guarda el binario
python3 verificacion/fuzz_interactivo.py 150 1 # 150 sesiones de menú aleatorias (semilla 1): LC-3 original vs NZP
python3 verificacion/fuzz_interactivo.py 150 1 verificacion/port_fiel
                                               # idem, pero benchmark/ contra el port fiel (tiene que dar todo idéntico)
python3 verificacion/prueba_g21.py             # seno g21: los 3.601 ángulos 0..3600 (+ fuera de rango) contra el cálculo original
python3 verificacion/prueba_modulo.py g21_senotaylor_subrutina CALCULAR_SENO --r0=-3:-1,3599:3604,0:3600:37
                                               # g21 aislado, LC-3 original vs NZP
python3 verificacion/prueba_sumover.py         # SUMOVER (benchmark/ y variante B) contra la suma exacta
python3 verificacion/cobertura.py 100 1        # líneas del benchmark ejecutadas por todo lo anterior
python3 verificacion/prueba_modulo.py g22_Tabla_SIN_y_COS COSENO_TABLA --r0 0:25736:97
                                               # un módulo aislado, barrido de entradas, LC-3 vs NZP
python3 verificacion/ref_lc3.py verificacion/original_lc3/main_grupo27.asm --solo-salida
                                               # corre el benchmark ORIGINAL en el simulador de referencia
```

`verificacion/original_lc3/` contiene los `.asm` originales de la cátedra sin
tocar; `verificacion/cambios.log` es el registro línea por línea de todo lo
modificado.

Resultados obtenidos:

* Benchmark automático: salida idéntica a la LC-3 (136.243 instrucciones).
* Seno `g21` reescrito: los 3.601 ángulos 0..3600 y los fuera de rango (resultado −1) dan
  exactamente lo mismo que el módulo original, conservando R1–R5, R6 y R7. Contra la LC-3
  original aislado: 116 ángulos, 0 diferencias.
* Menú interactivo, pruebas diferenciales con entradas aleatorias contra la LC-3 original
  (semillas 1–5, 7, 11 y 21, ≈1.200 sesiones): idénticas salvo los casos descritos abajo.
* Menú interactivo, `benchmark/` contra el port fiel (`verificacion/port_fiel/`): 300 sesiones
  aleatorias, todas idénticas.
* Barrido exhaustivo de `COSENO_TABLA` y `SENO_TABLA` con todos los ángulos del dominio
  (0 a 2π en Q3.12, 25.737 valores) y con la imagen completa en memoria: 0 diferencias.

### Caso conocido: ángulos fuera de dominio en seno/coseno por tabla

Si se le da a las rutinas de tabla (`g22`) un ángulo negativo o mayor que 2π
(≈ 25.736 en Q3.12), el índice se sale del final de la tabla y la rutina lee
memoria vecina. Eso es comportamiento indefinido del propio módulo: el resultado
depende de qué haya a continuación de la tabla, que en la LC-3 y en la ISA-NZP
no es lo mismo (otro mapa de memoria). Por eso en unas pocas sesiones aleatorias
con ángulos como `-1.5`, `-7.23828125` o `6.3671875` el valor de
seno/coseno por tabla difiere (siempre con módulo mayor que 1, es decir, basura
en ambas máquinas). No ocurre con ninguna entrada válida.

## 6. Notas

* Los programas se cargan en `x3000`; la pila arranca en `xFE00` y crece hacia abajo.
* `bench.py`/`simulador.py`/`ensamblador.py` son los mismos archivos de la v1.5 de
  la cátedra con la extensión 1.6 (saltos/LD/ST/LEA largos y `ADDI`) y sin el sufijo de versión
  en el nombre; las codificaciones de la 1.5 no cambian.
* La métrica «pila máx» solo cuenta valores de R6 que apuntan a una zona de pila
  válida (por encima de la imagen cargada); algunos módulos usan R6 como registro
  de uso general con valores chicos y eso no es pila.

## 7. Interfaz gráfica (opcional)

```
python3 interfaz.py                         # abre un programa de ejemplo
python3 interfaz.py benchmark/main_interactivo.asm
python3 interfaz.py binario/main_grupo27.bin
```

(En Windows: `python interfaz.py`.) Usa solo Tkinter, que viene con el instalador
de Python para Windows y macOS; en Linux puede hacer falta `sudo apt install python3-tk`.

* **Editor** con resaltado de sintaxis; los errores de ensamblado marcan la línea y, con doble
  clic sobre el mensaje, saltan a ella. Los `.EXTERNAL` se resuelven igual que en la línea de comandos.
* **F5** ensambla · **F6** ejecuta · **F7** paso a paso · **F8** pausa · **F9** reinicia. La velocidad
  se regula con el deslizador (de 1 instrucción/s a máxima).
* **Registros** (cambios en naranja), banderas N/Z/P, **desensamblado** alrededor del PC (con la
  línea de fuente correspondiente) y **memoria** en hexadecimal (admite una dirección, `Rn`, `PC` o una etiqueta).
* Un clic sobre una instrucción del desensamblado pone o quita un **breakpoint** (●).
* La **salida** del programa aparece en la consola; cuando el programa pide una tecla (GETC/IN) la interfaz
  espera lo que se escriba en «Entrada» (Enter para enviar; la casilla «↵ al final» agrega el salto de línea).
* Archivo ▸ Exportar genera `.bin`, `.hex`, `.lst` y `.sym` del programa ensamblado.

