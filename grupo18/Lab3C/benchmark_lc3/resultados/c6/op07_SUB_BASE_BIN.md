# C6 operación 7: ==EXPRESION CON BASE (BIN)==

- Función llamada por el menú: `g24_conversor_lc3_max:SUB_BASE_BIN` (controlador `main_menu_one_int_noresult`)
- Operandos (del bloque `programa_del_menu_completo`): a = xFBCA (-1078), b = x0000 (0)
- Resultado guardado por el menú: R0 = xFBCA (-1078), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['xFBCA (-1078)', 'x0000 (0)']
- Terminación: HALTED tras 509 instrucciones (TRAP: {'OUT': 18, 'PUTS': 4, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida 'Binario: 1111101111001010\n'
- Estado: **OK**

## Contrato

- Tipo de expectativa: texto
- Contrato: imprime el entero de R0 en binario (16 bits) (`lib/g24_conversor_lc3_max.asm:71-76`)
- Resultado: **OK** — la salida contiene 'Binario: 1111101111001010'
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-07.txt (driver para generarla: `drivers/C6-07.asm`)

## Salida (modo verboso)

```


==EXPRESION CON BASE (BIN)==
(int) -1078
Binario: 1111101111001010
```
