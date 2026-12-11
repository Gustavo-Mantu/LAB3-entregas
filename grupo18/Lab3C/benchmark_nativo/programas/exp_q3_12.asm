; =============================================================================
; EXP_Q3_12 - ISA nativa Lab3C. Benchmark nativo (operación 10 del recorrido).
; Traducción fiel de EXP_Q3_12 de lib/g6_EXP.asm (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Exporta EXP_Q3_12.
;
; Contrato (el del original):
;   Entrada:  R0 = x en Q3.12 con signo.
;   Salida:   R0 = exp(x) en Q7.8 con signo. Las banderas NZP reflejan R0 al volver.
;             G6_EST_EXP y G6_NUM_ITER quedan en memoria (0=normal, 1=sat, 2=cero; 6 o 0).
;   Preserva: R1, R2, R3, R4, R5 y R7. R6 vuelve igual.
;
; Reglas de traducción:
;   - Guardado de R1-R5 y R7 en marco de 12 bytes en la pila R6; R7 de G6_EXP_CALCULA y
;     R7/R3 de REDONDEA también se guardan en R6 (lo que libera los 3 slots #0, #16 y #17
;     de TRABAJO).
;   - Con R5 = G6_TRABAJO_BASE (palabra 9 de TRABAJO), las palabras 1..15 quedan en los
;     desplazamientos pares -16..+12, dentro del rango de LDW/STW.
;   - Índices en palabras -> bytes (TABLA_D16: 4 bytes por entrada, 68 bytes por fila).
;   - Inmediatos de ADD en -8..7. RET -> JMP R7.
; =============================================================================

EXP_Q3_12:
    ADD R6, R6, #-8
    ADD R6, R6, #-4         ; marco: R1 #0, R2 #2, R3 #4, R4 #6, R5 #8, R7 #10
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
    STW R5, R6, #8
    STW R7, R6, #10
    LEA R5, G6_PTR_TRABAJO
    LDW R5, R5, #0
    AND R1, R1, #0
    STW R1, R5, #-10        ; TRABAJO+4 (k)
    STW R1, R5, #-8         ; TRABAJO+5 (signo)
    STW R1, R5, #6          ; TRABAJO+12 (iteraciones)
    ADD R0, R0, #0
    BRn g6_exp_neg
    LEA R2, G6_NEG_LIMITE
    LDW R2, R2, #0
    ADD R2, R0, R2
    BRp g6_sat_tramp
    BRnzp g6_escala
g6_sat_tramp:
    LEA R0, G6_PTR_EXP_SAT
    LDW R0, R0, #0
    JMP R0

G6_PTR_TRABAJO: .FILL G6_TRABAJO_BASE
G6_NEG_LIMITE:  .FILL #-19873
G6_MASK15_TOP:  .FILL x7FFF
G6_PTR_EXP_SAT: .FILL g6_exp_sat
G6_LN_LO:       .FILL #1534
G6_LN_MI:       .FILL #22713
g6_exp_neg:
    ADD R1, R1, #1
    STW R1, R5, #-8
    NOT R0, R0
    ADD R0, R0, #1          ; Magnitud sin signo, incluso x8000.

g6_escala:
    ; De Q3.12 a escala 2^30: magnitud << 18.
    ; V0=0, V1=(magnitud << 3) mod 2^15, V2=magnitud >> 12.
    SHL R1, R0, #3
    LEA R7, G6_MASK15_TOP
    LDW R7, R7, #0
    AND R1, R1, R7
    SHR R2, R0, #12
    AND R0, R0, #0          ; V0 = 0
    LEA R3, G6_LN_LO
    LDW R3, R3, #0          ; R3 = 1534
    LEA R4, G6_LN_MI
    LDW R4, R4, #0          ; R4 = 22713
    AND R5, R5, #0          ; R5 = k = 0

    ; Reducir |x| por restas de ln(2) en registros.
g6_reduce:
    SUB R0, R0, R3
    BRzp g6_reduce_med
    ADD R1, R1, #-1
g6_reduce_med:
    SUB R1, R1, R4
    BRzp g6_reduce_alto
    ADD R2, R2, #-1
g6_reduce_alto:
    ADD R2, R2, #0
    BRn g6_reduce_undo
    AND R0, R0, R7
    AND R1, R1, R7
    ADD R5, R5, #1
    BRnzp g6_reduce

g6_reduce_undo:
    ADD R1, R1, R4
    ADD R0, R0, #0
    BRzp g6_reduce_no_b
    ADD R1, R1, #1
g6_reduce_no_b:
    ADD R0, R0, R3
    ADD R2, R5, #0          ; R2 = k
    LEA R5, G6_PTR_TRABAJO
    LDW R5, R5, #0

g6_reduce_signo:
    LDW R3, R5, #-8         ; signo
    BRz g6_reduce_guarda
    NOT R2, R2              ; Si hay resto, k = -cociente - 1.
    ADD R3, R0, R1          ; Suma cero solo si ambas palabras son cero.
    BRnp g6_reduce_comp
    ADD R2, R2, #1          ; Resto cero: k = -cociente.
    BRnzp g6_reduce_guarda
g6_reduce_comp:
    ; Residuo de x negativo: ln(2) - residuo de |x|.
    LEA R3, G6_LN_LO
    LDW R3, R3, #0
    SUB R0, R3, R0
    LEA R3, G6_LN_MI
    LDW R3, R3, #0
    SUB R1, R3, R1
    ADD R0, R0, #0
    BRzp g6_reduce_guarda
    AND R0, R0, R7
    ADD R1, R1, #-1
g6_reduce_guarda:
    STW R0, R5, #-16        ; TRABAJO+1 (r_lo)
    STW R1, R5, #-14        ; TRABAJO+2 (r_mi)
    STW R2, R5, #-10        ; TRABAJO+4 (k)

g6_exp_inicia:
    ; E = 1 -> entero 2^30 -> palabras [0, 0, 1].
    AND R0, R0, #0
    STW R0, R5, #-6         ; TRABAJO+6
    STW R0, R5, #-4         ; TRABAJO+7
    ADD R0, R0, #1
    STW R0, R5, #-2         ; TRABAJO+8
    ADD R0, R0, #3
    STW R0, R5, #4          ; TRABAJO+11 (4*j)
    LEA R0, G6_PTR_D16
    LDW R0, R0, #0
    STW R0, R5, #2          ; TRABAJO+10 (row_base)
    BRnzp g6_exp_paso

; Constantes locales para el bucle principal.
G6_PTR_D16:     .FILL G6_TABLA_BASE
G6_PTR_TRAB_M:  .FILL G6_TRABAJO_BASE
G6_MASK15:      .FILL x7FFF

g6_exp_paso:
    LDW R0, R5, #-16        ; r_lo en R0
    LDW R1, R5, #-14        ; r_mi en R1
    LDW R5, R5, #2          ; R5 = row_base (d=0)
    AND R3, R3, #0          ; R3 = d = 0
    AND R4, R4, #0
    ADD R4, R4, #1
    SHL R4, R4, #3          ; R4 = step = 8
    ; Comprobar d=16 (offset 64 = step << 3)
    SHL R7, R4, #3
    ADD R2, R5, R7
    LDW R7, R2, #2
    CMP R1, R7
    BRp g6_busca_d16
    BRn g6_busca_loop
    LDW R7, R2, #0
    CMP R0, R7
    BRn g6_busca_loop
g6_busca_d16:
    ADD R3, R4, R4          ; d = 16
    BRnzp g6_exp_sub
g6_busca_loop:
    ADD R2, R3, R4          ; cand = d + step
    SHL R2, R2, #2          ; cand * 4
    ADD R2, R5, R2          ; ptr = row_base + cand*4
    LDW R7, R2, #2          ; tab_mi
    CMP R1, R7
    BRp g6_busca_ge
    BRn g6_busca_lt
    LDW R7, R2, #0          ; tab_lo
    CMP R0, R7
    BRn g6_busca_lt
g6_busca_ge:
    ADD R3, R3, R4          ; d = cand
g6_busca_lt:
    SHR R4, R4, #1
    ADD R4, R4, #0
    BRp g6_busca_loop
    ADD R3, R3, #0
    BRz g6_d0_skip
    SHL R2, R3, #2
    ADD R2, R5, R2
g6_exp_sub:
    LEA R5, G6_PTR_TRAB_M
    LDW R5, R5, #0
    LDW R7, R2, #0          ; tab_lo
    LDW R4, R2, #2          ; tab_mi
    SUB R0, R0, R7
    BRzp g6_exp_sub_mi
    ADD R1, R1, #-1
    SHL R0, R0, #1
    SHR R0, R0, #1
g6_exp_sub_mi:
    SUB R1, R1, R4
    STW R0, R5, #-16
    STW R1, R5, #-14

    ; Producto E*d con extensión M (d <= 16, limbs de 15 bits). R2:R1:R0 acumula.
    LEA R7, G6_MASK15
    LDW R7, R7, #0
    ; Limb 0: E0 * d
    LDW R4, R5, #-6
    MUL R0, R4, R3
    MULHU R1, R4, R3
    SHL R1, R1, #1
    SHR R2, R0, #15
    OR R2, R1, R2           ; carry c0 en R2 (0..15)
    AND R0, R0, R7          ; limb0 = (E0 * d) & 0x7FFF
    ; Limb 1: E1 * d + c0
    LDW R4, R5, #-4
    MUL R1, R4, R3
    MULHU R4, R4, R3
    SHL R4, R4, #1
    SHR R7, R1, #15
    OR R4, R4, R7           ; carry base c1 en R4
    LEA R7, G6_MASK15_L
    LDW R7, R7, #0
    AND R1, R1, R7
    ADD R1, R1, R2          ; (lo1 & 0x7FFF) + c0 (<= 32782)
    BRzp g6_exp_mult_l2
    AND R1, R1, R7
    ADD R4, R4, #1
g6_exp_mult_l2:
    ; Limb 2: E2 * d + c1 (E2 <= 2, d <= 16 -> cabe en 16 bits)
    LDW R2, R5, #-2
    MUL R2, R2, R3
    ADD R2, R2, R4
    LDW R3, R5, #4          ; n = 4*j
    JSR G6_REDONDEA

    ; Acumular E <- E + redondeo(E*d/2^(4*j)).
    LEA R7, G6_MASK15_L
    LDW R7, R7, #0
    LDW R3, R5, #-6
    ADD R0, R0, R3
    BRzp g6_exp_suma_mi
    AND R0, R0, R7
    ADD R1, R1, #1
g6_exp_suma_mi:
    LDW R3, R5, #-4
    ADD R1, R1, R3
    BRzp g6_exp_suma_alto
    AND R1, R1, R7
    ADD R2, R2, #1
g6_exp_suma_alto:
    LDW R3, R5, #-2
    ADD R2, R2, R3
    STW R0, R5, #-6
    STW R1, R5, #-4
    STW R2, R5, #-2
    BRnzp g6_exp_next_iter
G6_MASK15_L:    .FILL x7FFF

g6_d0_skip:
    LEA R5, G6_PTR_TRAB_2
    LDW R5, R5, #0
g6_exp_next_iter:
    LDW R3, R5, #6
    ADD R3, R3, #1
    STW R3, R5, #6
    ADD R3, R3, #-6
    BRz g6_exp_salida
    LDW R0, R5, #2
    LEA R4, G6_ROW_STRIDE
    LDW R4, R4, #0
    ADD R0, R0, R4          ; 17 constantes de dos palabras (68 bytes) por fila.
    STW R0, R5, #2
    LDW R0, R5, #4
    ADD R0, R0, #4
    STW R0, R5, #4
    BRnzp g6_exp_paso

g6_exp_salida:
    ; Q7.8 = redondeo(E_entero / 2^(30-8-k)).
    LDW R0, R5, #-6
    LDW R1, R5, #-4
    LDW R2, R5, #-2
    LDW R3, R5, #-10
    NOT R3, R3
    ADD R3, R3, #1
    ADD R3, R3, #7
    ADD R3, R3, #7
    ADD R3, R3, #7
    ADD R3, R3, #1          ; +22
    JSR G6_REDONDEA
    ADD R3, R1, R2          ; Palabras altas distintas de cero: no cabe.
    BRnp g6_exp_sat
    ADD R0, R0, #0
    BRnp g6_exp_fin         ; R1 ya contiene cero (estado normal).
    ADD R1, R1, #2
    BRnzp g6_exp_fin
g6_exp_sat:
    LEA R0, G6_MASK15_2
    LDW R0, R0, #0
    AND R1, R1, #0
    ADD R1, R1, #1
g6_exp_fin:
    LDW R2, R5, #6
    LEA R3, G6_EST_EXP
    STW R1, R3, #0
    LEA R3, G6_NUM_ITER
    STW R2, R3, #0
    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    LDW R5, R6, #8
    LDW R7, R6, #10
    ADD R6, R6, #6
    ADD R6, R6, #6
    ADD R0, R0, #0
    JMP R7

G6_EST_EXP:     .BLKW #1
G6_NUM_ITER:    .BLKW #1
G6_PTR_TRAB_2:  .FILL G6_TRABAJO_BASE

G6_MASK15_2:    .FILL x7FFF
G6_ROW_STRIDE: .FILL #68
G6_POW2:
    .FILL #1
    .FILL #2
    .FILL #4
    .FILL #8
    .FILL #16
    .FILL #32
    .FILL #64
    .FILL #128
    .FILL #256
    .FILL #512
    .FILL #1024
    .FILL #2048
    .FILL #4096
    .FILL #8192
    .FILL #16384
    .FILL #32768

; G6_REDONDEA: entero sin signo de 45 bits en R2:R1:R0 (V2:V1:V0).
; R3 entra con n (1..44). Retorna V/2^n redondeado en R2:R1:R0.
; Preserva R5, R6. Usa R4, R7.
G6_REDONDEA:
    ADD R6, R6, #-2
    STW R7, R6, #0
    ADD R4, R3, #-8
    ADD R4, R4, #-7         ; R4 = n - 15
    BRn g6_red_case0
    ADD R7, R4, #-8
    ADD R7, R7, #-7         ; R7 = n - 30
    BRn g6_red_case1
    ; Caso 2: 30 <= n <= 44, m = R7 (0..14)
    ADD R7, R7, #0
    BRp g6_red_c2_nz
    SHR R4, R1, #14
    AND R4, R4, #1          ; round_bit = bit 14 de V1
    ADD R0, R2, #0
    AND R1, R1, #0
    AND R2, R2, #0
    AND R3, R3, #0
    BRnzp g6_red_shift
g6_red_c2_nz:
    ADD R0, R2, #0          ; V_lo = V2
    AND R1, R1, #0          ; V_mid = 0
    ADD R2, R7, #0          ; m = R7
    AND R3, R3, #0          ; V_hi = 0
    BRnzp g6_red_rbit_cur
g6_red_case1:
    ; Caso 1: 15 <= n < 30, m = R4 (0..14)
    ADD R4, R4, #0
    BRp g6_red_c1_nz
    SHR R4, R0, #14
    AND R4, R4, #1          ; round_bit = bit 14 de V0
    ADD R0, R1, #0          ; V_lo = V1
    ADD R1, R2, #0          ; V_mid = V2
    AND R2, R2, #0          ; m = 0
    AND R3, R3, #0          ; V_hi = 0
    BRnzp g6_red_shift
g6_red_c1_nz:
    ADD R0, R1, #0          ; V_lo = V1
    ADD R1, R2, #0          ; V_mid = V2
    ADD R2, R4, #0          ; m = R4
    AND R3, R3, #0          ; V_hi = 0
    BRnzp g6_red_rbit_cur
g6_red_case0:
    ; Caso 0: 1 <= n < 15, m = R3 (1..14)
    ADD R4, R3, #0          ; m
    ADD R3, R2, #0          ; V_hi = V2
    ADD R2, R4, #0          ; m
g6_red_rbit_cur:
    ; round_bit = V_lo & POW2[m - 1] en R4
    ADD R4, R2, #-1
    SHL R4, R4, #1
    LEA R7, G6_POW2
    ADD R7, R7, R4
    LDW R4, R7, #0
    AND R4, R0, R4
g6_red_shift:
    ; R2 = m (0..14), R0 = V_lo, R1 = V_mid, R3 = V_hi, R4 = round_bit
    LEA R7, G6_SHIFT_TAB
    SHL R2, R2, #1
    ADD R7, R7, R2
    LDW R7, R7, #0
    JMP R7
G6_SHIFT_TAB:
    .FILL g6_sh_0
    .FILL g6_sh_1
    .FILL g6_sh_2
    .FILL g6_sh_3
    .FILL g6_sh_4
    .FILL g6_sh_5
    .FILL g6_sh_6
    .FILL g6_sh_7
    .FILL g6_sh_8
    .FILL g6_sh_9
    .FILL g6_sh_10
    .FILL g6_sh_11
    .FILL g6_sh_12
    .FILL g6_sh_13
    .FILL g6_sh_14
g6_sh_0:
    ADD R2, R3, #0
    BRnzp g6_red_mask
g6_sh_1:
    SHR R0, R0, #1
    SHL R7, R1, #14
    OR  R0, R0, R7
    SHR R1, R1, #1
    SHL R7, R3, #14
    OR  R1, R1, R7
    SHR R2, R3, #1
    BRnzp g6_red_mask
g6_sh_2:
    SHR R0, R0, #2
    SHL R7, R1, #13
    OR  R0, R0, R7
    SHR R1, R1, #2
    SHL R7, R3, #13
    OR  R1, R1, R7
    SHR R2, R3, #2
    BRnzp g6_red_mask
g6_sh_3:
    SHR R0, R0, #3
    SHL R7, R1, #12
    OR  R0, R0, R7
    SHR R1, R1, #3
    SHL R7, R3, #12
    OR  R1, R1, R7
    SHR R2, R3, #3
    BRnzp g6_red_mask
g6_sh_4:
    SHR R0, R0, #4
    SHL R7, R1, #11
    OR  R0, R0, R7
    SHR R1, R1, #4
    SHL R7, R3, #11
    OR  R1, R1, R7
    SHR R2, R3, #4
    BRnzp g6_red_mask
g6_sh_5:
    SHR R0, R0, #5
    SHL R7, R1, #10
    OR  R0, R0, R7
    SHR R1, R1, #5
    SHL R7, R3, #10
    OR  R1, R1, R7
    SHR R2, R3, #5
    BRnzp g6_red_mask
g6_sh_6:
    SHR R0, R0, #6
    SHL R7, R1, #9
    OR  R0, R0, R7
    SHR R1, R1, #6
    SHL R7, R3, #9
    OR  R1, R1, R7
    SHR R2, R3, #6
    BRnzp g6_red_mask
g6_sh_7:
    SHR R0, R0, #7
    SHL R7, R1, #8
    OR  R0, R0, R7
    SHR R1, R1, #7
    SHL R7, R3, #8
    OR  R1, R1, R7
    SHR R2, R3, #7
    BRnzp g6_red_mask
g6_sh_8:
    SHR R0, R0, #8
    SHL R7, R1, #7
    OR  R0, R0, R7
    SHR R1, R1, #8
    SHL R7, R3, #7
    OR  R1, R1, R7
    SHR R2, R3, #8
    BRnzp g6_red_mask
g6_sh_9:
    SHR R0, R0, #9
    SHL R7, R1, #6
    OR  R0, R0, R7
    SHR R1, R1, #9
    SHL R7, R3, #6
    OR  R1, R1, R7
    SHR R2, R3, #9
    BRnzp g6_red_mask
g6_sh_10:
    SHR R0, R0, #10
    SHL R7, R1, #5
    OR  R0, R0, R7
    SHR R1, R1, #10
    SHL R7, R3, #5
    OR  R1, R1, R7
    SHR R2, R3, #10
    BRnzp g6_red_mask
g6_sh_11:
    SHR R0, R0, #11
    SHL R7, R1, #4
    OR  R0, R0, R7
    SHR R1, R1, #11
    SHL R7, R3, #4
    OR  R1, R1, R7
    SHR R2, R3, #11
    BRnzp g6_red_mask
g6_sh_12:
    SHR R0, R0, #12
    SHL R7, R1, #3
    OR  R0, R0, R7
    SHR R1, R1, #12
    SHL R7, R3, #3
    OR  R1, R1, R7
    SHR R2, R3, #12
    BRnzp g6_red_mask
g6_sh_13:
    SHR R0, R0, #13
    SHL R7, R1, #2
    OR  R0, R0, R7
    SHR R1, R1, #13
    SHL R7, R3, #2
    OR  R1, R1, R7
    SHR R2, R3, #13
    BRnzp g6_red_mask
g6_sh_14:
    SHR R0, R0, #14
    SHL R7, R1, #1
    OR  R0, R0, R7
    SHR R1, R1, #14
    SHL R7, R3, #1
    OR  R1, R1, R7
    SHR R2, R3, #14
g6_red_mask:
    LEA R7, G6_MASK15_3
    LDW R7, R7, #0
    AND R0, R0, R7
    AND R1, R1, R7
    ; Aplicar redondeo si round_bit != 0
    ADD R4, R4, #0
    BRz g6_red_retorno
    ADD R0, R0, #1
    BRzp g6_red_retorno
    AND R0, R0, R7
    ADD R1, R1, #1
    BRzp g6_red_retorno
    AND R1, R1, R7
    ADD R2, R2, #1
g6_red_retorno:
    LDW R7, R6, #0
    ADD R6, R6, #2
    JMP R7
G6_MASK15_3:    .FILL x7FFF

; TRABAJO+1..15 (15 palabras): TRABAJO+1..8 antes de G6_TRABAJO_BASE (-16..-2),
; TRABAJO+9 en G6_TRABAJO_BASE (0), TRABAJO+10..15 despues (+2..+12).
    .BLKW #8
G6_TRABAJO_BASE:
    .BLKW #7

; Misma tabla del C. Cada constante se guarda como [bajo15, medio15].
; Las filas se guardan contiguas y el seleccionador empieza en d=16.
; j = 1
G6_TABLA_BASE:
          .FILL x0000 ; d=0, bajo
          .FILL x0000 ; medio
          .FILL x4618 ; d=1, bajo
          .FILL x07C2 ; medio
          .FILL x41DC ; d=2, bajo
          .FILL x0F13 ; medio
          .FILL x1838 ; d=3, bajo
          .FILL x15FF ; medio
          .FILL x7BE4 ; d=4, bajo
          .FILL x1C8F ; medio
          .FILL x5CAC ; d=5, bajo
          .FILL x22CE ; medio
          .FILL x0BC2 ; d=6, bajo
          .FILL x28C3 ; medio
          .FILL x57F7 ; d=7, bajo
          .FILL x2E73 ; medio
          .FILL x23ED ; d=8, bajo
          .FILL x33E6 ; medio
          .FILL x77C8 ; d=9, bajo
          .FILL x391F ; medio
          .FILL x0F60 ; d=10, bajo
          .FILL x3E25 ; medio
          .FILL x65C8 ; d=11, bajo
          .FILL x42F9 ; medio
          .FILL x3EBD ; d=12, bajo
          .FILL x47A1 ; medio
          .FILL x2E67 ; d=13, bajo
          .FILL x4C1F ; medio
          .FILL x1FD1 ; d=14, bajo
          .FILL x5076 ; medio
          .FILL x5A4D ; d=15, bajo
          .FILL x54A8 ; medio
G6_TABLA_D16:
          .FILL x05FE ; d=16, bajo
          .FILL x58B9 ; medio
; j = 2
          .FILL x0000 ; d=0, bajo
          .FILL x0000 ; medio
          .FILL x6015 ; d=1, bajo
          .FILL x007F ; medio
          .FILL x00AA ; d=2, bajo
          .FILL x00FF ; medio
          .FILL x623B ; d=3, bajo
          .FILL x017D ; medio
          .FILL x0546 ; d=4, bajo
          .FILL x01FC ; medio
          .FILL x6A44 ; d=5, bajo
          .FILL x0279 ; medio
          .FILL x11B0 ; d=6, bajo
          .FILL x02F7 ; medio
          .FILL x7C02 ; d=7, bajo
          .FILL x0373 ; medio
          .FILL x29B1 ; d=8, bajo
          .FILL x03F0 ; medio
          .FILL x1B31 ; d=9, bajo
          .FILL x046C ; medio
          .FILL x50F7 ; d=10, bajo
          .FILL x04E7 ; medio
          .FILL x4B76 ; d=11, bajo
          .FILL x0562 ; medio
          .FILL x0B1F ; d=12, bajo
          .FILL x05DD ; medio
          .FILL x1062 ; d=13, bajo
          .FILL x0657 ; medio
          .FILL x5BAE ; d=14, bajo
          .FILL x06D0 ; medio
          .FILL x6D71 ; d=15, bajo
          .FILL x0749 ; medio
          .FILL x4618 ; d=16, bajo
          .FILL x07C2 ; medio
; j = 3
          .FILL x0000 ; d=0, bajo
          .FILL x0000 ; medio
          .FILL x7FE0 ; d=1, bajo
          .FILL x0007 ; medio
          .FILL x7F80 ; d=2, bajo
          .FILL x000F ; medio
          .FILL x7EE0 ; d=3, bajo
          .FILL x0017 ; medio
          .FILL x7E00 ; d=4, bajo
          .FILL x001F ; medio
          .FILL x7CE1 ; d=5, bajo
          .FILL x0027 ; medio
          .FILL x7B81 ; d=6, bajo
          .FILL x002F ; medio
          .FILL x79E2 ; d=7, bajo
          .FILL x0037 ; medio
          .FILL x7803 ; d=8, bajo
          .FILL x003F ; medio
          .FILL x75E4 ; d=9, bajo
          .FILL x0047 ; medio
          .FILL x7385 ; d=10, bajo
          .FILL x004F ; medio
          .FILL x70E7 ; d=11, bajo
          .FILL x0057 ; medio
          .FILL x6E09 ; d=12, bajo
          .FILL x005F ; medio
          .FILL x6AEB ; d=13, bajo
          .FILL x0067 ; medio
          .FILL x678E ; d=14, bajo
          .FILL x006F ; medio
          .FILL x63F2 ; d=15, bajo
          .FILL x0077 ; medio
          .FILL x6015 ; d=16, bajo
          .FILL x007F ; medio
; j = 4
          .FILL x0000 ; d=0, bajo
          .FILL x0000 ; medio
          .FILL x4000 ; d=1, bajo
          .FILL x0000 ; medio
          .FILL x0000 ; d=2, bajo
          .FILL x0001 ; medio
          .FILL x3FFF ; d=3, bajo
          .FILL x0001 ; medio
          .FILL x7FFE ; d=4, bajo
          .FILL x0001 ; medio
          .FILL x3FFD ; d=5, bajo
          .FILL x0002 ; medio
          .FILL x7FFC ; d=6, bajo
          .FILL x0002 ; medio
          .FILL x3FFA ; d=7, bajo
          .FILL x0003 ; medio
          .FILL x7FF8 ; d=8, bajo
          .FILL x0003 ; medio
          .FILL x3FF6 ; d=9, bajo
          .FILL x0004 ; medio
          .FILL x7FF4 ; d=10, bajo
          .FILL x0004 ; medio
          .FILL x3FF1 ; d=11, bajo
          .FILL x0005 ; medio
          .FILL x7FEE ; d=12, bajo
          .FILL x0005 ; medio
          .FILL x3FEB ; d=13, bajo
          .FILL x0006 ; medio
          .FILL x7FE8 ; d=14, bajo
          .FILL x0006 ; medio
          .FILL x3FE4 ; d=15, bajo
          .FILL x0007 ; medio
          .FILL x7FE0 ; d=16, bajo
          .FILL x0007 ; medio
; j = 5
          .FILL x0000 ; d=0, bajo
          .FILL x0000 ; medio
          .FILL x0400 ; d=1, bajo
          .FILL x0000 ; medio
          .FILL x0800 ; d=2, bajo
          .FILL x0000 ; medio
          .FILL x0C00 ; d=3, bajo
          .FILL x0000 ; medio
          .FILL x1000 ; d=4, bajo
          .FILL x0000 ; medio
          .FILL x1400 ; d=5, bajo
          .FILL x0000 ; medio
          .FILL x1800 ; d=6, bajo
          .FILL x0000 ; medio
          .FILL x1C00 ; d=7, bajo
          .FILL x0000 ; medio
          .FILL x2000 ; d=8, bajo
          .FILL x0000 ; medio
          .FILL x2400 ; d=9, bajo
          .FILL x0000 ; medio
          .FILL x2800 ; d=10, bajo
          .FILL x0000 ; medio
          .FILL x2C00 ; d=11, bajo
          .FILL x0000 ; medio
          .FILL x3000 ; d=12, bajo
          .FILL x0000 ; medio
          .FILL x3400 ; d=13, bajo
          .FILL x0000 ; medio
          .FILL x3800 ; d=14, bajo
          .FILL x0000 ; medio
          .FILL x3C00 ; d=15, bajo
          .FILL x0000 ; medio
          .FILL x4000 ; d=16, bajo
          .FILL x0000 ; medio
; j = 6
          .FILL x0000 ; d=0, bajo
          .FILL x0000 ; medio
          .FILL x0040 ; d=1, bajo
          .FILL x0000 ; medio
          .FILL x0080 ; d=2, bajo
          .FILL x0000 ; medio
          .FILL x00C0 ; d=3, bajo
          .FILL x0000 ; medio
          .FILL x0100 ; d=4, bajo
          .FILL x0000 ; medio
          .FILL x0140 ; d=5, bajo
          .FILL x0000 ; medio
          .FILL x0180 ; d=6, bajo
          .FILL x0000 ; medio
          .FILL x01C0 ; d=7, bajo
          .FILL x0000 ; medio
          .FILL x0200 ; d=8, bajo
          .FILL x0000 ; medio
          .FILL x0240 ; d=9, bajo
          .FILL x0000 ; medio
          .FILL x0280 ; d=10, bajo
          .FILL x0000 ; medio
          .FILL x02C0 ; d=11, bajo
          .FILL x0000 ; medio
          .FILL x0300 ; d=12, bajo
          .FILL x0000 ; medio
          .FILL x0340 ; d=13, bajo
          .FILL x0000 ; medio
          .FILL x0380 ; d=14, bajo
          .FILL x0000 ; medio
          .FILL x03C0 ; d=15, bajo
          .FILL x0000 ; medio
          .FILL x0400 ; d=16, bajo
          .FILL x0000 ; medio
