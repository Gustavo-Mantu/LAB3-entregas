# C6 operación 22: ==MINIMO COMUN MULTIPLO==

- Función llamada por el menú: `g7_mcm:MCM` (controlador `main_menu_two_int`)
- Operandos (del bloque `programa_del_menu_completo`): a = x0010 (16), b = x0026 (38)
- Resultado guardado por el menú: R0 = x0130 (304), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x0130 (304)', 'x0000 (0)']
- Terminación: HALTED tras 845 instrucciones (TRAP: {'OUT': 3, 'PUTS': 7, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **OK**

## Contrato

- Tipo de expectativa: exacto
- Contrato: MCM(|a|, |b|) exacto (x8000 si supera 32767) (`lib/g7_mcm.asm:9-13`)
- Resultado: **OK** — resultado exacto x0130 (304)
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-22.txt (driver para generarla: `drivers/C6-22.asm`)

## Salida (modo verboso)

```


==MINIMO COMUN MULTIPLO==
(int) 16
(int) 38
(int) 304
```
