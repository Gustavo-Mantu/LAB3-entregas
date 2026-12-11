; demo_nativo.asm - Demostración de la IDE con la ISA propia de Lab3C.
;
; El mismo cálculo que demo_lc3.asm: multiplica A por B con sumas sucesivas, guarda
; el producto en RES, lo vuelve a cargar desde memoria y lo compara con 15.
; Con A = 5 y B = 3 imprime "OK: 5 x 3 = 15". Si se cambia B a #4, imprime "ERROR".
;
; Registros: R5 = dirección de los datos, R1 = A, R0 = vueltas que faltan,
;            R2 = producto parcial, R3 = producto leído de RES, R4 = 15.

.ORIG x3000
    LEA R5, A               ; no hay LD/ST relativos al PC: primero la dirección...
    LDW R1, R5, #0          ; ...y después la palabra. A = R5 + 0 bytes
    LDW R0, R5, #2          ; B = R5 + 2 bytes (las palabras ocupan 2 bytes)
    AND R2, R2, #0          ; producto = 0
SUMAR:
    ADD R2, R2, R1          ; producto = producto + A
    ADD R0, R0, #-1         ; una vuelta menos
    BRp SUMAR               ; repetir mientras queden vueltas
    STW R2, R5, #4          ; guardar el producto en RES = R5 + 4 bytes...
    LDW R3, R5, #4          ; ...y volver a leerlo

; Los inmediatos tienen 4 bits (-8..7): 15 se arma con tres sumas.
    AND R4, R4, #0
    ADD R4, R4, #7
    ADD R4, R4, #7
    ADD R4, R4, #1          ; R4 = 15
    CMP R3, R4              ; la ISA propia sí tiene CMP: fija N, Z y P
    BRnp FALLA
    LEA R0, MSG_OK
    TRAP x22                ; PUTS: imprime la cadena que empieza en R0
    HALT
FALLA:
    LEA R0, MSG_ERROR
    TRAP x22
    HALT

; Datos (A, B y RES, en ese orden: los desplazamientos de arriba dependen de él)
A:
    .FILL #5
B:
    .FILL #3
RES:
    .FILL #0
MSG_OK:
    .STRINGZ "OK: 5 x 3 = 15"
MSG_ERROR:
    .STRINGZ "ERROR"
.END
