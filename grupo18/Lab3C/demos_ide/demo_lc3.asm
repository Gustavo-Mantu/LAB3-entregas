; demo_lc3.asm - Demostración de la IDE con LC-3 clásico.
;
; Multiplica A por B con sumas sucesivas, guarda el producto en RES, lo vuelve a
; cargar desde memoria y lo compara con ESPERADO (15).
; Con A = 5 y B = 3 imprime "OK: 5 x 3 = 15". Si se cambia B a #4, imprime "ERROR".
;
; Registros: R1 = A, R0 = vueltas que faltan, R2 = producto parcial,
;            R3 = producto leído de RES, R4 = diferencia con ESPERADO.

        .ORIG x3000
        LD R1, A                ; LD y ST son relativos al PC: la dirección sale de la etiqueta
        LD R0, B
        AND R2, R2, #0          ; producto = 0
SUMAR   ADD R2, R2, R1          ; producto = producto + A
        ADD R0, R0, #-1         ; una vuelta menos
        BRp SUMAR               ; repetir mientras queden vueltas
        ST R2, RES              ; guardar el producto en memoria...
        LD R3, RES              ; ...y volver a leerlo

; LC-3 no tiene CMP: se resta sumando el complemento a dos (NOT y +1).
        LD R4, ESPERADO
        NOT R4, R4
        ADD R4, R4, #1          ; R4 = -ESPERADO
        ADD R4, R3, R4          ; R4 = RES - ESPERADO: Z si son iguales
        BRnp FALLA
        LEA R0, MSG_OK
        PUTS
        HALT
FALLA   LEA R0, MSG_ERROR
        PUTS
        HALT

; Datos
A         .FILL #5
B         .FILL #3
RES       .FILL #0
ESPERADO  .FILL #15
MSG_OK    .STRINGZ "OK: 5 x 3 = 15"
MSG_ERROR .STRINGZ "ERROR"
        .END
