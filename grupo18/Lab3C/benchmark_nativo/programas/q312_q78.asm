; =============================================================================
; G15_Q312_Q78 - ISA nativa Lab3C. Benchmark nativo, N11 (operación 23 del recorrido).
; Traducción fiel de G15_Q312_Q78 de lib/g15_G15_Q312_Q78.asm (benchmark original, que no
; se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Exporta G15_Q312_Q78.
;
; Contrato (el del original):
;   Entrada:  R0 = x en Q3.12 (con signo).
;   Salida:   R0 = x en Q7.8, igual al desplazamiento aritmético x >> 4 (truncado hacia
;             -infinito). Las banderas NZP reflejan R0 al volver (ADD R0, R0, #0 final).
;   Algoritmo: x * 16 en 32 bits (R2:R1) con 16 sumas, propagando el acarreo de la palabra
;             baja y la extensión de signo del sumando a la alta; después arma el resultado
;             con los 8 bits bajos de la palabra alta y los 8 bits altos de la baja (8
;             desplazamientos por suma).
;   Preserva: R1-R4 (el original los guarda en G15_GUARDADO_R1..R4); R5 no se usa. R6 y R7
;             no cambian (no llama a nadie).
;
; Reglas de traducción (las de E8/E10/N-F/N4):
;   - ST/LD de R1-R4 a G15_GUARDADO_* -> marco de 8 bytes en la pila (al entrar no hay
;     registro libre ni ST relativo al PC). Precondición: R6 válido, con 8 bytes libres.
;   - ADD R4, R4, #15 -> ADD #7, ADD #7, ADD #1 (imm4 nativo: -8..7). El ADD R4, R4, #1
;     siguiente del original se mantiene.
;   - ADD R4, R4, #8 -> ADD #7, ADD #1.
;   - RET -> JMP R7. Liberar el marco (ADD R6 #4, #4) va antes del ADD R0, R0, #0 final,
;     para que las banderas al volver sean las del original.
;   - El resto de las instrucciones es el mismo, en el mismo orden (no se usa SHR/SAR).
; =============================================================================

G15_Q312_Q78:
    ADD R6, R6, #-8         ; marco: R1 #0, R2 #2, R3 #4, R4 #6
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
    AND R1, R1, #0
    AND R2, R2, #0
    AND R4, R4, #0
    ADD R4, R4, #7
    ADD R4, R4, #7
    ADD R4, R4, #1          ; ADD R4, R4, #15 del original
    ADD R4, R4, #1
g15_mult16:
    ADD R3, R1, #0          ; palabra baja anterior
    ADD R1, R1, R0
    ADD R0, R0, #0
    BRn g15_sumando_neg
    ADD R3, R3, #0
    BRzp g15_siguiente
    ADD R1, R1, #0
    BRzp g15_acarreo
    BRnzp g15_siguiente
g15_sumando_neg:
    ADD R2, R2, #-1         ; extensión de signo del sumando
    ADD R3, R3, #0
    BRn g15_acarreo
    ADD R1, R1, #0
    BRn g15_siguiente
g15_acarreo:
    ADD R2, R2, #1
g15_siguiente:
    ADD R4, R4, #-1
    BRp g15_mult16

    ADD R0, R2, #0
    ADD R3, R1, #0          ; copia para conservar el intermedio en R2:R1
    ADD R4, R4, #7
    ADD R4, R4, #1          ; ADD R4, R4, #8 del original
g15_leer_lo:
    ADD R0, R0, R0
    ADD R3, R3, #0
    BRzp g15_bit_cero
    ADD R0, R0, #1
g15_bit_cero:
    ADD R3, R3, R3
    ADD R4, R4, #-1
    BRp g15_leer_lo
    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    ADD R6, R6, #4
    ADD R6, R6, #4          ; libera el marco (8 bytes)
    ADD R0, R0, #0
    JMP R7
