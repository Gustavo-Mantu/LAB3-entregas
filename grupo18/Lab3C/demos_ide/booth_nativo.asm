; booth_nativo.asm - Multiplicación con el algoritmo de Booth en la ISA propia de Lab3C.
;
; Multiplica los siete pares de la tabla CASOS con la subrutina BOOTH, guarda cada producto
; de 32 bits en la tabla y lo compara con el esperado. Si los siete coinciden imprime
; "OK: 7 productos correctos"; si alguno no coincide, "ERROR".
; El mismo algoritmo, con las mismas filas, está en booth_lc3.asm.
;
; Booth trabaja sobre A:Q:Q-1 (16 + 16 + 1 bits). M = X (multiplicando), Q = Y
; (multiplicador), A = 0, Q-1 = 0. En cada una de las 16 vueltas:
;   par (Q0, Q-1) = 01: A = A + M      10: A = A - M      00 o 11: A no cambia
;   después, A:Q:Q-1 se desplaza un bit a la derecha, aritmético (A conserva su signo).
; Al terminar, A:Q es el producto de 32 bits.
;
; La ISA propia tiene SUB, SHL, SHR, SAR y OR: el desplazamiento de A:Q son cinco
; instrucciones en línea, sin subrutina.

.ORIG x3000
    LEA R6, CASOS           ; R6 recorre la tabla (BOOTH no lo usa)
CASO:
    LDW R0, R6, #0          ; R0 = X
    LDW R1, R6, #2          ; R1 = Y (desplazamientos en bytes)
    JSR BOOTH               ; R4:R5 = X * Y; destruye R0-R3
    STW R4, R6, #8          ; guardar el producto obtenido en la fila
    STW R5, R6, #10
    LDW R0, R6, #4          ; comparar la mitad alta con la esperada...
    CMP R4, R0
    BRnp FALLO
    LDW R0, R6, #6          ; ...y la mitad baja
    CMP R5, R0
    BRz SIGUIENTE
FALLO:
    LEA R0, ERRORES
    LDW R1, R0, #0
    ADD R1, R1, #1
    STW R1, R0, #0
SIGUIENTE:
    ADD R6, R6, #6
    ADD R6, R6, #6          ; próxima fila (12 bytes: el inmediato llega hasta 7)
    LEA R0, RESTANTES
    LDW R1, R0, #0
    ADD R1, R1, #-1
    STW R1, R0, #0          ; STW no cambia las banderas: quedan las de ADD
    BRp CASO
    LEA R0, ERRORES
    LDW R1, R0, #0
    BRnp HAY_ERROR
    LEA R0, MSG_OK
    TRAP x22                ; PUTS
    HALT
HAY_ERROR:
    LEA R0, MSG_ERROR
    TRAP x22
    HALT

RESTANTES:
    .FILL #7                ; filas que faltan
ERRORES:
    .FILL #0                ; productos que no coincidieron
MSG_OK:
    .STRINGZ "OK: 7 productos correctos"
MSG_ERROR:
    .STRINGZ "ERROR"

; Tabla de casos. Una fila por producto (12 bytes): X, Y, PH esperado, PL esperado,
; PH obtenido, PL obtenido (las dos últimas las escribe el programa).
CASOS:
    .FILL #3
    .FILL #5
    .FILL x0000
    .FILL x000F             ; 3 x 5 = 15
    .FILL #0
    .FILL #0
    .FILL #-3
    .FILL #5
    .FILL xFFFF
    .FILL xFFF1             ; -3 x 5 = -15
    .FILL #0
    .FILL #0
    .FILL #7
    .FILL #-4
    .FILL xFFFF
    .FILL xFFE4             ; 7 x -4 = -28
    .FILL #0
    .FILL #0
    .FILL #-8
    .FILL #-8
    .FILL x0000
    .FILL x0040             ; -8 x -8 = 64
    .FILL #0
    .FILL #0
    .FILL #0
    .FILL #9
    .FILL x0000
    .FILL x0000             ; 0 x 9 = 0
    .FILL #0
    .FILL #0
    .FILL #127
    .FILL #-128
    .FILL xFFFF
    .FILL xC080             ; 127 x -128 = -16256
    .FILL #0
    .FILL #0
    .FILL #-128
    .FILL #-128
    .FILL x0000
    .FILL x4000             ; -128 x -128 = 16384
    .FILL #0
    .FILL #0

; -----------------------------------------------------------------------------
; BOOTH: producto de 32 bits de X por Y con el algoritmo de Booth.
;   Entrada:  R0 = X, R1 = Y (enteros con signo en [-128, 127]).
;   Salida:   R4 = A = mitad alta (PH), R5 = Q = mitad baja (PL).
;   Destruye: R0, R1, R2 y R3. No usa R6 ni escribe R7 (vuelve con JMP R7).
;   Con |X| <= 128, A + M y A - M nunca desbordan 16 bits: SAR conserva el signo de A.
;   Registros durante el bucle: R1 = M, R0 = Q-1, R2 = contador, R3 = temporal.
; -----------------------------------------------------------------------------
BOOTH:
    ADD R5, R1, #0          ; Q = Y
    ADD R1, R0, #0          ; M = X
    AND R4, R4, #0          ; A = 0
    AND R0, R0, #0          ; Q-1 = 0
    AND R2, R2, #0
    ADD R2, R2, #-8
    ADD R2, R2, #-8         ; 16 vueltas (el inmediato llega hasta -8)
BT_VUELTA:
    AND R3, R5, #1          ; R3 = Q0
    SUB R3, R0, R3          ; Q-1 - Q0: +1 si el par es 01, -1 si es 10, 0 si no
    BRz BT_DESPLAZAR
    BRn BT_RESTAR
    ADD R4, R4, R1          ; par 01: A = A + M
    BRnzp BT_DESPLAZAR
BT_RESTAR:
    SUB R4, R4, R1          ; par 10: A = A - M
BT_DESPLAZAR:
    AND R0, R5, #1          ; Q-1 = Q0, el bit que sale por la derecha
    AND R3, R4, #1
    SHL R3, R3, #15         ; A0 en el bit 15
    SHR R5, R5, #1
    OR R5, R5, R3           ; Q = {A0, Q[15:1]}
    SAR R4, R4, #1          ; A = A >> 1, aritmético
    ADD R2, R2, #1
    BRn BT_VUELTA
    JMP R7
.END
