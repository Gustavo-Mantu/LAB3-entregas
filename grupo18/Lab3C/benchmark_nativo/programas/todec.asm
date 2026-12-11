; =============================================================================
; TODEC - ISA nativa Lab3C. Benchmark nativo, N4 (cadena de impresión).
; Traducción fiel de lib/g27_todec.asm (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END.
; (Iteración 7a: extensión M en parte entera y fraccionaria; ver OPTIMIZACION_BENCHMARK.md.)
;
; Contrato (el del original):
;   Entrada:  R0 = parte entera, R1 = parte fraccionaria (bits 2^-1, 2^-2, ...),
;             R2 = puntero al buffer, R3 = formato (bit 0 SHOW_PLUS, bit 1 SHOW_LEADZ,
;             bit 2 SHOW_ENDZ). OUTVAL siempre pasa formato 0.
;   Salida:   R2 = puntero al buffer, con la cadena decimal terminada en 0.
;   Preserva: R0, R1, R3, R4, R5 y R7 (marco de 12 bytes en la pila). R6 vuelve igual.
;
; Representación de la cadena: un carácter por BYTE (STBL); el cursor avanza 1.
;
; Cambios de 6a (el texto producido es idéntico al del original):
;   - Parte entera: el cursor vive en R1 y el valor en R0; se descartan los ceros a la
;     izquierda en un bucle aparte (sin consultar el formato por dígito) y cada dígito se
;     obtiene restando la potencia de 10 de forma optimista (R3 += -P; si <0 se deshace).
;   - Parte decimal: el valor 32 bits V = sum(T[k]) sobre los bits k de la fracción, con
;     T[k] = (10^9 << k) >> 16 (lo que sumaba el original con su desplazamiento de 48 bits),
;     se calcula con una tabla T en dos palabras de 15 bits (hi = T >> 15, lo = T & x7FFF).
;     Con limbs de 15 bits (V < 10^9 < 2^30) todos los valores son no negativos, el acarreo
;     se detecta con el signo y la comparación V >= 10^k es la resta con préstamo opcional:
;     ya no hay detección de acarreo por OR/AND ni copias entre registros en el bucle.
;   - Los caracteres '0' y '1' (y el cursor) se guardan como constantes/celdas junto a R7;
;     el contador de dígitos arranca en el carácter '0'.
;   - El STW del cursor tras el NUL final (variable muerta) se eliminó.
; =============================================================================
; ---- Bloque de variables y constantes (base R7 = todec_base) ----
todec_c_52581:          ; R7-14
    .FILL xCD65
todec_c_2147:           ; R7-12
    .FILL #2147
todec_c_16960:          ; R7-10
    .FILL #16960
todec_c_30:             ; R7-8
    .FILL #30
todec_fraccion:         ; R7-6
    .FILL #0
todec_cursor_beg:       ; R7-4
    .FILL #0
todec_cursor_wr:        ; R7-2
    .FILL #0
todec_base:
todec_chr_plus:         ; R7+0
    .FILL #43
todec_chr_minus:        ; R7+2
    .FILL #45
todec_chr_dot:          ; R7+4
    .FILL #46
todec_chr_zero:         ; R7+6
    .FILL #48
todec_c_1000:           ; R7+8
    .FILL #1000
todec_c_100:            ; R7+10
    .FILL #100
todec_c_10:             ; R7+12
    .FILL #10

TODEC:
    ADD R6, R6, #-8
    ADD R6, R6, #-4         ; marco: R0 #0, R1 #2, R3 #4, R4 #6, R5 #8, R7 #10
    STW R0, R6, #0
    STW R1, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
    STW R5, R6, #8
    STW R7, R6, #10
    LEA R7, todec_base      ; base del bloque
    STW R1, R7, #-6         ; [fraccion]
    STW R2, R7, #-4         ; [cursor_beg]
    ADD R1, R2, #0          ; R1 = cursor (hasta el final de la parte entera)

;   ==- Signo -=================================================================
    ADD R0, R0, #0
    BRzp todec_sig_elif     ; if entero < 0:
    LDW R4, R7, #2          ; chr_minus
    STBL R4, R1, #0
    ADD R1, R1, #1          ;     texto = texto + '-'
    NOT R0, R0
    LDW R4, R7, #-6
    BRnp todec_sig_neg
    ADD R0, R0, #1          ;     fraccion == 0: entero = -entero
    BRnzp todec_int
todec_sig_neg:
    NOT R4, R4
    ADD R4, R4, #1
    STW R4, R7, #-6         ;     [entero, decimal] = -[entero, decimal]
    BRnzp todec_int

todec_sig_elif:
    AND R4, R3, #1
    BRz todec_int           ; elif formato & SHOW_PLUS:
    LDW R4, R7, #0          ; chr_plus
    STBL R4, R1, #0
    ADD R1, R1, #1          ;     texto = texto + '+'

;   ==- Entero (R0 = valor, R1 = cursor) -==========================================
todec_int:
    AND R4, R3, #2
    LDW R3, R7, #6          ; R3 = '0'
    ADD R4, R4, #0
    BRnp todec_leadz        ; SHOW_LEADZ: se imprimen los 5 dígitos

    LDW R4, R7, #12         ; 10
    DIVU R2, R0, R4         ; R2 = R0 // 10
    BRz todec_int_1d        ; 0..9: un dígito directo
    DIVU R5, R2, R4         ; R5 = R0 // 100
    BRz todec_int_emit2     ; 10..99: dos dígitos directos
    DIVU R2, R5, R4         ; R2 = R0 // 1000
    BRnp todec_int_4d       ; >= 1000: tabla de potencias

    ; 100..999: emite centena (R5) y cae en emisión de 2 dígitos
    ADD R5, R5, R3
    STBL R5, R1, #0
    ADD R1, R1, #1
    LDW R4, R7, #10         ; 100
    MODU R0, R0, R4
    LDW R4, R7, #12         ; 10
    DIVU R2, R0, R4
todec_int_emit2:
    MODU R0, R0, R4
    ADD R2, R2, R3
    STBL R2, R1, #0
    ADD R0, R0, R3
    STBL R0, R1, #1
    ADD R1, R1, #2
    BRnzp todec_int_done

todec_int_1d:
    ADD R0, R0, R3
    STBL R0, R1, #0
    ADD R1, R1, #1
    BRnzp todec_int_done

todec_int_4d:
    LEA R5, todec_tab_int
todec_skip:                 ; descarta ceros a la izquierda (siempre hay un dígito != 0)
    LDW R4, R5, #0
    DIVU R2, R0, R4
    BRnp todec_nz
    ADD R5, R5, #2
    BRnzp todec_skip

todec_nz:
    MODU R0, R0, R4
    ADD R2, R2, R3          ; R2 = '0' + dígito
    STBL R2, R1, #0
    ADD R1, R1, #1
    ADD R5, R5, #2
todec_main:
    LDW R4, R5, #0
    BRz todec_int_done      ; fin de la tabla
    DIVU R2, R0, R4
    BRnzp todec_nz

todec_leadz:
    LEA R5, todec_tab_int
    BRnzp todec_main

; ---- Potencias de 10 de la parte entera (stride 2) y terminador: nunca se ejecuta ----
todec_tab_int:
    .FILL #10000
    .FILL #1000
    .FILL #100
    .FILL #10
    .FILL #1
    .FILL #0

todec_int_done:
    LDW R0, R7, #-6
    BRnp todec_dec          ; if decimal == 0:

;   ==- Retorno temprano -===========================================================
    LDW R0, R6, #4          ; formato original
    AND R0, R0, #4
    BRz todec_end           ;     if formato & SHOW_ENDZ:
    LDW R0, R7, #4          ; chr_dot
    STBL R0, R1, #0
    ADD R1, R1, #1
    LDW R0, R7, #6          ; chr_zero
    AND R2, R2, #0
    ADD R2, R2, #7
    ADD R2, R2, #2          ;         contador = 9
todec_early_loop:
    STBL R0, R1, #0
    ADD R1, R1, #1
    ADD R2, R2, #-1
    BRp todec_early_loop
    BRnzp todec_end

todec_end:
    AND R0, R0, #0
    STBL R0, R1, #0         ; texto = texto + '\0'

;   ==- Return -================================================================
    LDW R2, R7, #-4         ; cursor_beg
    LDW R0, R6, #0
    LDW R1, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    LDW R5, R6, #8
    LDW R7, R6, #10
    ADD R6, R6, #6
    ADD R6, R6, #6          ; libera el marco (12 bytes)
    JMP R7

; ---- Tabla (hi15, lo15) de T[k] para los 7 bits bajos k=0..6 de la fracción ----
todec_tab_lo:
    .FILL #0
    .FILL #15258            ; k=0
    .FILL #0
    .FILL #30517            ; k=1
    .FILL #1
    .FILL #28267            ; k=2
    .FILL #3
    .FILL #23766            ; k=3
    .FILL #7
    .FILL #14764            ; k=4
    .FILL #14
    .FILL #29529            ; k=5
    .FILL #29
    .FILL #26290            ; k=6

;   ==- Decimal -===================================================================
todec_dec:                  ; R0 = fraccion != 0, R1 = cursor
    LDW R2, R7, #4          ; chr_dot
    STBL R2, R1, #0
    ADD R1, R1, #1
    STW R1, R7, #-2         ; [cursor_wr]  (texto = texto + '.')
    SHR R5, R0, #7          ; R5 = f_hi (0..511)
    BRz todec_f_hi_zero
    LDW R4, R7, #-14        ; 52581 (xCD65)
    MULHU R2, R5, R4        ; R2 = (f_hi * 52581) >> 16
    SHL R1, R5, #5          ; f_hi * 32
    MUL R3, R5, #3          ; f_hi * 3
    SUB R1, R1, R3          ; f_hi * 29
    ADD R2, R1, R2          ; R2 = hi16
    SHL R2, R2, #1          ; (hi16, lo16) -> (hi15, lo15)
    MUL R3, R5, R4          ; R3 = (f_hi * 52581) & 0xFFFF, actualiza NZP
    BRzp todec_f_lo
    ADD R2, R2, #1
    SHL R3, R3, #1
    SHR R3, R3, #1          ; R3 = lo15
    BRnzp todec_f_lo
todec_f_hi_zero:
    AND R2, R2, #0
    AND R3, R3, #0          ; R2 = 0, R3 = 0

todec_f_lo:
    SHL R0, R0, #9
    SHR R0, R0, #9          ; R0 = f & 0x7F
    BRz todec_split
    LEA R5, todec_tab_lo
todec_flo_loop:
    AND R4, R0, #1
    BRz todec_flo_next
    LDW R4, R5, #0          ; hi15
    LDW R1, R5, #2          ; lo15
    ADD R3, R3, R1
    BRzp todec_flo_hi
    SHL R3, R3, #1
    SHR R3, R3, #1          ; lo15 -= 32768
    ADD R2, R2, #1          ; acarreo
todec_flo_hi:
    ADD R2, R2, R4
todec_flo_next:
    SHR R0, R0, #1
    BRz todec_split
    ADD R5, R5, #4
    BRnzp todec_flo_loop

todec_split:                ; V = (R2, R3) en limbs de 15 bits -> D2, D1, D0
    LDW R4, R7, #-12        ; 2147
    MULHU R0, R2, R4        ; R0 = q_est = (hi15 * 2147) >> 16
    LDW R4, R7, #-10        ; 16960
    MULHU R5, R0, R4        ; q_hi16
    SHL R5, R5, #1
    MUL R1, R0, R4          ; q_lo, actualiza NZP
    BRzp todec_p_pos
    ADD R5, R5, #1
    SHL R1, R1, #1
    SHR R1, R1, #1          ; R1 = p15_lo
todec_p_pos:
    LDW R4, R7, #-8         ; 30
    MUL R4, R0, R4          ; q_est * 30
    ADD R5, R5, R4          ; R5 = p15_hi
    SUB R3, R3, R1          ; r_lo = lo15 - p15_lo
    BRzp todec_sub_pos
    SHL R3, R3, #1
    SHR R3, R3, #1          ; r_lo += 32768
    ADD R2, R2, #-1
todec_sub_pos:
    SUB R2, R2, R5          ; r_hi = hi15 - p15_hi
    LDW R4, R7, #-8         ; 30
    CMP R2, R4
    BRn todec_d2_ok
    BRp todec_d2_adj
    LDW R4, R7, #-10        ; 16960
    CMP R3, R4
    BRn todec_d2_ok
todec_d2_adj:
    ADD R0, R0, #1          ; D2 += 1
    LDW R4, R7, #-10        ; 16960
    SUB R3, R3, R4
    BRzp todec_adj_pos
    SHL R3, R3, #1
    SHR R3, R3, #1
    ADD R2, R2, #-1
todec_adj_pos:
    LDW R4, R7, #-8         ; 30
    SUB R2, R2, R4
todec_d2_ok:
    MUL R4, R2, #3
    SHL R4, R4, #8          ; r_hi * 768
    ADD R4, R4, R3          ; S = r_hi * 768 + r_lo (< 65536)
    LDW R5, R7, #8          ; 1000
    DIVU R1, R4, R5         ; S // 1000
    SHL R2, R2, #5          ; r_hi * 32
    ADD R2, R2, R1          ; R2 = D1
    MODU R3, R4, R5         ; R3 = D0
    LDW R1, R7, #-2         ; cursor
    LDW R4, R7, #6          ; '0'
    LDW R5, R6, #4          ; formato original
    AND R5, R5, #4
    BRnp todec_emit_all9    ; SHOW_ENDZ: emite los 9 dígitos
    ADD R3, R3, #0
    BRnp todec_has_d0
    ADD R2, R2, #0
    BRz todec_emit_last3    ; D1 == 0 y D0 == 0 -> solo emite D2 sin ceros finales
    STW R2, R7, #-6         ; guarda D1
    LEA R5, todec_ret_d1last
    BRnzp todec_emit3       ; emite D2
todec_ret_d1last:
    LDW R0, R7, #-6         ; D1 -> cae en todec_emit_last3
    BRnzp todec_emit_last3
todec_go_end:
    BRnzp todec_end
todec_has_d0:
    STW R2, R7, #-6         ; guarda D1
    STW R3, R7, #-2         ; guarda D0
    LEA R5, todec_ret1
    BRnzp todec_emit3       ; emite D2
todec_ret1:
    LDW R0, R7, #-6         ; D1
    LEA R5, todec_ret2
    BRnzp todec_emit3       ; emite D1
todec_ret2:
    LDW R0, R7, #-2         ; D0 -> cae en todec_emit_last3

; Emite la última terna no nula R0 (1..999) omitiendo ceros finales. R4 = '0'.
todec_emit_last3:
    LDW R3, R7, #10         ; 100
    DIVU R2, R0, R3
    ADD R2, R2, R4
    STBL R2, R1, #0
    MODU R0, R0, R3
    BRz todec_last1
    LDW R3, R7, #12         ; 10
    DIVU R2, R0, R3
    ADD R2, R2, R4
    STBL R2, R1, #1
    MODU R0, R0, R3
    BRz todec_last2
    ADD R0, R0, R4
    STBL R0, R1, #2
    ADD R1, R1, #3
    BRnzp todec_go_end
todec_last1:
    ADD R1, R1, #1
    BRnzp todec_go_end
todec_last2:
    ADD R1, R1, #2
    BRnzp todec_go_end

todec_emit_all9:
    STW R2, R7, #-6
    STW R3, R7, #-2
    LEA R5, todec_ret_e1
    BRnzp todec_emit3
todec_ret_e1:
    LDW R0, R7, #-6
    LEA R5, todec_ret_e2
    BRnzp todec_emit3
todec_ret_e2:
    LDW R0, R7, #-2
    LEA R5, todec_go_end    ; cae en todec_emit3 y retorna vía todec_go_end

; Emite 3 dígitos de R0 (0..999) en R1 con R4 = '0'; retorna por R5. Destruye R0, R2, R3.
todec_emit3:
    LDW R3, R7, #10         ; 100
    DIVU R2, R0, R3
    MODU R0, R0, R3
    ADD R2, R2, R4
    STBL R2, R1, #0
    LDW R3, R7, #12         ; 10
    DIVU R2, R0, R3
    MODU R0, R0, R3
    ADD R2, R2, R4
    STBL R2, R1, #1
    ADD R0, R0, R4
    STBL R0, R1, #2
    ADD R1, R1, #3
    JMP R5
