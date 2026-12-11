; =============================================================================
; SUB_BASE_HEX y SUB_BASE_BIN - ISA nativa Lab3C. Benchmark nativo, N4 (formatos de salida).
; Traducción fiel de lib/g24_conversor_lc3_max.asm (benchmark original, que no se modifica).
; En el recorrido automático son las rutinas de las operaciones 6 y 7: son las únicas que
; imprimen en hexadecimal y en binario.
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END.
;
; Contrato (el del original):
;   SUB_BASE_HEX  Entrada R0 = valor. Escribe "Hexadecimal: " + 4 dígitos (0-9, A-F) + '\n'.
;                 Preserva R0, R2-R5 y R7 (guardados); R1 no se usa.
;   SUB_BASE_BIN  Entrada R0 = valor. Escribe "Binario: " + 16 dígitos + '\n'.
;                 Preserva R0, R2, R3 y R7 (guardados); R1, R4 y R5 no se usan.
;   R6 vuelve igual.
;
; Reglas de traducción:
;   - Guardado (ST R7, R0, ... a BASE_SAVE_*) -> marco en la pila, en el mismo orden (al entrar
;     no hay registro libre). Precondición: R6 apunta a una pila válida.
;   - LD Rx, ETIQ -> LEA Rx, ETIQ + LDW Rx, Rx, #0.  PUTS -> TRAP x22.  OUT -> TRAP x21.
;   - ADD R3, R3, #15 -> ADD #7, #7, #1; ADD R3, R3, #10 -> ADD #7, #3; ADD R3, R3, #3 igual
;     (inmediato de 4 bits: -8..7).
;   - RET -> JMP R7.
;   - Las cadenas son de un byte por carácter (el PUTS nativo lee bytes); el texto es el mismo.
; =============================================================================

SUB_BASE_HEX:
    ADD R6, R6, #-8
    ADD R6, R6, #-4         ; marco: R7 #0, R0 #2, R2 #4, R3 #6, R4 #8, R5 #10
    STW R7, R6, #0
    STW R0, R6, #2
    STW R2, R6, #4
    STW R3, R6, #6
    STW R4, R6, #8
    STW R5, R6, #10

    ADD R2, R0, #0          ; resguardar el entero en R2

    LEA R0, BASE_HEX_LBL
    TRAP x22

    LEA R4, BASE_CNT_4
    LDW R4, R4, #0
BASE_HEX_NIBBLE:
    AND R3, R3, #0
    LEA R5, BASE_CNT_4
    LDW R5, R5, #0
BASE_HEX_BIT:
    ADD R3, R3, R3
    ADD R2, R2, #0
    BRzp BASE_HEX_BIT_CERO
    ADD R3, R3, #1
BASE_HEX_BIT_CERO:
    ADD R2, R2, R2
    ADD R5, R5, #-1
    BRp BASE_HEX_BIT

    LEA R5, BASE_NEG_10
    LDW R5, R5, #0
    ADD R5, R3, R5
    BRn BASE_HEX_DECIMAL
    ADD R3, R3, #7
    ADD R3, R3, #7
    ADD R3, R3, #1          ; +15
    ADD R3, R3, #7
    ADD R3, R3, #7
    ADD R3, R3, #1          ; +15
    ADD R3, R3, #7
    ADD R3, R3, #7
    ADD R3, R3, #1          ; +15
    ADD R3, R3, #7
    ADD R3, R3, #3          ; +10
    BRnzp BASE_HEX_EMITE
BASE_HEX_DECIMAL:
    ADD R3, R3, #7
    ADD R3, R3, #7
    ADD R3, R3, #1          ; +15
    ADD R3, R3, #7
    ADD R3, R3, #7
    ADD R3, R3, #1          ; +15
    ADD R3, R3, #7
    ADD R3, R3, #7
    ADD R3, R3, #1          ; +15
    ADD R3, R3, #3          ; +3
BASE_HEX_EMITE:
    ADD R0, R3, #0
    TRAP x21
    ADD R4, R4, #-1
    BRp BASE_HEX_NIBBLE

    LEA R0, BASE_NL
    LDW R0, R0, #0
    TRAP x21

    LDW R5, R6, #10
    LDW R4, R6, #8
    LDW R3, R6, #6
    LDW R2, R6, #4
    LDW R0, R6, #2
    LDW R7, R6, #0
    ADD R6, R6, #6
    ADD R6, R6, #6          ; libera el marco (12 bytes)
    JMP R7

; --- Datos locales (entre las dos rutinas: al alcance de LEA desde ambas) ---
BASE_NL:
    .FILL #10
BASE_CHR_0:
    .FILL #48
BASE_CHR_1:
    .FILL #49
BASE_CNT_16:
    .FILL #16
BASE_CNT_4:
    .FILL #4
BASE_NEG_10:
    .FILL #-10
BASE_HEX_LBL:
    .STRINGZ "Hexadecimal: "
BASE_BIN_LBL:
    .STRINGZ "Binario: "    ; 14 + 10 bytes: SUB_BASE_BIN queda en dirección par

SUB_BASE_BIN:
    ADD R6, R6, #-8         ; marco: R7 #0, R0 #2, R2 #4, R3 #6
    STW R7, R6, #0
    STW R0, R6, #2
    STW R2, R6, #4
    STW R3, R6, #6

    ADD R2, R0, #0          ; resguardar el entero en R2

    LEA R0, BASE_BIN_LBL
    TRAP x22

    LEA R3, BASE_CNT_16
    LDW R3, R3, #0
BASE_BIN_BUCLE:
    ADD R2, R2, #0
    BRn BASE_BIN_UNO
    LEA R0, BASE_CHR_0
    LDW R0, R0, #0
    TRAP x21
    BRnzp BASE_BIN_SIGUE
BASE_BIN_UNO:
    LEA R0, BASE_CHR_1
    LDW R0, R0, #0
    TRAP x21
BASE_BIN_SIGUE:
    ADD R2, R2, R2
    ADD R3, R3, #-1
    BRp BASE_BIN_BUCLE

    LEA R0, BASE_NL
    LDW R0, R0, #0
    TRAP x21

    LDW R3, R6, #6
    LDW R2, R6, #4
    LDW R0, R6, #2
    LDW R7, R6, #0
    ADD R6, R6, #4
    ADD R6, R6, #4          ; libera el marco (8 bytes)
    JMP R7
