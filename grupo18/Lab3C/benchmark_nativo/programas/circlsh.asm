; =============================================================================
; CIRCLSH - ISA nativa Lab3C. Benchmark nativo, N4 (cadena de impresión).
; Traducción fiel de lib/g27_circlsh.asm (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END.
;
; Contrato (el del original):
;   Entrada:  R0 = registro A, R1 = registro B, R2 = n (veces).
;   Salida:   R0 y R1 corridos n veces a la izquierda en forma circular (los bits que salen
;             de uno entran en el otro), exactamente como el original.
;   Preserva: R2 y R3 (el original los guarda en circlsh_r2/r3); R4 y R5 no se usan.
;             R6 vuelve igual. R7: dirección de retorno.
;
; Reglas de traducción (las de E8/E10/N-F):
;   - ST/LD del guardado de R2 y R3 -> marco de 4 bytes en la pila (al entrar no hay
;     registro libre ni ST relativo al PC). Precondición: R6 apunta a una pila válida.
;   - RET -> JMP R7. El resto de las instrucciones es el mismo, en el mismo orden.
; =============================================================================
CIRCLSH:
    ADD R6, R6, #-4         ; marco: [R6+0] R2, [R6+2] R3
    STW R2, R6, #0
    STW R3, R6, #2

circlsh_loop:
    AND R3, R3, #0          ; carry = 0
    ADD R2, R2, #0
    BRnz circlsh_ret        ; while n > 0:
    ADD R0, R0, #0
    BRzp circlsh_sk1
    ADD R3, R3, #1
circlsh_sk1:
    ADD R0, R0, R0
    ADD R1, R1, #0
    BRzp circlsh_sk2
    ADD R0, R0, #1
circlsh_sk2:
    ADD R1, R1, R1
    ADD R1, R1, R3
    ADD R2, R2, #-1
    BRnzp circlsh_loop

circlsh_ret:
    LDW R2, R6, #0
    LDW R3, R6, #2
    ADD R6, R6, #4
    JMP R7
