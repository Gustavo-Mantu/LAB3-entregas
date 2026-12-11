; =============================================================================
; CORDIC_LOG_BASE - ISA nativa Lab3C. Benchmark nativo, operación 20 del recorrido.
; Traducción fiel de CORDIC_LOG_BASE de lib/g11_CORDICLog.asm
; (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Exporta CORDIC_LOG_BASE.
;
; Contrato (el del original):
;   Entrada:  R0 = m en Q3.12 (0 < m <= 7.9998 = x7FFF).
;   Salida:   R0 = ln(m) en Q3.12 (-8.0 .. 7.99); x8000 si m <= 0 o ln(m) < -8.
;   Preserva: R1-R5 y R6 (pila), R7 vuelve por JMP R7.
;
; Reglas de traducción:
;   - Registros y temporales locales (var_k, var_xs) guardados en la pila (R6).
;   - Constantes y tablas cerca de los LEA (alcance de LEA nativo: -128..127 bytes).
;   - Índices de SEQ_I y LUT_ATANH en palabras -> bytes: ADD R0, R4, R4.
;   - Inmediatos de ADD fuera de -8..7 divididos en sumas sucesivas (#-11, #16).
;   - RET -> JMP R7.
; =============================================================================

CORDIC_LOG_BASE:
    ADD R6, R6, #-8         ; marco (16 bytes): R1 #0, R2 #2, R3 #4, R4 #6,
    ADD R6, R6, #-8         ;   R5 #8, R7 #10, var_k #12, var_xs #14
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
    STW R5, R6, #8
    STW R7, R6, #10

    ADD R0, R0, #0
    BRnz CL_LOG_MIN         ; m <= 0 : no definido
    BR CL_START

CL_TOP_CONSTS:
    .FILL x0800             ; +0: HALF_Q12 (0.5)
    .FILL xF800             ; +2: NEG_HALF (-0.5)

CL_START:
    ; ---- normalizacion: llevar m a >= 0.5 (x0800) contando k ----
    AND R5, R5, #0
    LEA R4, CL_TOP_CONSTS
    LDW R4, R4, #2          ; NEG_HALF
CL_NORM:
    ADD R1, R0, R4
    BRzp CL_NORM_OK
    ADD R0, R0, R0
    ADD R5, R5, #1
    BR CL_NORM
CL_NORM_OK:
    STW R5, R6, #12         ; var_k

    ; ---- x = m/2 + 0.5 ; y = m/2 - 0.5 ; z = 0 ----
    SHR R0, R0, #1          ; R0 = m >> 1
    LEA R4, CL_TOP_CONSTS
    LDW R4, R4, #0          ; HALF_Q12
    ADD R1, R0, R4          ; x
    SUB R2, R0, R4          ; y
    AND R3, R3, #0          ; z
    AND R4, R4, #0          ; indice de tabla
    BR CL_ITER

CL_SH_TAB:
    JMP R7                  ; i=0 (no usado)
    .FILL #0
    SHR R0, R0, #1          ; i=1
    JMP R7
    SHR R0, R0, #2          ; i=2
    JMP R7
    SHR R0, R0, #3          ; i=3
    JMP R7
    SHR R0, R0, #4          ; i=4
    JMP R7
    SHR R0, R0, #5          ; i=5
    JMP R7
    SHR R0, R0, #6          ; i=6
    JMP R7
    SHR R0, R0, #7          ; i=7
    JMP R7
    SHR R0, R0, #8          ; i=8
    JMP R7
    SHR R0, R0, #9          ; i=9
    JMP R7
    SHR R0, R0, #10         ; i=10
    JMP R7
    SHR R0, R0, #11         ; i=11
    JMP R7
    SHR R0, R0, #12         ; i=12
    JMP R7

CL_SEQ_I:
    .FILL #1
    .FILL #2
    .FILL #3
    .FILL #4
    .FILL #4                ; repeticion obligatoria
    .FILL #5
    .FILL #6
    .FILL #7
    .FILL #8
    .FILL #9
    .FILL #10
    .FILL #11
    .FILL #12
    .FILL #0

CL_LUT_ATANH:               ; atanh(2^-i)*4096
    .FILL #2250
    .FILL #1046
    .FILL #515
    .FILL #256
    .FILL #256
    .FILL #128
    .FILL #64
    .FILL #32
    .FILL #16
    .FILL #8
    .FILL #4
    .FILL #2
    .FILL #1

CL_ITER:
    LEA R5, CL_SEQ_I
    ADD R0, R4, R4          ; indice en bytes
    ADD R5, R5, R0
    LDW R5, R5, #0          ; R5 = i (0 = fin)
    BRz CL_FIN

    SHL R5, R5, #2          ; i * 4 bytes
    LEA R0, CL_SH_TAB
    ADD R5, R5, R0          ; puntero a SHR R0, R0, #i; JMP R7

    ADD R0, R1, #0
    JSRR R5                 ; R0 = x >> i (x > 0)
    STW R0, R6, #14         ; var_xs

    ADD R2, R2, #0
    BRp CL_Y_POS

    AND R0, R0, #0          ; y <= 0: |y| = -y
    SUB R0, R0, R2
    JSRR R5                 ; R0 = (-y) >> i
    SUB R1, R1, R0          ; x += y >> i (redondeo hacia cero)
    LDW R0, R6, #14         ; var_xs
    ADD R2, R2, R0          ; y += x >> i
    LEA R5, CL_LUT_ATANH
    ADD R0, R4, R4          ; indice en bytes
    ADD R5, R5, R0
    LDW R5, R5, #0
    SUB R3, R3, R5          ; z -= atanh
    BR CL_NEXT

CL_Y_POS:
    ADD R0, R2, #0          ; y > 0
    JSRR R5                 ; R0 = y >> i
    SUB R1, R1, R0          ; x -= y >> i
    LDW R0, R6, #14         ; var_xs
    SUB R2, R2, R0          ; y -= x >> i
    LEA R5, CL_LUT_ATANH
    ADD R0, R4, R4          ; indice en bytes
    ADD R5, R5, R0
    LDW R5, R5, #0
    ADD R3, R3, R5          ; z += atanh

CL_NEXT:
    ADD R4, R4, #1
    BR CL_ITER

CL_FIN:
    ADD R3, R3, R3          ; 2*z = ln(m*2^k)
    LDW R5, R6, #12         ; var_k
    BRz CL_FIN_OK
    ADD R1, R5, #-8
    ADD R1, R1, #-3         ; k - 11
    BRzp CL_LOG_MIN         ; k >= 11 : ln < -8, satura
    LEA R1, CL_CONSTS
    LDW R1, R1, #0          ; LN2_Q12
CL_RESTA:
    SUB R3, R3, R1          ; ln(m) = ln(m*2^k) - k*ln2
    ADD R5, R5, #-1
    BRp CL_RESTA
CL_FIN_OK:
    ADD R0, R3, #0
    BR CL_LOG_RET

CL_LOG_MIN:
    LEA R0, CL_CONSTS
    LDW R0, R0, #2          ; MIN_Q12 (x8000)

CL_LOG_RET:
    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    LDW R5, R6, #8
    LDW R7, R6, #10
    ADD R6, R6, #6
    ADD R6, R6, #6
    ADD R6, R6, #4
    JMP R7

CL_CONSTS:
    .FILL #2839             ; +0: LN2_Q12 (ln(2)*4096)
    .FILL x8000             ; +2: MIN_Q12 (-8.0)
