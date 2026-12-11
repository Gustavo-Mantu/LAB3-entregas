

;   ============================================================================
;   Subrutina: SUMOVER
;       Sumador de 16 bits que incluye bit carry de entrada y salida.
;
;   -> INPUT  [R0] Valor A.
;   -> INPUT  [R1] Valor B.
;   -> INPUT  [R2] Carry de entrada (tiene que valer 0 o 1).
;   <- OUTPUT [R0] Valor resultado (A + B + carry).
;   <- OUTPUT [R2] Carry de salida (saldra con valor 0 o 1).
;
;   Variante B: el resultado se obtiene con las dos ADD y el carry se deduce de
;   los signos (bit 15) de A, B y del resultado, sin separar el valor en
;   mitades de 15 bits:
;       A<0 y B<0            -> carry = 1
;       A>=0 y B>=0          -> carry = 0
;       uno solo negativo    -> carry = 1 si el resultado es >= 0
;   Conserva R1, R3, R4 (R4 ni se toca).
;   ============================================================================

SUMOVER                                 ;
    ST R3 sumover_r3                    ;
    ADD R3 R0 R1                        ;
    ADD R3 R3 R2                        ;   [R3] resultado = A + B + carry (16 bits)

    ADD R0 R0 #0                        ;
    BRn sumover_a_neg                   ;   if A >= 0:
    ADD R1 R1 #0                        ;
    BRzp sumover_nocarry                ;       if B >= 0: carry = 0
    BRnzp sumover_uno_neg               ;       else: un solo negativo

sumover_a_neg                           ;   else:
    ADD R1 R1 #0                        ;
    BRn sumover_carry                   ;       if B < 0: carry = 1

sumover_uno_neg                         ;
    ADD R3 R3 #0                        ;
    BRn sumover_nocarry                 ;       si el resultado es negativo: carry = 0

sumover_carry                           ;
    AND R2 R2 #0                        ;
    ADD R2 R2 #1                        ;       carry = 1
    BRnzp sumover_ret                   ;

sumover_nocarry                         ;
    AND R2 R2 #0                        ;       carry = 0

sumover_ret                             ;
    ADD R0 R3 #0                        ;   [R0] = resultado
    LD R3 sumover_r3                    ;
    RET                                 ;

sumover_r3          .FILL #0

.END
