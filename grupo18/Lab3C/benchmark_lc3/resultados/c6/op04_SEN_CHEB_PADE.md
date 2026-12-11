# C6 operación 4: ==SENO TRIGONOMETRICO (CHEVYSHEV-PADE)==

- Función llamada por el menú: `g30_seno_cheb_pade:SEN_CHEB_PADE` (controlador `main_menu_one_q12_result_q14`)
- Operandos (del bloque `programa_del_menu_completo`): a = x10C1 (4289), b = x0000 (0)
- Resultado guardado por el menú: R0 = x376B (14187), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x376B (14187)', 'x0000 (0)']
- Terminación: HALTED tras 6886 instrucciones (TRAP: {'OUT': 2, 'PUTS': 5, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **BLOQUEADO**

## Contrato

- Tipo de expectativa: pendiente
- Contrato: aproximación minimax Q3.12 -> Q1.14, sin error máximo documentado (`lib/g30_seno_cheb_pade.asm:1-14`)
- Resultado: **BLOQUEADO** — sin referencia: falta resultado de referencia o error máximo
- Falta: resultado de referencia o error máximo
- Dato informativo (NO es un criterio de aprobación): valor matemático ideal 0.8659861958364236, obtenido 0.86590576171875, diferencia -1.318 LSB
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-04.txt (driver para generarla: `drivers/C6-04.asm`)

## Salida (modo verboso)

```


==SENO TRIGONOMETRICO (CHEVYSHEV-PADE)==
(Q3.12) 1.04711914
(Q1.14) 0.865905761
```
