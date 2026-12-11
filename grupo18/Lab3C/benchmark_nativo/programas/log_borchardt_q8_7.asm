; =============================================================================
; LN_GENERAL_Q8_7 - ISA nativa Lab3C. Benchmark nativo, operación 19 del recorrido.
; Traducción fiel de LN_GENERAL_Q8_7 de lib/g14_log_borchardt_q8_7.asm
; (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Exporta LN_GENERAL_Q8_7.
;
; Contrato (el del original):
;   Entrada:  R0 = x en Q8.7 (x > 0, 1.0 = 128 / x0080).
;   Salida:   R0 = ln(x) en Q8.7.
;   Preserva: R1-R5 y R6 (pila), R7 vuelve por JMP R7.
;
; Reglas de traducción:
;   - Registros y temporales locales guardados en la pila (R6, palabras de 2 bytes).
;   - Constantes en bloques locales tras JMP R7 (alcance de LEA nativo: -128..127 bytes).
;   - Índice de TABLA_SQRT en palabras -> bytes: ADD R2, R2, R2.
;   - Inmediatos de ADD fuera de -8..7 divididos en sumas sucesivas (#15, #-16).
;   - RET -> JMP R7.
; =============================================================================

LN_GENERAL_Q8_7:
    ADD R6, R6, #-8         ; marco (10 bytes): R1 #0, R2 #2, R4 #4, R7 #6, TEMP_LNM #8
    ADD R6, R6, #-2
    STW R1, R6, #0
    STW R2, R6, #2
    STW R4, R6, #4
    STW R7, R6, #6

    ADD R1, R0, #0          ; R1 = x_norm
    AND R2, R2, #0          ; R2 = k = 0

    LEA R4, LNG_CONSTS
    LDW R4, R4, #4          ; R4 = -256

LNG_LOOP_UP:
    ADD R0, R1, R4          ; x_norm - 256
    BRn LNG_CHECK_DOWN

    SHR R1, R1, #1
    ADD R2, R2, #1          ; k++
    BR LNG_LOOP_UP

LNG_CHECK_DOWN:
    LEA R4, LNG_CONSTS
    LDW R4, R4, #2          ; R4 = -128

LNG_LOOP_DOWN:
    ADD R0, R1, R4
    BRzp LNG_EVAL_KERNEL

    ADD R1, R1, R1          ; x_norm <<= 1
    ADD R2, R2, #-1         ; k--
    BR LNG_LOOP_DOWN

LNG_EVAL_KERNEL:
    ADD R0, R1, #0
    JSR BORCHARDT_KERNEL

    STW R0, R6, #8          ; LNG_TEMP_LNM
    LEA R1, LNG_CONSTS
    LDW R1, R1, #6          ; 89 en Q8.7 (~ln(2))
    MUL R0, R2, R1

    LDW R1, R6, #8          ; LNG_TEMP_LNM
    ADD R0, R0, R1

    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R4, R6, #4
    LDW R7, R6, #6
    ADD R6, R6, #6
    ADD R6, R6, #4
    JMP R7

LNG_CONSTS:
    .FILL #128              ; +0: VAL_Q_ONE
    .FILL #-128             ; +2: VAL_NEG_Q_ONE
    .FILL #-256             ; +4: VAL_NEG_Q_TWO
    .FILL #89               ; +6: CONST_LN2

; =============================================================================
; SUBRUTINA: BORCHARDT_KERNEL
; =============================================================================
BORCHARDT_KERNEL:
    ADD R6, R6, #-8         ; marco (14 bytes): R1 #0, R2 #2, R3 #4, R4 #6, R5 #8, R7 #10, BK_X_NORM #12
    ADD R6, R6, #-6
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
    STW R5, R6, #8
    STW R7, R6, #10
    STW R0, R6, #12         ; BK_X_NORM

    LEA R1, BK_CONSTS
    LDW R2, R1, #0          ; VAL_Q_ONE = 128
    ADD R2, R0, R2
    SHR R2, R2, #1          ; R2 = BK_A
    LDW R3, R1, #4          ; R3 = CONST_64 = 64

    JSR LEER_RAIZ_NORM_Q8_7 ; R0 = BK_B (preserva R2, R3)

    AND R5, R5, #0
    ADD R5, R5, #4          ; 4 iteraciones

BK_FOR_LOOP:
    ADD R2, R2, R0
    SHR R2, R2, #1          ; BK_A = (BK_A + BK_B) >> 1
    MUL R0, R2, R0
    ADD R0, R0, R3
    SHR R0, R0, #7
    JSR LEER_RAIZ_NORM_Q8_7 ; R0 = BK_B (preserva R2, R3, R5)
    ADD R5, R5, #-1
    BRp BK_FOR_LOOP

BK_LOOP_END:
    ADD R2, R2, R0
    SHR R2, R2, #1          ; R2 = BK_M = (BK_A + BK_B) >> 1

    LDW R0, R6, #12         ; BK_X_NORM
    LEA R1, BK_CONSTS
    LDW R1, R1, #2          ; VAL_NEG_Q_ONE = -128
    ADD R0, R0, R1
    SHL R0, R0, #7
    SHR R1, R2, #1
    ADD R0, R0, R1
    DIVU R0, R0, R2

    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    LDW R5, R6, #8
    LDW R7, R6, #10
    ADD R6, R6, #7
    ADD R6, R6, #7
    JMP R7

BK_CONSTS:
    .FILL #128              ; +0: VAL_Q_ONE
    .FILL #-128             ; +2: VAL_NEG_Q_ONE
    .FILL #64               ; +4: CONST_64

; =============================================================================
; SUBRUTINA: LEER_RAIZ_NORM_Q8_7 (sin marco de pila; preserva R2, R3, R5, R6, R7)
; =============================================================================
LEER_RAIZ_NORM_Q8_7:
    LEA R1, LR_CONSTS
    LDW R4, R1, #2          ; VAL_NEG_Q_ONE = -128
    ADD R4, R0, R4          ; R4 = val - 128

    BRp LR_CHECK_MAX
    LDW R0, R1, #0          ; VAL_Q_ONE = 128
    JMP R7

LR_CHECK_MAX:
    LDW R0, R1, #2          ; -128
    ADD R0, R4, R0
    BRn LR_LOOKUP
    LDW R4, R1, #4          ; CONST_127 = 127

LR_LOOKUP:
    LDW R1, R1, #6          ; PTR_TABLA_SQRT
    ADD R4, R4, R4          ; índice en palabras -> bytes
    ADD R1, R1, R4
    LDW R0, R1, #0
    JMP R7

LR_CONSTS:
    .FILL #128              ; +0: VAL_Q_ONE
    .FILL #-128             ; +2: VAL_NEG_Q_ONE
    .FILL #127              ; +4: CONST_127
    .FILL TABLA_SQRT        ; +6: PTR_TABLA_SQRT

; =============================================================================
; TABLA DE RAÍCES CUADRADAS (LUT - 128 PALABRAS EN FORMATO Q8.7)
; =============================================================================
TABLA_SQRT:
    .FILL #128
    .FILL #128
    .FILL #129
    .FILL #129
    .FILL #130
    .FILL #130
    .FILL #131
    .FILL #131
    .FILL #132
    .FILL #132
    .FILL #133
    .FILL #133
    .FILL #134
    .FILL #134
    .FILL #135
    .FILL #135
    .FILL #136
    .FILL #136
    .FILL #137
    .FILL #137
    .FILL #138
    .FILL #138
    .FILL #138
    .FILL #139
    .FILL #139
    .FILL #140
    .FILL #140
    .FILL #141
    .FILL #141
    .FILL #142
    .FILL #142
    .FILL #143
    .FILL #143
    .FILL #144
    .FILL #144
    .FILL #144
    .FILL #145
    .FILL #145
    .FILL #146
    .FILL #146
    .FILL #147
    .FILL #147
    .FILL #148
    .FILL #148
    .FILL #148
    .FILL #149
    .FILL #149
    .FILL #150
    .FILL #150
    .FILL #151
    .FILL #151
    .FILL #151
    .FILL #152
    .FILL #152
    .FILL #153
    .FILL #153
    .FILL #154
    .FILL #154
    .FILL #154
    .FILL #155
    .FILL #155
    .FILL #156
    .FILL #156
    .FILL #156
    .FILL #157
    .FILL #157
    .FILL #158
    .FILL #158
    .FILL #158
    .FILL #159
    .FILL #159
    .FILL #160
    .FILL #160
    .FILL #160
    .FILL #161
    .FILL #161
    .FILL #162
    .FILL #162
    .FILL #162
    .FILL #163
    .FILL #163
    .FILL #164
    .FILL #164
    .FILL #164
    .FILL #165
    .FILL #165
    .FILL #166
    .FILL #166
    .FILL #166
    .FILL #167
    .FILL #167
    .FILL #168
    .FILL #168
    .FILL #168
    .FILL #169
    .FILL #169
    .FILL #169
    .FILL #170
    .FILL #170
    .FILL #171
    .FILL #171
    .FILL #171
    .FILL #172
    .FILL #172
    .FILL #172
    .FILL #173
    .FILL #173
    .FILL #174
    .FILL #174
    .FILL #174
    .FILL #175
    .FILL #175
    .FILL #175
    .FILL #176
    .FILL #176
    .FILL #176
    .FILL #177
    .FILL #177
    .FILL #178
    .FILL #178
    .FILL #178
    .FILL #179
    .FILL #179
    .FILL #179
    .FILL #180
    .FILL #180
    .FILL #180
    .FILL #181
