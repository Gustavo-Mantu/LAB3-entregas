; =============================================================================
; Desplazamientos con cantidad VARIABLE - LC-3 clásico. Benchmark comparativo, E3.
;
; Solo las rutinas (sin .ORIG ni .END): benchmark_comparativo/desplazamientos.py les
; antepone el driver y agrega .END, en memoria.
;
; LC-3 no tiene instrucciones de desplazamiento.
;   SHLV  misma descomposición binaria que la nativa: prueba los bits 3, 2, 1 y 0 de n con
;         AND y suma R0 consigo mismo 8, 4, 2 y 1 veces (ADD R0,R0,R0 = desplazar 1).
;         Instrucciones: 9 + n.
;   SHRV  LC-3 no tiene desplazamiento a derecha. Rota R0 a la IZQUIERDA 16 - n veces
;         (cada rotación: el bit 15 entra por el bit 0) y deja los 16 - n bits bajos con
;         una máscara leída de la tabla DESP_MASCARAS. Es otro algoritmo que el de la
;         nativa: la comparación de SHR y SAR variables es de nivel 2 (mejor
;         implementación razonable de cada ISA).
;         Instrucciones: n = 0 -> 3; si no, 8 + 6 * (16 - n).
;   SARV  Si A < 0, usa SAR(A,n) = NOT(SHR(NOT A, n)); si no, SAR = SHR.
;         Instrucciones: n = 0 -> 3; si no, 12 + 6 * (16 - n), más 2 si A < 0.
;
; Contrato (el mismo que programas/nativo/desplazamientos_variable.asm):
;   Entrada:  R0 = A (palabra de 16 bits), R1 = n (0..15; fuera de rango lo rechaza
;             desplazamientos.py antes de ensamblar)
;   Salida:   R0 = SHL(A,n) / SHR(A,n) / SAR(A,n)
;   Destruye: R1-R3 (SHLV usa R2; SHRV usa R1 y R2; SARV usa R1, R2 y R3)
;   Preserva: R4-R7
;   Entrada por JSR/JSRR; vuelve con RET.
; =============================================================================
SHLV    AND R2, R1, #8          ; bit 3 de n
        BRz SHLV_4
        ADD R0, R0, R0
        ADD R0, R0, R0
        ADD R0, R0, R0
        ADD R0, R0, R0
        ADD R0, R0, R0
        ADD R0, R0, R0
        ADD R0, R0, R0
        ADD R0, R0, R0
SHLV_4  AND R2, R1, #4          ; bit 2
        BRz SHLV_2
        ADD R0, R0, R0
        ADD R0, R0, R0
        ADD R0, R0, R0
        ADD R0, R0, R0
SHLV_2  AND R2, R1, #2          ; bit 1
        BRz SHLV_1
        ADD R0, R0, R0
        ADD R0, R0, R0
SHLV_1  AND R2, R1, #1          ; bit 0
        BRz SHLV_FIN
        ADD R0, R0, R0
SHLV_FIN RET

SHRV    ADD R1, R1, #0          ; n = 0: R0 queda igual
        BRz SHRV_FIN
        LEA R2, DESP_MASCARAS
        ADD R2, R2, R1
        LDR R2, R2, #0          ; R2 = máscara de los 16 - n bits bajos
        ADD R1, R1, #-16        ; contador: n - 16 (sube hasta 0: 16 - n rotaciones)
SHRV_ROT ADD R0, R0, #0         ; N = bit 15 de R0
        BRn SHRV_UNO
        ADD R0, R0, R0          ; rotar: entra 0
        BRnzp SHRV_SIG
SHRV_UNO ADD R0, R0, R0         ; rotar: entra 1
        ADD R0, R0, #1
SHRV_SIG ADD R1, R1, #1
        BRn SHRV_ROT
        AND R0, R0, R2
SHRV_FIN RET

SARV    ADD R1, R1, #0          ; n = 0: R0 queda igual
        BRz SARV_FIN
        ADD R3, R0, #0          ; R3 = A (para recordar el signo)
        BRzp SARV_POS
        NOT R0, R0              ; A < 0: desplazar NOT A
SARV_POS LEA R2, DESP_MASCARAS
        ADD R2, R2, R1
        LDR R2, R2, #0
        ADD R1, R1, #-16
SARV_ROT ADD R0, R0, #0
        BRn SARV_UNO
        ADD R0, R0, R0
        BRnzp SARV_SIG
SARV_UNO ADD R0, R0, R0
        ADD R0, R0, #1
SARV_SIG ADD R1, R1, #1
        BRn SARV_ROT
        AND R0, R0, R2
        ADD R3, R3, #0
        BRzp SARV_FIN
        NOT R0, R0              ; A < 0: NOT del resultado
SARV_FIN RET

; Máscara de los 16 - n bits bajos, indexada por n (n = 0 no se usa).
DESP_MASCARAS .FILL xFFFF
        .FILL x7FFF
        .FILL x3FFF
        .FILL x1FFF
        .FILL x0FFF
        .FILL x07FF
        .FILL x03FF
        .FILL x01FF
        .FILL x00FF
        .FILL x007F
        .FILL x003F
        .FILL x001F
        .FILL x000F
        .FILL x0007
        .FILL x0003
        .FILL x0001
