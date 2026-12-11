

;   ============================================================================
;   Subrutina: SUMOVER
;       Sumador de 16 bits que incluye bit carry de entrada y salida.
;
;   -> INPUT  [R0] Valor A.
;   -> INPUT  [R1] Valor B.
;   -> INPUT  [R2] Carry de entrada (tiene que valer 0 o 1).
;   <- OUTPUT [R0] Valor resultado (A + B).
;   <- OUTPUT [R2] Carry de salida (saldra con valor 0 o 1).
;   ============================================================================

SUMOVER                                 ;
    ADDC R0 R0 R1                       ;   [R0] = valor_a + valor_b + carry_in
    RET                                 ;   [R2] = carry_out

sumover_r1          .FILL #0
sumover_r3          .FILL #0
sumover_r4          .FILL #0
sumover_mask        .FILL x7FFF
sumover_msb         .FILL x8000

.END
