; =============================================================================
; División restoring con signo, a*2^s / b truncada hacia cero - LC-3 clásico.
; Benchmark comparativo, E5. Especificación: DIVIDIR de g10_division_larga.asm
; (benchmark original; este archivo no lo copia: es una implementación propia con el
; mismo contrato, el mismo algoritmo y la misma estrategia general).
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/division.py le antepone el
; driver y agrega .END, en memoria.
;
; Contrato (el mismo que programas/nativo/division_restoring.asm):
;   Entrada:  R0 = a, R1 = b   enteros con signo de 16 bits (x8000 incluido)
;             R2 = s           0..16 (fuera de ese rango, comportamiento no definido)
;   Salida:   R0 = truncar_hacia_cero(a * 2^s / b)
;             b = 0                 -> R0 = 0,     DIV_ESTADO = 1
;             cociente > 32767      -> R0 = x7FFF, DIV_ESTADO = 2
;             cociente < -32768     -> R0 = x8000, DIV_ESTADO = 2
;             si no                 -> DIV_ESTADO = 0   (-32768 no satura)
;   Preserva: R1-R5 (zona estática DIV_G1..DIV_G5, con ST/LD; no es reentrante)
;   R6:       no se usa.  R7: no se usa; al salir tiene la dirección de retorno.
;   Banderas NZP al volver: indefinidas.
;   Memoria:  escribe DIV_ESTADO (0 al entrar; 1 o 2 si hay error) y DIV_G1..DIV_G5.
;   Entrada por JSR/JSRR a DIVIDIR; vuelve con RET.
;
; Algoritmo (restoring, 16 vueltas fijas):
;   neg = signos distintos; A = |a|, B = |b| (sin signo: x8000 vale 32768)
;   (alta:baja) = (0:A) << s, un bit por vuelta
;   si alta >= B: desborde previo (el cociente no entra en 16 bits)
;   16 veces: (resto:coc) <<= 1; si resto >= x8000: resto -= B, coc += 1
;             si no: t = resto - B; si t >= 0: resto = t, coc += 1
;   signo y rango: positivo <= x7FFF; negativo <= x8000 (desborde posterior)
;
; Por qué no hace falta comparar sin signo:
;   - Antes de cada desplazamiento resto < B <= 32768, así que después de desplazar
;     resto <= 2B - 1 <= 65535: cabe en 16 bits sin signo.
;   - Si el bit 15 del resto es 1, resto >= 32768 >= B: se resta siempre (DIV_SIEMPRE),
;     y el resultado (resto - B <= B - 1) es exacto en 16 bits. Esta rama es un ATAJO del
;     original (g10, L_SIEMPRE), no una necesidad: la resta de prueba también daría
;     resto - B en [0, 32767], positivo, y la confirmaría. Se conserva por ser parte
;     del algoritmo original; cuesta menos instrucciones que el camino de prueba.
;   - Si es 0, resto <= 32767 y 1 <= B <= 32768: resto - B está en [-32768, 32766], no
;     desborda, y su signo dice exactamente si resto >= B. La resta solo se confirma
;     si ese signo es positivo o cero.
;   (Comprobado aparte, de forma exhaustiva, para todo B y todo resto previo < B.)
;   - Desborde previo: alta <= 32768 y B <= 32768; alta + (-B) en 16 bits es negativo si
;     y solo si alta < B (con B = x8000, -B = x8000; con alta = x8000 la suma da >= 0).
;
; Disposición (la misma en las dos ISA). Los bloques son rangos de direcciones
; contiguos que division.py mide por separado:
;   DIV_ERR  [DIV_DESB, DIV_ESTADO)  desborde y división por cero (antes de la entrada)
;   datos    DIV_ESTADO, DIV_K8000, DIV_G1..DIV_G5 (no se ejecutan)
;   DIV_P    [DIVIDIR, DIV_INI)      prólogo: guardar R1-R5
;   DIV_INI  [DIV_INI, DIV_PRE)      ESTADO = 0, b = 0, signo y magnitudes
;   DIV_PRE  [DIV_PRE, DIV_LAZO)     pre-desplazamiento de s bits y desborde previo
;   DIV_LAZO [DIV_LAZO, DIV_POST)    contador y 16 vueltas
;   DIV_POST [DIV_POST, DIV_E)       signo y desborde posterior
;   DIV_E    [DIV_E, DIV_RET]        epílogo: restaurar R1-R5 y RET
;
; Registros internos: R0 = baja / cociente, R1 = alta / resto, R2 = s / contador,
;   R3 = -B, R4 = temporal, R5 = signo (0 o -1, se alterna con NOT).
; =============================================================================

; ---- errores (solo se llega por salto; el bloque DIV_ERR empieza en DIV_DESB) ---
DIV_DESB
        AND R4, R4, #0
        ADD R4, R4, #2
        ST R4, DIV_ESTADO       ; ESTADO = 2
        LD R0, DIV_K8000        ; x8000
        ADD R5, R5, #0
        BRn DIV_E               ; cociente negativo: x8000
        NOT R0, R0              ; positivo: x7FFF
        BRnzp DIV_E
DIV_DIV0
        AND R0, R0, #0          ; R0 = 0
        AND R4, R4, #0
        ADD R4, R4, #1
        ST R4, DIV_ESTADO       ; ESTADO = 1
        BRnzp DIV_E

; ---- datos ------------------------------------------------------------------
DIV_ESTADO .FILL x5A5A          ; centinela: la rutina siempre lo sobrescribe
DIV_K8000  .FILL x8000
DIV_G1     .BLKW #1
DIV_G2     .BLKW #1
DIV_G3     .BLKW #1
DIV_G4     .BLKW #1
DIV_G5     .BLKW #1

; ---- rutina -----------------------------------------------------------------
DIVIDIR
        ST R1, DIV_G1
        ST R2, DIV_G2
        ST R3, DIV_G3
        ST R4, DIV_G4
        ST R5, DIV_G5
DIV_INI
        AND R5, R5, #0          ; signo = 0 y, a la vez, el 0 para ESTADO
        ST R5, DIV_ESTADO       ; ESTADO = 0
        ADD R1, R1, #0
        BRz DIV_DIV0
        BRp DIV_B_POS
        NOT R1, R1              ; B = |b| (x8000 queda x8000)
        ADD R1, R1, #1
        NOT R5, R5              ; alternar el signo
DIV_B_POS
        NOT R3, R1
        ADD R3, R3, #1          ; R3 = -B
        ADD R0, R0, #0
        BRzp DIV_PRE
        NOT R0, R0              ; A = |a|
        ADD R0, R0, #1
        NOT R5, R5
DIV_PRE
        AND R1, R1, #0          ; alta = 0
        ADD R2, R2, #0
        BRz DIV_PRE_FIN         ; s = 0
DIV_PRE_VUELTA
        ADD R1, R1, R1          ; alta << 1
        ADD R0, R0, #0
        BRzp DIV_PRE_B0
        ADD R1, R1, #1          ; bit 15 de baja -> bit 0 de alta
DIV_PRE_B0
        ADD R0, R0, R0          ; baja << 1
DIV_PRE_SIG
        ADD R2, R2, #-1
        BRp DIV_PRE_VUELTA
DIV_PRE_FIN
        ADD R4, R1, R3          ; alta - B
        BRzp DIV_DESB           ; alta >= B: desborde previo
DIV_LAZO
        AND R2, R2, #0
        ADD R2, R2, #-16        ; contador = -16
DIV_VUELTA
        ADD R0, R0, #0
        BRzp DIV_D0
        ADD R0, R0, R0          ; sale un 1 de la baja...
        ADD R1, R1, R1
        ADD R1, R1, #1          ; ...y entra al resto (N = bit 15 del resto)
        BRnzp DIV_CMP
DIV_D0
        ADD R0, R0, R0
        ADD R1, R1, R1          ; N = bit 15 del resto
DIV_CMP
        BRn DIV_SIEMPRE         ; resto >= x8000 >= B
        ADD R4, R1, R3          ; resta de prueba (resto <= x7FFF: no desborda)
        BRn DIV_SIG             ; resto < B: bit 0
        ADD R1, R4, #0          ; confirmar la resta
        ADD R0, R0, #1          ; bit del cociente = 1
        BRnzp DIV_SIG
DIV_SIEMPRE
        ADD R1, R1, R3          ; resto - B, exacto en 16 bits sin signo
        ADD R0, R0, #1
DIV_SIG
        ADD R2, R2, #1
        BRn DIV_VUELTA
DIV_POST
        ADD R5, R5, #0
        BRn DIV_NEG
        ADD R0, R0, #0          ; positivo: debe ser <= x7FFF
        BRn DIV_DESB
        BRnzp DIV_E
DIV_NEG
        ADD R0, R0, #0          ; negativo: debe ser <= x8000
        BRzp DIV_NEGAR
        ADD R4, R0, R0          ; R0 >= x8000: solo vale x8000 (R0 + R0 = 0)
        BRnp DIV_DESB
DIV_NEGAR
        NOT R0, R0
        ADD R0, R0, #1
DIV_E
        LD R1, DIV_G1
        LD R2, DIV_G2
        LD R3, DIV_G3
        LD R4, DIV_G4
        LD R5, DIV_G5
DIV_RET
        RET
