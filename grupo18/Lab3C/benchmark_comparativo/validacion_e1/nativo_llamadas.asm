; Validación E1 (ISA nativa): lo mismo que lc3_llamadas.asm. Para guardar R7 hace falta
; LEA + STW (no hay carga PC-relativa); el retorno es JMP R7.
;
; Traza esperada (calculada a mano):
;   driver:  AND, ADD               R0 = 2
;            JSR AUX                (llamada directa del driver)
;     AUX:   ADD R0,R0,R0, JMP R7   R0 = 4
;            JSR RUTINA
;     RUTINA: ADD #1, LEA R3, STW R7, JSR AUX, [AUX: ADD, JMP R7], LDW R7, JMP R7
;                                   R0 = 5, después 10
;            HALT
; Total 15: driver 5 + AUX desde el driver 2 + RUTINA 6 + AUX desde la rutina 2.
; Por mnemónico (total): AND 1, ADD 4, JSR 3, JMP 3, LEA 1, STW 1, LDW 1, HALT 1.
; Ventana por llamada a RUTINA: 8 (RUTINA 6 + AUX 2); fuera: 7.
;   dentro: ADD 2, LEA 1, STW 1, JSR 1, LDW 1, JMP 2. Lecturas 1, escrituras 1.
; Ventana por rangos [RUTINA, GUARDA_R7): 6 (no incluye AUX).
; Ventana por rangos RUTINA + AUX: 10 (incluye también la llamada directa del driver).
.ORIG x3000
    AND R0, R0, #0
    ADD R0, R0, #2
    JSR AUX
    JSR RUTINA
    HALT
RUTINA:
    ADD R0, R0, #1
    LEA R3, GUARDA_R7
    STW R7, R3, #0
    JSR AUX
    LDW R7, R3, #0
    JMP R7
GUARDA_R7:
    .FILL #0
AUX:
    ADD R0, R0, R0
    JMP R7
FIN_AUX:
    .FILL #0
.END
