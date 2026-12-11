; =============================================================================
; Multiplicación 16 x 16 -> 32 con signo, NIVEL 1 - LC-3 clásico. Benchmark comparativo, E4a.
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/multiplicacion.py le antepone
; el driver y agrega .END, en memoria.
;
; Contrato (el mismo que programas/nativo/multiplicacion_n1.asm):
;   Entrada:  R0 = A, R1 = B   enteros con signo de 16 bits (todo el dominio, -32768 incluido)
;   Salida:   R0 = HI (bits 31..16), R1 = LO (bits 15..0) de A*B en complemento a 2
;   Destruye: R2-R5 (R2 = |A|, R3 = |B| desplazándose, R4 = contador, R5 = signo)
;   R6:       se conserva exactamente (no se usa)
;   R7:       al salir contiene la dirección de retorno que dejó JSR/JSRR (no se usa)
;   Memoria:  no lee ni escribe datos.
;   Entrada por JSR/JSRR a MUL; vuelve con RET.
;
; Algoritmo: suma y desplazamiento, del bit más significativo al menos significativo,
; sobre magnitudes (|-32768| = x8000, sin signo), y negación de 32 bits al final si los
; signos difieren. Por vuelta, en este orden:
;   1. inspeccionar el bit 15 de R3 (todavía sin desplazar)
;   2. HI:LO <- HI:LO << 1   (el bit 15 de LO pasa al bit 0 de HI)
;   3. si el bit era 1: LO <- LO + |A|
;   4. acarreo: como |A| <= x8000, hay acarreo si y solo si LO era negativo antes de sumar
;      (x15, las banderas del ADD que desplaza LO) y la suma no lo es
;   5. R3 <- R3 << 1
;   6. contador: de -16 a 0 (16 vueltas)
; =============================================================================
MUL     AND R5, R5, #0          ; signo del resultado = 0
        ADD R2, R0, #0          ; R2 = A
        BRzp MUL_A_POS
        NOT R2, R2              ; R2 = |A|
        ADD R2, R2, #1
        NOT R5, R5              ; alternar el signo
MUL_A_POS
        ADD R3, R1, #0          ; R3 = B
        BRzp MUL_B_POS
        NOT R3, R3              ; R3 = |B|
        ADD R3, R3, #1
        NOT R5, R5
MUL_B_POS
        AND R0, R0, #0          ; HI = 0
        AND R1, R1, #0          ; LO = 0
        AND R4, R4, #0
        ADD R4, R4, #-16        ; contador = -16
MUL_BUCLE
        ADD R3, R3, #0          ; (1) N = bit 15 del multiplicador
        BRn MUL_SUMA
        ADD R0, R0, R0          ; (2) bit = 0: HI << 1
        ADD R1, R1, #0
        BRzp MUL_S0
        ADD R0, R0, #1          ;     bit 15 de LO -> bit 0 de HI
MUL_S0  ADD R1, R1, R1          ;     LO << 1
        BRnzp MUL_SIG
MUL_SUMA
        ADD R0, R0, R0          ; (2) bit = 1: HI << 1
        ADD R1, R1, #0
        BRzp MUL_S1
        ADD R0, R0, #1          ;     bit 15 de LO -> bit 0 de HI
MUL_S1  ADD R1, R1, R1          ;     LO << 1; N = x15 (LO antes de sumar)
        BRn MUL_X15
        ADD R1, R1, R2          ; (3) x15 = 0: no puede haber acarreo
        BRnzp MUL_SIG
MUL_X15 ADD R1, R1, R2          ; (3) x15 = 1
        BRn MUL_SIG             ; (4) suma negativa: sin acarreo
        ADD R0, R0, #1          ; (4) acarreo hacia HI
MUL_SIG ADD R3, R3, R3          ; (5) multiplicador << 1
        ADD R4, R4, #1          ; (6)
        BRn MUL_BUCLE
        ADD R5, R5, #0          ; ¿producto negativo?
        BRzp MUL_FIN
        NOT R0, R0              ; -(HI:LO) en 32 bits
        NOT R1, R1
        ADD R1, R1, #1
        BRnp MUL_FIN
        ADD R0, R0, #1          ; LO quedó en 0: acarreo hacia HI
MUL_FIN RET
