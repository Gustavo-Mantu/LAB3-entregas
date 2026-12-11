; =============================================================================
; Raíz cuadrada non-restoring, Q7.8 -> Q6.9 redondeada al más cercano - LC-3 clásico.
; Benchmark comparativo, E6. Especificación: SQRT_NR de g23_modulo_sqrt_nr.asm (benchmark
; original; este archivo no lo copia: es una implementación propia con el mismo contrato,
; el mismo algoritmo y la misma estrategia; el original se mide aparte como referencia).
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/raiz_nonrestoring.py le
; antepone el driver y agrega .END, en memoria.
;
; Contrato (el mismo que programas/nativo/raiz_nonrestoring.asm):
;   Entrada:  R0 = x en Q7.8
;   Salida:   x en 0..x7FFF -> R0 = nint(sqrt(1024 * x)) = sqrt(x) en Q6.9, redondeada al
;             más cercano (error < 0,5 LSB = 0,0009765625; no hay empates)
;             x < 0         -> R0 = x8000, sin tocar la pila
;   Preserva: R1-R4 (se apilan: 4 palabras en [R6-4, R6-1], solo si x >= 0)
;   R5, R7:   no se modifican.  R6: vuelve con el mismo valor.
;   Banderas NZP al volver: no forman parte del contrato.
;   Entrada por JSR/JSRR a SQRT_NR; vuelve con RET.
;
; Algoritmo (dígito a dígito, non-restoring, 13 vueltas fijas):
;   R = 0 (resto parcial con signo), Q = 0 (raíz parcial)
;   13 veces: R = 4R + (siguiente par de bits de D = x << 10, del más significativo)
;             si R >= 0: R = R - (4Q + 1);  si no: R = R + (4Q + 3)
;             Q = 2Q + [R >= 0]
;   si R < 0: R = R + 2Q + 1        (corrección final: R = D - Q^2)
;   si R > Q: Q = Q + 1             (redondeo: sqrt(D) >= Q + 1/2  <=>  D - Q^2 > Q)
;
; Transformaciones autorizadas (D2), equivalentes al original vuelta por vuelta:
;   1. -(4Q + 1) = NOT(4Q) en complemento a 2 (NOT y = -y - 1).
;   2. Q se dobla al principio de la vuelta (Q' = 2Q); entonces 4Q = Q' + Q', y el bit
;      de Q se decide con las banderas del ADD que actualiza el resto.
;
; Cotas (comprobadas en un modelo Python sobre todo el dominio, no en el simulador):
;   |R| después de actualizarlo en cada vuelta <= 11585; el valor intermedio 4R + par,
;   antes de actualizar R, llega hasta 23172 en valor absoluto (11585 NO acota todos los
;   intermedios); 4Q <= 11584; Q final <= 5793 (x16A1). Como 23172 < 32768, ningún valor
;   sale del rango de 16 bits con signo: no hay desborde.
;
; Bloques (rangos contiguos que raiz_nonrestoring.py mide por separado):
;   SQ_ENT  [SQRT_NR, SQ_P)   prueba de negativo
;   SQ_P    [SQ_P, SQ_INI)    apilar R1-R4
;   SQ_INI  [SQ_INI, SQ_LAZO) contador, R, Q
;   SQ_LAZO [SQ_LAZO, SQ_CORR) 13 vueltas (SQ_PASO: justo después de bajar el par)
;   SQ_CORR [SQ_CORR, SQ_RED) corrección final del resto
;   SQ_RED  [SQ_RED, SQ_E)    redondeo y R0 = Q
;   SQ_E    [SQ_E, SQ_RET]    desapilar y RET
;   SQ_NEG  [SQ_NEG, SQ_NEG_RET]  x < 0: x8000 y RET
;
; Registros: R0 = x (se corre a la izquierda) / resultado, R1 = contador, R2 = R,
;   R3 = Q, R4 = temporal.
; =============================================================================
SQRT_NR
        ADD R0, R0, #0
        BRn SQ_NEG              ; x < 0: error, sin tocar la pila
SQ_P
        ADD R6, R6, #-4         ; apilar R1-R4
        STR R1, R6, #0
        STR R2, R6, #1
        STR R3, R6, #2
        STR R4, R6, #3
SQ_INI
        AND R1, R1, #0
        ADD R1, R1, #13         ; 13 vueltas
        AND R2, R2, #0          ; R = 0
        AND R3, R3, #0          ; Q = 0
SQ_LAZO
        ADD R3, R3, R3          ; Q' = 2Q (doblado adelantado)
        ADD R2, R2, R2          ; R = 2R
        ADD R0, R0, #0
        BRzp SQ_B1
        ADD R2, R2, #1          ; + bit 15 de x
SQ_B1
        ADD R0, R0, R0
        ADD R2, R2, R2          ; R = 2R
        ADD R0, R0, #0
        BRzp SQ_B2
        ADD R2, R2, #1          ; + bit 15 de x
SQ_B2
        ADD R0, R0, R0
SQ_PASO
        ADD R4, R3, R3          ; 4Q = Q' + Q'
        ADD R2, R2, #0
        BRn SQ_SUMA
        NOT R4, R4              ; -(4Q + 1)
        ADD R2, R2, R4          ; R = R - (4Q + 1); N = signo del nuevo R
        BRnzp SQ_BIT
SQ_SUMA
        ADD R4, R4, #3
        ADD R2, R2, R4          ; R = R + (4Q + 3); N = signo del nuevo R
SQ_BIT
        BRn SQ_SIG
        ADD R3, R3, #1          ; Q = 2Q + 1
SQ_SIG
        ADD R1, R1, #-1
        BRp SQ_LAZO
SQ_CORR
        ADD R2, R2, #0
        BRzp SQ_RED
        ADD R4, R3, R3
        ADD R4, R4, #1
        ADD R2, R2, R4          ; R = R + 2Q + 1
SQ_RED
        NOT R4, R3
        ADD R4, R4, #1          ; -Q
        ADD R4, R2, R4          ; R - Q
        BRnz SQ_R0
        ADD R3, R3, #1          ; R > Q: redondear hacia arriba
SQ_R0
        ADD R0, R3, #0          ; resultado en Q6.9
SQ_E
        LDR R1, R6, #0          ; desapilar en el mismo orden
        LDR R2, R6, #1
        LDR R3, R6, #2
        LDR R4, R6, #3
        ADD R6, R6, #4          ; R6 vuelve a su valor de entrada
SQ_RET
        RET
SQ_NEG
        LD R0, SQ_ERR           ; R0 = x8000
SQ_NEG_RET
        RET
SQ_ERR  .FILL x8000
