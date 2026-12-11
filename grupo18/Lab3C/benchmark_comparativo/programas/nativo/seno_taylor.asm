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
T2_Q12:                 ; R3-6
    .FILL #0
CUADRADO_Q12:           ; R3-4
    .FILL #0
ANGULO_Q12:             ; R3-2
    .FILL #0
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
; ---- Grupo 0: límites ----
LIMITE:
    .FILL #3600
LIMITE90:
    .FILL #900
LIMITE180:
    .FILL #1800
LIMITE270:
    .FILL #2700
LIMITE360:
    .FILL #3600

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
    LEA R1, LIMITE
    LDW R1, R1, #0
    SUB R2, R0, R1          ; T5
    BRp ERROR
    BRnzp CONTINUAR
ERROR:
    AND R0, R0, #0
    ADD R0, R0, #-1
    BRnzp RESTAURAR_ERROR
RESTAURAR_ERROR:
    LDW R1, R3, #0
    LDW R2, R3, #2
    LDW R4, R3, #6
    LDW R5, R3, #8
    LDW R7, R3, #10
    LDW R3, R3, #4
    JMP R7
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
; CONVERSION A RADIANES Q3.12: x = angulo_reducido * 12868 / 1800
CONVERSION:
    AND R4, R4, #0
    AND R5, R5, #0
    LEA R1, MULTIPLICADOR
    LDW R1, R1, #0
BUCLE_MULT:
    ADD R2, R2, #0
    BRz FIN_MULT
    ADD R4, R4, R1
    BRn ACARREO
    ADD R2, R2, #-1
    BRnzp BUCLE_MULT
ACARREO:
    LEA R7, BASE32768_A
    LDW R7, R7, #0
    ADD R4, R4, R7
    ADD R5, R5, #1
    ADD R2, R2, #-1
    BRnzp BUCLE_MULT
; ---- Grupo A (no se ejecuta) ----
MULTIPLICADOR:
    .FILL #12868
BASE32768_A:
    .FILL x8000
POS1800:
    .FILL #1800
FIN_MULT:
; DIVISION POR 1800 (binaria de 16 iteraciones)
    SHL R0, R5, #15         ; convertir (R5, R4) de base 32768 a 32 bits (R5, R4)
    OR R4, R4, R0
    SHR R5, R5, #1
    AND R2, R2, #0
    LEA R1, POS1800
    LDW R1, R1, #0
    AND R0, R0, #0
    ADD R0, R0, #1
    SHL R0, R0, #4          ; R0 = 16 iteraciones
BUCLE_DIV1800:
    SHL R5, R5, #1
    ADD R4, R4, #0
    BRzp DIV1800_NO_BIT
    ADD R5, R5, #1
DIV1800_NO_BIT:
    SHL R4, R4, #1
    SHL R2, R2, #1
    SUB R7, R5, R1
    BRn DIV1800_NEXT
    ADD R5, R7, #0
    ADD R2, R2, #1
DIV1800_NEXT:
    ADD R0, R0, #-1
    BRp BUCLE_DIV1800
FIN_DIV1800:
    STW R2, R3, #-2         ; ST R2, ANGULO_Q12 (T6)
; CALCULANDO X^2
    LDW R2, R3, #-2         ; LD R2, ANGULO_Q12 (T6)
    AND R4, R4, #0
    AND R5, R5, #0
    ADD R1, R2, #0
BUCLE_CUADRADO:
    ADD R2, R2, #0
    BRz FIN_CUADRADO
    ADD R4, R4, R1
    BRn ACARREO_CUADRADO
    ADD R2, R2, #-1
    BRnzp BUCLE_CUADRADO
ACARREO_CUADRADO:
    LEA R7, BASE32768_B
    LDW R7, R7, #0
    ADD R4, R4, R7
    ADD R5, R5, #1
    ADD R2, R2, #-1
    BRnzp BUCLE_CUADRADO
; ---- Grupo B (no se ejecuta) ----
BASE32768_B:
    .FILL x8000
NEG4096_B:
    .FILL #-4096
FIN_CUADRADO:
; DIVISION POR 4096
    AND R2, R2, #0
    LEA R1, NEG4096_B
    LDW R1, R1, #0
BUCLE_DIV4096:
    ADD R7, R4, R1
    BRzp RESTA4096
    ADD R5, R5, #0
    BRz FIN_DIV4096
    ADD R5, R5, #-1
    LEA R0, BASE32768_B
    LDW R0, R0, #0
    ADD R7, R7, R0
    ADD R4, R7, #0
    ADD R2, R2, #1
    BRnzp BUCLE_DIV4096
RESTA4096:
    ADD R4, R7, #0
    ADD R2, R2, #1
    BRnzp BUCLE_DIV4096
FIN_DIV4096:
    STW R2, R3, #-4         ; ST R2, CUADRADO_Q12 (T6)
; CALCULAR X^3 = X * X^2
    LDW R1, R3, #-4         ; LD R1, CUADRADO_Q12 (T6)
    LDW R2, R3, #-2         ; LD R2, ANGULO_Q12 (T6)
    AND R4, R4, #0
    AND R5, R5, #0
BUCLE_CUBO:
    ADD R2, R2, #0
    BRz FIN_CUBO
    ADD R4, R4, R1
    BRn ACARREO_CUBO
    ADD R2, R2, #-1
    BRnzp BUCLE_CUBO
ACARREO_CUBO:
    LEA R7, BASE32768_C
    LDW R7, R7, #0
    ADD R4, R4, R7
    ADD R5, R5, #1
    ADD R2, R2, #-1
    BRnzp BUCLE_CUBO
; ---- Grupo C (no se ejecuta) ----
BASE32768_C:
    .FILL x8000
NEG4096_C:
    .FILL #-4096
CUBO_BAJO:
    .FILL #0
CUBO_ALTO:
    .FILL #0
CUBO_Q12:
    .FILL #0
NEG6:
    .FILL #-6
FIN_CUBO:
    LEA R1, CUBO_BAJO       ; ST R4, CUBO_BAJO (T2)
    STW R4, R1, #0
    LEA R1, CUBO_ALTO       ; ST R5, CUBO_ALTO (T2)
    STW R5, R1, #0
; CONVERTIR X^3 A Q3.12: DIVISION POR 4096
    AND R2, R2, #0
    LEA R1, NEG4096_C
    LDW R1, R1, #0
BUCLE_DIV_X3:
    ADD R7, R4, R1
    BRzp RESTA_DIV_X3
    ADD R5, R5, #0
    BRz FIN_DIV_X3
    ADD R5, R5, #-1
    LEA R0, BASE32768_C
    LDW R0, R0, #0
    ADD R7, R7, R0
    ADD R4, R7, #0
    ADD R2, R2, #1
    BRnzp BUCLE_DIV_X3
RESTA_DIV_X3:
    ADD R4, R7, #0
    ADD R2, R2, #1
    BRnzp BUCLE_DIV_X3
FIN_DIV_X3:
    LEA R1, CUBO_Q12        ; ST R2, CUBO_Q12 (T2)
    STW R2, R1, #0
; CALCULAR T2 = -X3_Q12 / 6
    LEA R1, NEG6
    LDW R1, R1, #0
    AND R2, R2, #0
    LEA R4, CUBO_Q12
    LDW R4, R4, #0
BUCLE_DIV_T2:
    ADD R4, R4, R1
    BRn FIN_DIV_T2
    ADD R2, R2, #1
    BRnzp BUCLE_DIV_T2
FIN_DIV_T2:
    NOT R2, R2
    ADD R2, R2, #1
    STW R2, R3, #-6         ; ST R2, T2_Q12 (T6)
; CALCULAR X^5 = X3_Q12 * X2_Q12
    LEA R1, CUBO_Q12
    LDW R1, R1, #0
    LDW R2, R3, #-4         ; LD R2, CUADRADO_Q12 (T6)
    AND R4, R4, #0
    AND R5, R5, #0
    LEA R0, BASE32768_D
    LDW R0, R0, #0
BUCLE_QUINTO:
    ADD R2, R2, #0
    BRz FIN_QUINTO
    ADD R4, R4, R1
    BRn ACARREO_QUINTO
    ADD R2, R2, #-1
    BRnzp BUCLE_QUINTO
ACARREO_QUINTO:
    ADD R4, R4, R0
    ADD R5, R5, #1
    ADD R2, R2, #-1
    BRnzp BUCLE_QUINTO
; ---- Grupo D (no se ejecuta) ----
BASE32768_D:
    .FILL x8000
NEG4096_D:
    .FILL #-4096
QUINTA_BAJO:
    .FILL #0
QUINTA_ALTO:
    .FILL #0
QUINTA_Q12:
    .FILL #0
FIN_QUINTO:
    LEA R1, QUINTA_BAJO     ; ST R4, QUINTA_BAJO (T2)
    STW R4, R1, #0
    LEA R1, QUINTA_ALTO     ; ST R5, QUINTA_ALTO (T2)
    STW R5, R1, #0
; CONVERTIR X^5 A Q3.12: DIVISION POR 4096
    LEA R4, QUINTA_BAJO
    LDW R4, R4, #0
    LEA R5, QUINTA_ALTO
    LDW R5, R5, #0
    AND R2, R2, #0
    LEA R1, NEG4096_D
    LDW R1, R1, #0
BUCLE_DIV_X5:
    ADD R7, R4, R1
    BRzp RESTA_DIV_X5
    ADD R5, R5, #0
    BRz FIN_DIV_X5
    ADD R5, R5, #-1
    LEA R0, BASE32768_D
    LDW R0, R0, #0
    ADD R7, R7, R0
    ADD R4, R7, #0
    ADD R2, R2, #1
    BRnzp BUCLE_DIV_X5
RESTA_DIV_X5:
    ADD R4, R7, #0
    ADD R2, R2, #1
    BRnzp BUCLE_DIV_X5
FIN_DIV_X5:
    LEA R1, QUINTA_Q12      ; ST R2, QUINTA_Q12 (T2)
    STW R2, R1, #0
; CALCULAR T3 = X5_Q12 / 120 (R2 sin signo: se separa en base 32768)
    AND R5, R5, #0
    ADD R4, R2, #0
    BRzp INICIO_DIV_T3
    AND R5, R5, #0
    ADD R5, R5, #1
    LEA R7, BASE32768_E
    LDW R7, R7, #0
    ADD R4, R4, R7
INICIO_DIV_T3:
    AND R2, R2, #0
    LEA R1, NEG120
    LDW R1, R1, #0
BUCLE_DIV_T3:
    ADD R4, R4, R1
    BRn PRESTAR_T3
    ADD R2, R2, #1
    BRnzp BUCLE_DIV_T3
; ---- Grupo E (no se ejecuta) ----
BASE32768_E:
    .FILL x8000
NEG120:
    .FILL #-120
T3_Q12:
    .FILL #0
PRESTAR_T3:
    ADD R5, R5, #0
    BRz FIN_DIV_T3
    ADD R5, R5, #-1
    LEA R7, BASE32768_E
    LDW R7, R7, #0
    ADD R4, R4, R7
    ADD R2, R2, #1
    BRnzp BUCLE_DIV_T3
FIN_DIV_T3:
    LEA R1, T3_Q12          ; ST R2, T3_Q12 (T2)
    STW R2, R1, #0
; CALCULAR T4 = (T3_Q12 * X2_Q12) / (4096 * 42)
    LEA R1, T3_Q12
    LDW R1, R1, #0
    LDW R2, R3, #-4         ; LD R2, CUADRADO_Q12 (T6)
    AND R4, R4, #0
    AND R5, R5, #0
    LEA R0, BASE32768_F
    LDW R0, R0, #0
BUCLE_T4_MULT:
    ADD R2, R2, #0
    BRz FIN_T4_MULT
    ADD R4, R4, R1
    BRn ACARREO_T4
    ADD R2, R2, #-1
    BRnzp BUCLE_T4_MULT
ACARREO_T4:
    ADD R4, R4, R0
    ADD R5, R5, #1
    ADD R2, R2, #-1
    BRnzp BUCLE_T4_MULT
; ---- Grupo F (no se ejecuta) ----
BASE32768_F:
    .FILL x8000
NEG4096_F:
    .FILL #-4096
NEG42:
    .FILL #-42
T4_Q12:
    .FILL #0
SENO_Q12:
    .FILL #0
FIN_T4_MULT:
; DIVIDIR EL PRODUCTO POR 4096
    AND R2, R2, #0
    LEA R1, NEG4096_F
    LDW R1, R1, #0
BUCLE_DIV4096_T4:
    ADD R7, R4, R1
    BRzp RESTA4096_T4
    ADD R5, R5, #0
    BRz FIN_DIV4096_T4
    ADD R5, R5, #-1
    LEA R0, BASE32768_F
    LDW R0, R0, #0
    ADD R7, R7, R0
    ADD R4, R7, #0
    ADD R2, R2, #1
    BRnzp BUCLE_DIV4096_T4
RESTA4096_T4:
    ADD R4, R7, #0
    ADD R2, R2, #1
    BRnzp BUCLE_DIV4096_T4
FIN_DIV4096_T4:
; DIVIDIR POR 42
    AND R1, R1, #0
    LEA R4, NEG42
    LDW R4, R4, #0
BUCLE_DIV42:
    ADD R2, R2, R4
    BRn FIN_DIV42
    ADD R1, R1, #1
    BRnzp BUCLE_DIV42
FIN_DIV42:
    LEA R0, T4_Q12          ; ST R1, T4_Q12 (T2, base R0)
    STW R1, R0, #0
; SUMAR SERIE DE TAYLOR: S = X - X^3/6 + X^5/120 - X^7/5040
    LDW R0, R3, #-2         ; LD R0, ANGULO_Q12 (T6)
    LDW R1, R3, #-6         ; LD R1, T2_Q12 (T6)
    ADD R0, R0, R1
    LEA R1, T3_Q12
    LDW R1, R1, #0
    ADD R0, R0, R1
    LEA R1, T4_Q12
    LDW R1, R1, #0
    SUB R0, R0, R1          ; T5: - T4
; Aplicar signo del cuadrante
    LDW R1, R3, #12
    ADD R1, R1, #0
    BRzp SIGNO_OK
    NOT R0, R0
    ADD R0, R0, #1
SIGNO_OK:
    LEA R1, SENO_Q12        ; ST R0, SENO_Q12 (T2)
    STW R0, R1, #0
FIN_CALCULAR_SENO:
    LDW R1, R3, #0
    LDW R2, R3, #2
    LDW R4, R3, #6
    LDW R5, R3, #8
    LDW R7, R3, #10
    LDW R3, R3, #4
    JMP R7
NF_FIN:
