; =============================================================================
; OUTVAL - ISA nativa Lab3C. Benchmark nativo, N4 (cadena de impresión).
; Traducción fiel de lib/g27_outval.asm (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Importa BUFFER (módulo
; getval_buffer), TODEC y FROM_QM_N.
;
; Contrato (el del original):
;   Entrada:  R0 = valor Qm.n o parte entera, R1 = 0 o parte fraccionaria, R2 = n.
;             n = 0: entero de 16 bits; n = 16: Q15.16 (R0 entero, R1 fracción);
;             otro n: Qm.n, convertido con FROM_QM_N.
;   Efecto:   escribe el valor en decimal (TODEC con formato 0, en BUFFER) y un salto de línea.
;   Preserva: R0-R4 y R7 (el original los guarda en outval_r0..r7); R5 no se usa (TODEC y
;             FROM_QM_N lo preservan). R6 vuelve igual.
;
; Reglas de traducción:
;   - Guardado de R0-R4 y R7 -> marco de 12 bytes en la pila (al entrar no hay registro libre).
;   - LD Rx, ETIQ -> LEA Rx, ETIQ + LDW Rx, Rx, #0.  PUTS -> TRAP x22.  OUT -> TRAP x21.
;   - ADD R3, R2, #-16 -> dos ADD #-8; ADD R0, R0, #10 -> ADD #7 + ADD #3 (inmediato de 4 bits).
;   - RET -> JMP R7.
; =============================================================================
.EXTERNAL BUFFER
.EXTERNAL TODEC
.EXTERNAL FROM_QM_N

OUTVAL:
    ADD R6, R6, #-8
    ADD R6, R6, #-2         ; marco: R0 #0, R1 #2, R2 #4, R3 #6, R7 #8 (10 bytes, par)
    STW R0, R6, #0
    STW R1, R6, #2
    STW R2, R6, #4
    STW R3, R6, #6
    STW R7, R6, #8

    ADD R2, R2, #0
    BRnp outval_sk1         ; if n == 0:
    AND R1, R1, #0          ;     fraccion = 0
    BR outval_out

outval_sk1:
    ADD R3, R2, #-8
    ADD R3, R3, #-8
    BRz outval_out          ; if n != 16:
    ADD R1, R2, #0
    JSR FROM_QM_N           ;     (entero, fraccion) = fromQm_n(qm_n, n)

outval_out:
    LEA R2, ext_buffer
    LDW R2, R2, #0
    AND R3, R3, #0
    JSR TODEC               ; devuelve R2 = BUFFER, preserva R3 (= 0)
    ADD R0, R2, #0
    TRAP x22                ; print(todec(value))
    ADD R0, R3, #7
    ADD R0, R0, #3
    TRAP x21                ; print('\n')

    LDW R0, R6, #0
    LDW R1, R6, #2
    LDW R2, R6, #4
    LDW R3, R6, #6
    LDW R7, R6, #8
    ADD R6, R6, #5
    ADD R6, R6, #5          ; libera el marco (10 bytes)
    JMP R7

ext_buffer:
    .FILL BUFFER
