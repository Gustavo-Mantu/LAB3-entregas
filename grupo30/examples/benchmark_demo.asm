; benchmark_demo.asm - Demostración de la ISA Skynet (16 bits)
; Calcula: (16384 * 8192) en Q1.14 (1.0 * 0.5 = 0.5 -> 8192) usando MULQ
; Luego divide 8192 / 16384 en Q1.14 (0.5 / 1.0 = 0.5 -> 8192) usando DIVQ
; Y muestra "OK" seguido de PUTI

.ORIG x3000
    LEA R0, MSG_HELLO
    PUTS

    ; MULQ en Q1.14: R1 = 16384 (1.0), R2 = 8192 (0.5)
    LD R1, VAL_UNO
    LD R2, VAL_MEDIO
    MULQ R1, R2, #14        ; R1 = (16384 * 8192) >> 14 = 8192

    ; DIVQ en Q1.14: R1 (8192) / R2 (16384) = 8192
    LD R2, VAL_UNO
    DIVQ R1, R2, #14        ; R1 = (8192 << 14) / 16384 = 8192

    ; Llamada a subrutina con PUSHM / POPM
    JSR IMPRIMIR_RESULTADO

    HALT

IMPRIMIR_RESULTADO:
    PUSHM {R1, R7}
    ADD R0, R1, #0          ; R0 = R1 (8192)
    PUTI
    LEA R0, MSG_NL
    PUTS
    POPM {R1, R7}
    RET

MSG_HELLO:
    .STRINGZ "Test Q1.14: "
    .BYTE 0                 ; Alineación para que MSG_NL quede en dirección par
MSG_NL:
    .STRINGZ "\n"
VAL_UNO:
    .FILL #16384
VAL_MEDIO:
    .FILL #8192
.END
