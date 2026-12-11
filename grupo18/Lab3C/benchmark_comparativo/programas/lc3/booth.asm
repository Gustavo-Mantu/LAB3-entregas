; =============================================================================
; MULT_BOOTH: multiplicador de Booth (base 2) 16x16 con resultado en Q7.8 - LC-3 clásico.
; Benchmark comparativo, E9. Especificación: MULT_BOOTH de g18_booth.asm (benchmark
; original; este archivo no lo enlaza ni lo modifica: es una implementación propia, fiel a
; su algoritmo, a su estructura de ramas, a su marco de pila y a sus subrutinas SHR1/ASR1;
; el original se mide aparte).
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/booth.py le antepone el driver y
; agrega .END, en memoria.
;
; Contrato (el mismo que programas/nativo/booth.asm, salvo el marco de pila):
;   Entrada:  R0 = X, R1 = Y (Q7.8, 16 bits con signo; cualquier par es válido).
;   Salida:   R0 = floor(s(X) * s(Y) / 256) mód 2^16  (= P[23:8] del producto de 32 bits).
;             Única salida del contrato; con desbordamiento el valor da la vuelta.
;   Preserva: R1-R5, en un marco de 7 palabras en la pila: [R6-7, R6-1]
;             (R6+0..4 = R1..R5, R6+5 = R7, R6+6 = contador). R6 vuelve con el mismo valor.
;             R7: se apila y se restaura (las JSR internas lo pisan); al volver contiene la
;             dirección de retorno. Banderas NZP al volver: no forman parte del contrato.
;   Precondición: R6 apunta a una pila con al menos 7 palabras libres debajo.
;   Diagnóstico (fuera del contrato, se verifica aparte): BT_PH:BT_PL = producto de 32 bits;
;             BT_RES = R0; BT_OVFV = 1 si floor(P / 256) no entra en 16 bits con signo.
;   Memoria:  escribe el marco, BT_PH, BT_PL, BT_RES, BT_OVFV, BT_MCAND, BT_MNEG, BT_QM1 y
;             BT_Q0SAVE (zona estática: NO es reentrante).
;   Entrada por JSR/JSRR a MULT_BOOTH; vuelve con RET.
;
; Algoritmo (el del original): A:Q:Q-1 de 16+16+1 bits; 16 vueltas: según (Q[0], Q-1) se
;   suma M, se suma -M o nada a A; después {A:Q} se desplaza un bit a la derecha. El bit que
;   entra en A[15] es E, la extensión del acumulador de 17 bits: E = 1 si A' < 0 y A' no es
;   x8000 (A' = x8000 solo aparece cuando la suma desbordó: el valor real es +32768).
;   RES = {A:Q} >>a 8 (8 vueltas de un bit con SHR1/ASR1). OVF = ((PH + x0080) AND xFF00) != 0.
;
; Bloques (rangos que booth.py mide por separado):
;   BT_P    [MULT_BOOTH, BT_INI)   reservar el marco y apilar R1-R5, R7
;   BT_INI  [BT_INI, BT_LAZO)      M, -M, Q, A, Q-1 y contador = -16
;   BT_LAZO [BT_LAZO, BT_CONV)     16 vueltas de Booth (las JSR cuentan aquí)
;   BT_CONV [BT_CONV, BT_OVF)      PH, PL y 8 vueltas de P >>a 1; RES
;   BT_OVF  [BT_OVF, BT_E)         OVFV
;   BT_E    [BT_E, BT_RET]         desapilar, R0 = RES y RET
;   (datos)
;   BT_SHR  [BT_ASR1, BT_SRET]     subrutinas SHR1/ASR1 (desplazamiento de un bit emulado)
;
; Registros: R0 = temporal / argumento de SHR1, R1 = temporal, R3 = relleno de SHR1,
;   R4 = A (hi), R5 = Q (lo). R2 lo usa solo SHR1. R6 = pila (base del marco).
; =============================================================================
MULT_BOOTH
        ADD R6, R6, #-7         ; reservar el marco
        STR R1, R6, #0          ; apilar R1..R5 y R7
        STR R2, R6, #1
        STR R3, R6, #2
        STR R4, R6, #3
        STR R5, R6, #4
        STR R7, R6, #5
BT_INI
        ST R0, BT_MCAND         ; M = X
        ADD R5, R1, #0          ; Q = Y
        NOT R1, R0
        ADD R1, R1, #1          ; MNEG = NOT(M) + 1
        ST R1, BT_MNEG
        AND R4, R4, #0          ; A = 0
        AND R0, R0, #0
        ST R0, BT_QM1           ; Q-1 = 0
        ADD R0, R0, #-16
        STR R0, R6, #6          ; contador = -16 (en el marco)
BT_LAZO
        AND R0, R5, #1          ; q0 = Q[0]
        ST R0, BT_Q0SAVE
        NOT R0, R0
        ADD R0, R0, #1          ; -q0
        LD R1, BT_QM1
        ADD R0, R0, R1          ; d = Q-1 - q0
        BRz BT_SINSUM           ; d = 0
        BRn BT_RESTA            ; d = -1
        LD R1, BT_MCAND         ; d = +1: A = A + M
        ADD R4, R4, R1
        BRnzp BT_SINSUM
BT_RESTA
        LD R1, BT_MNEG          ; d = -1: A = A - M
        ADD R4, R4, R1
BT_SINSUM
        AND R3, R4, #1          ; a0 = A'[0]
        NOT R3, R3
        ADD R3, R3, #1          ; relleno = -a0 (negativo <=> a0 = 1)
        ADD R0, R5, #0
        JSR BT_SHR1             ; R0 = {a0, Q[15:1]}
        ADD R5, R0, #0          ; Q = R0
        ADD R0, R4, #0          ; argumento = A'
        ADD R3, R4, #0          ; relleno = A'; CC = signo de A'
        BRzp BT_ECERO           ; A' >= 0: E = 0
        ADD R1, R4, R4          ; A' < 0: A' + A' = 0 <=> A' = x8000
        BRnp BT_ECUNO           ; distinto de x8000: E = 1
BT_ECERO
        AND R3, R3, #0          ; E = 0 (A' >= 0 o A' = x8000)
BT_ECUNO
        JSR BT_SHR1             ; R0 = {E, A'[15:1]}
        ADD R4, R0, #0          ; A = R0
        LD R0, BT_Q0SAVE
        ST R0, BT_QM1           ; Q-1 = q0
        LDR R0, R6, #6
        ADD R0, R0, #1          ; contador + 1
        STR R0, R6, #6
        BRn BT_LAZO             ; 16 vueltas
BT_CONV
        ST R4, BT_PH            ; producto de 32 bits = A:Q
        ST R5, BT_PL
        AND R0, R0, #0
        ADD R0, R0, #-8
        STR R0, R6, #6          ; contador = -8
BT_CVUELTA
        AND R3, R4, #1          ; hi[0]
        NOT R3, R3
        ADD R3, R3, #1          ; relleno = -hi[0]
        ADD R0, R5, #0
        JSR BT_SHR1             ; lo = {hi[0], lo[15:1]}
        ADD R5, R0, #0
        ADD R0, R4, #0
        JSR BT_ASR1             ; hi = hi >>a 1
        ADD R4, R0, #0
        LDR R0, R6, #6
        ADD R0, R0, #1
        STR R0, R6, #6
        BRn BT_CVUELTA          ; 8 vueltas
        ST R5, BT_RES           ; RES = P[23:8]
BT_OVF
        LD R0, BT_PH
        LD R1, BT_C0080
        ADD R0, R0, R1          ; PH + 128
        LD R1, BT_CFF00
        AND R0, R0, R1          ; byte alto
        BRz BT_GOVF             ; 0: OVF = 0 (R0 ya vale 0)
        AND R0, R0, #0
        ADD R0, R0, #1          ; OVF = 1
BT_GOVF
        ST R0, BT_OVFV
BT_E
        LDR R1, R6, #0          ; desapilar
        LDR R2, R6, #1
        LDR R3, R6, #2
        LDR R4, R6, #3
        LDR R5, R6, #4
        LDR R7, R6, #5          ; dirección de retorno
        ADD R6, R6, #7          ; R6 vuelve a su valor de entrada
        LD R0, BT_RES           ; R0 = RES
BT_RET
        RET

; ---- datos del módulo -------------------------------------------------------
BT_PH     .FILL x0000           ; diagnóstico
BT_PL     .FILL x0000
BT_RES    .FILL x0000
BT_OVFV   .FILL x0000
BT_MCAND  .FILL x0000           ; internos del algoritmo
BT_MNEG   .FILL x0000
BT_QM1    .FILL x0000
BT_Q0SAVE .FILL x0000
BT_C0080  .FILL x0080
BT_CFF00  .FILL xFF00
BT_C8000  .FILL x8000

; ---- SHR1 / ASR1: R0 = {relleno, R0[15:1]}; relleno = 1 si R3 < 0 -----------------
;   ASR1 toma el relleno del propio argumento. Destruyen R1, R2, R3.
BT_ASR1
        ADD R3, R0, #0
BT_SHR1
        ADD R1, R0, #0          ; W = X
        AND R2, R2, #0
        ADD R2, R2, #1          ; R = 1 (centinela en el bit 0)
BT_SLAZO
        ADD R2, R2, R2          ; R = 2R
        ADD R1, R1, #0          ; CC = bit 15 de W
        BRzp BT_SNOBIT
        ADD R2, R2, #1
BT_SNOBIT
        ADD R1, R1, R1          ; W = 2W
        ADD R2, R2, #0          ; ¿centinela en el bit 15?
        BRzp BT_SLAZO           ; 15 vueltas
        ADD R3, R3, #0
        BRn BT_SFIN             ; relleno 1: el centinela es el bit 15
        LD R3, BT_C8000
        ADD R2, R2, R3          ; relleno 0: borrar el centinela
BT_SFIN
        ADD R0, R2, #0
BT_SRET
        RET
