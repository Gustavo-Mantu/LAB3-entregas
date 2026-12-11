; =============================================================================
; FROMHEX: cadena hexadecimal -> valor de 16 bits - LC-3 clásico. Benchmark comparativo, E7.
; Especificación: FROMHEX de g27_fromhex.asm (benchmark original; este archivo no lo copia:
; es una implementación propia con el mismo algoritmo; el original se mide aparte).
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/fromhex.py le antepone el driver
; y agrega .END, en memoria.
;
; Contrato (el mismo que programas/nativo/fromhex.asm):
;   Entrada:  R0 = dirección de la cadena: UN CARÁCTER POR PALABRA, terminada en 0.
;   Salida:   R0 = valor; R5 = banderas: bit 0 INVALID_INPUT, bit 1 OVERFLOW, bits 15..2 en 0.
;   Válidos:  0-9, a-f, A-F. Cualquier otro carácter: INVALID y se corta ahí.
;   Vacía:    R0 = 0, R5 = 1.
;   OVERFLOW: más de 4 dígitos válidos consumidos (cantidad de dígitos, no valor).
;   Preserva: R1-R4 (zona estática FH_R1..FH_R4; no es reentrante). R6, R7: no se usan.
;   Memoria:  escribe FH_R1..FH_R4 y FH_INI (dirección inicial). No usa pila, ni TRAP, ni
;             llamadas. Entrada por JSR/JSRR a FROMHEX; vuelve con RET.
;   (Contractual: R5 siempre y R0 en cadenas válidas de 1 a 4 dígitos. El valor de R0 con
;   INVALID u OVERFLOW se DEDUCE del original: dígitos consumidos, mód 2^16.)
;
; Algoritmo (el del original, con D5: la dirección inicial se guarda en FH_INI porque la
; usa la prueba de OVERFLOW; el puntero de recorrido se inicializa con ADD R1,R0,#0 en lugar
; de releerla de memoria):
;   si el primer carácter es 0: INVALID, fin
;   bucle: R2 = 0; c = carácter; si c = 0: salir
;          tres pruebas de rango, en secuencia (no excluyentes), con constantes negativas:
;            '0'..'9' -> R2 = -48;  'a'..'f' -> R2 = -97 + 10;  'A'..'F' -> R2 = -65 + 10
;          si R2 = 0: INVALID y salir
;          R0 = R0 * 16 + c + R2; avanzar 1 carácter
;   si (puntero - inicio - 4) > 0: OVERFLOW
;
; Disposición (la misma en las dos ISA). Bloques medidos por separado:
;   FH_P     [FROMHEX, FH_VACIA)   guardar R1-R4 y el inicio; R1, R0, R5
;   FH_VACIA [FH_VACIA, FH_LEER)   primer carácter = 0
;   FH_LEER  [FH_LEER, FH_DIG)     cabeza del bucle
;   FH_DIG   [FH_DIG, FH_MIN)      rango de dígitos
;   FH_MIN   [FH_MIN, FH_MAY)      rango de minúsculas
;   FH_MAY   [FH_MAY, FH_VAL)      rango de mayúsculas
;   FH_VAL   [FH_VAL, FH_ACUM)     carácter inválido
;   FH_ACUM  [FH_ACUM, FH_R1)      R0 * 16 + dígito y avance
;   datos    FH_R1 .. FH_KUF       (no se ejecutan)
;   FH_DESB  [FH_DESB, FH_E)       prueba de OVERFLOW
;   FH_E     [FH_E, FH_RET]        restaurar R1-R4 y RET
; =============================================================================
FROMHEX
        ST R1, FH_R1
        ST R2, FH_R2
        ST R3, FH_R3
        ST R4, FH_R4
        ST R0, FH_INI           ; dirección inicial (la usa FH_DESB)
        ADD R1, R0, #0          ; R1 = puntero de recorrido (D5)
        AND R0, R0, #0          ; valor = 0
        AND R5, R5, #0          ; banderas = 0
FH_VACIA
        LDR R2, R1, #0
        BRnp FH_LEER            ; primer carácter distinto de 0
        NOT R5, R5
        AND R5, R5, #-2
        NOT R5, R5              ; banderas |= INVALID
        BRnzp FH_E
FH_LEER
        AND R2, R2, #0          ; desplazamiento = 0
        LDR R3, R1, #0          ; c
        BRz FH_DESB             ; terminador
FH_DIG
        LD R4, FH_K0
        ADD R4, R4, R3
        BRn FH_MIN              ; c < '0'
        LD R4, FH_K9
        ADD R4, R4, R3
        BRp FH_MIN              ; c > '9'
        LD R2, FH_K0            ; desplazamiento = -48
FH_MIN
        LD R4, FH_KA
        ADD R4, R4, R3
        BRn FH_MAY              ; c < 'a'
        LD R4, FH_KF
        ADD R4, R4, R3
        BRp FH_MAY              ; c > 'f'
        LD R2, FH_KA
        ADD R2, R2, #10         ; desplazamiento = -97 + 10
FH_MAY
        LD R4, FH_KUA
        ADD R4, R4, R3
        BRn FH_VAL              ; c < 'A'
        LD R4, FH_KUF
        ADD R4, R4, R3
        BRp FH_VAL              ; c > 'F'
        LD R2, FH_KUA
        ADD R2, R2, #10         ; desplazamiento = -65 + 10
FH_VAL
        ADD R2, R2, #0
        BRnp FH_ACUM            ; desplazamiento != 0: dígito válido
        NOT R5, R5
        AND R5, R5, #-2
        NOT R5, R5              ; banderas |= INVALID
        BRnzp FH_DESB
FH_ACUM
        ADD R0, R0, R0
        ADD R0, R0, R0
        ADD R0, R0, R0
        ADD R0, R0, R0          ; valor * 16
        ADD R0, R0, R3
        ADD R0, R0, R2          ; + dígito (c + desplazamiento)
        ADD R1, R1, #1          ; siguiente carácter (1 palabra)
        BRnzp FH_LEER

; ---- datos (no se ejecutan: FH_ACUM termina con BRnzp) ----------------------
FH_R1   .FILL #0
FH_R2   .FILL #0
FH_R3   .FILL #0
FH_R4   .FILL #0
FH_INI  .FILL #0
FH_K0   .FILL #-48              ; -'0'
FH_K9   .FILL #-57              ; -'9'
FH_KA   .FILL #-97              ; -'a'
FH_KF   .FILL #-102             ; -'f'
FH_KUA  .FILL #-65              ; -'A'
FH_KUF  .FILL #-70              ; -'F'

FH_DESB
        LD R4, FH_INI
        ADD R4, R4, #4
        NOT R4, R4
        ADD R4, R4, #1
        ADD R4, R4, R1          ; puntero - (inicio + 4)
        BRnz FH_E
        NOT R5, R5
        AND R5, R5, #-3
        NOT R5, R5              ; banderas |= OVERFLOW
FH_E
        LD R1, FH_R1
        LD R2, FH_R2
        LD R3, FH_R3
        LD R4, FH_R4
FH_RET
        RET
