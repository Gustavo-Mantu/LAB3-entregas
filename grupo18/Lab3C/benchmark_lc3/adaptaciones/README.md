# Adaptaciones del benchmark

**No hay adaptaciones: ninguno de los 38 archivos necesitó una copia modificada.** Esta
carpeta existe para alojarlas si alguna vez hacen falta; cada una debería indicar qué
cambió, por qué y qué comportamiento conserva.

## Por qué los archivos T2 y T3 no necesitan portado en el modo LC-3

La clasificación T1/T2/T3 proviene de la *Auditoría LC-3 — Etapa 2* (matriz de
compatibilidad, págs. 14-17). Allí se definió para **traducir el benchmark a la ISA
nativa de Lab3C**, que direcciona bytes:

- T1: traducción automática (sintaxis, alias, offsets ×2, enlace);
- T2: T1 más una regla fija para la pila en R6 (offsets ×2 sobre R6);
- T3: portado asistido, porque hay registros con direcciones cuyo origen no es local
  (tablas indexadas, cursores, recorridos de cadenas) que habría que duplicar a mano.

El subsistema `lc3/` no traduce a esa ISA: implementa LC-3 con memoria de 65 536
**palabras**, PC + 1 y desplazamientos en palabras. Las sumas de 1 a un puntero, los
índices de tabla y los marcos de pila del benchmark ya están en esas unidades, así que
el original se ensambla y se ejecuta tal cual.

| Nivel | Archivos | Qué significa en el modo LC-3 | Evidencia (ver `resultados/informe.md`) |
|---|---|---|---|
| T2 | g5, g18, g23 | La regla de pila se reduce a la convención del runner: R6 inicial = xFE00 (`lc3/simulator/runner.py`). | N1-N4 OK; los casos C5 de g5, g18 y g23 comprueban que R6 vuelve a su valor; `main` también termina igual con R6 = 0 y memoria plana. |
| T3 | g6, g11, g12, g14, g22, g27_getcfiltered, g27_getline, g27_fromhex, g27_fromdec, g27_todec, g27_main_menu_PROGRESO | Sin cambios: los recorridos ya cuentan palabras. | N1-N4 OK. Se ejercitan las tablas de g6, g11, g12, g14 y g22 (C6), los recorridos de cadenas de getcfiltered, getline, fromhex, fromdec y todec (C5) y el cursor, los nodos y la tabla de saltos del menú (23 operaciones C6 y 3 sesiones interactivas). |
| T1 | los 24 restantes | Sin cambios. | N1-N4 OK (getval_buffer: N4 no aplica, solo datos). |

Una adaptación solo se justificaría para cambiar el **comportamiento** de un programa.
Eso no se hizo: el defecto de g3 se documenta y se deja como está, porque corregirlo
escondería una diferencia real del benchmark.
