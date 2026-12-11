# C6 operación 9: ==RAIZ CUADRADA (NEWTON-RAPHSON)==

- Función llamada por el menú: `g9_sqrt_nr_dq16:SQRT_NR_DQ16` (controlador `main_menu_one_dq16`)
- Operandos (del bloque `programa_del_menu_completo`): a = x0004 (4), b = x5B63 (23395)
- Resultado guardado por el menú: R0 = x0002 (2), R1 = x1700 (5888)
- Mismo resultado dentro de main_grupo27: ['x0002 (2)', 'x1700 (5888)']
- Terminación: HALTED tras 10698 instrucciones (TRAP: {'OUT': 2, 'PUTS': 5, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **BLOQUEADO**

## Contrato

- Tipo de expectativa: pendiente
- Contrato: Q15.16 -> Q15.16, sin precisión documentada (`lib/g9_sqrt_nr_dq16.asm:3-6`)
- Resultado: **BLOQUEADO** — sin referencia: falta resultado de referencia o precisión de Newton-Raphson
- Falta: resultado de referencia o precisión de Newton-Raphson
- Dato informativo (NO es un criterio de aprobación): valor matemático ideal 2.0873378667856306, obtenido 2.08984375, diferencia 164.226 LSB
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-09.txt (driver para generarla: `drivers/C6-09.asm`)

## Salida (modo verboso)

```


==RAIZ CUADRADA (NEWTON-RAPHSON)==
(Q15.16) 4.356979368
(Q15.16) 2.08984375
```
