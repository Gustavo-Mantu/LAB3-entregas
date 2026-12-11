; driver C6 generado por benchmark_lc3 (C6-09)
.ORIG x3000
.EXTERNAL G27_MAIN_MENU_PROGRESO-MAIN_MENU
        LEA R0 BLOQUE
        LD R1 MENU
        JSRR R1
        HALT
MENU .FILL G27_MAIN_MENU_PROGRESO-MAIN_MENU
BLOQUE .FILL #1
        .FILL #9
        .FILL x0004
        .FILL x5B63
        .FILL #0
        .FILL #0
        .FILL #0
.END
