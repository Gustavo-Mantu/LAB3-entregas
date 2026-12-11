; =============================================================================
; SEN_CHEB_PADE - ISA nativa Lab3C. Benchmark nativo, N14 (operación 4 del recorrido).
; Traducción fiel de lib/g30_seno_cheb_pade.asm (benchmark original, que no se modifica):
; SEN_CHEB_PADE y sus subrutinas internas MULS15, MULU_Q14 y DIVF.
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Exporta SEN_CHEB_PADE.
;
; Contrato (el del original):
;   Entrada:  R0 = ángulo en Q3.12.   Salida: R0 = sen(x) en Q1.14,
;             sen(x) ~ x*(1 - A*u)/(1 + B*u), u = x^2/2, con x reducido a [0, pi/2].
;   Preserva R1-R5; R6 vuelve igual; retorno por R7. MULS15, MULU_Q14 y DIVF destruyen R1-R5
;   (guardados por SEN_CHEB_PADE) y vuelven con JMP R7.
;   Escribe solo sus estáticos SN_SIGN, SN_X, SN_U, SN_NUM, MU_SQ y MU_RND.
;   Banderas al volver: las de la carga de R7 (como el LD R7 final del original).
;   Las comparaciones son ADD + BR con desborde de 16 bits, como en el original (x = -32768
;   da |x| = x8000 y se reduce por desborde): no se usa CMP. Las multiplicaciones y la
;   división son las del original (desplazamiento y suma; restauradora): no se usan SHL, SHR
;   ni SAR.
;
; Reglas de traducción (las de E8/E10/N-F/N4/N12/N13):
;   - ST/LD de R1-R7 a SN_R1..SN_R7 -> marco de 12 bytes en la pila (R1-R5 y R7; R6 vuelve igual
;     al liberar el marco). ADD R6 #-12 / #12 no entran en imm4: dos ADD de 6 (+1 al entrar, +1
;     al salir). El marco se libera ANTES de cargar R7 (LDW R7, R6, #-2), para que esa carga
;     sea la última que fija N/Z/P. Precondición: R6 apunta a una pila válida con 12 bytes
;     libres (el original no usa la pila).
;   - LD Rx, VAR -> LEA Rx, VAR + LDW Rx, Rx, #0 (+1).  ST Rx, VAR -> LEA Rt, VAR +
;     STW Rx, Rt, #0 (+1), con Rt un registro muerto en ese punto: R1 en SEN_CHEB_PADE (lo
;     reescribe la instrucción siguiente) y R5 en MULS15/MULU_Q14 (se carga antes de usarse).
;     LEA no modifica N/Z/P; LDW sí, como el LD original.
;   - ADD R4, R4, #15 -> #7, #7, #1 (+2); ADD R0, R0, #14 -> #7, #7 (+1).  RET -> JMP R7.
;   - Datos reubicados por el alcance de LEA (-128..127 bytes), sin instrucciones nuevas: las
;     constantes de la reducción antes de la etiqueta de entrada (nunca se ejecutan); el resto
;     después del retorno de cada rutina, como en el original.
;   Costo: original + 2 (marco) + (LD/ST ejecutados fuera del guardado de registros)
;          + 2 por cada ADD #15 ejecutado + 1 por cada ADD #14 ejecutado.
; =============================================================================

; ---- constantes de la reducción: antes de la entrada (nunca se ejecutan), al alcance de LEA ----
SN_N2PI:
    .FILL #-25736 ; -2pi  (Q3.12)
SN_PI:
    .FILL #12868 ; pi    (Q3.12)
SN_NPI:
    .FILL #-12868
SN_NHALFPI:
    .FILL #-6434 ; -pi/2 (Q3.12)

SEN_CHEB_PADE:
    ADD  R6, R6, #-6 ; marco de 12 bytes: R1 #0, R2 #2, R3 #4, R4 #6, R5 #8, R7 #10
    ADD  R6, R6, #-6
    STW  R1, R6, #0 ; guardar los registros del llamador (ST R1..R7 a SN_R1..SN_R7 del original)
    STW  R2, R6, #2
    STW  R3, R6, #4
    STW  R4, R6, #6
    STW  R5, R6, #8
    STW  R7, R6, #10 ; (R7 se pisa en cada JSR interno)

        ; ---- 1) Reduccion de rango (Q3.12) a [0, pi/2] ---------------
    AND  R4, R4, #0 ; R4 = bandera de signo (1 = negativo)
    ADD  R0, R0, #0
    BRzp SN_P1
    NOT  R0, R0
    ADD  R0, R0, #1 ; R0 = |x|  (x = -8.0 da x8000 = 32768)
    ADD  R4, R4, #1
SN_P1:
    LEA  R1, SN_N2PI
    LDW  R1, R1, #0
    ADD  R2, R0, R1 ; |x| - 2pi  (siempre en [-25736, 7032])
    BRnz SN_P2 ; |x| <= 2pi: sin cambios
    ADD  R0, R2, #0 ; |x| -= 2pi         -> [0, 2pi]
SN_P2:
    LEA  R1, SN_NPI
    LDW  R1, R1, #0
    ADD  R2, R0, R1 ; |x| - pi
    BRnz SN_P3 ; |x| <= pi: ya esta en [0, pi]
    ADD  R0, R2, #0 ; |x| -= pi          -> [0, pi]
    NOT  R4, R4 ; sen(x) = -sen(x-pi): invertir signo
    AND  R4, R4, #1
SN_P3:
    LEA  R1, SN_NHALFPI
    LDW  R1, R1, #0
    ADD  R2, R0, R1 ; |x| - pi/2
    BRnz SN_P4
    NOT  R0, R0
    ADD  R0, R0, #1 ; -|x|
    LEA  R1, SN_PI
    LDW  R1, R1, #0
    ADD  R0, R0, R1 ; pi - |x|           -> [0, pi/2]
SN_P4:
    SHL  R0, R0, #2 ; Q3.12 -> Q1.14 (<< 2)
    BRz  SN_EXIT ; sen(0) = 0
    LEA  R1, SN_SIGN
    STW  R4, R1, #0
    LEA  R1, SN_X
    STW  R0, R1, #0

        ; ---- 2) Nucleo racional --------------------------------------
    ADD  R1, R0, #0
    JSR  MULS15 ; u = x*x/2   (redondeado)
    LEA  R1, SN_U
    STW  R0, R1, #0
    LEA  R1, SN_A
    LDW  R1, R1, #0
    JSR  MULU_Q14 ; A*u
    NOT  R0, R0
    ADD  R0, R0, #1
    LEA  R1, SN_ONE
    LDW  R1, R1, #0
    ADD  R0, R0, R1 ; num = 1 - A*u
    LEA  R1, SN_NUM
    STW  R0, R1, #0
    LEA  R0, SN_U
    LDW  R0, R0, #0
    LEA  R1, SN_B
    LDW  R1, R1, #0
    JSR  MULU_Q14 ; B*u
    LEA  R1, SN_ONE
    LDW  R1, R1, #0
    ADD  R1, R0, R1 ; den = 1 + B*u
    LEA  R0, SN_NUM
    LDW  R0, R0, #0
    JSR  DIVF ; ratio = num/den  (<= 1.0)
    ADD  R1, R0, #0
    LEA  R0, SN_X
    LDW  R0, R0, #0
    JSR  MULU_Q14 ; sen = x * ratio
    LEA  R1, SN_NEG_ONE ; saturar a 1.0
    LDW  R1, R1, #0
    ADD  R1, R0, R1
    BRnz SN_SGN
    LEA  R0, SN_ONE
    LDW  R0, R0, #0

        ; ---- 3) Signo ------------------------------------------------
SN_SGN:
    LEA  R1, SN_SIGN
    LDW  R1, R1, #0
    BRz  SN_EXIT
    NOT  R0, R0
    ADD  R0, R0, #1

        ; ---- 4) Restaurar los registros del llamador -----------------
SN_EXIT:
    LDW  R1, R6, #0 ; restaurar los registros del llamador
    LDW  R2, R6, #2
    LDW  R3, R6, #4
    LDW  R4, R6, #6
    LDW  R5, R6, #8
    ADD  R6, R6, #6 ; libera el marco (12 bytes) ANTES de cargar R7:
    ADD  R6, R6, #6
    LDW  R7, R6, #-2 ; dirección de retorno original; fija N/Z/P como el LD R7 del original
    JMP  R7

; ---- datos de SEN_CHEB_PADE (SN_R1..SN_R7 no hacen falta: el marco los reemplaza) ----
SN_SIGN:
    .BLKW #1
SN_X:
    .BLKW #1
SN_U:
    .BLKW #1
SN_NUM:
    .BLKW #1
SN_ONE:
    .FILL #16384 ; 1.0 (Q1.14)
SN_NEG_ONE:
    .FILL #-16384
SN_A:
    .FILL #3672 ; A = 0.2241
SN_B:
    .FILL #1814 ; B = 0.1107


; =====================================================================
; MULS15 : R0 = (R0*R1 + 2^14) >> 15   (0 <= R0,R1 <= 32767)
; MULU_Q14: R0 = (R0*R1 + 2^13) >> 14   (producto Q1.14 redondeado)
;
; Shift-and-add "de izquierda a derecha" (Horner): acc = 2*acc + bit*a.
; El multiplicando 'a' (R0) ocupa un solo limb de 15 bits; el acumulador
; de 32 bits son dos limbs de 15 bits: acc = hi*2^15 + lo, lo < 2^15
;   R0 = a (el mayor)     R1 = multiplicador (el menor, bit 14 -> bit 15)
;   R2 = acc_lo           R3 = acc_hi
;   R4 = contador         R5 = temporal
; Una suma de limbs nunca desborda 16 bits y el acarreo es el bit 15
; (la LC-3 no tiene flag de acarreo). El redondeo se suma al final.
; No usa R6 ni R7. Destruye R1-R5.
; =====================================================================
MULS15:
    MULHU R2, R0, R1
    MUL  R3, R0, R1
    SHL  R2, R2, #1
    SHR  R3, R3, #14
    ADD  R3, R3, #1
    SHR  R3, R3, #1
    ADD  R0, R2, R3
    JMP  R7

MULU_Q14:
    MULHU R2, R0, R1
    MUL  R3, R0, R1
    SHL  R2, R2, #2
    SHR  R3, R3, #13
    ADD  R3, R3, #1
    SHR  R3, R3, #1
    ADD  R0, R2, R3
    JMP  R7

; =====================================================================
; DIVF : R0 = R0 / R1 en Q1.14 (redondeado), con 0 < R0 <= R1 < 32768.
; Division restauradora de 14 pasos. Destruye R1-R4. No usa R6 ni R7.
; (r<<1 puede pasar de 15 bits, pero 2r-d queda en [-d, d): el signo
;  de esa resta en 16 bits es correcto.)
; =====================================================================
DIVF:
DV_NORM:
    ADD  R2, R1, R1 ; normalizar d a [16384, 32767]
    BRn  DV_NORM_OK
    ADD  R0, R0, R0
    ADD  R1, R1, R1
    BR   DV_NORM
DV_NORM_OK:
    SHR  R2, R1, #7
    ADD  R2, R2, #1 ; d_hi = (d >> 7) + 1
    SHL  R3, R0, #1
    DIVU R3, R3, R2 ; q0
    SHL  R0, R0, #8 ; (n << 8) & xFFFF
    MUL  R4, R3, R1
    SUB  R4, R0, R4 ; rem0
    SHR  R4, R4, #1
    DIVU R4, R4, R2 ; q1
    SHL  R3, R3, #6
    ADD  R3, R3, R4 ; q = (q0 << 6) + q1
    SHL  R0, R0, #6 ; (n << 14) & xFFFF
    MUL  R4, R3, R1
    SUB  R0, R0, R4 ; rem = (n << 14) - q*d (< 65536)
    DIVU R2, R0, R1 ; dq (0..2)
    ADD  R3, R3, R2
    MODU R0, R0, R1 ; rem final (< d)
    ADD  R1, R1, #1
    SHR  R1, R1, #1 ; (d + 1) >> 1
    SUB  R0, R0, R1
    BRn  DV_NR
    ADD  R3, R3, #1
DV_NR:
    ADD  R0, R3, #0
    JMP  R7

