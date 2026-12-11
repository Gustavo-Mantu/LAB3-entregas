; =============================================================================
; EXP_RAPIDA: potencia entera B^E por exponenciación binaria - ISA nativa Lab3C.
; Benchmark comparativo, E10. Especificación: EXP_RAPIDA de g4_potencia.asm (benchmark
; original; este archivo no lo copia: es una implementación propia con el mismo contrato y
; el mismo algoritmo, con la estructura de control de la versión LC-3).
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/exp_rapida.py le antepone el
; driver y agrega .END, en memoria.
;
; Contrato (el mismo que programas/lc3/exp_rapida.asm, salvo el guardado):
;   Entrada:  R0 = B, R1 = E (enteros de 16 bits con signo).
;   Dominio:  E >= 0; B distinto de x8000 si E >= 1; B^E en [-32768, 32767]; 0^0 = 1.
;   Salida:   R0 = B^E exacto, en complemento a dos. Fuera del dominio no hay contrato.
;   Preserva: R1-R5, en un marco de 12 bytes en la pila: [R6-12, R6-1]
;             (#0 R1, #2 R2, #4 R3, #6 R4, #8 R5, #10 paridad). R6 vuelve con el mismo valor.
;             R7: no se usa; al volver contiene la dirección de retorno.
;             Banderas NZP al volver: no forman parte del contrato.
;   Precondición: R6 apunta a una pila válida con al menos 12 bytes libres debajo.
;   Memoria:  escribe solo el marco. No hay datos estáticos.
;   Entrada por JSR/JSRR a EXP_RAPIDA; vuelve con JMP R7.
;
; Algoritmo: el mismo que la versión LC-3, con las mismas ramas y las mismas
; multiplicaciones por sumas sucesivas. Diferencias:
;   - ÚNICA sustitución algorítmica deliberada: la mitad del exponente con SHR R3, R3, #1
;     en lugar del bucle de restas de 2 (para R3 en [1, 32767], igual a floor(R3 / 2)).
;     Se conserva el ADD R3, R3, #0 posterior (redundante: SHR ya fija NZP) y la prueba de
;     salida, para mantener la misma estructura de control.
;   - Guardado en un marco de pila (no hay ST/LD relativos al PC ni un registro libre para
;     usar como base de una zona estática); la paridad va en el marco (#10).
;   - Vuelta con JMP R7.
;
; Bloques (rangos contiguos que exp_rapida.py mide por separado): los mismos que en LC-3.
;   EX_P     [EXP_RAPIDA, EX_INI)    marco y R1-R5
;   EX_INI   [EX_INI, EX_LAZO)       copias, R4 = 1, paridad, |B|
;   EX_LAZO  [EX_LAZO, EX_MUL)       control: R3 > 0 y paridad de R3
;   EX_MUL   [EX_MUL, EX_MITAD)      R4 = R4 * R2
;   EX_MITAD [EX_MITAD, EX_CUAD)     R3 = R3 SHR 1 y prueba de salida
;   EX_CUAD  [EX_CUAD, EX_POST)      R2 = R2 * R2 y vuelta al control
;   EX_POST  [EX_POST, EX_E)         R0 = R4 y signo
;   EX_E     [EX_E, EX_RET]          restaurar R1-R5, liberar el marco y volver
; =============================================================================
EXP_RAPIDA:
    ADD R6, R6, #-8
    ADD R6, R6, #-4         ; marco de 12 bytes
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
    STW R5, R6, #8
EX_INI:
    ADD R2, R0, #0          ; R2 = base
    ADD R3, R1, #0          ; R3 = exponente
    AND R4, R4, #0
    ADD R4, R4, #1          ; R4 = 1
    AND R0, R3, #1          ; paridad del exponente original
    STW R0, R6, #10
    AND R5, R5, #0          ; R5 = 0: base positiva
    ADD R2, R2, #0
    BRzp EX_LAZO
    ADD R5, R5, #1          ; base negativa
    NOT R2, R2
    ADD R2, R2, #1          ; R2 = |base|
EX_LAZO:
    ADD R3, R3, #0
    BRnz EX_POST            ; exponente <= 0: termina
    AND R0, R3, #1
    BRz EX_MITAD            ; par: no multiplica
EX_MUL:
    AND R0, R0, #0          ; producto = 0
    ADD R1, R2, #0          ; contador = R2
EX_MLAZO1:
    ADD R1, R1, #0
    BRnz EX_MFIN1
    ADD R0, R0, R4          ; producto += acumulador
    ADD R1, R1, #-1
    BRnzp EX_MLAZO1
EX_MFIN1:
    ADD R4, R0, #0          ; R4 = R4 * R2
EX_MITAD:
    SHR R3, R3, #1          ; R3 = R3 / 2
    ADD R3, R3, #0          ; (redundante: se conserva por la estructura de control)
    BRnz EX_POST            ; nuevo exponente 0: termina
EX_CUAD:
    AND R0, R0, #0          ; producto = 0
    ADD R1, R2, #0          ; contador = R2
EX_MLAZO2:
    ADD R1, R1, #0
    BRnz EX_MFIN2
    ADD R0, R0, R2          ; producto += base
    ADD R1, R1, #-1
    BRnzp EX_MLAZO2
EX_MFIN2:
    ADD R2, R0, #0          ; R2 = R2 * R2
    BRnzp EX_LAZO
EX_POST:
    ADD R0, R4, #0          ; resultado absoluto
    ADD R5, R5, #0
    BRz EX_E                ; base positiva
    LDW R1, R6, #10         ; paridad
    ADD R1, R1, #0
    BRz EX_E                ; exponente par
    NOT R0, R0
    ADD R0, R0, #1          ; resultado negativo
EX_E:
    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    LDW R5, R6, #8
    ADD R6, R6, #7
    ADD R6, R6, #5          ; R6 vuelve a su valor de entrada (+12)
EX_RET:
    JMP R7
