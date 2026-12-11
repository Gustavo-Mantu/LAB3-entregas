; =============================================================================
; Multiplicación 16 x 16 -> 32 con signo, NIVEL 2 (N2-b) - ISA nativa Lab3C.
; Benchmark comparativo, E4b. No tiene versión LC-3: LC-3 no tiene desplazamiento a derecha.
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/multiplicacion_n2.py le
; antepone el driver y agrega .END, en memoria.
;
; Contrato (el mismo que E4a, programas/<isa>/multiplicacion_n1.asm):
;   Entrada:  R0 = A, R1 = B   enteros con signo de 16 bits (todo el dominio, -32768 incluido)
;   Salida:   R0 = HI (bits 31..16), R1 = LO (bits 15..0) de A*B en complemento a 2
;   Destruye: R2-R5 (R2 = |A|, R3 = contador, R4 = temporal, R5 = signo)
;   R6:       se conserva exactamente (no se usa)
;   R7:       al salir contiene la dirección de retorno que dejó JSR/JSRR (no se usa)
;   Memoria:  no lee ni escribe datos.
;   Entrada por JSR/JSRR a MUL; vuelve con JMP R7.
;
; Algoritmo: registro de producto desplazado a la derecha, sobre magnitudes
; (|-32768| = x8000, sin signo). HI = 0 y LO = |B|; 16 vueltas:
;   - si el bit 0 de LO es 1: HI <- HI + |A|
;   - HI:LO <- HI:LO >> 1 (lógico): SHL R4,HI,#15 lleva el bit 0 de HI al bit 15;
;     SHR LO; OR LO,LO,R4; SHR HI
; Al terminar, LO tiene los 16 bits bajos y HI los altos de |A|*|B|. Si los signos
; difieren, se niega HI:LO en 32 bits.
;
; Sin detección de acarreo. Invariante antes de cada suma: si |A| > 0, HI < |A| (al
; principio HI = 0); si |A| = 0, HI = 0. Entonces HI + |A| < 2*|A| <= 65536 (o vale 0) y
; no se sale de 16 bits; después del desplazamiento, HI = floor((HI + |A|)/2) < |A| otra
; vez. Por eso hace falta SHR (lógico) y no SAR: la suma puede dejar el bit 15 de HI en 1
; y no debe replicarse.
; =============================================================================
MUL:
    AND R5, R5, #0          ; signo del producto = 0
    ADD R2, R0, #0          ; R2 = A
    BRzp MUL_A_POS
    NOT R2, R2              ; R2 = |A|
    ADD R2, R2, #1
    NOT R5, R5              ; alternar el signo
MUL_A_POS:
    CMP R1, #0              ; LO = B
    BRzp MUL_B_POS
    NOT R1, R1              ; LO = |B|
    ADD R1, R1, #1
    NOT R5, R5
MUL_B_POS:
    AND R0, R0, #0          ; HI = 0
    AND R3, R3, #0
    ADD R3, R3, #-8
    ADD R3, R3, #-8         ; contador = -16
MUL_BUCLE:
    AND R4, R1, #1          ; bit 0 del multiplicador (en LO)
    BRz MUL_DESP
MUL_SUMA:
    ADD R0, R0, R2          ; HI <- HI + |A| (no hay acarreo: HI < |A|)
MUL_DESP:
    SHL R4, R0, #15         ; bit 0 de HI -> bit 15 de R4
    SHR R1, R1, #1          ; LO >> 1 (lógico)
    OR R1, R1, R4           ; el bit 0 de HI entra por el bit 15 de LO
    SHR R0, R0, #1          ; HI >> 1 (lógico)
    ADD R3, R3, #1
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
