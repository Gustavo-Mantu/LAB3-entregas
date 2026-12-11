; seno_lc3.asm - Seno de 30 grados con dos términos de Taylor, en LC-3 clásico.
;
; Demostración didáctica simplificada: sen(x) ~ x - x^3/6, en punto fijo Q8.8 (256 = 1,0).
; No es el experimento S1 del benchmark comparativo ni reproduce sus resultados.
; El mismo cálculo, con los mismos truncamientos, está en seno_nativo.asm.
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
; LC-3 no tiene multiplicación, división ni desplazamientos: MULT multiplica con sumas
; sucesivas y DIVIDIR divide con restas sucesivas (también por 256).

        .ORIG x3000
        LD R1, X                ; x * x
        ADD R2, R1, #0
        JSR MULT                ; R3 = 17956
        ADD R1, R3, #0
        LD R2, C256
        JSR DIVIDIR             ; R3 = 17956 / 256 = 70
        ST R3, CUADRADO         ; x^2

        ADD R1, R3, #0          ; x^2 * x
        LD R2, X
        JSR MULT                ; R3 = 9380
        ADD R1, R3, #0
        LD R2, C256
        JSR DIVIDIR             ; R3 = 9380 / 256 = 36
        ST R3, CUBO             ; x^3

        ADD R1, R3, #0          ; x^3 / 6
        AND R2, R2, #0
        ADD R2, R2, #6
        JSR DIVIDIR             ; R3 = 6
        ST R3, TERMINO

        LD R1, X                ; seno = x - x^3/6
        NOT R3, R3
        ADD R3, R3, #1
        ADD R3, R1, R3          ; R3 = 128
        ST R3, SENO             ; guardar el resultado en memoria...
        LD R2, SENO             ; ...y compararlo leído de memoria
        LD R4, ESPERADO
        NOT R4, R4
        ADD R4, R4, #1
        ADD R4, R2, R4          ; SENO - ESPERADO: Z si son iguales
        BRnp FALLA
        LEA R0, MSG_OK
        PUTS
        HALT
FALLA   LEA R0, MSG_ERROR
        PUTS
        HALT

; -----------------------------------------------------------------------------
; MULT: R3 = R1 * R2 con sumas sucesivas (R2 >= 0). Destruye R2.
; -----------------------------------------------------------------------------
MULT    AND R3, R3, #0
        ADD R2, R2, #0
        BRz MULT_FIN
MULT_VUELTA
        ADD R3, R3, R1
        ADD R2, R2, #-1
        BRp MULT_VUELTA
MULT_FIN
        RET

; -----------------------------------------------------------------------------
; DIVIDIR: R3 = R1 / R2 truncado, con restas sucesivas (R1 >= 0, R2 > 0). Destruye R1 y R4.
; -----------------------------------------------------------------------------
DIVIDIR AND R3, R3, #0
        NOT R4, R2
        ADD R4, R4, #1          ; R4 = -R2
DIV_VUELTA
        ADD R1, R1, R4          ; R1 = R1 - R2
        BRn DIV_FIN             ; ya no alcanza: R3 es el cociente
        ADD R3, R3, #1
        BRnzp DIV_VUELTA
DIV_FIN RET

; Datos (Q8.8)
X         .FILL #134            ; 30 grados en radianes
CUADRADO  .FILL #0              ; x^2
CUBO      .FILL #0              ; x^3
TERMINO   .FILL #0              ; x^3 / 6
SENO      .FILL #0              ; x - x^3/6
ESPERADO  .FILL x0080           ; 0,5
C256      .FILL #256
MSG_OK    .STRINGZ "OK: sen(30 grados) = x0080 = 0.5 en Q8.8"
MSG_ERROR .STRINGZ "ERROR"
        .END
