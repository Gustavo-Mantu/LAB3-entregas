# Grupo 27 - Formato de punto fijo (Formato Q) - Agentes - _LC3 Assembly_

**Consigna**: Se debe desarrollar y depurar, tanto en un lenguaje de alto nivel como en lenguaje ensamblador de la LC3, algunas operaciones entre datos en formato Q.

## Integrantes

- Zimmermann, Miguel Angel (@ZimmerMaster26)
- Espinola, Tobias (@T0bias1)
- Gonzalez, Nahuel Sebastián (@Acelerator909)

## Contenidos

- `main.py`: Programa en Python que realiza conversiones y operaciones en formato Q:
    - Pide por consola los valores de `num_A` y `num_B` en formato decimal ($float$).
    - Se convierte `num_A` a $Q3.12$ y `num_B` a $Q7.8$.
    - Se convierte `num_A` a $Q7.8$.
    - Se realiza la multiplicación entre `num_A` y `num_B`.
    - Se realiza la división entre `num_A` y `num_B`. 

- `main.asm`: Programa en ensamblador que realiza una conversión y una multiplicación:
    - Tiene guardado como constantes en memoria $\pi$ en $Q3.12$ y $-e$ en $Q7.8$.
    - Convierte $\pi$ de $Q3.12$ a $Q7.8$ (de `x3243` a `x0324`).
    - Multiplica $\pi$ por $-e$ en formato $Q7.8$ (aprox. $-8.53$ osease `xF776`).

<!--
## Observaciones
-->

