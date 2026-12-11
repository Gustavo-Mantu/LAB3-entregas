; driver C6 generado por benchmark_lc3 (C6-18)
.ORIG x3000
.EXTERNAL G27_MAIN_MENU_PROGRESO-MAIN_MENU
        LEA R0 BLOQUE
        LD R1 MENU
        JSRR R1
        HALT
MENU .FILL G27_MAIN_MENU_PROGRESO-MAIN_MENU
BLOQUE .FILL #1
        .FILL #18
        .FILL x2000
        .FILL x599A
        .FILL #0
        .FILL #0
        .FILL #0
.END
