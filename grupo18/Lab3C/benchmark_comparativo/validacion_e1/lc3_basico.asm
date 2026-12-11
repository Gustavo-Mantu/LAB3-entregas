; Validación E1 (LC-3): aritmética, BR no tomado, BR tomado hacia la instrucción
; siguiente, bucle, una lectura, una escritura y HALT.
;
; Traza esperada (calculada a mano):
;   AND, ADD                    R0 = 3 (P)
;   BRz NUNCA                   no tomado (P)
;   BRp SIGUE                   TOMADO; el destino es la instrucción siguiente
;   LD R1, DATO                 lectura: R1 = 5
;   AND R2                      R2 = 0
;   3 vueltas de ADD, ADD, BRp  BRp tomado 2 veces, no tomado 1; R2 = 15, R0 = 0
;   ST R2, RES                  escritura: RES = 15
;   HALT                        TRAP x25
; Total: 6 + 9 + 2 = 17 instrucciones.
; Por mnemónico: AND 2, ADD 7, BR 5, LD 1, ST 1, TRAP 1.
; BR ejecutados 5, tomados 3. Lecturas 1, escrituras 1.
        .ORIG x3000
        AND R0, R0, #0
        ADD R0, R0, #3
        BRz NUNCA
        BRp SIGUE
SIGUE   LD R1, DATO
        AND R2, R2, #0
BUCLE   ADD R2, R2, R1
        ADD R0, R0, #-1
        BRp BUCLE
        ST R2, RES
        HALT
NUNCA   HALT
DATO    .FILL #5
RES     .FILL #0
        .END
