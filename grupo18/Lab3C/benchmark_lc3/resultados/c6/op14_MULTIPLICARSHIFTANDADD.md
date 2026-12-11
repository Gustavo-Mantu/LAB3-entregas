# C6 operación 14: ==MULTIPLICACION (BASIC)==

- Función llamada por el menú: `g3_MultiplicacionSHIFTandADD:MULTIPLICARSHIFTANDADD` (controlador `main_menu_two_q8_result_dq16`)
- Operandos (del bloque `programa_del_menu_completo`): a = x0DD4 (3540), b = xF8C3 (-1853)
- Resultado guardado por el menú: R0 = xFF9A (-102), R1 = xE87C (-6020)
- Mismo resultado dentro de main_grupo27: ['xFF9A (-102)', 'xE87C (-6020)']
- Terminación: HALTED tras 8511 instrucciones (TRAP: {'OUT': 3, 'PUTS': 7, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **ERROR**

## Contrato

- Tipo de expectativa: exacto
- Contrato: R0:R1 = producto exacto Q16.16 de los dos operandos Q8.8 (`lib/g3_MultiplicacionSHIFTandADD.asm:1-8`)
- Resultado: **ERROR** — R0 = xFF9A (-102), esperado xFF9B (-101)
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-14.txt (driver para generarla: `drivers/C6-14.asm`)

## Salida (modo verboso)

```


==MULTIPLICACION (BASIC)==
(Q7.8) 13.828125
(Q7.8) -7.23828125
(Q15.16) -101.09185791
```
