; =============================================================================
; Multiplicación 16 x 16 -> 32 con signo, NIVEL 1 - ISA nativa Lab3C. Benchmark comparativo, E4a.
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/multiplicacion.py le antepone
; el driver y agrega .END, en memoria.
;
; Contrato (el mismo que programas/lc3/multiplicacion_n1.asm):
;   Entrada:  R0 = A, R1 = B   enteros con signo de 16 bits (todo el dominio, -32768 incluido)
;   Salida:   R0 = HI (bits 31..16), R1 = LO (bits 15..0) de A*B en complemento a 2
;   Destruye: R2-R5 (R2 = |A|, R3 = |B| desplazándose, R4 = contador, R5 = signo)
;   R6:       se conserva exactamente (no se usa)
;   R7:       al salir contiene la dirección de retorno que dejó JSR/JSRR (no se usa)
;   Memoria:  no lee ni escribe datos.
;   Entrada por JSR/JSRR a MUL_E4A; vuelve con JMP R7.
;
; El mismo algoritmo y el mismo orden que la versión LC-3 (ver ese archivo). Diferencias
; idiomáticas: CMP R,#0 para probar el signo y SHL R,R,#1 para desplazar. El inmediato de
; ADD va de -8 a 7, así que el contador -16 necesita dos ADD #-8 (una instrucción más).
; =============================================================================
MUL_E4A:
    AND R5, R5, #0          ; signo del resultado = 0
    ADD R2, R0, #0          ; R2 = A
    BRzp MUL_A_POS
    NOT R2, R2              ; R2 = |A|
    ADD R2, R2, #1
    NOT R5, R5              ; alternar el signo
MUL_A_POS:
    ADD R3, R1, #0          ; R3 = B
    BRzp MUL_B_POS
    NOT R3, R3              ; R3 = |B|
    ADD R3, R3, #1
    NOT R5, R5
MUL_B_POS:
    AND R0, R0, #0          ; HI = 0
    AND R1, R1, #0          ; LO = 0
    AND R4, R4, #0
    ADD R4, R4, #-8
    ADD R4, R4, #-8         ; contador = -16
MUL_BUCLE:
    CMP R3, #0              ; (1) N = bit 15 del multiplicador
    BRn MUL_SUMA
    SHL R0, R0, #1          ; (2) bit = 0: HI << 1
    CMP R1, #0
    BRzp MUL_S0
    ADD R0, R0, #1          ;     bit 15 de LO -> bit 0 de HI
MUL_S0:
    SHL R1, R1, #1          ;     LO << 1
    BRnzp MUL_SIG
MUL_SUMA:
    SHL R0, R0, #1          ; (2) bit = 1: HI << 1
    CMP R1, #0
    BRzp MUL_S1
    ADD R0, R0, #1          ;     bit 15 de LO -> bit 0 de HI
MUL_S1:
    SHL R1, R1, #1          ;     LO << 1; N = x15 (LO antes de sumar)
    BRn MUL_X15
    ADD R1, R1, R2          ; (3) x15 = 0: no puede haber acarreo
    BRnzp MUL_SIG
MUL_X15:
    ADD R1, R1, R2          ; (3) x15 = 1
    BRn MUL_SIG             ; (4) suma negativa: sin acarreo
    ADD R0, R0, #1          ; (4) acarreo hacia HI
MUL_SIG:
    SHL R3, R3, #1          ; (5) multiplicador << 1
    ADD R4, R4, #1          ; (6)
    BRn MUL_BUCLE
    CMP R5, #0              ; ¿producto negativo?
    BRzp MUL_FIN
    NOT R0, R0              ; -(HI:LO) en 32 bits
    NOT R1, R1
    ADD R1, R1, #1
    BRnp MUL_FIN
    ADD R0, R0, #1          ; LO quedó en 0: acarreo hacia HI
MUL_FIN:
    JMP R7
