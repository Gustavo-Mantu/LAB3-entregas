; =============================================================================
; Reduccion_Argumento - ISA nativa Lab3C. Benchmark nativo, N12 (operación 1 del recorrido).
; Traducción fiel de Reduccion_Argumento de lib/g20_Cordic_reduccion_de_argumento.asm
; (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Exporta Reduccion_Argumento.
;
; Contrato (el del original):
;   Entrada:  R0 = theta en Q3.12 (con signo).
;   Salida:   R0 = theta reducido. Mientras theta + (-6434) > 0 resta PI (12867); después,
;             mientras theta + 6433 < 0 suma PI. Rango de salida: [-6433, 6434].
;   Las comparaciones son sumas de 16 bits con desborde (ADD y banderas), NO comparaciones
;   con signo: para theta <= -26335 la suma theta + (-6434) da la vuelta y queda positiva, y
;   el resultado difiere de una reducción sin desborde (p. ej. -32768 -> -5833). Se reproduce
;   tal cual: no se usa CMP.
;   Preserva: R1-R3 (el original los guarda en GUARDADO_R1..R3); R4, R5, R6 y R7 no cambian
;             (no llama a nadie ni usa TRAP). La bandera R3 (paridad de vueltas de PI) se
;             calcula y se pierde al restaurar R3, como en el original.
;   Banderas al volver: las de la carga de R3 (el R3 del llamador), como el LD R3 final del
;             original.
;
; Reglas de traducción (las de E8/E10/N-F/N4):
;   - ST/LD de R1-R3 a GUARDADO_* -> marco de 6 bytes en la pila. Precondición: R6 válido,
;     con 6 bytes libres.
;   - LD R1, constante -> LEA R1 + LDW R1, R1, #0.  RET -> JMP R7.
;   - El marco se libera ANTES de cargar R3 (LDW R3, R6, #-2, por debajo del tope: no hay
;     interrupciones), para que esa carga sea la última instrucción que fija N/Z/P.
;   - El resto de las instrucciones es el mismo, en el mismo orden. TITA (dato del ejemplo,
;     nunca leído) no se incluye.
;   Costo: 18 + 10k instrucciones (original: 14 + 8k), k = iteraciones de los dos lazos.
; =============================================================================

Reduccion_Argumento:
    ADD R6, R6, #-6         ; marco: R1 #0, R2 #2, R3 #4
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4

    AND R3, R3, #0          ; inicializa la bandera

ra_reduccion_pos:
    LEA R1, ra_npi_dos
    LDW R1, R1, #0
    ADD R2, R0, R1          ; R2 = tita - Pi/2
    BRnz ra_reduccion_neg
    LEA R1, ra_npi
    LDW R1, R1, #0
    ADD R0, R0, R1          ; tita = tita - Pi
    NOT R3, R3              ; niega la bandera
    ADD R3, R3, #2          ; alterna la bandera entre 0 y 1
    BRnzp ra_reduccion_pos

ra_reduccion_neg:
    LEA R1, ra_pi_dos
    LDW R1, R1, #0
    ADD R2, R0, R1          ; R2 = tita + Pi/2
    BRzp ra_fin
    LEA R1, ra_pi
    LDW R1, R1, #0
    ADD R0, R0, R1          ; tita = tita + Pi
    NOT R3, R3              ; niega la bandera
    ADD R3, R3, #2          ; alterna la bandera entre 0 y 1
    BRnzp ra_reduccion_neg

ra_fin:
    LDW R1, R6, #0
    LDW R2, R6, #2
    ADD R6, R6, #6          ; libera el marco (6 bytes)
    LDW R3, R6, #-2         ; R3 del llamador (#4 del marco): fija N/Z/P como el original
    JMP R7

; ---- constantes (las del original) ----
ra_pi:
    .FILL #12867
ra_npi:
    .FILL #-12867
ra_pi_dos:
    .FILL #6433
ra_npi_dos:
    .FILL #-6434
