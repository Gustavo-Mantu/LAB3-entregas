# C6 operación 1: ==REDUCCION DE ARGUMENTO (CORDIC)==

- Función llamada por el menú: `g20_Cordic_reduccion_de_argumento:Reduccion_Argumento` (controlador `main_menu_one_q12`)
- Operandos (del bloque `programa_del_menu_completo`): a = x25B3 (9651), b = x0000 (0)
- Resultado guardado por el menú: R0 = xF370 (-3216), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['xF370 (-3216)', 'x0000 (0)']
- Terminación: HALTED tras 5587 instrucciones (TRAP: {'OUT': 2, 'PUTS': 5, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **BLOQUEADO**

## Contrato

- Tipo de expectativa: pendiente
- Contrato: sin encabezado; solo el ejemplo 25081 -> -653 (verificado en C5-g20-1) (`lib/g20_Cordic_reduccion_de_argumento.asm`)
- Resultado: **BLOQUEADO** — sin referencia: falta resultado de referencia para a=9651 (o precisión documentada)
- Falta: resultado de referencia para a=9651 (o precisión documentada)
- Dato informativo (NO es un criterio de aprobación): valor matemático ideal -0.7853914817147931, obtenido -0.78515625, diferencia 0.964 LSB
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-01.txt (driver para generarla: `drivers/C6-01.asm`)

## Salida (modo verboso)

```


==REDUCCION DE ARGUMENTO (CORDIC)==
(Q3.12) 2.356201171
(Q3.12) -0.78515625
```
