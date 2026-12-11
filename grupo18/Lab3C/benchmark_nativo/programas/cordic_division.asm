; =============================================================================
; CORDIC_DIV - ISA nativa Lab3C. Benchmark nativo, operación 18 del recorrido.
; Traducción fiel de CORDIC_DIV de lib/g1_cordic_division.asm
; (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Exporta CORDIC_DIV.
;
; Contrato (el del original):
;   Entrada:  R0 = y0 (dividendo, Q15 con signo),
;             R1 = x0 (divisor, Q15 con signo, con x0 > 0 y |y0| < x0).
;   Salida:   R0 = y0 / x0 en Q15, rango [-1, 1).
;   Preserva: R1-R5 y R6 (pila), R7 vuelve por JMP R7.
;
; Reglas de traducción:
;   - Registros R2, R3, R4 guardados en la pila (R6, marco de 6 bytes).
;   - Inmediato #15 de ADD dividido en #7 + #7 + #1 (imm4 con signo: -8..7).
;   - RET -> JMP R7.
; =============================================================================

CORDIC_DIV:
    ADD R6, R6, #-6         ; marco (6 bytes): R2 #0, R3 #2, R4 #4
    STW R2, R6, #0
    STW R3, R6, #2
    STW R4, R6, #4

    ADD R2, R0, #0          ; R2 = P = y0
    AND R0, R0, #0          ; R0 = Z = 0, el resultado
    NOT R3, R1              ; R3 = -x0
    ADD R3, R3, #1

    ; Iteración 0
    ADD R2, R2, #0          ; actualizar CC con signo de y0 (P)
    BRp cd_ini_neg
    ADD R2, R2, R1          ; y <= 0 : d = +1 -> P = P + x
    ADD R0, R0, #-1         ; z = -d = -1
    BRnzp cd_ini_loop
cd_ini_neg:
    ADD R2, R2, R3          ; y > 0 : d = -1 -> P = P - x
    ADD R0, R0, #1          ; z = -d = +1

    ; Iteraciones 1 a 15
cd_ini_loop:
    AND R4, R4, #0          ; R4 = 15 (imm4 máx. 7)
    ADD R4, R4, #7
    ADD R4, R4, #7
    ADD R4, R4, #1
cd_loop:
    ADD R2, R2, #0          ; actualizar CC con signo de P
    BRp cd_ppos
    ADD R2, R2, R2          ; P <= 0 : d = +1
    ADD R2, R2, R1          ; P = 2P + x
    ADD R0, R0, R0
    ADD R0, R0, #-1         ; z = 2z - 1
    BRnzp cd_goon
cd_ppos:
    ADD R2, R2, R2          ; P > 0 : d = -1
    ADD R2, R2, R3          ; P = 2P - x
    ADD R0, R0, R0
    ADD R0, R0, #1          ; z = 2z + 1
cd_goon:
    ADD R4, R4, #-1
    BRp cd_loop

    LDW R2, R6, #0
    LDW R3, R6, #2
    LDW R4, R6, #4
    ADD R6, R6, #6
    JMP R7
