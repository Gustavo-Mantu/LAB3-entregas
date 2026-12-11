; Validación E1 (ISA nativa): lo mismo que lc3_basico.asm. La nativa no tiene carga
; PC-relativa: la dirección de los datos se obtiene con LEA y se usa LDW/STW.
;
; Traza esperada (calculada a mano):
;   AND, ADD                    R0 = 3 (P)
;   BRz NUNCA                   no tomado (P)
;   BRp SIGUE                   TOMADO; el destino es la instrucción siguiente
;   LEA R3, DATO                dirección de DATO (no toca banderas ni memoria)
;   LDW R1, R3, #0              lectura: R1 = 5
;   AND R2                      R2 = 0
;   3 vueltas de ADD, ADD, BRp  BRp tomado 2 veces, no tomado 1; R2 = 15, R0 = 0
;   STW R2, R3, #2              escritura en RES (DATO + 2 bytes): RES = 15
;   HALT
; Total: 7 + 9 + 2 = 18 instrucciones.
; Por mnemónico: AND 2, ADD 7, BR 5, LEA 1, LDW 1, STW 1, HALT 1.
; BR ejecutados 5, tomados 3. Lecturas 1, escrituras 1.
.ORIG x3000
    AND R0, R0, #0
    ADD R0, R0, #3
    BRz NUNCA
    BRp SIGUE
SIGUE:
    LEA R3, DATO
    LDW R1, R3, #0
    AND R2, R2, #0
BUCLE:
    ADD R2, R2, R1
    ADD R0, R0, #-1
    BRp BUCLE
    STW R2, R3, #2
    HALT
NUNCA:
    HALT
DATO:
    .FILL #5
RES:
    .FILL #0
.END
