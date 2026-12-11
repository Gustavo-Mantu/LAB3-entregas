; =============================================================================
; FROMHEX: cadena hexadecimal -> valor de 16 bits - ISA nativa Lab3C. Benchmark comparativo, E7.
; Especificación: FROMHEX de g27_fromhex.asm.
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/fromhex.py le antepone el driver
; y agrega .END, en memoria.
;
; Contrato (el mismo que programas/lc3/fromhex.asm), salvo la representación:
;   Entrada:  R0 = dirección de la cadena: UN CARÁCTER POR BYTE (.STRINGZ), terminada en 0.
;   Salida:   R0 = valor; R5 = banderas: bit 0 INVALID_INPUT, bit 1 OVERFLOW, bits 15..2 en 0.
;   Preserva: R1-R4 (zona estática FH_R1..FH_R4). R6, R7: no se usan. Sin pila, TRAP ni
;             llamadas. Memoria: escribe FH_R1..FH_R4 y FH_INI. Vuelve con JMP R7.
;
; Algoritmo: el mismo que la versión LC-3 (ver su encabezado). Diferencias de EXPRESIÓN:
;   - LDBL lee un byte (con extensión de signo; actualiza NZP) y el puntero avanza 1 byte.
;     Como cada carácter ocupa 1 byte, puntero - inicio sigue siendo la cantidad de
;     caracteres y el umbral de OVERFLOW sigue siendo 4.
;   - Sin LD/ST relativos al PC (D3, D4):
;       * guardar: LEA R5, FH_R1 y STW con base R5 (R5 es salida: está libre al entrar;
;         después se pone en 0 para las banderas);
;       * cada constante: LEA Rk + LDW Rk, Rk, #0, con el propio registro destino como base;
;       * restaurar: LEA R4, FH_R1; LDW R1..R3 con base R4; LDW R4 al final. R5 y R7 no
;         se tocan.
;   - El inmediato es de 4 bits: "+ 10" se hace con ADD #7 y ADD #3 (D9: se conserva la
;     estructura "constante y + 10" del original).
;   - * 16: SHL R0, R0, #4. Banderas: OR R5, R5, #1 y OR R5, R5, #2.
;   - Prueba de OVERFLOW con SUB (resta de direcciones, no CMP: CMP compara con signo y
;     fallaría si la cadena cruza x8000).
;
; Disposición: la misma que en LC-3. Los datos van después de FH_ACUM (que termina en
; BRnzp) para que todos los LEA queden en -128..127 bytes.
; =============================================================================
FROMHEX:
    LEA R5, FH_R1           ; R5 = base temporal de la zona estática
    STW R1, R5, #0
    STW R2, R5, #2
    STW R3, R5, #4
    STW R4, R5, #6
    STW R0, R5, #8          ; FH_INI = dirección inicial
    ADD R1, R0, #0          ; R1 = puntero de recorrido (D5)
    AND R0, R0, #0          ; valor = 0
    AND R5, R5, #0          ; banderas = 0
FH_VACIA:
    LDBL R2, R1, #0
    BRnp FH_LEER            ; primer carácter distinto de 0
    OR R5, R5, #1           ; banderas |= INVALID
    BRnzp FH_E
FH_LEER:
    AND R2, R2, #0          ; desplazamiento = 0
    LDBL R3, R1, #0         ; c
    BRz FH_DESB             ; terminador
FH_DIG:
    LEA R4, FH_K0
    LDW R4, R4, #0
    ADD R4, R4, R3
    BRn FH_MIN              ; c < '0'
    LEA R4, FH_K9
    LDW R4, R4, #0
    ADD R4, R4, R3
    BRp FH_MIN              ; c > '9'
    LEA R2, FH_K0
    LDW R2, R2, #0          ; desplazamiento = -48
FH_MIN:
    LEA R4, FH_KA
    LDW R4, R4, #0
    ADD R4, R4, R3
    BRn FH_MAY              ; c < 'a'
    LEA R4, FH_KF
    LDW R4, R4, #0
    ADD R4, R4, R3
    BRp FH_MAY              ; c > 'f'
    LEA R2, FH_KA
    LDW R2, R2, #0
    ADD R2, R2, #7
    ADD R2, R2, #3          ; desplazamiento = -97 + 10
FH_MAY:
    LEA R4, FH_KUA
    LDW R4, R4, #0
    ADD R4, R4, R3
    BRn FH_VAL              ; c < 'A'
    LEA R4, FH_KUF
    LDW R4, R4, #0
    ADD R4, R4, R3
    BRp FH_VAL              ; c > 'F'
    LEA R2, FH_KUA
    LDW R2, R2, #0
    ADD R2, R2, #7
    ADD R2, R2, #3          ; desplazamiento = -65 + 10
FH_VAL:
    ADD R2, R2, #0
    BRnp FH_ACUM            ; desplazamiento != 0: dígito válido
    OR R5, R5, #1           ; banderas |= INVALID
    BRnzp FH_DESB
FH_ACUM:
    SHL R0, R0, #4          ; valor * 16
    ADD R0, R0, R3
    ADD R0, R0, R2          ; + dígito (c + desplazamiento)
    ADD R1, R1, #1          ; siguiente carácter (1 byte)
    BRnzp FH_LEER

; ---- datos (no se ejecutan: FH_ACUM termina con BRnzp) ----------------------
FH_R1:
    .FILL #0
FH_R2:
    .FILL #0
FH_R3:
    .FILL #0
FH_R4:
    .FILL #0
FH_INI:
    .FILL #0
FH_K0:
    .FILL #-48              ; -'0'
FH_K9:
    .FILL #-57              ; -'9'
FH_KA:
    .FILL #-97              ; -'a'
FH_KF:
    .FILL #-102             ; -'f'
FH_KUA:
    .FILL #-65              ; -'A'
FH_KUF:
    .FILL #-70              ; -'F'

FH_DESB:
    LEA R4, FH_INI
    LDW R4, R4, #0
    ADD R4, R4, #4
    SUB R4, R1, R4          ; puntero - (inicio + 4)
    BRnz FH_E
    OR R5, R5, #2           ; banderas |= OVERFLOW
FH_E:
    LEA R4, FH_R1
    LDW R1, R4, #0
    LDW R2, R4, #2
    LDW R3, R4, #4
    LDW R4, R4, #6          ; la base se restaura última
FH_RET:
    JMP R7
