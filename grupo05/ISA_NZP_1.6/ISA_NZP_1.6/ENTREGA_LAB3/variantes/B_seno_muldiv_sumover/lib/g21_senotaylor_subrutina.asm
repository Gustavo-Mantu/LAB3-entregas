.ORIG x3000
INICIO

  ; LEA R0, MENSAJE
    ;PUTS

    ; Inicializar registros
    AND R1, R1, #0       ; Parte entera
    AND R2, R2, #0       ; Primer decimal
    AND R4, R4, #0       ; Estado del punto decimal

LECTURA

   GETC

    ; Detectar ENTER (LF)
    ADD R3, R0, #-10
    BRz FIN_LECTURA

    ; Detectar ENTER (CR)
    ADD R3, R0, #-13
    BRz FIN_LECTURA

    OUT

    ; Detectar punto decimal
    ADD R3, R0, #-14
    ADD R3, R3, #-14
    ADD R3, R3, #-14
    ADD R3, R3, #-4
    BRz PUNTO

    ; Convertir ASCII a numero
    LD R3, NEG48
    ADD R0, R0, R3

    ; Validar digito
    BRn LECTURA

    ADD R3, R0, #-10
    BRzp LECTURA

    ; Determinar si es parte entera o decimal
    ADD R4, R4, #0
    BRz PARTE_ENTERA

    ADD R3, R4, #-1
    BRp LECTURA

    ; Guardar primer decimal
    ADD R2, R0, #0
    ADD R4, R4, #1

    BRnzp LECTURA

PARTE_ENTERA

    ; R1 = R1 * 10 + digito
    ADD R3, R1, R1
    ADD R5, R3, R3
    ADD R5, R5, R5
    ADD R1, R3, R5
    ADD R1, R1, R0

    BRnzp LECTURA

PUNTO

    ADD R4, R4, #0
    BRp LECTURA

    ADD R4, R4, #1
    BRnzp LECTURA


FIN_LECTURA

    ; Convertir parte entera a decimas
    ADD R3, R1, R1
    ADD R5, R3, R3
    ADD R5, R5, R5
    ADD R1, R3, R5

    ; Sumar primer decimal
    ADD R0, R1, R2

     ; Llamar a la subrutina
    JSR CALCULAR_SENO

    ST R0, RESULTADO
    HALT

;==============================================================
; SUBRUTINA SENO TAYLOR  -  variante A (usa MUL, DIV, MOD y SHF de la ISA-NZP)
;
;   Entrada : R0 = angulo en decimas de grado (0..3600)
;   Salida  : R0 = seno en Q3.12  (R0 = -1 si el angulo esta fuera de rango)
;   Conserva: R1..R5, R7 (se guardan y restauran), R6 no se toca.
;
; Es el mismo calculo de la version original (serie de Taylor, mismos
; truncamientos, mismo resultado bit a bit):
;     x  = angulo_reducido * 12868 / 1800            (radianes en Q3.12)
;     X2 = x*x/4096      X3 = x*X2/4096      X5 = X3*X2/4096
;     S  = x - X3/6 + X5/120 - (X5/120)*X2/4096/42   (signo segun cuadrante)
; pero sin bucles de suma/resta repetida:
;   - x*12868/1800 = 7*r + (67*r)/450            (12868 = 7*1800 + 4*67)
;   - los productos de 32 bits se parten en dos mitades de 6 bits
;     (a = 64*h + l) y se arman con MUL (16 bits bajos) y SHF:
;       a*b/4096 = h*H + ((h*L + l*H + ((l*L) >> 6)) >> 6)   (exacto)
;   - las divisiones por 6, 15, 42, 225 usan DIV.
;==============================================================

NEG48 .FILL #-48

RESULTADO .FILL #0

GUARDADO_R1 .FILL #0
GUARDADO_R2 .FILL #0
GUARDADO_R3 .FILL #0
GUARDADO_R4 .FILL #0
GUARDADO_R5 .FILL #0
GUARDADO_R7 .FILL #0

SIGNO_CUADRANTE .FILL #0

CALCULAR_SENO

    ST R1, GUARDADO_R1
    ST R2, GUARDADO_R2
    ST R3, GUARDADO_R3
    ST R4, GUARDADO_R4
    ST R5, GUARDADO_R5
    ST R7, GUARDADO_R7

; =================================
; VALIDAR ANGULO  (0..3600)
; =================================

    ADD R0, R0, #0
    BRn ERROR

    LD R1, NEG3600
    ADD R1, R0, R1
    BRp ERROR

; =================================
; REDUCCION AL PRIMER CUADRANTE
;   si a > 1800: signo negativo y s = a - 1800, si no s = a
;   si s > 900 : r = 1800 - s,                 si no r = s
; =================================

    AND R4, R4, #0              ; R4 = signo (0 = +, -1 = -)
    LD R5, NEG1800
    ADD R2, R0, R5              ; a - 1800
    BRnz SIN_CAMBIO
    ADD R0, R2, #0              ; s = a - 1800
    ADD R4, R4, #-1
SIN_CAMBIO
    ST R4, SIGNO_CUADRANTE

    LD R1, NEG900
    ADD R1, R0, R1              ; s - 900
    BRnz REDUCIDO
    ADD R0, R0, R5              ; s - 1800
    NOT R0, R0
    ADD R0, R0, #1              ; r = 1800 - s
REDUCIDO

; =================================
; CONVERSION A RADIANES Q3.12
;   x = r*12868/1800 = 7*r + (67*r)/450     (67*r puede pasar de 32767:
;   se trata como sin signo, se divide por 2 con SHR y luego por 225)
; =================================

    LD R1, C67
    MUL R1, R0, R1              ; 67*r (16 bits)
    SHR R1, R1, #1              ; (67*r)/2
    LD R2, C225
    DIV R1, R1, R2              ; (67*r)/450
    LD R2, C7
    MUL R2, R0, R2              ; 7*r
    ADD R0, R1, R2              ; x
    ST R0, ANGULO_Q12

; =================================
; X2 = x*x/4096     (x = 64*h + l)
;   X2 = h*h + ((2*h*l + ((l*l) >> 6)) >> 6)
; =================================

    LD R3, C63                  ; mascara de 6 bits (se mantiene)
    SHR R1, R0, #6              ; h
    AND R2, R0, R3              ; l
    MUL R4, R1, R1              ; h*h
    MUL R5, R1, R2              ; h*l
    ADD R5, R5, R5              ; 2*h*l
    MUL R7, R2, R2              ; l*l
    SHR R7, R7, #6
    ADD R5, R5, R7
    SHR R5, R5, #6
    ADD R4, R4, R5              ; X2
    ST R4, CUADRADO_Q12

; =================================
; X3 = x*X2/4096    (X2 = 64*H + L)
;   X3 = h*H + ((h*L + l*H + ((l*L) >> 6)) >> 6)
; =================================

    SHR R5, R4, #6              ; H
    AND R7, R4, R3              ; L
    MUL R4, R1, R5              ; h*H
    MUL R0, R1, R7              ; h*L
    MUL R1, R2, R5              ; l*H
    ADD R0, R0, R1
    MUL R2, R2, R7              ; l*L
    SHR R2, R2, #6
    ADD R0, R0, R2
    SHR R0, R0, #6
    ADD R4, R4, R0              ; X3
    ST R4, CUBO_Q12

; =================================
; X5 = X3*X2/4096   (X3 = 64*H3 + L3; resultado hasta ~39000: sin signo)
; =================================

    SHR R1, R4, #6              ; H3
    AND R2, R4, R3              ; L3
    MUL R4, R1, R5              ; H3*H
    MUL R0, R1, R7              ; H3*L
    MUL R1, R2, R5              ; L3*H
    ADD R0, R0, R1
    MUL R2, R2, R7              ; L3*L
    SHR R2, R2, #6
    ADD R0, R0, R2
    SHR R0, R0, #6
    ADD R4, R4, R0              ; X5 (sin signo)

; =================================
; T3 = X5/120 = (X5 >> 3)/15       (X5 sin signo: SHR logico)
; =================================

    SHR R4, R4, #3
    LD R1, C15
    DIV R4, R4, R1              ; T3
    ST R4, T3_Q12

; =================================
; T4 = (T3*X2/4096)/42      (T3*X2/4096 = (T3*H + ((T3*L) >> 6)) >> 6)
; =================================

    MUL R1, R4, R5              ; T3*H  (sin signo)
    MUL R2, R4, R7              ; T3*L
    SHR R2, R2, #6
    ADD R1, R1, R2
    SHR R1, R1, #6
    LD R2, C42
    DIV R1, R1, R2              ; T4
    ST R1, T4_Q12

; =================================
; T2 = -X3/6
; =================================

    LD R0, CUBO_Q12
    LD R2, C6
    DIV R0, R0, R2              ; X3/6
    NOT R0, R0
    ADD R0, R0, #1
    ST R0, T2_Q12

; =================================
; SERIE:  S = x + T2 + T3 - T4
; =================================

    LD R2, ANGULO_Q12
    ADD R0, R0, R2
    ADD R0, R0, R4
    NOT R1, R1
    ADD R1, R1, #1
    ADD R0, R0, R1

    ; Aplicar signo del cuadrante
    LD R1, SIGNO_CUADRANTE
    BRzp SIGNO_OK
    NOT R0, R0
    ADD R0, R0, #1
SIGNO_OK
    ST R0, SENO_Q12

RESTAURAR
    LD R1, GUARDADO_R1
    LD R2, GUARDADO_R2
    LD R3, GUARDADO_R3
    LD R4, GUARDADO_R4
    LD R5, GUARDADO_R5
    LD R7, GUARDADO_R7
    RET

ERROR
    AND R0, R0, #0
    ADD R0, R0, #-1
    BRnzp RESTAURAR

T2_Q12   .FILL #0
T3_Q12   .FILL #0
T4_Q12   .FILL #0

ANGULO_Q12   .FILL #0
CUADRADO_Q12 .FILL #0
CUBO_Q12     .FILL #0

SENO_Q12 .FILL #0

NEG3600  .FILL #-3600
NEG1800  .FILL #-1800
NEG900   .FILL #-900
C67      .FILL #67
C225     .FILL #225
C7       .FILL #7
C63      .FILL #63
C15      .FILL #15
C42      .FILL #42
C6       .FILL #6

.END
