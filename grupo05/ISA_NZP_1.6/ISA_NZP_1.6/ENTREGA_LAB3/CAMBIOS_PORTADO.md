# Cambios hechos al benchmark para la ISA-NZP

El benchmark de la cátedra está escrito para la LC-3 original (memoria
direccionable por palabra). La ISA del grupo es direccionable por byte (palabra
de 16 bits = 2 bytes, PC += 2), así que todo lo que hacía aritmética con
direcciones o contaba "palabras" hubo que ajustarlo. La esencia de cada módulo
(el algoritmo y la operación matemática) **no se tocó**; solo se cambiaron las
líneas de abajo, con una excepción: el módulo del seno de Taylor (`g21`), que se
reescribió para aprovechar las instrucciones de la ISA (sección «Reescritura de
g21»; la cátedra permite modificar las subrutinas pensando en la ISA propuesta).
`main_grupo27.asm` y `main_interactivo.asm` están sin cambios.

Registro línea por línea (original → nuevo): `verificacion/cambios.log`.
Los originales sin modificar están en `verificacion/original_lc3/`. El port sin la
reescritura de `g21` (solo los ajustes de direcciones) se conserva en
`verificacion/port_fiel/`.

## Criterios aplicados

| Situación en LC-3 | Ajuste en ISA-NZP |
|---|---|
| Push/pop o marco de pila de *n* palabras (`ADD R6,R6,#±n`) | `#±2n` |
| Puntero que avanza/retrocede una palabra (`ADD Rx,Rx,#1`) | `#2` |
| Índice en una tabla de palabras o vector de punteros | índice × 2 (por ejemplo `ADD Ri,Ri,Ri`) antes de sumarlo a la base |
| Offset de tabla mayor al alcance de `LDH/STH` (5 bits) | acceso PC-relativo con `LEA` + offset en bytes |
| Texto en memoria con una palabra por carácter (`.STRINGZ` ocupa 1 palabra/carácter en LC-3) | cadena de bytes (`.STRINGZ` = 1 byte/carácter): `LDB`/`STB` y cursor `+1` |
| Símbolos PC-relativos (`TRABAJO+32`) | están en bytes en la ISA-NZP |

## Por módulo (`benchmark/lib/`)

| Archivo | Cambios | Qué se ajustó |
|---|---|---|
| `g5_Mul_Sucesiva_POW.asm` | 4 | marcos de pila de 4 y 5 palabras → 8 y 10 bytes |
| `g6_EXP.asm` | 8 | punteros y paso de tablas de pares (2 palabras = 4 bytes), fila de 17×2 palabras = 68 bytes, offset fuera de alcance de `LDH/STH` pasado a PC-relativo |
| `g11_CORDICLog.asm` | 1 | índice de `SEQ_I` / `LUT_ATANH` avanza 2 bytes |
| `g12_subrutina_grupo_12.asm` | 1 | índice de tabla de palabras × 2 |
| `g14_log_borchardt_q8_7.asm` | 1 | índice de tabla de palabras × 2 |
| `g18_booth.asm` | 2 | marco de pila de 7 palabras → 14 bytes |
| `g19_cordic_multiplicacion.asm` | 1 | puntero a `CM_TABLA_Z` avanza 2 bytes |
| `g22_Tabla_SIN_y_COS.asm` | 31 | 15 push + 15 pop de 1 palabra → 2 bytes; índice de tabla × 2 |
| `g23_modulo_sqrt_nr.asm` | 2 | apila 4 palabras → 8 bytes |
| `g27_main_menu_PROGRESO.asm` | 13 | índices en vectores/tablas de punteros × 2, buffer de texto como cadena de bytes, `incr` del cursor de operaciones en bytes |
| `g27_todec.asm` | 14 | buffer de dígitos como bytes (`STB`/`LDB`), tabla de pares de potencias de 10 (paso de 4 bytes) |
| `g27_getline.asm` | 2 | línea leída como cadena de bytes |
| `g27_fromdec.asm` | 3 | idem (lectura de decimal desde bytes) |
| `g27_fromhex.asm` | 2 | idem (lectura de hexadecimal desde bytes) |
| `g27_getcfiltered.asm` | 2 | el filtro de caracteres es un `.STRINGZ` (bytes) |

Los otros 22 módulos ensamblan y funcionan sin ningún cambio de direcciones
(entre ellos `g21`, que se reescribió por rendimiento; ver abajo).

## Reescritura de `g21` (seno de Taylor): `g21_senotaylor_subrutina.asm`

Entrada y salida no cambian: `R0` = ángulo en décimas de grado (0..3600); devuelve
el seno en Q3.12 en `R0`, o −1 si el ángulo está fuera de rango; conserva
R1–R5, R6 y R7. El cálculo es el mismo de la versión original:

    x = r·12868/1800     X2 = x²/4096     X3 = x·X2/4096     X5 = X3·X2/4096
    S = x − X3/6 + X5/120 − (X5/120·X2/4096)/42     (con el signo del cuadrante)

pero en lugar de multiplicar y dividir con bucles de suma y resta repetida (en
base 32768; de ~150 a ~640.000 instrucciones por llamada según el ángulo, 221.428 con el del benchmark) se usa:

| Operación original | Ahora |
|---|---|
| `r·12868/1800` | `7·r + (67·r)/450` (`MUL`, `SHR`, `DIV`; 12868 = 7·1800 + 4·67) |
| productos de 32 bits `a·b/4096` | `a = 64h + l`, `b = 64H + L`: `h·H + ((h·L + l·H + ((l·L) >> 6)) >> 6)`, exacto, con `MUL` (16 bits bajos) y `SHR` |
| `X5` hasta ~39.000 (no entra con signo) | se trata sin signo: `X5/120 = (X5 >> 3)/15` con `SHR` lógico y `DIV` |
| división por 6, 42, 450 | `DIV` |
| reducción de cuadrante (4 comparaciones) | `a > 1800` → signo negativo y `a − 1800`; luego `s > 900` → `1800 − s` |

Verificación: `verificacion/prueba_g21.py` compara los 3.601 ángulos de 0 a 3600 y los
fuera de rango contra el módulo original (resultado idéntico, registros conservados), y
`verificacion/prueba_modulo.py g21_senotaylor_subrutina CALCULAR_SENO ...` contra la LC-3
original (116 ángulos, 0 diferencias). Instrucciones por llamada: 18 a 104 (original: de
~150 a ~640.000). El código ocupa 191 palabras contra 391 del módulo original enlazado.

## Resultado

| | LC-3 original | ISA-NZP, port fiel | ISA-NZP, `benchmark/` (definitivo) |
|---|---|---|---|
| Instrucciones ejecutadas (usuario) | 357.505 | 357.574 | **136.243** |
| Tamaño de la imagen | 7896 palabras | 6817 palabras (13.634 bytes) | 6617 palabras (13.234 bytes) |
| Salida del benchmark | — | idéntica a la de la LC-3 | idéntica a la de la LC-3 |

La diferencia de 69 instrucciones del port fiel (0,02 %) corresponde a las
instrucciones extra de los ajustes `×2` de índices y punteros. La baja de 221.331
instrucciones (−61,9 %) del definitivo es la reescritura de `g21`.
