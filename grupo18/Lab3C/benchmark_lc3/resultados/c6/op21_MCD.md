# C6 operación 21: ==MAXIMO COMUN DIVISOR==

- Función llamada por el menú: `g7_mcd:MCD` (controlador `main_menu_two_int`)
- Operandos (del bloque `programa_del_menu_completo`): a = x0030 (48), b = x0012 (18)
- Resultado guardado por el menú: R0 = x0006 (6), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x0006 (6)', 'x0000 (0)']
- Terminación: HALTED tras 757 instrucciones (TRAP: {'OUT': 3, 'PUTS': 7, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **OK**

## Contrato

- Tipo de expectativa: exacto
- Contrato: MCD(|a|, |b|) exacto (`lib/g7_mcd.asm:8-11`)
- Resultado: **OK** — resultado exacto x0006 (6)
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-21.txt (driver para generarla: `drivers/C6-21.asm`)

## Salida (modo verboso)

```


==MAXIMO COMUN DIVISOR==
(int) 48
(int) 18
(int) 6
```
