; =============================================================================
; POTENCIA y MULT: potencia Q7.8 por multiplicaciones sucesivas - LC-3 clásico.
; Benchmark comparativo, E11. Especificación: Mul_Sucesiva_POW y MULT de
; g5_Mul_Sucesiva_POW.asm (benchmark original; este archivo no lo enlaza ni lo modifica:
; es una implementación propia, fiel a su algoritmo, a su orden de operaciones, a sus
; ramas, a sus marcos de pila y a sus datos estáticos; el original se mide aparte).
;
; Solo las rutinas (sin .ORIG ni .END): benchmark_comparativo/potencia_q8.py les antepone
; el driver y agrega .END, en memoria.
;
; Contrato de POTENCIA (el mismo que las dos variantes nativas, salvo el almacenamiento):
;   Entrada:  R0 = A (Q7.8 con signo), R1 = B (entero con signo).
;   Dominio:  cualquier A; 0 <= B <= 32767. B < 0: error de entrada (x8000).
;   Salida:   B < 0 -> x8000. B = 0: A = 0 -> x8000 (0^0); si no -> x0100 (incluido x8000).
;             B >= 1: A = 0 -> 0; A = x8000 -> x8000; si no, r = A y B - 1 veces
;             r = MULT(r, A), cortando en el primer x8000. x8000 es el centinela de error
;             (y coincide con A cuando A = x8000 y B = 1, y con -128.0).
;   Preserva: R1-R5 y R6. R7: se apila (JSR MULT lo pisa) y al volver contiene la dirección
;             de retorno. Banderas NZP: fuera del contrato.
;   Pila:     marco de 4 palabras (R1, R2, R3, R7) y, anidado, el de MULT (5 palabras).
;   Memoria:  datos estáticos PQ_UNO, PQ_ERRQ (lectura); MULT escribe PM_SGNV y PM_BFV:
;             NO es reentrante.
; Contrato de MULT (auxiliar):
;   Entrada R0 = a, R1 = b (Q7.8). Si a o b es x8000 -> x8000. Si no, q = floor(|a||b|/256);
;   q >= 32768 -> x8000; si no, +-q (negativo si exactamente un operando es negativo):
;   truncamiento hacia cero. Preserva R1-R5 y R6; no usa R7. Escribe PM_SGNV y PM_BFV salvo
;   cuando un operando es x8000.
;
; Bloques (rangos que potencia_q8.py mide por separado):
;   PQ_P     [POTENCIA, PQ_CASOS)    marco de POTENCIA
;   PQ_CASOS [PQ_CASOS, PQ_BUC)      B < 0, B = 0, A = 0, B = 1
;   PQ_BUC   [PQ_BUC, PQ_ERR)        JSR MULT, corte por x8000, contador
;   PQ_ERR   [PQ_ERR, PQ_FIN)        R0 = x8000
;   PQ_FIN   [PQ_FIN, PQ_RET]        desapilar y RET
;   PM_P     [PQ_MULT, PM_SGN)       marco de MULT
;   PM_SGN   [PM_SGN, PM_DIVB)       copias, |a|, |b|, signo (ST PM_SGNV)
;   PM_DIVB  [PM_DIVB, PM_F1)        |b| = BI*256 + BF por restas (ST PM_BFV)
;   PM_F1    [PM_F1, PM_DIVA)        fase 1: |a| sumado BI veces
;   PM_DIVA  [PM_DIVA, PM_F2)        |a| = AI*256 + AF por restas
;   PM_F2    [PM_F2, PM_FINM)        fase 2: AI sumado BF veces, con acarreo de AF
;   PM_FINM  [PM_FINM, PM_DESB)      signo del resultado
;   PM_DESB  [PM_DESB, PM_E)         R0 = x8000
;   PM_E     [PM_E, PM_RET]          desapilar y RET
; =============================================================================
POTENCIA
        ADD R6, R6, #-4         ; apilar R1, R2, R3 y R7
        STR R1, R6, #0
        STR R2, R6, #1
        STR R3, R6, #2
        STR R7, R6, #3          ; R7 se pisa con el JSR
PQ_CASOS
        ADD R3, R1, #0          ; R3 = B (cuenta las multiplicaciones)
        ADD R1, R0, #0          ; R1 = A (MULT preserva R1)
        ADD R3, R3, #0
        BRn PQ_ERR              ; exponente negativo
        BRp PQ_POS
        ADD R0, R0, #0          ; B = 0
        BRz PQ_ERR              ; 0^0
PQ_UNOK
        LD R0, PQ_UNO           ; A^0 = 1.00
        BRnzp PQ_FIN
PQ_POS
        ADD R0, R0, #0
        BRz PQ_FIN              ; 0^B = 0
        ADD R3, R3, #-1         ; B - 1 multiplicaciones
        BRz PQ_FIN              ; B = 1: R0 = A
PQ_BUC
        JSR PQ_MULT             ; R0 = R0 * R1
        LD R2, PQ_ERRQ
        ADD R2, R0, R2          ; 0 solo si R0 = x8000
        BRz PQ_FIN              ; desborde: se corta
        ADD R3, R3, #-1
        BRp PQ_BUC
        BRnzp PQ_FIN
PQ_ERR
        LD R0, PQ_ERRQ
PQ_FIN
        LDR R1, R6, #0
        LDR R2, R6, #1
        LDR R3, R6, #2
        LDR R7, R6, #3
        ADD R6, R6, #4          ; R6 vuelve a su valor de entrada
PQ_RET
        RET

PQ_UNO  .FILL x0100             ; 1.00 en Q7.8
PQ_ERRQ .FILL x8000             ; código de error

PQ_MULT
        ADD R6, R6, #-5         ; apilar R1..R5
        STR R1, R6, #0
        STR R2, R6, #1
        STR R3, R6, #2
        STR R4, R6, #3
        STR R5, R6, #4
PM_SGN
        ADD R2, R1, #0          ; R2 = b
        ADD R1, R0, #0          ; R1 = a
        AND R5, R5, #0          ; R5 = cantidad de operandos negativos
        ADD R1, R1, #0
        BRzp PM_APOS
        NOT R1, R1
        ADD R1, R1, #1          ; R1 = |a|
        BRn PM_DESB             ; x8000 no tiene opuesto
        ADD R5, R5, #1
PM_APOS
        ADD R2, R2, #0
        BRzp PM_BPOS
        NOT R2, R2
        ADD R2, R2, #1          ; R2 = |b|
        BRn PM_DESB
        ADD R5, R5, #1
PM_BPOS
        AND R0, R0, #0
        ADD R5, R5, #-1         ; con un solo negativo R5 queda en 0
        BRnp PM_SGNSET
        ADD R0, R0, #1          ; R0 = 1 -> resultado negativo
PM_SGNSET
        ST R0, PM_SGNV
PM_DIVB
        ADD R3, R2, #0          ; R3 = resto (termina siendo BF)
        AND R4, R4, #0          ; R4 = BI
        LD R5, PM_NEG256
PM_DIVBL
        ADD R2, R3, R5
        BRn PM_FINB
        ADD R3, R2, #0
        ADD R4, R4, #1
        BRnzp PM_DIVBL
PM_FINB
        ST R3, PM_BFV           ; BF (0..255)
PM_F1
        AND R0, R0, #0          ; acumulador del resultado
        ADD R4, R4, #0
        BRz PM_DIVA
PM_F1L
        ADD R0, R0, R1          ; resultado += |a|
        BRn PM_DESB
        ADD R4, R4, #-1
        BRp PM_F1L
PM_DIVA
        ADD R3, R1, #0          ; R3 = resto (termina siendo AF)
        AND R4, R4, #0          ; R4 = AI
        LD R5, PM_NEG256
PM_DAL
        ADD R2, R3, R5
        BRn PM_F2
        ADD R3, R2, #0
        ADD R4, R4, #1
        BRnzp PM_DAL
PM_F2
        AND R5, R5, #0          ; acumulador de fracciones
        LD R1, PM_BFV           ; contador
        BRz PM_FINM
PM_F2L
        ADD R0, R0, R4          ; resultado += AI
        BRn PM_DESB
        ADD R5, R5, R3          ; fracciones += AF
        LD R2, PM_NEG256        ; carga de -256 en la fase 2
        ADD R2, R5, R2
        BRn PM_SIG
        ADD R5, R2, #0          ; fracciones -= 256
        ADD R0, R0, #1          ; acarreo
        BRn PM_DESB
PM_SIG
        ADD R1, R1, #-1
        BRp PM_F2L
PM_FINM
        LD R1, PM_SGNV
        BRz PM_E
        NOT R0, R0
        ADD R0, R0, #1          ; resultado negativo
        BRnzp PM_E
PM_DESB
        LD R0, PM_ERRQ
PM_E
        LDR R1, R6, #0
        LDR R2, R6, #1
        LDR R3, R6, #2
        LDR R4, R6, #3
        LDR R5, R6, #4
        ADD R6, R6, #5          ; R6 vuelve a su valor de entrada
PM_RET
        RET

PM_NEG256 .FILL #-256
PM_ERRQ   .FILL x8000
PM_SGNV   .FILL #0              ; 1 si el resultado es negativo
PM_BFV    .FILL #0              ; parte fraccionaria de |b|
