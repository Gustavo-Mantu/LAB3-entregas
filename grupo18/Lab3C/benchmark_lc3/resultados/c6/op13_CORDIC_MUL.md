# C6 operación 13: ==MULTIPLICACION (CORDIC)==

- Función llamada por el menú: `g19_cordic_multiplicacion:CORDIC_MUL` (controlador `main_menu_two_q8`)
- Operandos (del bloque `programa_del_menu_completo`): a = x0DD4 (3540), b = xF8C3 (-1853)
- Resultado guardado por el menú: R0 = x9BE8 (-25624), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x9BE8 (-25624)', 'x0000 (0)']
- Terminación: HALTED tras 12516 instrucciones (TRAP: {'OUT': 3, 'PUTS': 7, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **BLOQUEADO**

## Contrato

- Tipo de expectativa: pendiente
- Contrato: aproximación CORDIC; solo el ejemplo 512 x 768 -> 1536 (C5-g19-1) (`lib/g19_cordic_multiplicacion.asm:10`)
- Resultado: **BLOQUEADO** — sin referencia: falta resultado de referencia para estos operandos o precisión de CORDIC
- Falta: resultado de referencia para estos operandos o precisión de CORDIC
- Dato informativo (NO es un criterio de aprobación): valor matemático ideal -100.09185791015625, obtenido -100.09375, diferencia -0.484 LSB
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-13.txt (driver para generarla: `drivers/C6-13.asm`)

## Salida (modo verboso)

```


==MULTIPLICACION (CORDIC)==
(Q7.8) 13.828125
(Q7.8) -7.23828125
(Q7.8) -100.09375
```
