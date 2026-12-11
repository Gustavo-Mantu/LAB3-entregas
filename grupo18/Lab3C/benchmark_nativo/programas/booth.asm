; =============================================================================
; MULT_BOOTH: multiplicador de Booth (base 2) 16x16 con resultado en Q7.8 - ISA nativa Lab3C.
; Benchmark comparativo, E9. Especificación: MULT_BOOTH de g18_booth.asm (benchmark
; original; este archivo no lo copia: es una implementación propia con el mismo contrato y
; el mismo algoritmo, expresado con las primitivas de la ISA nativa).
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/booth.py le antepone el driver y
; agrega .END, en memoria.
;
; Contrato (el mismo que programas/lc3/booth.asm, salvo el marco de pila):
;   Entrada:  R0 = X, R1 = Y (Q7.8, 16 bits con signo; cualquier par es válido).
;   Salida:   R0 = floor(s(X) * s(Y) / 256) mód 2^16  (= P[23:8] del producto de 32 bits).
;             Única salida del contrato; con desbordamiento el valor da la vuelta.
;   Preserva: R1-R5, en un marco de 18 bytes en la pila: [R6-18, R6-1] (ver abajo).
;             R6 vuelve con el mismo valor. R7: no se usa; al volver contiene la dirección
;             de retorno. Banderas NZP al volver: no forman parte del contrato.
;   Precondición: R6 apunta a una pila con al menos 18 bytes libres debajo.
;   Diagnóstico (fuera del contrato, se verifica aparte): BT_PH:BT_PL = producto de 32 bits;
;             BT_RES = R0; BT_OVFV = 1 si floor(P / 256) no entra en 16 bits con signo.
;   Memoria:  escribe el marco y BT_PH, BT_PL, BT_RES, BT_OVFV (NO es reentrante).
;   Entrada por JSR/JSRR a MULT_BOOTH; vuelve con JMP R7.
;
; Marco de dos niveles (S = R6 al entrar). OFFSET5 llega a -16..15 bytes: con una sola base
; no se alcanzan las 9 palabras.
;   Nivel 1 (R6 = S-10):  #0 R1, #2 R2, #4 R3, #6 R4, #8 R5        -> S-10 .. S-1
;   Nivel 2 (R6 = S-18):  #0 MCAND, #2 MNEG, #4 QM1, #6 Q0SAVE      -> S-18 .. S-11
;   Prólogo: -8 -2 (nivel 1), STW R1..R5, -8 (nivel 2). Epílogo: +7 +1 (nivel 1), LDW R1..R5,
;   +7 +3. Total -18 / +18: R6 vuelve a S.
;
; Algoritmo: el mismo que la versión LC-3 (ver su encabezado). Diferencias de EXPRESIÓN:
;   - SHR1 en línea: {relleno, X[15:1]} = (X SHR 1) OR (relleno en el bit 15). Para Q el
;     relleno es a0 SHL 15; para A es el bit 15 de R3 (A' si E = 1, 0 si E = 0), con las
;     mismas ramas BT_ECERO / BT_ECUNO del original, incluida la excepción A' = x8000.
;     No se usa SAR: daría E = 1 para A' = x8000.
;   - d = Q-1 - q0 con SUB.
;   - Conversión con desplazamientos directos: RES = (PH SHL 8) OR (PL SHR 8), en lugar de
;     ocho vueltas de un bit (primitiva idiomática).
;   - OVF: x0080 armado en el registro; "AND xFF00 != 0" como "SHR 8 != 0".
;   - Contador en R2 (en el original va en la pila porque R6 pasó a ser el puntero de pila);
;     R2 se guarda y se restaura. Variables del algoritmo en el marco (no hay ST relativo
;     al PC); diagnósticos con LEA + STW.
;
; Bloques (rangos contiguos que booth.py mide por separado):
;   BT_P    [MULT_BOOTH, BT_INI)   marco de dos niveles y R1-R5
;   BT_INI  [BT_INI, BT_LAZO)      M, -M, Q, A, Q-1 y contador = -16
;   BT_LAZO [BT_LAZO, BT_CONV)     16 vueltas de Booth
;   BT_CONV [BT_CONV, BT_OVF)      PH, PL y RES
;   BT_OVF  [BT_OVF, BT_E)         OVFV
;   BT_E    [BT_E, BT_RET]         restaurar R1-R5, liberar el marco y volver
;
; Registros: R0 = q0 / temporal / RES, R1 = temporal / base de los diagnósticos,
;   R2 = contador, R3 = relleno, R4 = A (hi), R5 = Q (lo).
; =============================================================================
MULT_BOOTH:
    ADD R6, R6, #-8
    ADD R6, R6, #-2         ; nivel 1: 10 bytes
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
    STW R5, R6, #8
    ADD R6, R6, #-8         ; nivel 2: 8 bytes de variables
BT_INI:
    STW R0, R6, #0          ; MCAND = X
    ADD R5, R1, #0          ; Q = Y
    NOT R1, R0
    ADD R1, R1, #1          ; MNEG = NOT(M) + 1
    STW R1, R6, #2
    AND R4, R4, #0          ; A = 0
    AND R0, R0, #0
    STW R0, R6, #4          ; Q-1 = 0
    AND R2, R2, #0
    ADD R2, R2, #-8
    ADD R2, R2, #-8         ; contador = -16
BT_LAZO:
    AND R0, R5, #1          ; q0 = Q[0]
    STW R0, R6, #6          ; Q0SAVE
    LDW R1, R6, #4          ; Q-1
    SUB R0, R1, R0          ; d = Q-1 - q0
    BRz BT_SINSUM           ; d = 0
    BRn BT_RESTA            ; d = -1
    LDW R1, R6, #0          ; d = +1: A = A + M
    ADD R4, R4, R1
    BRnzp BT_SINSUM
BT_RESTA:
    LDW R1, R6, #2          ; d = -1: A = A - M
    ADD R4, R4, R1
BT_SINSUM:
    AND R3, R4, #1          ; a0 = A'[0]
    SHL R3, R3, #15         ; relleno de Q en el bit 15
    SHR R5, R5, #1
    OR R5, R5, R3           ; Q = {a0, Q[15:1]}
    ADD R3, R4, #0          ; relleno = A'; CC = signo de A'
    BRzp BT_ECERO           ; A' >= 0: E = 0
    ADD R1, R4, R4          ; A' < 0: A' + A' = 0 <=> A' = x8000
    BRnp BT_ECUNO           ; distinto de x8000: E = 1
BT_ECERO:
    AND R3, R3, #0          ; E = 0 (A' >= 0 o A' = x8000)
BT_ECUNO:
    SHR R4, R4, #1
    SHR R3, R3, #15
    SHL R3, R3, #15         ; E en el bit 15
    OR R4, R4, R3           ; A = {E, A'[15:1]}
    LDW R0, R6, #6
    STW R0, R6, #4          ; Q-1 = q0
    ADD R2, R2, #1          ; contador + 1
    BRn BT_LAZO             ; 16 vueltas
BT_CONV:
    LEA R1, BT_PH
    STW R4, R1, #0          ; PH = A
    STW R5, R1, #2          ; PL = Q
    SHL R0, R4, #8
    SHR R3, R5, #8
    OR R0, R0, R3           ; RES = P[23:8]
    STW R0, R1, #4
BT_OVF:
    AND R3, R3, #0
    ADD R3, R3, #1
    SHL R3, R3, #7          ; x0080
    ADD R3, R4, R3          ; PH + 128
    SHR R3, R3, #8          ; byte alto
    BRz BT_GOVF             ; 0: OVF = 0 (R3 ya vale 0)
    AND R3, R3, #0
    ADD R3, R3, #1          ; OVF = 1
BT_GOVF:
    STW R3, R1, #6
BT_E:
    ADD R6, R6, #7
    ADD R6, R6, #1          ; nivel 1
    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    LDW R5, R6, #8
    ADD R6, R6, #7
    ADD R6, R6, #3          ; R6 vuelve a su valor de entrada (+18 en total)
BT_RET:
    JMP R7

; ---- datos (diagnóstico; LEA R1, BT_PH y offsets #0..#6) ---------------------
BT_PH:
    .FILL x0000
BT_PL:
    .FILL x0000
BT_RES:
    .FILL x0000
BT_OVFV:
    .FILL x0000
