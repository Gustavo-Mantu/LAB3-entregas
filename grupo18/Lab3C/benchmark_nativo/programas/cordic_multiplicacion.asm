; =============================================================================
; CORDIC_MUL - ISA nativa Lab3C. Benchmark nativo, operación 13 del recorrido.
; Traducción fiel de CORDIC_MUL de lib/g19_cordic_multiplicacion.asm
; (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Exporta CORDIC_MUL.
;
; Contrato (el del original):
;   Entrada:  R0 = a_q8 (Q7.8 con signo), R1 = b_q8 (Q7.8 con signo).
;   Salida:   R0 = resultado en Q7.8 (0 si R1 != 0).
;             R1 = estado: 0 = ok, 1 = desbordamiento (|a*b| > 127.996),
;                  2 = b_q8 inválido (-32768, x8000).
;   Preserva: R2-R5 y R6 (pila), R7 vuelve por JMP R7.
;
; Reglas de traducción:
;   - Registros guardados en la pila (R6), con marcos de 2 bytes por palabra.
;   - En CORDIC_MUL el puntero a cm_tabla_z usa R4 en lugar de R6 (pila);
;     en REDUCIR_Q78 se lee &resultado_q78 desde el marco (R6+#0) en R3.
;   - Pares de 32 bits (.BLKW #2): hi en #0, lo en #2 (bytes).
;   - Avance en cm_tabla_z: ADD R4, R4, #2 (2 bytes por palabra).
;   - LD -> LEA + LDW; ST -> LEA + STW; RET -> JMP R7.
; =============================================================================

CORDIC_MUL:
    ADD R6, R6, #-8         ; marco (10 bytes): R2 #0, R3 #2, R4 #4, R5 #6, R7 #8
    ADD R6, R6, #-2
    STW R2, R6, #0
    STW R3, R6, #2
    STW R4, R6, #4
    STW R5, R6, #6
    STW R7, R6, #8

    ADD R4, R1, #0          ; z = b_q8
    AND R3, R3, #0
    ADD R3, R3, #1
    SHL R3, R3, #15         ; x8000
    CMP R4, R3              ; b_q8 == -32768?
    BRz cm_b_invalido

    ; x = a_q8 * 2^14 -> R2:R3
    AND R3, R0, #3
    SHL R3, R3, #14         ; x.lo
    SAR R2, R0, #2          ; x.hi

    ; y = 0 -> R0:R1
    AND R0, R0, #0
    AND R1, R1, #0

    ; current_z = 16384 -> R5 (15 pasos: 16384..1)
    AND R5, R5, #0
    ADD R5, R5, #1
    SHL R5, R5, #14

cm_lazo:
    ADD R4, R4, #0          ; if (z == 0) break
    BRz cm_fin_lazo
    BRn cm_z_neg

    ; z > 0: z = z - current_z; y = y + x
    SUB R4, R4, R5
    ADD R7, R1, R3          ; nuevo y.lo
    ADD R1, R1, #0
    BRn cm_add_r1_neg
    ADD R3, R3, #0
    BRzp cm_add_no_carry
    ADD R7, R7, #0
    BRzp cm_add_carry
    BRnzp cm_add_no_carry
cm_add_r1_neg:
    ADD R3, R3, #0
    BRn cm_add_carry
    ADD R7, R7, #0
    BRzp cm_add_carry
cm_add_no_carry:
    ADD R0, R0, R2
    BRnzp cm_add_done
cm_add_carry:
    ADD R0, R0, R2
    ADD R0, R0, #1
cm_add_done:
    ADD R1, R7, #0
    BRnzp cm_sigue

cm_z_neg:
    ; z < 0: z = z + current_z; y = y - x
    ADD R4, R4, R5
    SUB R7, R1, R3          ; nuevo y.lo
    ADD R1, R1, #0
    BRn cm_sub_r1_neg
    ADD R3, R3, #0
    BRn cm_sub_borrow
    ADD R7, R7, #0
    BRn cm_sub_borrow
    BRnzp cm_sub_no_borrow
cm_sub_r1_neg:
    ADD R3, R3, #0
    BRzp cm_sub_no_borrow
    ADD R7, R7, #0
    BRn cm_sub_borrow
cm_sub_no_borrow:
    SUB R0, R0, R2
    BRnzp cm_sub_done
cm_sub_borrow:
    SUB R0, R0, R2
    ADD R0, R0, #-1
cm_sub_done:
    ADD R1, R7, #0

cm_sigue:
    ; x = x / 2 (aritmético sobre 32 bits)
    AND R7, R2, #1
    SHL R7, R7, #15
    SHR R3, R3, #1
    OR  R3, R3, R7
    SAR R2, R2, #1
    SHR R5, R5, #1          ; current_z >>= 1
    BRp cm_lazo

cm_fin_lazo:
    ; Reducir y (Q16 en R0:R1) a Q7.8 con redondeo (+128)
    AND R7, R7, #0
    ADD R7, R7, #1
    SHL R7, R7, #7          ; 128
    ADD R1, R1, R7
    BRn cm_red_no_carry
    CMP R1, R7
    BRzp cm_red_no_carry
    ADD R0, R0, #1
cm_red_no_carry:
    ADD R2, R0, R7          ; y.hi + 128
    SHR R2, R2, #8
    ADD R2, R2, #0
    BRnp cm_desborda
    SHL R0, R0, #8
    SHR R1, R1, #8
    ADD R0, R0, R1          ; resultado Q7.8
    AND R1, R1, #0          ; estado = 0
    BRnzp cm_fin

cm_desborda:
    AND R0, R0, #0          ; sin resultado valido
    ADD R1, R0, #1          ; estado = 1
    BRnzp cm_fin

cm_b_invalido:
    AND R1, R1, #0
    ADD R1, R1, #2          ; estado = 2
    AND R0, R0, #0

cm_fin:
    LDW R2, R6, #0
    LDW R3, R6, #2
    LDW R4, R6, #4
    LDW R5, R6, #6
    LDW R7, R6, #8
    ADD R6, R6, #7
    ADD R6, R6, #3
    JMP R7
