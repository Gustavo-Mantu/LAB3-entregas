; =============================================================================
; POTENCIA y MULT: potencia Q7.8 por multiplicaciones sucesivas - ISA nativa Lab3C,
; VARIANTE B (variables y constantes en el marco de pila, con acceso relativo a R6).
; Benchmark comparativo, E11. Especificación: Mul_Sucesiva_POW y MULT de
; g5_Mul_Sucesiva_POW.asm (benchmark original; este archivo no lo copia: es una
; implementación propia con el mismo contrato y el mismo algoritmo que programas/lc3/
; potencia_q8.asm, incluidas las separaciones en base 256 por restas).
;
; Solo las rutinas (sin .ORIG ni .END): potencia_q8.py les antepone el driver.
;
; Contrato: el mismo que la versión LC-3 (ver su encabezado), salvo el almacenamiento:
;   POTENCIA: marco de 10 bytes [R6-10, R6-1]: #0 R1, #2 R2, #4 R3, #6 R7, #8 copia de x8000.
;   MULT:     marco de 16 bytes anidado: #0 R1, #2 R2, #4 R3, #6 R4, #8 R5, #10 SGN, #12 BF,
;             #14 copia de -256.
;   Precondición: R6 apunta a una pila válida con al menos 26 bytes libres debajo.
;   NO escribe datos estáticos (no tiene): es reentrante si cada invocación usa una pila
;   propia y válida. Diferencia de contrato con el original y con la variante A: es una
;   DECISIÓN de almacenamiento, no una propiedad de la ISA.
;
; Diferencias de expresión respecto de LC-3:
;   - las constantes repetidas (-256 en MULT, x8000 en POTENCIA) se arman una vez por
;     llamada en el prólogo (AND, ADD, SHL, STW) y se leen con LDW relativo a R6, también
;     dentro de la fase 2: una sola instrucción, como el LD de LC-3;
;   - SGN y BF se guardan y leen en el marco con STW/LDW;
;   - x0100 (A^0) y x8000 (error de MULT) se arman en el registro solo cuando se usan;
;   - marcos con STW/LDW y varios ADD R6 (el inmediato llega a -8..7); JMP R7.
;
; Bloques: los de la versión LC-3 más PQ_K y PM_K (armado de las constantes del marco).
; =============================================================================
POTENCIA:
    ADD R6, R6, #-8
    ADD R6, R6, #-2         ; marco de 10 bytes
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R7, R6, #6          ; R7 se pisa con el JSR
PQ_K:
    AND R2, R2, #0
    ADD R2, R2, #1
    SHL R2, R2, #15
    STW R2, R6, #8          ; copia de x8000 en el marco
PQ_CASOS:
    ADD R3, R1, #0          ; R3 = B
    ADD R1, R0, #0          ; R1 = A
    ADD R3, R3, #0
    BRn PQ_ERR              ; exponente negativo
    BRp PQ_POS
    ADD R0, R0, #0          ; B = 0
    BRz PQ_ERR              ; 0^0
PQ_UNOK:
    AND R0, R0, #0
    ADD R0, R0, #1
    SHL R0, R0, #8          ; A^0 = 1.00 (x0100)
    BRnzp PQ_FIN
PQ_POS:
    ADD R0, R0, #0
    BRz PQ_FIN              ; 0^B = 0
    ADD R3, R3, #-1
    BRz PQ_FIN              ; B = 1: R0 = A
PQ_BUC:
    JSR PQ_MULT             ; R0 = R0 * R1
    LDW R2, R6, #8          ; x8000 del marco
    ADD R2, R0, R2          ; 0 solo si R0 = x8000
    BRz PQ_FIN              ; desborde: se corta
    ADD R3, R3, #-1
    BRp PQ_BUC
    BRnzp PQ_FIN
PQ_ERR:
    LDW R0, R6, #8          ; x8000
PQ_FIN:
    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R7, R6, #6
    ADD R6, R6, #7
    ADD R6, R6, #3          ; R6 vuelve a su valor de entrada (+10)
PQ_RET:
    JMP R7

PQ_MULT:
    ADD R6, R6, #-8
    ADD R6, R6, #-8         ; marco de 16 bytes
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
    STW R5, R6, #8
PM_K:
    AND R3, R3, #0
    ADD R3, R3, #-1
    SHL R3, R3, #8
    STW R3, R6, #14         ; copia de -256 (xFF00) en el marco
PM_SGN:
    ADD R2, R1, #0          ; R2 = b
    ADD R1, R0, #0          ; R1 = a
    AND R5, R5, #0
    ADD R1, R1, #0
    BRzp PM_APOS
    NOT R1, R1
    ADD R1, R1, #1          ; R1 = |a|
    BRn PM_DESB
    ADD R5, R5, #1
PM_APOS:
    ADD R2, R2, #0
    BRzp PM_BPOS
    NOT R2, R2
    ADD R2, R2, #1          ; R2 = |b|
    BRn PM_DESB
    ADD R5, R5, #1
PM_BPOS:
    AND R0, R0, #0
    ADD R5, R5, #-1
    BRnp PM_SGNSET
    ADD R0, R0, #1          ; resultado negativo
PM_SGNSET:
    STW R0, R6, #10         ; SGN
PM_DIVB:
    ADD R3, R2, #0          ; R3 = resto (BF)
    AND R4, R4, #0          ; R4 = BI
    LDW R5, R6, #14         ; -256
PM_DIVBL:
    ADD R2, R3, R5
    BRn PM_FINB
    ADD R3, R2, #0
    ADD R4, R4, #1
    BRnzp PM_DIVBL
PM_FINB:
    STW R3, R6, #12         ; BF (0..255)
PM_F1:
    AND R0, R0, #0
    ADD R4, R4, #0
    BRz PM_DIVA
PM_F1L:
    ADD R0, R0, R1          ; resultado += |a|
    BRn PM_DESB
    ADD R4, R4, #-1
    BRp PM_F1L
PM_DIVA:
    ADD R3, R1, #0          ; R3 = resto (AF)
    AND R4, R4, #0          ; R4 = AI
    LDW R5, R6, #14         ; -256
PM_DAL:
    ADD R2, R3, R5
    BRn PM_F2
    ADD R3, R2, #0
    ADD R4, R4, #1
    BRnzp PM_DAL
PM_F2:
    AND R5, R5, #0
    LDW R1, R6, #12         ; contador = BF
    BRz PM_FINM
PM_F2L:
    ADD R0, R0, R4          ; resultado += AI
    BRn PM_DESB
    ADD R5, R5, R3          ; fracciones += AF
    LDW R2, R6, #14         ; carga de -256 en la fase 2
    ADD R2, R5, R2
    BRn PM_SIG
    ADD R5, R2, #0
    ADD R0, R0, #1          ; acarreo
    BRn PM_DESB
PM_SIG:
    ADD R1, R1, #-1
    BRp PM_F2L
PM_FINM:
    LDW R1, R6, #10         ; SGN
    BRz PM_E
    NOT R0, R0
    ADD R0, R0, #1          ; resultado negativo
    BRnzp PM_E
PM_DESB:
    AND R0, R0, #0
    ADD R0, R0, #1
    SHL R0, R0, #15         ; x8000
PM_E:
    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    LDW R5, R6, #8
    ADD R6, R6, #7
    ADD R6, R6, #7
    ADD R6, R6, #2          ; R6 vuelve a su valor de entrada (+16)
PM_RET:
    JMP R7
