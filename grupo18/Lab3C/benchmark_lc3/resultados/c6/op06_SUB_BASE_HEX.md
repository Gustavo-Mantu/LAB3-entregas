# C6 operación 6: ==EXPRESION CON BASE (HEX)==

- Función llamada por el menú: `g24_conversor_lc3_max:SUB_BASE_HEX` (controlador `main_menu_one_int_noresult`)
- Operandos (del bloque `programa_del_menu_completo`): a = x053E (1342), b = x0000 (0)
- Resultado guardado por el menú: R0 = x053E (1342), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x053E (1342)', 'x0000 (0)']
- Terminación: HALTED tras 510 instrucciones (TRAP: {'OUT': 6, 'PUTS': 4, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida 'Hexadecimal: 053E\n'
- Estado: **OK**

## Contrato

- Tipo de expectativa: texto
- Contrato: imprime el entero de R0 en hexadecimal (4 dígitos) (`lib/g24_conversor_lc3_max.asm:6-11`)
- Resultado: **OK** — la salida contiene 'Hexadecimal: 053E'
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-06.txt (driver para generarla: `drivers/C6-06.asm`)

## Salida (modo verboso)

```


==EXPRESION CON BASE (HEX)==
(int) 1342
Hexadecimal: 053E
```
