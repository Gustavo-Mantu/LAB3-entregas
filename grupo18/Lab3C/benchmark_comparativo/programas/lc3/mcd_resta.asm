; =============================================================================
; MCD por restas sucesivas (Euclides) - LC-3 clásico. Benchmark comparativo, E2.
;
; Este archivo contiene SOLO la rutina (sin .ORIG ni .END): benchmark_comparativo/mcd.py
; le antepone el driver y le agrega .END, en memoria.
;
; Contrato (el mismo que programas/nativo/mcd_resta.asm):
;   Entrada:  R0 = A, R1 = B   enteros con signo de 16 bits, distintos de -32768
;   Salida:   R0 = MCD(|A|, |B|) >= 0
;             A = 0 -> |B|;  B = 0 -> |A|;  A = B = 0 -> 0
;   Destruye: R1
;   Preserva: R2-R7 (R2 se guarda en MCD_GUARDA_R2; R3-R7 no se usan)
;   Entrada por JSR/JSRR a MCD; vuelve con RET.
;
; Algoritmo: |A| y |B|; si A = 0 devuelve B; si B = 0 devuelve A; mientras A != B,
; resta el menor del mayor. LC-3 no tiene SUB ni CMP: el bucle guarda -B en R1 y
; calcula A - B con una sola ADD en R2. Si B > A, el nuevo -B es -(B - A) = A - B,
; que ya está en R2. Cada vuelta que resta ejecuta 5 instrucciones, igual que la nativa.
; =============================================================================
MCD     ST R2, MCD_GUARDA_R2
        ADD R0, R0, #0          ; |A|
        BRzp MCD_A_POS
        NOT R0, R0
        ADD R0, R0, #1
MCD_A_POS
        ADD R1, R1, #0          ; |B|
        BRzp MCD_B_POS
        NOT R1, R1
        ADD R1, R1, #1
MCD_B_POS
        ADD R0, R0, #0          ; A = 0 -> devolver B
        BRnp MCD_A_NO_CERO
        ADD R0, R1, #0
        BRnzp MCD_FIN
MCD_A_NO_CERO
        ADD R1, R1, #0          ; B = 0 -> devolver A (ya está en R0)
        BRz MCD_FIN
        NOT R1, R1              ; R1 = -B
        ADD R1, R1, #1
MCD_BUCLE
        ADD R2, R0, R1          ; R2 = A - B
        BRz MCD_FIN             ; A = B: el MCD está en R0
        BRn MCD_B_MAYOR
        ADD R0, R2, #0          ; A > B: A = A - B
        BRnzp MCD_BUCLE
MCD_B_MAYOR
        ADD R1, R2, #0          ; B > A: B = B - A, es decir -B = A - B
        BRnzp MCD_BUCLE
MCD_FIN LD R2, MCD_GUARDA_R2
        RET
MCD_GUARDA_R2 .FILL #0
