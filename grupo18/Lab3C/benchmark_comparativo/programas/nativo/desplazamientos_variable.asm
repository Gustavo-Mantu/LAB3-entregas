; =============================================================================
; Desplazamientos con cantidad VARIABLE - ISA nativa Lab3C. Benchmark comparativo, E3.
;
; Solo las rutinas (sin .ORIG ni .END): benchmark_comparativo/desplazamientos.py les
; antepone el driver y agrega .END, en memoria.
;
; SHL, SHR y SAR nativas solo aceptan una cantidad INMEDIATA sin signo de 4 bits
; (simulator/isa.py: SHIFT_AMOUNT; M = 1). Con la cantidad en un registro, cada rutina
; descompone n en binario: lleva el bit 3 de n al signo con SHL R1,R1,#12 y aplica el
; desplazamiento fijo de 8, 4, 2 y 1 posiciones según los bits 3, 2, 1 y 0.
;
; Contrato (el mismo que programas/lc3/desplazamientos_variable.asm):
;   SHLV, SHRV, SARV
;   Entrada:  R0 = A (palabra de 16 bits), R1 = n (0..15; fuera de rango lo rechaza
;             desplazamientos.py antes de ensamblar)
;   Salida:   R0 = SHL(A,n) / SHR(A,n) / SAR(A,n)
;   Destruye: R1. El contrato común permite destruir R1-R3 y exige preservar R4-R7;
;             estas rutinas no usan R2 ni R3.
;   Entrada por JSR/JSRR; vuelve con JMP R7.
; Instrucciones: 9 + (cantidad de bits en 1 de n), para las tres.
; =============================================================================
SHLV:
    SHL R1, R1, #12         ; bit 3 de n -> bit 15
    BRzp SHLV_4
    SHL R0, R0, #8
SHLV_4:
    SHL R1, R1, #1          ; bit 2 -> bit 15
    BRzp SHLV_2
    SHL R0, R0, #4
SHLV_2:
    SHL R1, R1, #1          ; bit 1 -> bit 15
    BRzp SHLV_1
    SHL R0, R0, #2
SHLV_1:
    SHL R1, R1, #1          ; bit 0 -> bit 15
    BRzp SHLV_FIN
    SHL R0, R0, #1
SHLV_FIN:
    JMP R7

SHRV:
    SHL R1, R1, #12
    BRzp SHRV_4
    SHR R0, R0, #8
SHRV_4:
    SHL R1, R1, #1
    BRzp SHRV_2
    SHR R0, R0, #4
SHRV_2:
    SHL R1, R1, #1
    BRzp SHRV_1
    SHR R0, R0, #2
SHRV_1:
    SHL R1, R1, #1
    BRzp SHRV_FIN
    SHR R0, R0, #1
SHRV_FIN:
    JMP R7

SARV:
    SHL R1, R1, #12
    BRzp SARV_4
    SAR R0, R0, #8
SARV_4:
    SHL R1, R1, #1
    BRzp SARV_2
    SAR R0, R0, #4
SARV_2:
    SHL R1, R1, #1
    BRzp SARV_1
    SAR R0, R0, #2
SARV_1:
    SHL R1, R1, #1
    BRzp SARV_FIN
    SAR R0, R0, #1
SARV_FIN:
    JMP R7
