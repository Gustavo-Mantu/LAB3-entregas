; driver C6 generado por benchmark_lc3 (C6-23)
.ORIG x3000
.EXTERNAL G27_MAIN_MENU_PROGRESO-MAIN_MENU
        LEA R0 BLOQUE
        LD R1 MENU
        JSRR R1
        HALT
MENU .FILL G27_MAIN_MENU_PROGRESO-MAIN_MENU
BLOQUE .FILL #1
        .FILL #23
        .FILL x55DC
        .FILL x0000
        .FILL #0
        .FILL #0
        .FILL #0
.END
