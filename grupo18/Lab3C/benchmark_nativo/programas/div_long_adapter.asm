; =============================================================================
; DIV_LONG - ISA nativa Lab3C. Benchmark nativo, N9.2 (operación 16 del recorrido).
; Adaptador equivalente al DIV_LONG de lib/g10_division_larga.asm (benchmark original, que
; no se modifica). La división la hace DIVIDIR de E5
; (benchmark_comparativo/programas/nativo/division_restoring.asm, sin modificar), que
; implementa el DIVIDIR de g10 con el mismo contrato.
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Importa DIVIDIR.
;
; Contrato (el de DIV_LONG de g10):
;   Entrada:  R0 = a (Q7.8), R1 = b (Q7.8).
;   Salida:   R0 = a/b en Q7.8 (DIVIDIR con s = 8 + 8 - 8 = 8): truncado hacia cero;
;             b = 0 -> 0; saturado a x7FFF / x8000 si no entra.
;   Preserva: R1-R7 (R2 y R7 los guarda DIV_LONG; R1, R3, R4 y R5 los preserva DIVIDIR).
;   Estado:   el de DIVIDIR (palabra DIV_ESTADO de E5; en g10 es ESTADO).
;
; Traducción del original (mismas instrucciones, en el mismo orden):
;   ST R2 / ST R7 a GUARDADO_DL_* -> marco de 4 bytes en la pila (al entrar no hay registro
;     libre para una base estática). Precondición: R6 válido, con 4 bytes libres debajo más
;     los 10 que usa DIVIDIR.
;   ADD R2, R2, #8 -> ADD #7 + ADD #1 (inmediato de 4 bits).
;   JSR DIVIDIR -> LEA R7 + LDW R7 + JSRR R7 (DIVIDIR está en otro módulo; JSRR lee el
;     destino antes de escribir R7).
;   LD R2 / LD R7 -> LDW desde el marco.  RET -> JMP R7.
; =============================================================================
.EXTERNAL DIVIDIR

DIV_LONG:
    ADD R6, R6, #-4         ; marco: [R6+0] R2, [R6+2] R7
    STW R2, R6, #0
    STW R7, R6, #2
    AND R2, R2, #0
    ADD R2, R2, #7
    ADD R2, R2, #1          ; s = 8
    LEA R7, dl_p_dividir
    LDW R7, R7, #0
    JSRR R7                 ; R0 = a/b en Q7.8; R1..R5 vuelven intactos
    LDW R2, R6, #0
    LDW R7, R6, #2
    ADD R6, R6, #4
    JMP R7

dl_p_dividir:
    .FILL DIVIDIR
