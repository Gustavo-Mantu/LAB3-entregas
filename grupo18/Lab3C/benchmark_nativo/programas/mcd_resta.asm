; =============================================================================
; MCD por restas sucesivas (Euclides) - ISA nativa Lab3C. Benchmark comparativo, E2.
;
; Este archivo contiene SOLO la rutina (sin .ORIG ni .END): benchmark_comparativo/mcd.py
; le antepone el driver y le agrega .END, en memoria.
;
; Contrato (el mismo que programas/lc3/mcd_resta.asm):
;   Entrada:  R0 = A, R1 = B   enteros con signo de 16 bits, distintos de -32768
;   Salida:   R0 = MCD(|A|, |B|) >= 0
;             A = 0 -> |B|;  B = 0 -> |A|;  A = B = 0 -> 0
;   Destruye: R1
;   Preserva: R2-R7 (no se usan)
;   Entrada por JSR/JSRR a MCD; vuelve con JMP R7.
;
; Algoritmo: |A| y |B|; si A = 0 devuelve B; si B = 0 devuelve A; mientras A != B,
; resta el menor del mayor. La nativa compara con CMP (con signo, sin desborde) y
; resta con SUB, sin registro temporal. Cada vuelta que resta ejecuta 5 instrucciones.
; =============================================================================
MCD:
    CMP R0, #0              ; |A|
    BRzp MCD_A_POS
    NOT R0, R0
    ADD R0, R0, #1
MCD_A_POS:
    CMP R1, #0              ; |B|
    BRzp MCD_B_POS
    NOT R1, R1
    ADD R1, R1, #1
MCD_B_POS:
    CMP R0, #0              ; A = 0 -> devolver B
    BRnp MCD_A_NO_CERO
    ADD R0, R1, #0
    BRnzp MCD_FIN
MCD_A_NO_CERO:
    CMP R1, #0              ; B = 0 -> devolver A (ya está en R0)
    BRz MCD_FIN
MCD_BUCLE:
    CMP R0, R1
    BRz MCD_FIN             ; A = B: el MCD está en R0
    BRn MCD_B_MAYOR
    SUB R0, R0, R1          ; A > B: A = A - B
    BRnzp MCD_BUCLE
MCD_B_MAYOR:
    SUB R1, R1, R0          ; B > A: B = B - A
    BRnzp MCD_BUCLE
MCD_FIN:
    JMP R7
