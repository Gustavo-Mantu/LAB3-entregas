; =============================================================================
; EXP_RAPIDA: potencia entera B^E por exponenciación binaria - LC-3 clásico.
; Benchmark comparativo, E10. Especificación: EXP_RAPIDA de g4_potencia.asm (benchmark
; original; este archivo no lo enlaza ni lo modifica: es una implementación propia, fiel a
; su algoritmo, a su orden de operaciones, a sus ramas y a su guardado estático; el
; original se mide aparte).
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/exp_rapida.py le antepone el
; driver y agrega .END, en memoria.
;
; Contrato (el mismo que programas/nativo/exp_rapida.asm, salvo el guardado):
;   Entrada:  R0 = B, R1 = E (enteros de 16 bits con signo).
;   Dominio:  E >= 0; B distinto de x8000 si E >= 1; B^E en [-32768, 32767]; 0^0 = 1.
;   Salida:   R0 = B^E exacto, en complemento a dos. Fuera del dominio no hay contrato.
;   Preserva: R1-R5 (zona estática EX_GR1..EX_GR5: NO es reentrante). R6: no se usa.
;             R7: no se usa; al volver contiene la dirección de retorno.
;             Banderas NZP al volver: no forman parte del contrato.
;   Memoria:  escribe EX_GR1..EX_GR5 y EX_PARIDAD. Sin pila.
;   Entrada por JSR/JSRR a EXP_RAPIDA; vuelve con RET.
;
; Algoritmo (el del original): R2 = |B|, R3 = E, R4 = 1; paridad del E ORIGINAL guardada.
;   Mientras R3 > 0: si R3 es impar, R4 = R4 * R2 (sumas sucesivas, R2 veces); R3 = R3 / 2
;   (restas sucesivas de 2); si R3 > 0, R2 = R2 * R2 (sumas sucesivas, R2 veces).
;   Al final R0 = R4, negado si B < 0 y E es impar.
;
; Bloques (rangos contiguos que exp_rapida.py mide por separado):
;   EX_P     [EXP_RAPIDA, EX_INI)    guardar R1-R5
;   EX_INI   [EX_INI, EX_LAZO)       copias, R4 = 1, paridad, |B|
;   EX_LAZO  [EX_LAZO, EX_MUL)       control: R3 > 0 y paridad de R3
;   EX_MUL   [EX_MUL, EX_MITAD)      R4 = R4 * R2
;   EX_MITAD [EX_MITAD, EX_CUAD)     R3 = R3 / 2 por restas y prueba de salida
;   EX_CUAD  [EX_CUAD, EX_POST)      R2 = R2 * R2 y vuelta al control
;   EX_POST  [EX_POST, EX_E)         R0 = R4 y signo
;   EX_E     [EX_E, EX_RET]          restaurar R1-R5 y RET
;
; Registros: R0 = temporal / producto / resultado, R1 = contador / dividendo, R2 = base de
;   trabajo, R3 = exponente de trabajo, R4 = acumulador, R5 = signo de B.
; =============================================================================
EXP_RAPIDA
        ST R1, EX_GR1
        ST R2, EX_GR2
        ST R3, EX_GR3
        ST R4, EX_GR4
        ST R5, EX_GR5
EX_INI
        ADD R2, R0, #0          ; R2 = base
        ADD R3, R1, #0          ; R3 = exponente
        AND R4, R4, #0
        ADD R4, R4, #1          ; R4 = 1
        AND R0, R3, #1          ; paridad del exponente original
        ST R0, EX_PARIDAD
        AND R5, R5, #0          ; R5 = 0: base positiva
        ADD R2, R2, #0
        BRzp EX_LAZO
        ADD R5, R5, #1          ; base negativa
        NOT R2, R2
        ADD R2, R2, #1          ; R2 = |base|
EX_LAZO
        ADD R3, R3, #0
        BRnz EX_POST            ; exponente <= 0: termina
        AND R0, R3, #1
        BRz EX_MITAD            ; par: no multiplica
EX_MUL
        AND R0, R0, #0          ; producto = 0
        ADD R1, R2, #0          ; contador = R2
EX_MLAZO1
        ADD R1, R1, #0
        BRnz EX_MFIN1
        ADD R0, R0, R4          ; producto += acumulador
        ADD R1, R1, #-1
        BR EX_MLAZO1
EX_MFIN1
        ADD R4, R0, #0          ; R4 = R4 * R2
EX_MITAD
        AND R0, R0, #0          ; cociente = 0
        ADD R1, R3, #0          ; dividendo
EX_DLAZO
        ADD R1, R1, #-2
        BRn EX_DFIN
        ADD R0, R0, #1          ; cociente++
        BR EX_DLAZO
EX_DFIN
        ADD R3, R0, #0          ; R3 = R3 / 2
        ADD R3, R3, #0
        BRnz EX_POST            ; nuevo exponente 0: termina
EX_CUAD
        AND R0, R0, #0          ; producto = 0
        ADD R1, R2, #0          ; contador = R2
EX_MLAZO2
        ADD R1, R1, #0
        BRnz EX_MFIN2
        ADD R0, R0, R2          ; producto += base
        ADD R1, R1, #-1
        BR EX_MLAZO2
EX_MFIN2
        ADD R2, R0, #0          ; R2 = R2 * R2
        BR EX_LAZO
EX_POST
        ADD R0, R4, #0          ; resultado absoluto
        ADD R5, R5, #0
        BRz EX_E                ; base positiva
        LD R1, EX_PARIDAD
        ADD R1, R1, #0
        BRz EX_E                ; exponente par
        NOT R0, R0
        ADD R0, R0, #1          ; resultado negativo
EX_E
        LD R1, EX_GR1
        LD R2, EX_GR2
        LD R3, EX_GR3
        LD R4, EX_GR4
        LD R5, EX_GR5
EX_RET
        RET

; ---- datos del módulo -------------------------------------------------------
EX_PARIDAD .FILL #0
EX_GR1     .FILL #0
EX_GR2     .FILL #0
EX_GR3     .FILL #0
EX_GR4     .FILL #0
EX_GR5     .FILL #0
