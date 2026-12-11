# C6 operación 10: ==EXPONENCIACION==

- Función llamada por el menú: `g6_EXP:EXP_Q3_12` (controlador `main_menu_one_q12_result_q8`)
- Operandos (del bloque `programa_del_menu_completo`): a = x1000 (4096), b = x0000 (0)
- Resultado guardado por el menú: R0 = x02B8 (696), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x02B8 (696)', 'x0000 (0)']
- Terminación: HALTED tras 7680 instrucciones (TRAP: {'OUT': 2, 'PUTS': 5, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **OK**

## Contrato

- Tipo de expectativa: exacto
- Contrato: ejemplo documentado: R0=x1000 (1.0) -> R0=x02B8 (`lib/g6_EXP.asm:12`)
- Resultado: **OK** — resultado exacto x02B8 (696)
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-10.txt (driver para generarla: `drivers/C6-10.asm`)

## Salida (modo verboso)

```


==EXPONENCIACION==
(Q3.12) 1
(Q7.8) 2.71875
```
