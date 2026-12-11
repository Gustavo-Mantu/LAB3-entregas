# C6 operación 19: ==LOGARITMO== (BORCHARDT)

- Función llamada por el menú: `g14_log_borchardt_q8_7:LN_GENERAL_Q8_7` (controlador `main_menu_one_q7`)
- Operandos (del bloque `programa_del_menu_completo`): a = x0100 (256), b = x0000 (0)
- Resultado guardado por el menú: R0 = x0059 (89), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x0059 (89)', 'x0000 (0)']
- Terminación: HALTED tras 5557 instrucciones (TRAP: {'OUT': 2, 'PUTS': 5, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **BLOQUEADO**

## Contrato

- Tipo de expectativa: pendiente
- Contrato: sin contrato de precisión; el menú pasa el operando como Q8.7 (`lib/g14_log_borchardt_q8_7.asm`)
- Resultado: **BLOQUEADO** — sin referencia: falta contrato (precisión) o resultado de referencia
- Falta: contrato (precisión) o resultado de referencia
- Dato informativo (NO es un criterio de aprobación): valor matemático ideal 0.6931471805599453, obtenido 0.6953125, diferencia 0.277 LSB
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-19.txt (driver para generarla: `drivers/C6-19.asm`)

## Salida (modo verboso)

```


==LOGARITMO== (BORCHARDT)
(Q8.7) 2
(Q8.7) 0.6953125
```
