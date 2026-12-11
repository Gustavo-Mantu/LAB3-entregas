# C6 operación 11: ==POTENCIACION (MULTIPLICACIONES SUCESIVAS)==

- Función llamada por el menú: `g5_Mul_Sucesiva_POW:Mul_Sucesiva_POW` (controlador `main_menu_q8_int_result_q8`)
- Operandos (del bloque `programa_del_menu_completo`): a = xFE00 (-512), b = x0005 (5)
- Resultado guardado por el menú: R0 = xE000 (-8192), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['xE000 (-8192)', 'x0000 (0)']
- Terminación: HALTED tras 1646 instrucciones (TRAP: {'OUT': 3, 'PUTS': 7, 'HALT': 1}); pila usada xFDF7-xFDFF (9 palabras); separación con la imagen: 44960 palabras
- Modo silencioso: HALTED, salida ''
- Estado: **OK**

## Contrato

- Tipo de expectativa: exacto
- Contrato: A^B en Q7.8; con A entero y A^B representable no hay otro valor posible (`lib/g5_Mul_Sucesiva_POW.asm:10-25`)
- Resultado: **OK** — resultado exacto xE000 (-8192)
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-11.txt (driver para generarla: `drivers/C6-11.asm`)

## Salida (modo verboso)

```


==POTENCIACION (MULTIPLICACIONES SUCESIVAS)==
(Q7.8) -2
(int) 5
(Q7.8) -32
```
