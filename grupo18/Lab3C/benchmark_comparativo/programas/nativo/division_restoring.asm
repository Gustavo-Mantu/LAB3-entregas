; =============================================================================
; División restoring con signo, a*2^s / b truncada hacia cero - ISA nativa Lab3C.
; Benchmark comparativo, E5. Especificación: DIVIDIR de g10_division_larga.asm
; (benchmark original; este archivo no lo copia: es una implementación propia con el
; mismo contrato, el mismo algoritmo y la misma estrategia general).
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/division.py le antepone el
; driver y agrega .END, en memoria.
;
; Contrato (el mismo que programas/lc3/division_restoring.asm):
;   Entrada:  R0 = a, R1 = b   enteros con signo de 16 bits (x8000 incluido)
;             R2 = s           0..16 (fuera de ese rango, comportamiento no definido)
;   Salida:   R0 = truncar_hacia_cero(a * 2^s / b)
;             b = 0                 -> R0 = 0,     DIV_ESTADO = 1
;             cociente > 32767      -> R0 = x7FFF, DIV_ESTADO = 2
;             cociente < -32768     -> R0 = x8000, DIV_ESTADO = 2
;             si no                 -> DIV_ESTADO = 0   (-32768 no satura)
;   Preserva: R1-R5, en un marco de 10 bytes en la pila: [R6-10, R6-1]
;             (precondición: R6 apunta a una pila con al menos 10 bytes libres debajo)
;   R6:       vuelve con el mismo valor.  R7: no se usa; al salir tiene la dirección de
;             retorno.
;   Banderas NZP al volver: indefinidas.
;   Memoria:  escribe DIV_ESTADO (0 al entrar; 1 o 2 si hay error) y el marco de pila.
;   Entrada por JSR/JSRR a DIVIDIR; vuelve con JMP R7.
;
; Algoritmo: el mismo que la versión LC-3 (ver su encabezado, incluida la justificación
; de por qué no hace falta comparar sin signo y por qué DIV_SIEMPRE es un atajo del
; original y no una necesidad). Diferencias de EXPRESIÓN, no de algoritmo:
;   - Guardado en la pila con STW/LDW: sin ST relativo al PC, guardar en una zona
;     estática exige un registro base libre, y al entrar no hay ninguno.
;   - ESTADO con LEA + STW (no hay ST relativo al PC).
;   - Signo con XOR R5, R0, R1 (bit 15 = signos distintos) en lugar de alternarlo.
;   - Se guarda B (no -B) y se resta con SUB: mismo resultado y mismas banderas.
;   - Desplazamiento del par (alta:baja) sin ramas: SHR #15, SHL, SHL, OR.
;   - x8000 se arma en el registro (AND, ADD #1, SHL #15): no hay LD relativo al PC.
;   - Contador de -16 con dos ADD #-8 (el inmediato es de 4 bits).
;   Nunca se usa CMP para comparar magnitudes: CMP compara con signo, y B = x8000 o un
;   resto >= x8000 darían un resultado incorrecto.
;
; Disposición (la misma que en LC-3). DIV_ESTADO queda al alcance de todos los LEA
; (-128..127 bytes) porque está entre los bloques de error y la entrada.
;   DIV_ERR  [DIV_DESB, DIV_ESTADO)  desborde y división por cero (antes de la entrada)
;   datos    DIV_ESTADO (no se ejecuta)
;   DIV_P    [DIVIDIR, DIV_INI)      prólogo: marco de pila y guardar R1-R5
;   DIV_INI  [DIV_INI, DIV_PRE)      ESTADO = 0, signo, b = 0 y magnitudes
;   DIV_PRE  [DIV_PRE, DIV_LAZO)     pre-desplazamiento de s bits y desborde previo
;   DIV_LAZO [DIV_LAZO, DIV_POST)    contador y 16 vueltas
;   DIV_POST [DIV_POST, DIV_E)       signo y desborde posterior
;   DIV_E    [DIV_E, DIV_RET]        epílogo: restaurar R1-R5, liberar el marco y volver
;
; Registros internos: R0 = baja / cociente, R1 = alta / resto, R2 = s / contador,
;   R3 = B, R4 = temporal, R5 = a XOR b (bit 15 = cociente negativo).
; =============================================================================

; ---- errores (solo se llega por salto; el bloque DIV_ERR empieza en DIV_DESB) ---
DIV_DESB:
    AND R4, R4, #0
    ADD R4, R4, #2
    LEA R2, DIV_ESTADO
    STW R4, R2, #0          ; ESTADO = 2
    AND R0, R0, #0
    ADD R0, R0, #1
    SHL R0, R0, #15         ; x8000
    ADD R5, R5, #0
    BRn DIV_E               ; cociente negativo: x8000
    NOT R0, R0              ; positivo: x7FFF
    BRnzp DIV_E
DIV_DIV0:
    AND R0, R0, #0          ; R0 = 0
    AND R4, R4, #0
    ADD R4, R4, #1
    LEA R2, DIV_ESTADO
    STW R4, R2, #0          ; ESTADO = 1
    BRnzp DIV_E

; ---- datos ------------------------------------------------------------------
DIV_ESTADO:
    .FILL x5A5A             ; centinela: la rutina siempre lo sobrescribe

; ---- rutina -----------------------------------------------------------------
DIVIDIR:
    ADD R6, R6, #-8
    ADD R6, R6, #-2         ; marco de 10 bytes
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
    STW R5, R6, #8
DIV_INI:
    AND R5, R5, #0
    LEA R4, DIV_ESTADO
    STW R5, R4, #0          ; ESTADO = 0
    XOR R5, R0, R1          ; bit 15 = signos distintos
    ADD R3, R1, #0          ; R3 = b
    BRz DIV_DIV0
    BRp DIV_B_POS
    NOT R3, R3              ; B = |b| (x8000 queda x8000)
    ADD R3, R3, #1
DIV_B_POS:
    ADD R0, R0, #0
    BRzp DIV_PRE
    NOT R0, R0              ; A = |a|
    ADD R0, R0, #1
DIV_PRE:
    AND R1, R1, #0          ; alta = 0
    ADD R2, R2, #0
    BRz DIV_PRE_FIN         ; s = 0
DIV_PRE_VUELTA:
    SHR R4, R0, #15         ; bit 15 de baja
    SHL R1, R1, #1
    OR R1, R1, R4           ; alta = (alta << 1) | bit
    SHL R0, R0, #1          ; baja << 1
DIV_PRE_SIG:
    ADD R2, R2, #-1
    BRp DIV_PRE_VUELTA
DIV_PRE_FIN:
    SUB R4, R1, R3          ; alta - B
    BRzp DIV_DESB           ; alta >= B: desborde previo
DIV_LAZO:
    AND R2, R2, #0
    ADD R2, R2, #-8
    ADD R2, R2, #-8         ; contador = -16
DIV_VUELTA:
    SHR R4, R0, #15         ; bit que sale de la baja
    SHL R0, R0, #1
    SHL R1, R1, #1
    OR R1, R1, R4           ; resto = (resto << 1) | bit; N = bit 15 del resto
    BRn DIV_SIEMPRE         ; resto >= x8000 >= B
    SUB R4, R1, R3          ; resta de prueba (resto <= x7FFF: no desborda)
    BRn DIV_SIG             ; resto < B: bit 0
    ADD R1, R4, #0          ; confirmar la resta
    ADD R0, R0, #1          ; bit del cociente = 1
    BRnzp DIV_SIG
DIV_SIEMPRE:
    SUB R1, R1, R3          ; resto - B, exacto en 16 bits sin signo
    ADD R0, R0, #1
DIV_SIG:
    ADD R2, R2, #1
    BRn DIV_VUELTA
DIV_POST:
    ADD R5, R5, #0
    BRn DIV_NEG
    ADD R0, R0, #0          ; positivo: debe ser <= x7FFF
    BRn DIV_DESB
    BRnzp DIV_E
DIV_NEG:
    ADD R0, R0, #0          ; negativo: debe ser <= x8000
    BRzp DIV_NEGAR
    ADD R4, R0, R0          ; R0 >= x8000: solo vale x8000 (R0 + R0 = 0)
    BRnp DIV_DESB
DIV_NEGAR:
    NOT R0, R0
    ADD R0, R0, #1
DIV_E:
    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    LDW R5, R6, #8
    ADD R6, R6, #7
    ADD R6, R6, #3          ; R6 vuelve a su valor de entrada (+10; el inmediato llega a 7)
DIV_RET:
    JMP R7
