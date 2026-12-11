; booth_lc3.asm - Multiplicación con el algoritmo de Booth en LC-3 clásico.
;
; Multiplica los siete pares de la tabla CASOS con la subrutina BOOTH, guarda cada producto
; de 32 bits en la tabla y lo compara con el esperado. Si los siete coinciden imprime
; "OK: 7 productos correctos"; si alguno no coincide, "ERROR".
; El mismo algoritmo, con las mismas filas, está en booth_nativo.asm.
;
; Booth trabaja sobre A:Q:Q-1 (16 + 16 + 1 bits). M = X (multiplicando), Q = Y
; (multiplicador), A = 0, Q-1 = 0. En cada una de las 16 vueltas:
;   par (Q0, Q-1) = 01: A = A + M      10: A = A - M      00 o 11: A no cambia
;   después, A:Q:Q-1 se desplaza un bit a la derecha, aritmético (A conserva su signo).
; Al terminar, A:Q es el producto de 32 bits.
;
; LC-3 no tiene instrucciones de desplazamiento a la derecha: la subrutina DESPL_DER lo
; emula con un bucle de 15 vueltas. Es el costo principal de este programa.

        .ORIG x3000
        LEA R6, CASOS           ; R6 recorre la tabla (BOOTH no lo usa)
CASO    LDR R0, R6, #0          ; R0 = X
        LDR R1, R6, #1          ; R1 = Y
        JSR BOOTH               ; R4:R5 = X * Y; destruye R0-R3 y R7
        STR R4, R6, #4          ; guardar el producto obtenido en la fila
        STR R5, R6, #5
        LDR R0, R6, #2          ; comparar la mitad alta con la esperada...
        NOT R0, R0
        ADD R0, R0, #1
        ADD R0, R0, R4
        BRnp FALLO
        LDR R0, R6, #3          ; ...y la mitad baja
        NOT R0, R0
        ADD R0, R0, #1
        ADD R0, R0, R5
        BRz SIGUIENTE
FALLO   LD R0, ERRORES
        ADD R0, R0, #1
        ST R0, ERRORES
SIGUIENTE
        ADD R6, R6, #6          ; próxima fila (6 palabras)
        LD R0, RESTANTES
        ADD R0, R0, #-1
        ST R0, RESTANTES
        BRp CASO
        LD R0, ERRORES
        BRnp HAY_ERROR
        LEA R0, MSG_OK
        PUTS
        HALT
HAY_ERROR
        LEA R0, MSG_ERROR
        PUTS
        HALT

RESTANTES .FILL #7              ; filas que faltan
ERRORES   .FILL #0              ; productos que no coincidieron
MSG_OK    .STRINGZ "OK: 7 productos correctos"
MSG_ERROR .STRINGZ "ERROR"

; Tabla de casos. Una fila por producto: X, Y, PH esperado, PL esperado,
; PH obtenido, PL obtenido (las dos últimas las escribe el programa).
CASOS     .FILL #3
          .FILL #5
          .FILL x0000
          .FILL x000F           ; 3 x 5 = 15
          .FILL #0
          .FILL #0
          .FILL #-3
          .FILL #5
          .FILL xFFFF
          .FILL xFFF1           ; -3 x 5 = -15
          .FILL #0
          .FILL #0
          .FILL #7
          .FILL #-4
          .FILL xFFFF
          .FILL xFFE4           ; 7 x -4 = -28
          .FILL #0
          .FILL #0
          .FILL #-8
          .FILL #-8
          .FILL x0000
          .FILL x0040           ; -8 x -8 = 64
          .FILL #0
          .FILL #0
          .FILL #0
          .FILL #9
          .FILL x0000
          .FILL x0000           ; 0 x 9 = 0
          .FILL #0
          .FILL #0
          .FILL #127
          .FILL #-128
          .FILL xFFFF
          .FILL xC080           ; 127 x -128 = -16256
          .FILL #0
          .FILL #0
          .FILL #-128
          .FILL #-128
          .FILL x0000
          .FILL x4000           ; -128 x -128 = 16384
          .FILL #0
          .FILL #0

; -----------------------------------------------------------------------------
; BOOTH: producto de 32 bits de X por Y con el algoritmo de Booth.
;   Entrada:  R0 = X, R1 = Y (enteros con signo en [-128, 127]).
;   Salida:   R4 = A = mitad alta (PH), R5 = Q = mitad baja (PL).
;   Destruye: R0, R1, R2, R3 y R7 (se guarda para poder volver). No usa R6.
;   Con |X| <= 128, A + M y A - M nunca desbordan 16 bits: el bit 15 de A es su signo.
; -----------------------------------------------------------------------------
BOOTH   ST R7, VUELTA           ; las JSR a DESPL_DER pisan R7
        ST R0, M                ; M = X
        NOT R0, R0
        ADD R0, R0, #1
        ST R0, MENOS_M          ; -M (LC-3 no tiene SUB)
        ADD R5, R1, #0          ; Q = Y
        AND R4, R4, #0          ; A = 0
        AND R0, R0, #0
        ST R0, Q_1              ; Q-1 = 0
        ADD R0, R0, #-16
        ST R0, CONTADOR         ; 16 vueltas
BT_VUELTA
        AND R0, R5, #1          ; R0 = Q0
        LD R1, Q_1
        NOT R2, R0
        ADD R2, R2, #1
        ADD R2, R2, R1          ; Q-1 - Q0: +1 si el par es 01, -1 si es 10, 0 si no
        BRz BT_DESPLAZAR
        BRn BT_RESTAR
        LD R2, M                ; par 01: A = A + M
        ADD R4, R4, R2
        BRnzp BT_DESPLAZAR
BT_RESTAR
        LD R2, MENOS_M          ; par 10: A = A - M
        ADD R4, R4, R2
BT_DESPLAZAR
        ST R0, Q_1              ; Q-1 = Q0, el bit que sale por la derecha
        AND R3, R4, #1
        NOT R3, R3
        ADD R3, R3, #1          ; R3 negativo si A0 = 1: es el bit que entra en Q
        ADD R0, R5, #0
        JSR DESPL_DER
        ADD R5, R0, #0          ; Q = {A0, Q[15:1]}
        ADD R3, R4, #0          ; entra el bit de signo de A
        ADD R0, R4, #0
        JSR DESPL_DER
        ADD R4, R0, #0          ; A = A >> 1, aritmético
        LD R0, CONTADOR
        ADD R0, R0, #1
        ST R0, CONTADOR
        BRn BT_VUELTA
        LD R7, VUELTA
        RET

M         .FILL #0
MENOS_M   .FILL #0
Q_1       .FILL #0
CONTADOR  .FILL #0
VUELTA    .FILL #0

; -----------------------------------------------------------------------------
; DESPL_DER: R0 = {b, R0[15:1]}: desplaza R0 un bit a la derecha y pone b en el bit 15,
;   con b = 1 si R3 es negativo y b = 0 si no. Destruye R1 y R2.
;   Copia los bits 15..1 de R0 uno por uno, de izquierda a derecha, detrás de una marca
;   que empieza en el bit 0 y llega al bit 15 después de 15 vueltas.
; -----------------------------------------------------------------------------
DESPL_DER
        ADD R1, R0, #0          ; R1 = bits que faltan copiar
        AND R2, R2, #0
        ADD R2, R2, #1          ; R2 = resultado, con la marca en el bit 0
DD_VUELTA
        ADD R2, R2, R2          ; hacer lugar para un bit
        ADD R1, R1, #0
        BRzp DD_CERO
        ADD R2, R2, #1          ; copiar el bit 15 de R1
DD_CERO ADD R1, R1, R1          ; pasar al bit siguiente
        ADD R2, R2, #0
        BRzp DD_VUELTA          ; seguir hasta que la marca llegue al bit 15
        ADD R3, R3, #0
        BRn DD_FIN              ; b = 1: la marca queda como bit 15
        LD R1, BIT15
        ADD R2, R2, R1          ; b = 0: borrar la marca
DD_FIN  ADD R0, R2, #0
        RET

BIT15     .FILL x8000
        .END
