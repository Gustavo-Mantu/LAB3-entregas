; Validación E1 (LC-3): llamada a subrutina y auxiliar FUERA del rango de la rutina.
; El driver también llama al auxiliar directamente, para comprobar que la ventana por
; llamada excluye esa llamada y la ventana por rangos no.
;
; Traza esperada (calculada a mano):
;   driver:  AND, ADD               R0 = 2
;            JSR AUX                (llamada directa del driver)
;     AUX:   ADD R0,R0,R0, RET      R0 = 4
;            JSR RUTINA
;     RUTINA: ADD #1, ST R7, JSR AUX, [AUX: ADD, RET], LD R7, RET
;                                   R0 = 5, después 10
;            HALT
; Total 14: driver 5 (AND, ADD, JSR, JSR, HALT) + AUX desde el driver 2
;           + RUTINA 5 + AUX desde la rutina 2.
; Por mnemónico (total): AND 1, ADD 4, JSR 3, JMP 3 (los RET), ST 1, LD 1, TRAP 1.
; Ventana por llamada a RUTINA: 7 (RUTINA 5 + AUX 2); fuera: 7.
;   dentro: ADD 2, ST 1, JSR 1, LD 1, JMP 2. Lecturas 1, escrituras 1.
; Ventana por rangos [RUTINA, GUARDA_R7): 5 (no incluye AUX).
; Ventana por rangos RUTINA + AUX: 9 (incluye también la llamada directa del driver).
        .ORIG x3000
        AND R0, R0, #0
        ADD R0, R0, #2
        JSR AUX
        JSR RUTINA
        HALT
RUTINA  ADD R0, R0, #1
        ST R7, GUARDA_R7
        JSR AUX
        LD R7, GUARDA_R7
        RET
GUARDA_R7 .FILL #0
AUX     ADD R0, R0, R0
        RET
FIN_AUX .FILL #0
        .END
