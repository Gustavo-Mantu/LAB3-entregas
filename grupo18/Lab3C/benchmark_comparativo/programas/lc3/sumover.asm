; =============================================================================
; SUMOVER: suma de 16 bits con acarreo de entrada y de salida - LC-3 clásico.
; Benchmark comparativo, E8. Especificación: SUMOVER de g27_sumover.asm (benchmark original;
; este archivo no lo copia: es una implementación propia, fiel a su algoritmo y a su
; estructura de ramas, incluidas sus redundancias; el original se mide aparte).
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/sumover.py le antepone el driver
; y agrega .END, en memoria.
;
; Contrato (el mismo que programas/nativo/sumover.asm, salvo el guardado):
;   Entrada:  R0 = A, R1 = B (palabras de 16 bits), R2 = acarreo de entrada (0 o 1; otros
;             valores quedan fuera del dominio).
;   Salida:   R0 = (A + B + cin) mód 2^16;  R2 = acarreo de salida SIN SIGNO (0 o 1).
;             No hay salida de desbordamiento con signo.
;   Preserva: R1, R3, R4 (zona estática SO_R1, SO_R3, SO_R4: NO es reentrante).
;             R5 y R6: no se modifican. R7: al volver contiene la dirección de retorno.
;             Banderas NZP al volver: no forman parte del contrato.
;   Memoria:  escribe SO_R1, SO_R3, SO_R4; lee SO_MASK y, si hace falta, SO_MSBK. Sin pila.
;   Entrada por JSR/JSRR a SUMOVER; vuelve con RET.
;
; Algoritmo (el del original): a = 2^15 a15 + a', b = 2^15 b15 + b', con a', b' < 2^15.
;   k = a15 + b15;  T = cin + a' + b'  (<= 65535: entra en 16 bits sin signo);
;   c15 = bit 15 de T;  k = k + c15;
;   R0 = (T & x7FFF) + (x8000 si k es impar);  R2 = bit 1 de k  (k <= 3).
;   Demostración: A + B + cin = 2^15 k + (T mód 2^15), con T mód 2^15 < 2^15; por lo tanto
;   la suma mód 2^16 es 2^15 (k mód 2) + (T mód 2^15) y el acarreo es floor(k / 2).
;
; Bloques (rangos contiguos que sumover.py mide por separado):
;   SO_P    [SUMOVER, SO_MSB)   guardar R1, R3, R4
;   SO_MSB  [SO_MSB, SO_SUMA)   R3 = A, R0 = cin, k = 0; contar los bits 15 de A y de B
;   SO_SUMA [SO_SUMA, SO_RES)   máscara x7FFF, T = cin + a' + b', contar c15
;   SO_RES  [SO_RES, SO_C)      componer el resultado
;   SO_C    [SO_C, SO_E)        acarreo de salida = bit 1 de k
;   SO_E    [SO_E, SO_RET]      restaurar R1, R3, R4 y RET
;
; Registros: R0 = cin / resultado, R1 = B (se enmascara: por eso se guarda), R2 = k / acarreo,
;   R3 = A, R4 = máscara / temporal.
; =============================================================================
SUMOVER
        ST R1, SO_R1
        ST R3, SO_R3
        ST R4, SO_R4
SO_MSB
        ADD R3, R0, #0          ; R3 = A
        ADD R0, R2, #0          ; R0 = cin
        AND R2, R2, #0          ; k = 0
        ADD R3, R3, #0          ; (redundante en el original: se conserva, D4)
        BRzp SO_TEST_B
        ADD R2, R2, #1          ; bit 15 de A
SO_TEST_B
        ADD R1, R1, #0
        BRzp SO_SUMA
        ADD R2, R2, #1          ; bit 15 de B
SO_SUMA
        LD R4, SO_MASK          ; x7FFF
        AND R3, R3, R4          ; a'
        AND R1, R1, R4          ; b'
        ADD R0, R0, R3
        ADD R0, R0, R1          ; T = cin + a' + b'; N = c15
        BRzp SO_RES
        ADD R2, R2, #1          ; c15
SO_RES
        AND R0, R0, R4          ; T mód 2^15
        AND R4, R2, #1
        BRz SO_C                ; k par: bit 15 del resultado = 0
        LD R4, SO_MSBK
        ADD R0, R0, R4          ; + x8000
SO_C
        AND R4, R2, #2
        BRz SO_C0
        AND R2, R2, #0
        ADD R2, R2, #1          ; acarreo = 1
        BRnzp SO_E
SO_C0
        AND R2, R2, #0          ; acarreo = 0
SO_E
        LD R1, SO_R1
        LD R3, SO_R3
        LD R4, SO_R4
SO_RET
        RET

SO_R1   .FILL #0
SO_R3   .FILL #0
SO_R4   .FILL #0
SO_MASK .FILL x7FFF
SO_MSBK .FILL x8000
