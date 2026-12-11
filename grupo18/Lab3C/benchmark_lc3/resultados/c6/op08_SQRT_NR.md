# C6 operación 8: ==RAIZ CUADRADA (NON RESTORING)==

- Función llamada por el menú: `g23_modulo_sqrt_nr:SQRT_NR` (controlador `main_menu_one_q8_result_q9`)
- Operandos (del bloque `programa_del_menu_completo`): a = x045B (1115), b = x0000 (0)
- Resultado guardado por el menú: R0 = x042D (1069), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x042D (1069)', 'x0000 (0)']
- Terminación: HALTED tras 6979 instrucciones (TRAP: {'OUT': 2, 'PUTS': 5, 'HALT': 1}); pila usada xFDFC-xFDFF (4 palabras); separación con la imagen: 44965 palabras
- Modo silencioso: HALTED, salida ''
- Estado: **OK**

## Contrato

- Tipo de expectativa: exacto
- Contrato: sqrt(x) en Q6.9 redondeada al más cercano (`lib/g23_modulo_sqrt_nr.asm:21-24`)
- Resultado: **OK** — resultado exacto x042D (1069)
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-08.txt (driver para generarla: `drivers/C6-08.asm`)

## Salida (modo verboso)

```


==RAIZ CUADRADA (NON RESTORING)==
(Q7.8) 4.35546875
(Q6.9) 2.087890625
```
