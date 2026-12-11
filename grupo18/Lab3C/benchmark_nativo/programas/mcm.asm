; =============================================================================
; MCM - ISA nativa Lab3C. Benchmark nativo, N9.4 (operación 22 del recorrido).
; Traducción fiel de MCM de lib/g7_mcm.asm (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Exporta MCM.
;
; Contrato (el del original):
;   Entrada:  R0 = a, R1 = b (enteros con signo Q15.0, rango válido [-32767, 32767];
;             -32768 está fuera de dominio y no se valida).
;   Salida:   R0 = MCM(|a|, |b|), exacto, en [0, 32767]; a = 0 o b = 0 -> 0;
;             MCM real > 32767 -> x8000 (aviso de desborde).
;   Algoritmo: MCD por restas (Euclides), cociente Q = menor / MCD por restas y
;             MCM = Q * mayor por sumas, con corte temprano al desbordar.
;   Preserva: R1-R5 (el original los guarda en mcm_guardado_r1..r5). R6 y R7 no cambian
;             (no llama a nadie).
;
; Reglas de traducción (las de E8/E10/N-F/N4):
;   - ST/LD de R1-R5 a mcm_guardado_* -> marco de 10 bytes en la pila (al entrar no hay
;     registro libre ni ST relativo al PC). Precondición: R6 válido, con 10 bytes libres.
;   - LD R0, mcm_menor_valor -> LEA R0 + LDW R0, R0, #0.  RET -> JMP R7.
;   - El resto de las instrucciones es el mismo, en el mismo orden.
; =============================================================================

MCM:
    ADD R6, R6, #-8
    ADD R6, R6, #-2         ; marco: R1 #0, R2 #2, R3 #4, R4 #6, R5 #8
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
    STW R5, R6, #8

    ; Obtener |a| y |b| (actualizando flags antes de cada BRzp).
    ADD R0, R0, #0
    BRzp mcm_a_positivo
    NOT R0, R0
    ADD R0, R0, #1
mcm_a_positivo:
    ADD R1, R1, #0
    BRzp mcm_b_positivo
    NOT R1, R1
    ADD R1, R1, #1
mcm_b_positivo:

    ; Si alguno es cero, el MCM es cero.
    ADD R0, R0, #0
    BRz mcm_resultado_cero
    ADD R1, R1, #0
    BRz mcm_resultado_cero

    ; R4 = menor, R5 = mayor.
    NOT R2, R1
    ADD R2, R2, #1
    ADD R3, R0, R2
    BRn mcm_a_es_menor
    ADD R4, R1, #0
    ADD R5, R0, #0
    BRnzp mcm_iniciar_mcd
mcm_a_es_menor:
    ADD R4, R0, #0
    ADD R5, R1, #0
mcm_iniciar_mcd:

    ; Euclides optimizado: R2 ya conserva -R1.
    ADD R3, R0, R2
    BRz mcm_mcd_listo
    BRn mcm_r0_menor_r1
mcm_restar_r0:
    ADD R0, R3, #0
    ADD R3, R0, R2
    BRp mcm_restar_r0
    BRz mcm_mcd_listo
mcm_r0_menor_r1:
    NOT R2, R0
    ADD R2, R2, #1
mcm_restar_r1:
    ADD R1, R1, R2
    ADD R3, R1, R2
    BRp mcm_restar_r1
    BRz mcm_mcd_listo
    NOT R2, R1
    ADD R2, R2, #1
    ADD R3, R0, R2
    BRp mcm_restar_r0
    BRz mcm_mcd_listo
    BRnzp mcm_r0_menor_r1
mcm_mcd_listo:

    ; Cociente = menor / MCD por restas sucesivas.
    AND R2, R2, #0
    NOT R3, R0
    ADD R3, R3, #1
mcm_dividir:
    ADD R2, R2, #1
    ADD R4, R4, R3
    BRp mcm_dividir

    ; MCM = cociente * mayor, con corte temprano por overflow.
    AND R0, R0, #0
mcm_multiplicar:
    ADD R0, R0, R5
    BRn mcm_overflow
    ADD R2, R2, #-1
    BRp mcm_multiplicar
    BRnzp mcm_fin
mcm_overflow:
    LEA R0, mcm_menor_valor
    LDW R0, R0, #0
    BRnzp mcm_fin
mcm_resultado_cero:
    AND R0, R0, #0
mcm_fin:
    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    LDW R5, R6, #8
    ADD R6, R6, #5
    ADD R6, R6, #5          ; libera el marco (10 bytes)
    JMP R7

; ---- zona de datos ----
mcm_menor_valor:
    .FILL x8000
