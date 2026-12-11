; =============================================================================
; FROM_QM_N - ISA nativa Lab3C. Benchmark nativo, N4 (cadena de impresión).
; Traducción fiel de lib/g27_from_qm_n.asm (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END.
;
; Contrato (el del original):
;   Entrada:  R0 = valor Qm.n, R1 = n.
;   Salida:   R0 = parte entera y R1 = parte fraccionaria del Q15.16 equivalente.
;   Preserva: R2, R3 y R7; R4 y R5 no se usan. R6 vuelve igual.
;
; Optimización (Iteración 9a):
;   - Ruta rápida sin marco de pila para n=8, n=12, n=0 y n>=16 tras R1 = n - 8.
;   - Para el resto de 1<=n<=15, tabla de salto indexada con MUL #6 (marco mínimo de 2 B).
; =============================================================================
FROM_QM_N:
    ADD R1, R1, #-8         ; R1 = n - 8 (-8..+7 para n=0..15)
    BRz fqn_tab_8           ; n == 8
    CMP R1, #4
    BRz fqn_tab_12          ; n == 12
    CMP R1, #7
    BRp fqn_ge16            ; n >= 16
    CMP R1, #-8
    BRnz fqn_n0             ; n == 0

    ; 1 <= n <= 15 (distinto de 8 y 12): despacho directo por tabla (3 instr/entrada = 6 B)
    ADD R6, R6, #-2
    STW R2, R6, #0
    MUL R1, R1, #6          ; (n - 8) * 6 en [-42, +42]
    LEA R2, fqn_tab_8
    ADD R1, R2, R1
    LDW R2, R6, #0
    ADD R6, R6, #2
    JMP R1

fqn_n0:
    AND R1, R1, #0
    JMP R7

fqn_ge16:
    ADD R1, R0, #0
    SAR R0, R0, #15
    SAR R0, R0, #1
    JMP R7

fqn_tab_1:
    SHL R1, R0, #15
    SAR R0, R0, #1
    JMP R7
    SHL R1, R0, #14
    SAR R0, R0, #2
    JMP R7
    SHL R1, R0, #13
    SAR R0, R0, #3
    JMP R7
    SHL R1, R0, #12
    SAR R0, R0, #4
    JMP R7
    SHL R1, R0, #11
    SAR R0, R0, #5
    JMP R7
    SHL R1, R0, #10
    SAR R0, R0, #6
    JMP R7
    SHL R1, R0, #9
    SAR R0, R0, #7
    JMP R7
fqn_tab_8:
    SHL R1, R0, #8
    SAR R0, R0, #8
    JMP R7
    SHL R1, R0, #7
    SAR R0, R0, #9
    JMP R7
    SHL R1, R0, #6
    SAR R0, R0, #10
    JMP R7
    SHL R1, R0, #5
    SAR R0, R0, #11
    JMP R7
fqn_tab_12:
    SHL R1, R0, #4
    SAR R0, R0, #12
    JMP R7
    SHL R1, R0, #3
    SAR R0, R0, #13
    JMP R7
    SHL R1, R0, #2
    SAR R0, R0, #14
    JMP R7
    SHL R1, R0, #1
    SAR R0, R0, #15
    JMP R7
