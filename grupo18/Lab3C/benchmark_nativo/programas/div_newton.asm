; =============================================================================
; DIV_NEWTON - ISA nativa Lab3C. Benchmark nativo, operación 17 del recorrido.
; Traducción fiel de DIV_NEWTON de lib/g12_subrutina_grupo_12.asm
; (benchmark original, que no se modifica).
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Exporta DIV_NEWTON.
;
; Contrato (el del original):
;   Entrada:  R0 = Dividendo (Q7.8 con signo),
;             R1 = Divisor (Q7.8 con signo).
;   Salida:   R0 = Dividendo / Divisor en Q7.8 (xFFFF si divisor == 0).
;   Preserva: R1-R5 y R6 (pila), R7 vuelve por JMP R7.
;
; Reglas de traducción:
;   - Registros R1-R5 y R7 guardados en la pila (R6, marco de 12 bytes).
;   - Variables locales y constantes accedidas vía LEA + LDW/STW.
;   - Índice de TABLA_LUT escalado x2 (memoria direccionada por bytes).
;   - Inmediatos > 7 en ADD divididos en pasos <= 7.
;   - RET -> JMP R7.
; =============================================================================

DIV_NEWTON:
    ; --- 1. GUARDADO DE ESTADO ---
    ADD R6, R6, #-6         ; marco (12 bytes): R1 #0, R2 #2, R3 #4, R4 #6, R5 #8, R7 #10
    ADD R6, R6, #-6
    STW R1, R6, #0
    STW R2, R6, #2
    STW R3, R6, #4
    STW R4, R6, #6
    STW R5, R6, #8
    STW R7, R6, #10
    ADD R6, R6, #-6         ; locales (6 bytes): flag_signo #0, var_dividendo #2, saved_s #4

    ; --- 2. LOGICA DE SIGNOS (Entradas: R0=Dividendo, R1=Divisor) ---
    AND R2, R2, #0          ; R2 será el contador temporal de signos

    ADD R3, R0, #0          ; Evaluamos el Dividendo (R0)
    BRzp dn_chk_divisor
    NOT R3, R3
    ADD R3, R3, #1          ; Lo volvemos absoluto
    ADD R2, R2, #1          ; Contamos un negativo

dn_chk_divisor:
    ADD R4, R1, #0          ; Evaluamos el Divisor (R1)
    BRzp dn_sign_done
    NOT R4, R4
    ADD R4, R4, #1          ; Lo volvemos absoluto
    ADD R2, R2, #1          ; Contamos un negativo

dn_sign_done:
    AND R2, R2, #1          ; Máscara para saber si el resultado final será negativo
    STW R2, R6, #0          ; dn_flag_signo

    STW R3, R6, #2          ; dn_var_dividendo (Dividendo absoluto)
    ADD R2, R4, #0          ; Movemos el Divisor absoluto a R2 para iniciar el algoritmo

    ; --- 3. REDUCCION DE RANGO ---
    ADD R2, R2, #0
    BRz dn_error_div0

    AND R3, R3, #0
    ADD R5, R2, #0
dn_find_s_loop:
    ADD R5, R5, #0
    BRn dn_find_s_done
    ADD R5, R5, R5
    ADD R3, R3, #1
    BRnzp dn_find_s_loop
dn_find_s_done:
    STW R3, R6, #4          ; dn_saved_s

    ADD R4, R3, #-4
    BRz dn_norm_done
    BRp dn_norm_left
    NOT R4, R4
    ADD R4, R4, #1
dn_norm_right:
    SHR R2, R2, #1
    ADD R4, R4, #-1
    BRp dn_norm_right
    BRnzp dn_norm_done

dn_error_div0:
    AND R0, R0, #0          ; Carga bandera de error xFFFF en R0
    ADD R0, R0, #-1
    BRnzp dn_restaurar_estado

; --- CONSTANTES Y TABLA (cercanas para alcance LEA) ---
dn_dos_q312:        .FILL x2000
dn_tabla_lut:       .FILL x1E1E
                    .FILL x1AF2
                    .FILL x1861
                    .FILL x1642
                    .FILL x147A
                    .FILL x12F6
                    .FILL x11A7
                    .FILL x1084

dn_norm_left:
    ADD R2, R2, R2
    ADD R4, R4, #-1
    BRp dn_norm_left
dn_norm_done:

    SHR R5, R2, #8

    AND R3, R5, #7          ; máscara 0x0007
    ADD R3, R3, R3          ; índice en bytes (2 * i)
    LEA R4, dn_tabla_lut
    ADD R4, R4, R3
    LDW R5, R4, #0

    ; --- 4. NEWTON-RAPHSON (multiplicación modular en línea) ---
    LEA R1, dn_dos_q312
    LDW R1, R1, #0          ; R1 = 0x2000 (2.0 en Q3.12)

    ; Iteración 1: x1 = x0 * (2 - d * x0)
    MULHU R4, R2, R5
    MUL R3, R2, R5
    SHL R4, R4, #4
    SHR R3, R3, #12
    OR R3, R4, R3
    SUB R7, R1, R3
    MULHU R4, R5, R7
    MUL R3, R5, R7
    SHL R4, R4, #4
    SHR R3, R3, #12
    OR R5, R4, R3

    ; Iteración 2: x2 = x1 * (2 - d * x1)
    MULHU R4, R2, R5
    MUL R3, R2, R5
    SHL R4, R4, #4
    SHR R3, R3, #12
    OR R3, R4, R3
    SUB R7, R1, R3
    MULHU R4, R5, R7
    MUL R3, R5, R7
    SHL R4, R4, #4
    SHR R3, R3, #12
    OR R5, R4, R3

    ; Multiplicación Final: dividendo * x2
    LDW R0, R6, #2          ; dn_var_dividendo
    MULHU R4, R0, R5
    MUL R3, R0, R5
    SHL R4, R4, #4
    SHR R3, R3, #12
    OR R2, R4, R3           ; R2 alojará temporalmente el resultado

    ; --- 5. DESNORMALIZACION ---
    LDW R3, R6, #4          ; dn_saved_s
    ADD R4, R3, #-8
    BRz dn_denorm_done
    BRp dn_denorm_left
    NOT R4, R4
    ADD R4, R4, #1
dn_denorm_right:
    SHR R2, R2, #1
    ADD R4, R4, #-1
    BRp dn_denorm_right
    BRnzp dn_denorm_done
dn_denorm_left:
    ADD R2, R2, R2
    ADD R4, R4, #-1
    BRp dn_denorm_left
dn_denorm_done:

    ; --- 6. RESTAURACION DE SIGNO ---
    LDW R0, R6, #0          ; dn_flag_signo
    BRz dn_fin_exitoso
    NOT R2, R2
    ADD R2, R2, #1          ; Volvemos el resultado negativo si correspondía

dn_fin_exitoso:
    ADD R0, R2, #0          ; Carga el resultado final en R0 (Salida)

dn_restaurar_estado:
    ADD R6, R6, #6          ; liberar locales
    LDW R1, R6, #0
    LDW R2, R6, #2
    LDW R3, R6, #4
    LDW R4, R6, #6
    LDW R5, R6, #8
    LDW R7, R6, #10
    ADD R6, R6, #6
    ADD R6, R6, #6
    JMP R7
