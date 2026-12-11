# C6 operación 3: ==SENO TRIGONOMETRICO (TABLE)==

- Función llamada por el menú: `g22_Tabla_SIN_y_COS:SENO_TABLA` (controlador `main_menu_one_q12_result_q14`)
- Operandos (del bloque `programa_del_menu_completo`): a = x10C1 (4289), b = x0000 (0)
- Resultado guardado por el menú: R0 = x376C (14188), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x376C (14188)', 'x0000 (0)']
- Terminación: HALTED tras 6926 instrucciones (TRAP: {'OUT': 2, 'PUTS': 5, 'HALT': 1}); pila usada xFDF3-xFDFF (13 palabras); separación con la imagen: 44956 palabras
- Modo silencioso: HALTED, salida ''
- Estado: **BLOQUEADO**

## Contrato

- Tipo de expectativa: pendiente
- Contrato: Q3.12 -> Q1.14, sin precisión documentada (`lib/g22_Tabla_SIN_y_COS.asm:3-7`)
- Resultado: **BLOQUEADO** — sin referencia: falta resultado de referencia o precisión de la tabla
- Falta: resultado de referencia o precisión de la tabla
- Dato informativo (NO es un criterio de aprobación): valor matemático ideal 0.8659861958364236, obtenido 0.865966796875, diferencia -0.318 LSB
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-03.txt (driver para generarla: `drivers/C6-03.asm`)

## Salida (modo verboso)

```


==SENO TRIGONOMETRICO (TABLE)==
(Q3.12) 1.04711914
(Q1.14) 0.865966796
```
