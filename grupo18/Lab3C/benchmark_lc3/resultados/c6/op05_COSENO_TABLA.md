# C6 operación 5: ==COSENO TRIGONOMETRICO (TABLE)==

- Función llamada por el menú: `g22_Tabla_SIN_y_COS:COSENO_TABLA` (controlador `main_menu_one_q12_result_q14`)
- Operandos (del bloque `programa_del_menu_completo`): a = x10C1 (4289), b = x0000 (0)
- Resultado guardado por el menú: R0 = x2001 (8193), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x2001 (8193)', 'x0000 (0)']
- Terminación: HALTED tras 4821 instrucciones (TRAP: {'OUT': 2, 'PUTS': 5, 'HALT': 1}); pila usada xFDF2-xFDFF (14 palabras); separación con la imagen: 44955 palabras
- Modo silencioso: HALTED, salida ''
- Estado: **BLOQUEADO**

## Contrato

- Tipo de expectativa: pendiente
- Contrato: Q3.12 -> Q1.14, sin precisión documentada (`lib/g22_Tabla_SIN_y_COS.asm:3-7`)
- Resultado: **BLOQUEADO** — sin referencia: falta resultado de referencia o precisión de la tabla
- Falta: resultado de referencia o precisión de la tabla
- Dato informativo (NO es un criterio de aprobación): valor matemático ideal 0.5000679040098048, obtenido 0.50006103515625, diferencia -0.113 LSB
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-05.txt (driver para generarla: `drivers/C6-05.asm`)

## Salida (modo verboso)

```


==COSENO TRIGONOMETRICO (TABLE)==
(Q3.12) 1.04711914
(Q1.14) 0.500061035
```
