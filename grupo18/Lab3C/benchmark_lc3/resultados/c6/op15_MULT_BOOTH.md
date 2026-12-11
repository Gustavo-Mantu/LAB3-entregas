# C6 operación 15: ==MULTIPLICACION (BOOTH)==

- Función llamada por el menú: `g18_booth:MULT_BOOTH` (controlador `main_menu_two_q8`)
- Operandos (del bloque `programa_del_menu_completo`): a = x0DD4 (3540), b = xF8C3 (-1853)
- Resultado guardado por el menú: R0 = x9BE8 (-25624), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x9BE8 (-25624)', 'x0000 (0)']
- Terminación: HALTED tras 13123 instrucciones (TRAP: {'OUT': 3, 'PUTS': 7, 'HALT': 1}); pila usada xFDF9-xFDFF (7 palabras); separación con la imagen: 44962 palabras
- Modo silencioso: HALTED, salida ''
- Estado: **OK**

## Contrato

- Tipo de expectativa: exacto
- Contrato: R0 = P[23:8] del producto exacto (sin desbordamiento) (`lib/g18_booth.asm:13, 35-36`)
- Resultado: **OK** — resultado exacto x9BE8 (-25624)
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-15.txt (driver para generarla: `drivers/C6-15.asm`)

## Salida (modo verboso)

```


==MULTIPLICACION (BOOTH)==
(Q7.8) 13.828125
(Q7.8) -7.23828125
(Q7.8) -100.09375
```
