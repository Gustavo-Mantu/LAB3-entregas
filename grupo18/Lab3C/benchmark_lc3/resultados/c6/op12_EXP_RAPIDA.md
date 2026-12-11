# C6 operación 12: ==POTENCIACION (EXPONENCIACION BINARIA)==

- Función llamada por el menú: `g4_potencia:EXP_RAPIDA` (controlador `main_menu_two_int`)
- Operandos (del bloque `programa_del_menu_completo`): a = xFFFE (-2), b = x0005 (5)
- Resultado guardado por el menú: R0 = xFFE0 (-32), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['xFFE0 (-32)', 'x0000 (0)']
- Terminación: HALTED tras 875 instrucciones (TRAP: {'OUT': 3, 'PUTS': 7, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **OK**

## Contrato

- Tipo de expectativa: exacto
- Contrato: R0 = base ^ exponente (entero) (`lib/g4_potencia.asm:2-9`)
- Resultado: **OK** — resultado exacto xFFE0 (-32)
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-12.txt (driver para generarla: `drivers/C6-12.asm`)

## Salida (modo verboso)

```


==POTENCIACION (EXPONENCIACION BINARIA)==
(int) -2
(int) 5
(int) -32
```
