; seno_nativo.asm - Seno de 30 grados con dos términos de Taylor, en la ISA propia de Lab3C.
;
; Demostración didáctica simplificada: sen(x) ~ x - x^3/6, en punto fijo Q8.8 (256 = 1,0).
; No es el experimento S1 del benchmark comparativo ni reproduce sus resultados.
; El mismo cálculo, con los mismos truncamientos, está en seno_lc3.asm.
;
;   x       = 134 = x0086   30 grados = pi/6 = 0,5236 rad; 134/256 = 0,5234 (redondeado)
;   x^2     = 134 * 134 / 256 = 17956 / 256 = 70     (0,2734)
;   x^3     = 70 * 134 / 256  = 9380 / 256  = 36     (0,1406)
;   x^3 / 6 = 36 / 6 = 6                             (0,0234)
;   seno    = 134 - 6 = 128 = x0080                  (0,5)
; Todas las divisiones truncan (los valores son positivos). Guarda x^2, x^3, el término
; x^3/6 y el seno en memoria, vuelve a leer el seno y lo compara con ESPERADO = x0080.
; Imprime "OK: sen(30 grados) = x0080 = 0.5 en Q8.8" o "ERROR".
;
; La ISA propia tampoco tiene multiplicación ni división: MULT multiplica con sumas
; sucesivas y DIVIDIR divide por 6 con restas sucesivas. Dividir por 256 es SHR 8, que
; para valores positivos da el mismo cociente truncado.

.ORIG x3000
    LEA R5, X               ; R5 = base de los datos (ver el final del archivo)
    LDW R1, R5, #0          ; x * x
    ADD R2, R1, #0
    JSR MULT                ; R3 = 17956
    SHR R3, R3, #8          ; R3 = 17956 / 256 = 70
    STW R3, R5, #2          ; x^2

    ADD R1, R3, #0          ; x^2 * x
    LDW R2, R5, #0
    JSR MULT                ; R3 = 9380
    SHR R3, R3, #8          ; R3 = 9380 / 256 = 36
    STW R3, R5, #4          ; x^3

    ADD R1, R3, #0          ; x^3 / 6
    AND R2, R2, #0
    ADD R2, R2, #6
    JSR DIVIDIR             ; R3 = 6
    STW R3, R5, #6          ; TERMINO

    LDW R1, R5, #0          ; seno = x - x^3/6
    SUB R3, R1, R3          ; R3 = 128
    STW R3, R5, #8          ; guardar el resultado en SENO...
    LDW R2, R5, #8          ; ...y compararlo leído de memoria
    LDW R4, R5, #10         ; ESPERADO
    CMP R2, R4
    BRnp FALLA
    LEA R0, MSG_OK
    TRAP x22                ; PUTS
    HALT
FALLA:
    LEA R0, MSG_ERROR
    TRAP x22
    HALT

; -----------------------------------------------------------------------------
; MULT: R3 = R1 * R2 con sumas sucesivas (R2 >= 0). Destruye R2.
; -----------------------------------------------------------------------------
MULT:
    AND R3, R3, #0
    ADD R2, R2, #0
    BRz MULT_FIN
MULT_VUELTA:
    ADD R3, R3, R1
    ADD R2, R2, #-1
    BRp MULT_VUELTA
MULT_FIN:
    JMP R7

; -----------------------------------------------------------------------------
; DIVIDIR: R3 = R1 / R2 truncado, con restas sucesivas (R1 >= 0, R2 > 0). Destruye R1.
; -----------------------------------------------------------------------------
DIVIDIR:
    AND R3, R3, #0
DIV_VUELTA:
    SUB R1, R1, R2          ; R1 = R1 - R2
    BRn DIV_FIN             ; ya no alcanza: R3 es el cociente
    ADD R3, R3, #1
    BRnzp DIV_VUELTA
DIV_FIN:
    JMP R7

; Datos (Q8.8), en este orden: el driver los lee como R5 + 0, 2, 4, 6, 8 y 10 bytes
X:
    .FILL #134              ; 30 grados en radianes
CUADRADO:
    .FILL #0                ; x^2
CUBO:
    .FILL #0                ; x^3
TERMINO:
    .FILL #0                ; x^3 / 6
SENO:
    .FILL #0                ; x - x^3/6
ESPERADO:
    .FILL x0080             ; 0,5
MSG_OK:
    .STRINGZ "OK: sen(30 grados) = x0080 = 0.5 en Q8.8"
MSG_ERROR:
    .STRINGZ "ERROR"
.END
