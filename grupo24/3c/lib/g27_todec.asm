.EXTERNAL SUMOVER-SUMOVER
sub_sumover     .FILL SUMOVER-SUMOVER


;   ============================================================================
;   Subrutina: TODEC
;       Convierte un valor a cadena de texto decimal.
;       Utilizara el formato indicado, donde los bits indican:
;       - El bit 0 mostrar signo +.
;       - El bit 1 mantener los 0 a izquierda.
;       - El bit 2 mantener los 0 a derecha.
;       Se espera el valor separado en 2 registros:
;       - En R0 la parte entera (exponentes positivos y cero: [..., 2**1, 2**0])
;       - En R1 la parte fraccionaria (exponentes negativos: [2**-1, 2**-2, ...])
;
;   -> INPUT  [R0] Parte entera.
;   -> INPUT  [R1] Parte fraccionaria.
;   -> INPUT  [R2] Puntero al buffer de la cadena (17 WORDS minimo).
;   -> INPUT  [R3] Formato bits [15:3 none, 2 SHOW_ENDZ, 1 SHOW_LEADZ, 0 SHOW_PLUS]
;   <- OUTPUT [R2] Puntero al buffer de la cadena ya cargada.
;   ============================================================================

TODEC                                   ;
    ST R0 todec_r0                      ;
    ST R1 todec_r1                      ;
    ST R3 todec_r3                      ;
    ST R4 todec_r4                      ;
    ST R5 todec_r5                      ;
    ST R7 todec_r7                      ;

    ST R0 todec_entero                  ;   [entero] = entero
    ST R1 todec_fraccion                ;   [fraccion] = fraccion
    ST R2 todec_cursor_beg              ;   [cursor_beg] = cursor
    ST R2 todec_cursor_wr               ;   [cursor_wr] = cursor
    ST R3 todec_format                  ;   [formato] = formato

;   ==- Signo -=================================================================
    LD R0 todec_entero                  ;   
    BRzp todec_sig_elif                 ;   if [entero] < 0:
    LD R0 todec_chr_minus               ;
    LD R1 todec_cursor_wr               ;
    STR R0 R1 #0                        ;
    ADD R1 R1 #1                        ;       
    ST R1 todec_cursor_wr               ;       texto = texto + '-'
    
    LD R0 todec_entero                  ;
    NOT R0 R0                           ;
    LD R1 todec_fraccion                ;
    BRnp todec_sig_sk1                  ;
        ADD R0 R0 #1                    ;
todec_sig_sk1                           ;
    NOT R1 R1                           ;
    ADD R1 R1 #1                        ;
    ST R0 todec_entero                  ;
    ST R1 todec_fraccion                ;       [entero, decimal] = -[entero, decimal]
    BRnzp todec_int                     ;

todec_sig_elif                          ;   
    LD R0 todec_format                  ;
    AND R0 R0 #1                        ;
    BRz todec_int                       ;   elif [format] & SHOW_PLUS:
    LD R0 todec_chr_plus                ;
    LD R1 todec_cursor_wr               ;
    STR R0 R1 #0                        ;
    ADD R1 R1 #1                        ;
    ST R1 todec_cursor_wr               ;       texto = texto + '+'

;   ==- Entero -================================================================
todec_int                               ;
    LD R3 todec_entero                  ;   [R3] entero
    AND R5 R5 #0                        ;   [R5] se escribio al menos un digito

    LD R4 todec_10000
    DIV R2 R3 R4
    REM R3 R3 R4
    ADD R2 R2 #0
    BRz todec_int_k1000
    LD R0 todec_chr_zero
    LD R1 todec_cursor_wr
    ADD R0 R0 R2
    STR R0 R1 #0
    ADD R1 R1 #1
    ST R1 todec_cursor_wr
    AND R5 R5 #0
    ADD R5 R5 #1

todec_int_k1000                        ;
    LD R4 todec_1000
    DIV R2 R3 R4
    REM R3 R3 R4
    ADD R2 R2 #0
    BRz todec_int_k1000_chk
    BRnzp todec_int_k1000_append

todec_int_k1000_chk                    ;
    LD R0 todec_format
    AND R0 R0 #2
    BRnp todec_int_k1000_append
    ADD R0 R5 #0
    BRz todec_int_k100

todec_int_k1000_append                 ;
    LD R0 todec_chr_zero
    LD R1 todec_cursor_wr
    ADD R0 R0 R2
    STR R0 R1 #0
    ADD R1 R1 #1
    ST R1 todec_cursor_wr
    AND R5 R5 #0
    ADD R5 R5 #1

todec_int_k100                         ;
    LD R4 todec_100
    DIV R2 R3 R4
    REM R3 R3 R4
    ADD R2 R2 #0
    BRz todec_int_k100_chk
    BRnzp todec_int_k100_append

todec_int_k100_chk                     ;
    LD R0 todec_format
    AND R0 R0 #2
    BRnp todec_int_k100_append
    ADD R0 R5 #0
    BRz todec_int_k10

todec_int_k100_append                  ;
    LD R0 todec_chr_zero
    LD R1 todec_cursor_wr
    ADD R0 R0 R2
    STR R0 R1 #0
    ADD R1 R1 #1
    ST R1 todec_cursor_wr
    AND R5 R5 #0
    ADD R5 R5 #1

todec_int_k10                          ;
    LD R4 todec_10
    DIV R2 R3 R4
    REM R3 R3 R4
    ADD R2 R2 #0
    BRz todec_int_k10_chk
    BRnzp todec_int_k10_append

todec_int_k10_chk                      ;
    LD R0 todec_format
    AND R0 R0 #2
    BRnp todec_int_k10_append
    ADD R0 R5 #0
    BRz todec_int_k1

todec_int_k10_append                   ;
    LD R0 todec_chr_zero
    LD R1 todec_cursor_wr
    ADD R0 R0 R2
    STR R0 R1 #0
    ADD R1 R1 #1
    ST R1 todec_cursor_wr
    AND R5 R5 #0
    ADD R5 R5 #1

todec_int_k1                           ;
    LD R0 todec_chr_zero
    LD R1 todec_cursor_wr
    ADD R0 R0 R3
    STR R0 R1 #0
    ADD R1 R1 #1
    ST R1 todec_cursor_wr
    AND R5 R5 #0
    ADD R5 R5 #1

;   ==- Prueba para retorno temprano -==========================================
todec_early                             ;
    LD R0 todec_fraccion                ;
    BRnp todec_dec                      ;   if decimal == 0:
    LD R1 todec_cursor_wr               ;       [R1] cursor_wr
    LD R0 todec_format                  ;
    AND R0 R0 #4                        ;
    BRz todec_early_chk                 ;       if [formato] & SHOW_ENDZ:
    LD R0 todec_chr_dot                 ;
    STR R0 R1 #0                        ;
    ADD R1 R1 #1                        ;           texto = texto + '.'
    LD R0 todec_chr_zero                ;           [R0] char '0'
    AND R2 R2 #0                        ;
    ADD R2 R2 #9                        ;           [R2] contador = 9
todec_early_chk_loop                    ;           while contador > 0:
    ADD R2 R2 #0                        ;   
    BRnz todec_early_chk                ;
    STR R0 R1 #0                        ;
    ADD R1 R1 #1                        ;               texto = texto + '0'
    ADD R2 R2 #-1                       ;               contador -= 1
    BRnzp todec_early_chk_loop          ;

todec_early_chk                         ;
    AND R0 R0 #0                        ;
    STR R0 R1 #0                        ;       texto = texto + '\0'
    ST R1 todec_cursor_wr               ;
    BRnzp todec_ret                     ;       return

;   ==- Decimal -===============================================================
todec_dec                               ;
    LD R0 todec_chr_dot                 ;
    LD R1 todec_cursor_wr               ;
    STR R0 R1 #0                        ;
    ADD R1 R1 #1                        ;   
    ST R1 todec_cursor_wr               ;   texto = texto + '.'

    LD R5 todec_fraccion                ;   F = fraccion sin signo
    AND R4 R4 #0                        ;
    ADD R4 R4 #9                        ;   nueve decimales

todec_dec_digit_loop                    ;
    LI16 R1 #10
    MUL R0 R5 R1                        ;   bajo(F*10)
    MULH R3 R5 R1                       ;   digito = alto(F*10)
    ST R0 todec_fraccion                ;   nuevo resto fraccionario

    LD R0 todec_chr_zero
    ADD R0 R0 R3
    LD R1 todec_cursor_wr
    STR R0 R1 #0
    ADD R1 R1 #1
    ST R1 todec_cursor_wr

    LD R5 todec_fraccion
    ADD R4 R4 #-1
    BRp todec_dec_digit_loop

    LD R0 todec_format
    AND R0 R0 #4
    BRnp todec_dec_break2               ;   SHOW_ENDZ: conservar ceros

    LD R1 todec_cursor_wr
    ADD R1 R1 #-1

todec_trim_loop                         ;
    LDR R0 R1 #0
    CMP R0 #48
    BRz todec_trim_zero
    CMP R0 #46
    BRz todec_trim_dot
    BR todec_trim_done

todec_trim_zero                         ;
    AND R0 R0 #0
    STR R0 R1 #0
    ADD R1 R1 #-1
    BR todec_trim_loop

todec_trim_dot                          ;
    AND R0 R0 #0
    STR R0 R1 #0
    ST R1 todec_cursor_wr
    BR todec_dec_done

todec_trim_done                         ;
    ADD R1 R1 #1
    ST R1 todec_cursor_wr

todec_dec_break2                        ;
    LD R1 todec_cursor_wr

 todec_dec_done                         ;
    AND R0 R0 #0
    STR R0 R1 #0
    ADD R1 R1 #1
    ST R1 todec_cursor_wr

;   ==- Return -===============================================================
todec_ret                               ;
    LD R0 todec_r0                      ;
    LD R1 todec_r1                      ;
    LD R2 todec_cursor_beg              ;
    LD R3 todec_r3                      ;
    LD R4 todec_r4                      ;
    LD R5 todec_r5                      ;
    LD R7 todec_r7                      ;
    RET                                 ;

todec_r0            .FILL #0
todec_r1            .FILL #0
todec_r3            .FILL #0
todec_r4            .FILL #0
todec_r5            .FILL #0
todec_r7            .FILL #0

todec_entero        .FILL #0
todec_fraccion      .FILL #0
todec_cursor_beg    .FILL #0
todec_cursor_wr     .FILL #0
todec_format        .FILL #0
todec_fraccion_h    .FILL #0
todec_fraccion_l    .FILL #0
todec_10000         .FILL #10000
todec_1000          .FILL #1000
todec_100           .FILL #100
todec_10            .FILL #10

todec_chr_plus      .FILL #43
todec_chr_minus     .FILL #45
todec_chr_dot       .FILL #46
todec_chr_zero      .FILL #48

.END