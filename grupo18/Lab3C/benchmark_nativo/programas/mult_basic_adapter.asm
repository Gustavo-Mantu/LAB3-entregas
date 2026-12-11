; =============================================================================
; Adaptador de E4a (programas/nativo/multiplicacion_n1.asm) al contrato de
; MULTIPLICARSHIFTANDADD (g3_MultiplicacionSHIFTandADD, menú op 14).
;
; Contrato de MULTIPLICARSHIFTANDADD:
;   Entrada:  R0 = primer operando Q7.8, R1 = segundo operando Q7.8
;   Salida:   R0:R1 = producto DQ15.16 (R0 = palabra alta, R1 = palabra baja)
;   Preserva: R2-R5, R6, R7 (en la pila R6).
;
; E4a (MUL) calcula el producto con signo de 32 bits R0:R1 (HI:LO) de dos
; enteros de 16 bits con signo, lo que equivale exactamente a Q7.8 x Q7.8 ->
; DQ15.16, pero destruye R2-R5. Este adaptador guarda R2-R5 y R7 en la pila R6,
; llama a MUL y los restaura antes de volver.
; =============================================================================
.EXTERNAL MUL_E4A

MULTIPLICARSHIFTANDADD:
    ADD R6, R6, #-8
    ADD R6, R6, #-2         ; marco: 10 bytes (R2, R3, R4, R5, R7)
    STW R2, R6, #0
    STW R3, R6, #2
    STW R4, R6, #4
    STW R5, R6, #6
    STW R7, R6, #8

    LEA R2, mb_p_mul
    LDW R2, R2, #0
    JSRR R2                 ; R0:R1 = MUL(R0, R1), destruye R2-R5, preserva R6

    LDW R2, R6, #0
    LDW R3, R6, #2
    LDW R4, R6, #4
    LDW R5, R6, #6
    LDW R7, R6, #8
    ADD R6, R6, #5
    ADD R6, R6, #5
    JMP R7

mb_p_mul:
    .FILL MUL_E4A
