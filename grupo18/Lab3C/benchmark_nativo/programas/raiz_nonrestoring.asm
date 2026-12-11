; =============================================================================
; Raíz cuadrada non-restoring, Q7.8 -> Q6.9 redondeada al más cercano - ISA nativa Lab3C.
; Benchmark comparativo, E6. Especificación: SQRT_NR de g23_modulo_sqrt_nr.asm.
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/raiz_nonrestoring.py le
; antepone el driver y agrega .END, en memoria.
;
; Contrato (el mismo que programas/lc3/raiz_nonrestoring.asm):
;   Entrada:  R0 = x en Q7.8
;   Salida:   x en 0..x7FFF -> R0 = nint(sqrt(1024 * x)) en Q6.9 (error < 0,5 LSB)
;             x < 0         -> R0 = x8000, sin tocar la pila
;   Preserva: R1-R4 (se apilan: 8 bytes en [R6-8, R6-1], solo si x >= 0)
;   R5, R7:   no se modifican.  R6: vuelve con el mismo valor.
;   Banderas NZP al volver: no forman parte del contrato.
;   Entrada por JSR/JSRR a SQRT_NR; vuelve con JMP R7.
;
; Algoritmo y transformaciones D2: los mismos que la versión LC-3 (ver su encabezado).
; Diferencias de EXPRESIÓN, no de algoritmo:
;   - Bajar el par de bits: SHR R4,R0,#14 (los 2 bits altos de x, desplazamiento LÓGICO:
;     SAR replicaría el bit 15), SHL R0,R0,#2, SHL R2,R2,#2 y OR R2,R2,R4: 4 instrucciones
;     sin ramas. El OR queda último, así que sus banderas son las del nuevo R y no hace
;     falta probar R antes de decidir. SHL de un R negativo da 4R mod 2^16, igual que
;     doblar dos veces.
;   - Redondeo con CMP R2, R3 (R > Q). CMP compara con signo, y aquí es exacto: R y Q son
;     valores con signo acotados (|R| <= 11585, 0 <= Q <= 5793), nunca magnitudes sin
;     signo. CMP no se usa para nada más.
;   - Pila en bytes (STW/LDW con offsets 0, 2, 4, 6). ADD R6,#-8 entra en el inmediato de
;     4 bits; +8 no, así que se restaura con ADD #7 y ADD #1.
;   - Contador 13 = ADD #7 + ADD #6 (el inmediato llega a 7).
;   - x8000 se arma en el registro (AND, ADD #1, SHL #15): no hay LD relativo al PC.
;
; Bloques: los mismos que en LC-3 (SQ_ENT, SQ_P, SQ_INI, SQ_LAZO, SQ_CORR, SQ_RED, SQ_E,
;   SQ_NEG); SQ_PASO marca el punto justo después de bajar el par.
;
; Registros: R0 = x / resultado, R1 = contador, R2 = R, R3 = Q, R4 = temporal.
; =============================================================================
SQRT_NR:
    ADD R0, R0, #0
    BRn SQ_NEG              ; x < 0: error, sin tocar la pila
SQ_P:
    ADD R6, R6, #-8         ; apilar R1-R4
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
SQ_INI:
    AND R1, R1, #0
    ADD R1, R1, #7
    ADD R1, R1, #6          ; 13 vueltas
    AND R2, R2, #0          ; R = 0
    AND R3, R3, #0          ; Q = 0
SQ_LAZO:
    ADD R3, R3, R3          ; Q' = 2Q (doblado adelantado)
    SHR R4, R0, #14         ; par de bits más significativo de x
    SHL R0, R0, #2
    SHL R2, R2, #2
    OR R2, R2, R4           ; R = 4R + par; N = signo de R
SQ_PASO:
    BRn SQ_SUMA
    ADD R4, R3, R3          ; 4Q = Q' + Q'
    NOT R4, R4              ; -(4Q + 1)
    ADD R2, R2, R4          ; R = R - (4Q + 1); N = signo del nuevo R
    BRnzp SQ_BIT
SQ_SUMA:
    ADD R4, R3, R3          ; 4Q
    ADD R4, R4, #3
    ADD R2, R2, R4          ; R = R + (4Q + 3); N = signo del nuevo R
SQ_BIT:
    BRn SQ_SIG
    ADD R3, R3, #1          ; Q = 2Q + 1
SQ_SIG:
    ADD R1, R1, #-1
    BRp SQ_LAZO
SQ_CORR:
    ADD R2, R2, #0
    BRzp SQ_RED
    ADD R4, R3, R3
    ADD R4, R4, #1
    ADD R2, R2, R4          ; R = R + 2Q + 1
SQ_RED:
    CMP R2, R3              ; R > Q (con signo; ver cotas arriba)
    BRnz SQ_R0
    ADD R3, R3, #1          ; redondear hacia arriba
SQ_R0:
    ADD R0, R3, #0          ; resultado en Q6.9
SQ_E:
    LDW R1, R6, #0          ; desapilar
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    ADD R6, R6, #7
    ADD R6, R6, #1          ; R6 vuelve a su valor de entrada
SQ_RET:
    JMP R7
SQ_NEG:
    AND R0, R0, #0
    ADD R0, R0, #1
    SHL R0, R0, #15         ; R0 = x8000
SQ_NEG_RET:
    JMP R7
