# C6 operación 2: ==SENO TRIGONOMETRICO (TAYLOR)==

- Función llamada por el menú: `g21_senotaylor_subrutina:CALCULAR_SENO` (controlador `main_menu_one_int_result_q12`)
- Operandos (del bloque `programa_del_menu_completo`): a = x0258 (600), b = x0000 (0)
- Resultado guardado por el menú: R0 = x0DDB (3547), R1 = x0000 (0)
- Mismo resultado dentro de main_grupo27: ['x0DDB (3547)', 'x0000 (0)']
- Terminación: HALTED tras 225906 instrucciones (TRAP: {'OUT': 2, 'PUTS': 5, 'HALT': 1}); no escribió por encima de la imagen (sin uso de pila)
- Modo silencioso: HALTED, salida ''
- Estado: **BLOQUEADO**

## Contrato

- Tipo de expectativa: pendiente
- Contrato: sin contrato de precisión; entrada en décimas de grado (programa de g21) (`lib/g21_senotaylor_subrutina.asm`)
- Resultado: **BLOQUEADO** — sin referencia: falta resultado de referencia o precisión de la serie de Taylor
- Falta: resultado de referencia o precisión de la serie de Taylor
- Dato informativo (NO es un criterio de aprobación): valor matemático ideal 0.8660254037844386, obtenido 0.865966796875, diferencia -0.24 LSB
- Referencia de la cátedra: BLOQUEADO — falta referencias/catedra/C6-02.txt (driver para generarla: `drivers/C6-02.asm`)

## Salida (modo verboso)

```


==SENO TRIGONOMETRICO (TAYLOR)==
(int) 600
(Q3.12) 0.865966796
```
