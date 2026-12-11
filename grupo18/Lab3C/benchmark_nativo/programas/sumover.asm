; =============================================================================
; SUMOVER: suma de 16 bits con acarreo de entrada y de salida - ISA nativa Lab3C.
; Benchmark comparativo, E8. Especificación: SUMOVER de g27_sumover.asm.
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/sumover.py le antepone el driver
; y agrega .END, en memoria.
;
; Contrato (el mismo que programas/lc3/sumover.asm, salvo el guardado):
;   Entrada:  R0 = A, R1 = B, R2 = acarreo de entrada (0 o 1).
;   Salida:   R0 = (A + B + cin) mód 2^16;  R2 = acarreo de salida SIN SIGNO (0 o 1).
;   Preserva: R1, R3, R4, en un marco de 6 bytes en la pila: [R6-6, R6-1].
;             R5: no se modifica. R6: se restaura a su valor original.
;             R7: al volver contiene la dirección de retorno.
;   Precondición: R6 apunta a una pila válida con al menos 6 bytes libres debajo.
;   Memoria:  escribe solo el marco de pila (no hay almacenamiento estático modificable);
;             lee las constantes SO_MASK y SO_MSBK, que no se escriben nunca. Por eso es
;             reentrante si cada invocación usa una pila propia y válida.
;   Entrada por JSR/JSRR a SUMOVER; vuelve con JMP R7.
;
; Algoritmo y estructura de ramas: los mismos que la versión LC-3 (alternativa F, D3), con
; las mismas redundancias (D4). Diferencias impuestas por la ISA:
;   - Guardado en la pila (D2): al entrar no hay registro libre para usar como base de una
;     zona estática (R0-R2 son entradas, R3-R5 se preservan, R6 es la pila, R7 el retorno)
;     y no existe ST relativo al PC. ADD R6,#-6 y #6 entran en el inmediato de 4 bits.
;   - Constantes: LEA R4 + LDW R4, R4, #0 (no hay LD relativo al PC).
;
; Bloques: los mismos que en LC-3 (SO_P, SO_MSB, SO_SUMA, SO_RES, SO_C, SO_E).
; =============================================================================
SUMOVER:
    ADD R6, R6, #-6         ; marco de 6 bytes
    STW R1, R6, #0
    STW R3, R6, #2
    STW R4, R6, #4
SO_MSB:
    ADD R3, R0, #0          ; R3 = A
    ADD R0, R2, #0          ; R0 = cin
    AND R2, R2, #0          ; k = 0
    ADD R3, R3, #0          ; (redundante en el original: se conserva, D4)
    BRzp SO_TEST_B
    ADD R2, R2, #1          ; bit 15 de A
SO_TEST_B:
    ADD R1, R1, #0
    BRzp SO_SUMA
    ADD R2, R2, #1          ; bit 15 de B
SO_SUMA:
    LEA R4, SO_MASK
    LDW R4, R4, #0          ; x7FFF
    AND R3, R3, R4          ; a'
    AND R1, R1, R4          ; b'
    ADD R0, R0, R3
    ADD R0, R0, R1          ; T = cin + a' + b'; N = c15
    BRzp SO_RES
    ADD R2, R2, #1          ; c15
SO_RES:
    AND R0, R0, R4          ; T mód 2^15
    AND R4, R2, #1
    BRz SO_C                ; k par: bit 15 del resultado = 0
    LEA R4, SO_MSBK
    LDW R4, R4, #0
    ADD R0, R0, R4          ; + x8000
SO_C:
    AND R4, R2, #2
    BRz SO_C0
    AND R2, R2, #0
    ADD R2, R2, #1          ; acarreo = 1
    BRnzp SO_E
SO_C0:
    AND R2, R2, #0          ; acarreo = 0
SO_E:
    LDW R1, R6, #0
    LDW R3, R6, #2
    LDW R4, R6, #4
    ADD R6, R6, #6          ; R6 vuelve a su valor de entrada
SO_RET:
    JMP R7

SO_MASK:
    .FILL x7FFF
SO_MSBK:
    .FILL x8000
