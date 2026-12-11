# C6 operación 20: ==LOGARITMO== (CORDIC)

- Función llamada por el menú: `g11_CORDICLog:CORDIC_LOG_BASE` (controlador `main_menu_one_q12`)
- Operandos (del bloque `programa_del_menu_completo`): a = x2000 (8192), b = x0000 (0)
- Resultado guardado por el menú: R0 = x0B18 (2840), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x0B18 (2840)', 'x0000 (0)']
- Terminación: HALTED tras 6404 instrucciones (TRAP: {'OUT': 2, 'PUTS': 5, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **BLOQUEADO**

## Contrato

- Tipo de expectativa: pendiente
- Contrato: ln(m) en Q3.12, sin precisión documentada (`lib/g11_CORDICLog.asm:2-7`)
- Resultado: **BLOQUEADO** — sin referencia: falta resultado de referencia o precisión
- Falta: resultado de referencia o precisión
- Dato informativo (NO es un criterio de aprobación): valor matemático ideal 0.6931471805599453, obtenido 0.693359375, diferencia 0.869 LSB
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-20.txt (driver para generarla: `drivers/C6-20.asm`)

## Salida (modo verboso)

```


==LOGARITMO== (CORDIC)
(Q3.12) 2
(Q3.12) 0.693359375
```
