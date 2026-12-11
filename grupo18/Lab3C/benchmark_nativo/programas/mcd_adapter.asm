; =============================================================================
; MCD_G7 - ISA nativa Lab3C. Benchmark nativo, N9.3 (operación 21 del recorrido).
; Adaptador con el contrato de MCD de lib/g7_mcd.asm (benchmark original, que no se
; modifica). El cálculo lo hace MCD de E2 (benchmark_comparativo/programas/nativo/
; mcd_resta.asm, sin modificar): Euclides por restas, como el original.
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Importa MCD (E2) y exporta
; MCD_G7 (nombre global distinto del de E2).
;
; Contrato (el de MCD de g7):
;   Entrada:  R0 = a, R1 = b (enteros con signo Q15.0, rango válido [-32767, 32767];
;             -32768 está fuera de dominio y no se valida).
;   Salida:   R0 = MCD(|a|, |b|), exacto; MCD(0, b) = |b|, MCD(a, 0) = |a|, MCD(0, 0) = 0.
;   Preserva: R1-R3 (el original los guarda); R4, R5, R6 y R7 no cambian.
; Diferencia con E2: E2 destruye R1 (y no usa R2-R7). El adaptador guarda R1 y lo restaura;
; R2 y R3 ya los preserva E2. R7 se guarda porque la llamada a E2 lo escribe.
;
; Marco de 4 bytes en la pila: [R6+0] R1, [R6+2] R7. Precondición: R6 válido, con 4 bytes
; libres debajo (E2 no usa la pila). Llamada indirecta LEA + LDW + JSRR (E2 está en otro
; módulo; JSRR lee el destino antes de escribir R7).
; =============================================================================
.EXTERNAL MCD

MCD_G7:
    ADD R6, R6, #-4
    STW R1, R6, #0
    STW R7, R6, #2
    LEA R7, mcd_p_e2
    LDW R7, R7, #0
    JSRR R7                 ; R0 = MCD(|a|, |b|); R1 destruido por E2
    LDW R1, R6, #0
    LDW R7, R6, #2
    ADD R6, R6, #4
    JMP R7

mcd_p_e2:
    .FILL MCD
