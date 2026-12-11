; =============================================================================
; CALCULAR_SENO (serie de Taylor) - ISA nativa Lab3C. Benchmark comparativo, S1 (variante N-F).
;
; Traducción FIEL de programas/lc3/seno_taylor.asm (L-F = copia de CALCULAR_SENO de
; g21_senotaylor_subrutina.asm). Mismo algoritmo, mismo orden de operaciones, mismas
; etiquetas de fase, misma representación (dos limbs en base 32768), mismos acarreos,
; préstamos y truncamientos. Productos por sumas sucesivas y divisiones por restas
; sucesivas, como en el original (no se sustituye ninguna por desplazamientos).
;
; Solo la rutina (sin .ORIG ni .END): benchmark_comparativo/seno_taylor.py le antepone el
; driver y agrega .END, en memoria.
;
; Contrato: el de L-F, con UNA precondición agregada (decisión aprobada en S1, etapa 3):
;   Entrada:  R0 = ángulo en décimas de grado, 0..3600 (fuera de rango: R0 = xFFFF).
;   Salida:   R0 = seno en Q3.12, con los mismos truncamientos que L-F.
;   Preserva: R1-R5 y R7 (bloque estático GUARDADO_R1..R7). R6 vuelve con el mismo valor.
;   Precondición: R6 apunta a una pila con al menos 2 bytes libres debajo (R6-2).
;   Memoria:  variables estáticas (no es reentrante) y la palabra R6-2 (ENTRADA_ANGULO).
;   Motivo: la ISA nativa no tiene ST relativo al PC. Al entrar, R0 trae el ángulo y R1-R5 y
;   R7 deben preservarse: sin un registro libre no hay base para la primera escritura. El
;   original hace ST R0, ENTRADA_ANGULO para liberar R0; aquí es STW R0, R6, #-2.
;
; Reglas de traducción (todas las instrucciones conservan su lugar y su efecto):
;   T1  LD Rx, ETIQ   -> LEA Rx, ETIQ + LDW Rx, Rx, #0       (2 instrucciones, 1 lectura)
;   T2  ST Rx, ETIQ   -> LEA Rt, ETIQ + STW Rx, Rt, #0       (2 instrucciones, 1 escritura);
;                        Rt es un registro cuyo valor no se usa antes de volver a escribirse
;                        (R1, o R0 en FIN_DIV42).
;   T3  LDR/STR Rx, R3, #k -> LDW/STW Rx, R3, #2k            (offsets en bytes)
;   T4  RET           -> JMP R7
;   T5  NOT Ry; ADD Ry, #1; ADD Rd, Rx, Ry (resta)          -> SUB Rd, Rx, Ry
;       NOT/ADD/ADD + NOT Rd/ADD Rd, #1 (resta invertida)   -> SUB Rd, Ry, Rx
;       En las cinco comparaciones con LIMITE*, en las restas de CUADRANTE2/3/4 y en "- T4".
;       Rd y las banderas quedan iguales; Ry queda sin negar, pero se vuelve a escribir antes
;       de leerse. Se usa SUB y no CMP porque el original escribe Rd.
;   T6  Variables a las que LEA no llega (alcance ±127 bytes): ANGULO_Q12, CUADRADO_Q12 y
;       T2_Q12 se leen y escriben en las tres palabras anteriores al bloque GUARDADO, con
;       LDW/STW relativos a R3 (la base del bloque que el propio original mantiene en R3
;       toda la rutina para SIGNO_CUADRANTE). Una instrucción por acceso, igual que LD/ST.
;   T7  ENTRADA_ANGULO: R6-2 (ver precondición). Una instrucción, igual que ST/LD.
;   Las demás instrucciones (ADD, AND, NOT, BR) son las mismas. Todas las ramas condicionales
;   del original siguen a un ADD (o a un SUB nativo en T5), que fija N/Z/P igual.
;
; Disposición de datos: el bloque de R3 y los límites van antes de la rutina; el resto, en
; grupos locales colocados después de un BRnzp (nunca se ejecutan). Las constantes que se usan
; en zonas alejadas (x8000, -4096) tienen una copia por grupo (mismo valor; solo cambia la
; dirección). Cada variable mutable tiene una sola ubicación.
; =============================================================================

; ---- Bloque apuntado por R3 (offsets en bytes respecto de GUARDADO_R1) ----
GUARDADO_R1:            ; R3+0
    .FILL #0
GUARDADO_R2:            ; R3+2
    .FILL #0
GUARDADO_R3:            ; R3+4
    .FILL #0
GUARDADO_R4:            ; R3+6
    .FILL #0
GUARDADO_R5:            ; R3+8
    .FILL #0
GUARDADO_R7:            ; R3+10
    .FILL #0
SIGNO_CUADRANTE:        ; R3+12
    .FILL #0
; ---- Constantes ----
LIMITE90:
    .FILL #900
LIMITE180:
    .FILL #1800
LIMITE270:
    .FILL #2700
LIMITE360:
    .FILL #3600
MULTIPLICADOR:
    .FILL #12868

CALCULAR_SENO:
    STW R0, R6, #-2         ; ST R0, ENTRADA_ANGULO (T7)
    LEA R0, GUARDADO_R1
    STW R3, R0, #4
    LEA R3, GUARDADO_R1
    STW R1, R3, #0
    STW R2, R3, #2
    STW R4, R3, #6
    STW R5, R3, #8
    STW R7, R3, #10
    LDW R0, R6, #-2         ; LD R0, ENTRADA_ANGULO (T7)
; VALIDAR ANGULO
    ADD R0, R0, #0
    BRn ERROR
    LEA R1, LIMITE360
    LDW R1, R1, #0
    SUB R2, R0, R1          ; T5
    BRp ERROR
    BRnzp CONTINUAR
ERROR:
    AND R0, R0, #0
    ADD R0, R0, #-1
    BRnzp FIN_CALCULAR_SENO
; SELECCION DE CUADRANTE
CONTINUAR:
    LEA R1, LIMITE90
    LDW R1, R1, #0
    SUB R2, R0, R1          ; T5
    BRnz CUADRANTE1
    LEA R1, LIMITE180
    LDW R1, R1, #0
    SUB R2, R0, R1          ; T5
    BRnz CUADRANTE2
    LEA R1, LIMITE270
    LDW R1, R1, #0
    SUB R2, R0, R1          ; T5
    BRnz CUADRANTE3
    BRnzp CUADRANTE4
CUADRANTE1:
    ADD R2, R0, #0
    AND R1, R1, #0
    ADD R1, R1, #1
    STW R1, R3, #12
    BRnzp CONVERSION
CUADRANTE2:
    LEA R1, LIMITE180
    LDW R1, R1, #0
    SUB R2, R1, R0          ; T5: 1800 - a
    AND R1, R1, #0
    ADD R1, R1, #1
    STW R1, R3, #12
    BRnzp CONVERSION
CUADRANTE3:
    LEA R1, LIMITE180
    LDW R1, R1, #0
    SUB R2, R0, R1          ; T5: a - 1800
    AND R1, R1, #0
    ADD R1, R1, #-1
    STW R1, R3, #12
    BRnzp CONVERSION
CUADRANTE4:
    LEA R1, LIMITE360
    LDW R1, R1, #0
    SUB R2, R1, R0          ; T5: 3600 - a
    AND R1, R1, #0
    ADD R1, R1, #-1
    STW R1, R3, #12
; CONVERSION A RADIANES Q3.12: x = (angulo_reducido * 12868) / 1800
; Como 1800 = 8 * 225, x = ((angulo_reducido * 12868) >> 3) / 225
CONVERSION:
    LEA R1, MULTIPLICADOR
    LDW R1, R1, #0
    MUL R4, R2, R1
    MULHU R5, R2, R1
    SHR R4, R4, #3
    SHL R0, R5, #13
    OR R4, R4, R0           ; lo' = (N >> 3) & 0xFFFF
    SHR R5, R5, #3          ; hi' = N >> 19 (0..22)
    SHL R5, R5, #8
    SHR R0, R4, #8
    OR R5, R5, R0           ; t1 = (hi' << 8) | (lo' >> 8)
    LEA R1, POS225
    LDW R1, R1, #0
    DIVU R2, R5, R1         ; q1
    MODU R5, R5, R1         ; r1 (0..224)
    SHL R5, R5, #8
    LEA R7, MASK_FF
    LDW R7, R7, #0
    AND R4, R4, R7
    OR R5, R5, R4           ; t2 = (r1 << 8) | (lo' & 0xFF)
    DIVU R0, R5, R1         ; q0
    SHL R2, R2, #8
    OR R2, R2, R0           ; R2 = ANGULO_Q12 (X)
; CALCULANDO X^2 = (X * X) >> 12
    MUL R4, R2, R2
    MULHU R5, R2, R2
    SHL R5, R5, #4
    SHR R4, R4, #12
    OR R1, R5, R4           ; R1 = CUADRADO_Q12 (X^2)
; CALCULAR X^3 = (X * X^2) >> 12
    MUL R4, R2, R1
    MULHU R5, R2, R1
    SHL R5, R5, #4
    SHR R4, R4, #12
    OR R4, R5, R4           ; R4 = CUBO_Q12 (X^3)
; CALCULAR T2 = X^3 / 6 y acumular X - T2 en R2
    DIVU R0, R4, #6
    SUB R2, R2, R0          ; R2 = X - X^3/6
; CALCULAR X^5 = (X^3 * X^2) >> 12
    MUL R5, R4, R1
    MULHU R7, R4, R1
    SHL R7, R7, #4
    SHR R5, R5, #12
    OR R4, R7, R5           ; R4 = QUINTA_Q12 (X^5)
; CALCULAR T3 = X^5 / 120 y acumular + T3 en R2
    LEA R5, POS120
    LDW R5, R5, #0
    DIVU R4, R4, R5         ; R4 = T3_Q12
    ADD R2, R2, R4          ; R2 = X - T2 + T3
; CALCULAR T4 = ((T3 * X^2) >> 12) / 42 y restar - T4
    MUL R5, R4, R1
    MULHU R7, R4, R1
    SHL R7, R7, #4
    SHR R5, R5, #12
    OR R4, R7, R5
    LEA R5, POS42
    LDW R5, R5, #0
    DIVU R4, R4, R5         ; R4 = T4_Q12
    SUB R0, R2, R4          ; R0 = S = X - T2 + T3 - T4
; Aplicar signo del cuadrante
    LDW R1, R3, #12
    ADD R1, R1, #0
    BRzp FIN_CALCULAR_SENO
    NOT R0, R0
    ADD R0, R0, #1
FIN_CALCULAR_SENO:
    LDW R1, R3, #0
    LDW R2, R3, #2
    LDW R4, R3, #6
    LDW R5, R3, #8
    LDW R7, R3, #10
    LDW R3, R3, #4
    JMP R7
POS225:
    .FILL #225
MASK_FF:
    .FILL x00FF
POS120:
    .FILL #120
POS42:
    .FILL #42
NF_FIN:
