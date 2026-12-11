

    .ORIG x3000


; PASAJE DE num_A (Q3.12 -> Q7.8)
; *******************************

; [________________][_____num_A______] << 12
    LD R0 num_A
    LD R1 const_12
    AND R2 R2 #0
loop_1
    ADD R2 R2 R2
    ADD R0 R0 #0
    BRzp sk_1
    ADD R2 R2 #1
sk_1
    ADD R0 R0 R0
    ADD R1 R1 #-1
    BRp loop_1

; extension del signo
    LD R0 const_M12
    AND R0 R0 R2
    BRz sk_2
    NOT R2 R2
    ADD R2 R2 #1
sk_2

    ST R2 result_A


; Multiplicacion result_A * num_B
; *******************************

    LD R0 result_A
    LD R1 num_B

; sacamos signo del resultado y abs de operandos
    AND R2 R2 #0
    ADD R0 R0 #0
    BRzp sk_3
    NOT R2 R2
    NOT R0 R0
    ADD R0 R0 #1
sk_3
    ADD R1 R1 #0
    BRzp sk_4
    NOT R2 R2
    NOT R1 R1
    ADD R1 R1 #1
sk_4

; multiplicamos por sumas sucesivas
    AND R3 R3 #0    ; <- bits altos del resultado [30..15] (empieza en 15 por practicidad)
    AND R4 R4 #0    ; <- bits bajos del resultado [14..0]
    LD R5 const_msb
    NOT R5 R5

loop_2
    ADD R1 R1 #0
    BRnz break_2
    ADD R4 R4 R0
    BRzp sk_5
    ADD R3 R3 #1
    AND R4 R4 R5 
sk_5
    ADD R1 R1 #-1
    BR loop_2
break_2

; recomponemos lo del bit 15
    ADD R4 R4 R4

; desplazamos [R3 R4] << 7
    LD R0 const_7
loop_3
    ADD R3 R3 R3
    ADD R4 R4 #0
    BRzp sk_6
    ADD R3 R3 #1
sk_6
    ADD R4 R4 R4
    ADD R0 R0 #-1
    BRp loop_3

; signo
    ADD R2 R2 #0
    BRz sk_7
    NOT R3 R3
    ADD R3 R3 #1

sk_7

    ST R3 result_mult

    HALT

const_7         .FILL #7
const_12        .FILL #12
const_M12       .FILL x0800
const_msb       .FILL x8000
num_A           .FILL #12867    ; Q3.12 pi (3.141367)
num_B           .FILL #-695     ; Q7.8  e  (-2.714843)
result_A        .FILL #0
result_mult     .FILL #0

    .END