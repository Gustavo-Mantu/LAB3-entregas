# C6 operación 18: ==DIVISION (CORDIC)==

- Función llamada por el menú: `g1_cordic_division:CORDIC_DIV` (controlador `main_menu_two_q15`)
- Operandos (del bloque `programa_del_menu_completo`): a = x2000 (8192), b = x599A (22938)
- Resultado guardado por el menú: R0 = x2DB7 (11703), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x2DB7 (11703)', 'x0000 (0)']
- Terminación: HALTED tras 6326 instrucciones (TRAP: {'OUT': 3, 'PUTS': 7, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **OK**

## Contrato

- Tipo de expectativa: tolerancia
- Contrato: y0/x0 en Q15 con error típico de 1 LSB (`lib/g1_cordic_division.asm:5-11`)
- Resultado: **OK** — 0.347 LSB del valor exacto: dentro del umbral operativo del runner (1 LSB), tomado de un «error típico» de la fuente, no de una cota máxima
- Dato informativo (NO es un criterio de aprobación): valor matemático ideal 0.35713662917429595, obtenido 0.357147216796875, diferencia 0.347 LSB
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-18.txt (driver para generarla: `drivers/C6-18.asm`)

## Salida (modo verboso)

```


==DIVISION (CORDIC)==
(Q0.15) 0.25
(Q0.15) 0.700012206
(Q0.15) 0.357147215
```
