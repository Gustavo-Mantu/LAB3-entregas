# C6 operación 16: ==DIVISION (LONG DIVISION)==

- Función llamada por el menú: `g10_division_larga:DIV_LONG` (controlador `main_menu_two_q8`)
- Operandos (del bloque `programa_del_menu_completo`): a = x065E (1630), b = x033C (828)
- Resultado guardado por el menú: R0 = x01F7 (503), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x01F7 (503)', 'x0000 (0)']
- Terminación: HALTED tras 9055 instrucciones (TRAP: {'OUT': 3, 'PUTS': 7, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **OK**

## Contrato

- Tipo de expectativa: exacto
- Contrato: a/b en Q7.8 truncado hacia cero (`lib/g10_division_larga.asm:11-12, 29-31`)
- Resultado: **OK** — resultado exacto x01F7 (503)
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-16.txt (driver para generarla: `drivers/C6-16.asm`)

## Salida (modo verboso)

```


==DIVISION (LONG DIVISION)==
(Q7.8) 6.3671875
(Q7.8) 3.234375
(Q7.8) 1.96484375
```
