; =============================================================================
; SQRT_NR_DQ16 (Op 9) - Raíz cuadrada Newton-Raphson recíproco en Q15.16
; Traducción a la ISA nativa Lab3C de:
;   - benchmark_actual/lib/g9_sqrt_nr_dq16.asm (SQRT_NR_DQ16)
;   - benchmark_actual/lib/g9_sqrt_nr_q8.asm   (SQRT_NR_Q8, SQ9_MULQ)
;   - benchmark_actual/lib/g9_sq9_math_helpers.asm (SQ9_ROTL32, SQ9_DQ16_TO_Q8, SQ9_Q8_TO_DQ16)
;
; Contrato:
;   Entrada: R0 = palabra entera, R1 = palabra fraccionaria (Q15.16, signo 32 bits)
;   Salida:  R0 = palabra entera, R1 = palabra fraccionaria de sqrt(x) (Q15.16)
;            0 si x <= 0
;   Conserva: R2-R7 (usa pila R6 para guardar registros y la deja intacta).
;   No reentrante: utiliza variables estáticas internas en SQRT_NR_Q8.
; =============================================================================

SQRT_NR_DQ16:
    ADD R6, R6, #-8
    ADD R6, R6, #-2
    STW R2, R6, #0
    STW R3, R6, #2
    STW R4, R6, #4
    STW R5, R6, #6
    STW R7, R6, #8

    ; Evitar negativos: el menú muestra Invalid Argument.
    ADD R0, R0, #0
    BRn SQW_ZERO
    BRp SQW_PREPARE
    ADD R1, R1, #0
    BRz SQW_ZERO            ; sqrt(0) = 0

SQW_PREPARE:
    AND R4, R4, #0          ; k = 0

; Si el entero es >16, o es 16 con fracción no nula, dividir por 4 (SHR32 #2).
; Si el entero es <4, multiplicar por 4 (SHL32 #2).
; De otro modo, el número ya está normalizado (4 <= x <= 16).
SQW_NORM:
    ADD R2, R0, #-8
    ADD R2, R2, #-8         ; R2 = R0 - 16
    BRp SQW_DIV4
    BRn SQW_CHECK_LOW
    ADD R1, R1, #0
    BRnp SQW_DIV4
    BR SQW_NORMALIZED
SQW_CHECK_LOW:
    ADD R2, R0, #-4
    BRn SQW_MUL4
    BR SQW_NORMALIZED

SQW_DIV4:
    SHR R1, R1, #2
    SHL R2, R0, #14
    OR R1, R1, R2
    SHR R0, R0, #2
    ADD R4, R4, #1
    BR SQW_NORM

SQW_MUL4:
    SHL R0, R0, #2
    SHR R2, R1, #14
    OR R0, R0, R2
    SHL R1, R1, #2
    ADD R4, R4, #-1
    BR SQW_NORM

SQW_NORMALIZED:
    ; Q15.16 (R0:R1) -> Q7.8 redondeado en R5 (x)
    SHL R0, R0, #8
    SHR R2, R1, #8
    OR R5, R0, R2
    SHL R2, R1, #8          ; bit 7 original de R1 pasa al signo
    BRzp SQW_CIN_OK
    ADD R5, R5, #1
SQW_CIN_OK:
    ; Núcleo Newton-Raphson recíproco en Q7.8 (4 <= x <= 16, x0400..x1000)
    ; R5 = x, R2 = y (semilla 64), R3 = iteraciones (6), R7 = 768 (3.0 en Q7.8)
    AND R2, R2, #0
    ADD R2, R2, #1
    SHL R2, R2, #6          ; y = 64
    AND R3, R3, #0
    ADD R3, R3, #6          ; 6 iteraciones
    LEA R7, SQ9_THREE
    LDW R7, R7, #0

SQ9_ITER:
    ; y2 = floor(y * y / 256) (y <= 128 -> y*y <= 16384)
    MUL R0, R2, R2
    SHR R0, R0, #8
    ; xy2 = floor(x * y2 / 256)
    MUL R1, R5, R0
    MULHU R0, R5, R0
    SHR R1, R1, #8
    SHL R0, R0, #8
    OR R0, R0, R1
    ; factor = 768 - xy2
    SUB R0, R7, R0
    ; floor(factor * y / 256)
    MUL R1, R0, R2
    MULHU R0, R0, R2
    SHR R1, R1, #8
    SHL R0, R0, #8
    OR R0, R0, R1
    ; y = floor(R0 / 2)
    SHR R2, R0, #1
    ADD R3, R3, #-1
    BRp SQ9_ITER

    ; sqrt(x) ~= floor(x * y / 256) en Q7.8
    MUL R1, R5, R2
    MULHU R0, R5, R2
    SHR R1, R1, #8
    SHL R0, R0, #8
    OR R0, R0, R1

    ; Q7.8 (R0 >= 0) -> Q15.16 (R0:R1)
    SHL R1, R0, #8
    SHR R0, R0, #8

    ADD R4, R4, #0
    BRz SQW_DONE
    BRn SQW_SCALE_DOWN

SQW_SCALE_UP:
    SHL R0, R0, #1
    SHR R2, R1, #15
    OR R0, R0, R2
    SHL R1, R1, #1
    ADD R4, R4, #-1
    BRp SQW_SCALE_UP
    BR SQW_DONE

SQW_SCALE_DOWN:
    SHR R1, R1, #1
    SHL R2, R0, #15
    OR R1, R1, R2
    SHR R0, R0, #1
    ADD R4, R4, #1
    BRn SQW_SCALE_DOWN
    BR SQW_DONE

SQW_ZERO:
    AND R0, R0, #0
    AND R1, R1, #0

SQW_DONE:
    LDW R2, R6, #0
    LDW R3, R6, #2
    LDW R4, R6, #4
    LDW R5, R6, #6
    LDW R7, R6, #8
    ADD R6, R6, #7
    ADD R6, R6, #3
    JMP R7

SQ9_THREE:      .FILL #768
