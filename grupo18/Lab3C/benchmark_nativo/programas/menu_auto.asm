; =============================================================================
; MENU_AUTO - recorrido automático del menú del grupo 27 en la ISA nativa (N5, primera
; integración). Traducción del camino AUTOMÁTICO de MAIN_MENU (lib/g27_main_menu_PROGRESO.asm,
; benchmark original, que no se modifica): mismos nodos, controladores, variables, títulos y
; prefijos, y el mismo orden de impresión y de guardado de resultados.
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END.
;
; Contrato (el de MAIN_MENU con vector de operaciones):
;   Entrada:  R0 = puntero al bloque: bandera de verbosidad (0 silencioso, 1 verboso) y, por
;             operación, 5 palabras: índice, a, b, resultado R0, resultado R1. Índice 0 = fin.
;   Efecto:   por cada operación: en modo verboso imprime título, entradas y resultado (con
;             OUTVAL); llama a la rutina con R0 = a, R1 = b; guarda R0 y R1 (R1 solo si la
;             salida es Q15.16; si no, 0) en el bloque; avanza 4 palabras.
;   Preserva: R0-R5 y R7 (MAIN_MENU los guarda y restaura). R6 vuelve igual.
;
; Operaciones INTEGRADAS (tienen nodo y rutina nativa): 1 (Reduccion_Argumento:
; programas/reduccion_argumento.asm, traducción de g20), 2 (CALCULAR_SENO, S1 N-D),
; 3 (SENO_TABLA) y 5 (COSENO_TABLA) (programas/tabla_sin_cos.asm, traducción de g22),
; 4 (SEN_CHEB_PADE: programas/seno_cheb_pade.asm, traducción de g30),
; 6 (SUB_BASE_HEX) y 7 (SUB_BASE_BIN) (benchmark_nativo/programas/conversor_base.asm, N4),
; 8 (SQRT_NR, E6), 10 (EXP_Q3_12: programas/exp_q3_12.asm, traducción de g6_EXP),
; 11 (POTENCIA = Mul_Sucesiva_POW, E11 variante A), 12 (EXP_RAPIDA, E10),
; 14 (MULTIPLICARSHIFTANDADD: programas/mult_basic_adapter.asm sobre MUL de E4a),
; 15 (MULT_BOOTH, E9), 16 (DIV_LONG: programas/div_long_adapter.asm sobre DIVIDIR de E5),
; 21 (MCD_G7: programas/mcd_adapter.asm sobre MCD de E2), 22 (MCM: programas/mcm.asm,
; traducción de g7_mcm), 23 (G15_Q312_Q78: programas/q312_q78.asm, traducción de
; g15_G15_Q312_Q78). Las demás apuntan al nodo PENDIENTE.
; SUB_BASE_HEX y SUB_BASE_BIN imprimen por sí mismas, también en modo silencioso, como en
; el original (el menú solo imprime título y entrada; no hay resultado que mostrar).
;
; Diferencias deliberadas con el original (documentadas):
;   D1  Operación PENDIENTE (sin traducción nativa validada): no imprime nada, no llama a
;       ninguna rutina y no escribe el resultado; agrega su índice a mm_pend_lista y avanza
;       el cursor 4 palabras, como una operación ejecutada. El original no tiene este nodo.
;       Capacidad: mm_pend_lista tiene 24 lugares [mm_pend_lista, mm_pend_fin). mm_pend_cursor
;       avanza 2 bytes por CADA pendiente, pero el índice solo se escribe si mm_pend_cursor <
;       mm_pend_fin (CMP con signo: las dos direcciones están en la misma zona). Desde la
;       pendiente 25 no se escribe nada (ni la lista ni lo que sigue); el total de pendientes
;       es (mm_pend_cursor - mm_pend_lista) / 2 y las no registradas son ese total menos 24.
;       La ejecución sigue normalmente (no es un error).
;   D2  Modo interactivo (R0 = 0, o cursor en 0): no está implementado (necesita GETCFILTERED,
;       FROMHEX, GETVAL y PAUSE). MENU_AUTO vuelve sin hacer nada en ese caso.
;   D3  Solo se incluyen los controladores que usan las operaciones integradas.
;
; Reglas de traducción (las de E8/E10/N-F/N4):
;   T1  Guardado de R0-R5 y R7 -> marco de 14 bytes en la pila (al entrar no hay registro
;       libre). Precondición: R6 apunta a una pila válida.
;   T2  Variables y constantes del original -> bloque de 16 palabras direccionado con R7 como
;       base (R7 está guardado en el marco). LD/ST Rx, VAR -> LDW/STW Rx, R7, #k (una
;       instrucción, como LD/ST). Después de cada JSRR (OUTVAL o la rutina de la operación)
;       se vuelve a fijar R7 = mm_base con LEA R7, mm_p_base_k + LDW (2 instrucciones).
;       Offsets: verbose -16, cursor -14, state -12, aux_0 -10, aux_1 -8, aux_2 -6, aux_3 -4,
;       aux_4 -2, pend_cursor 0, c0 2, c_neg1 4, c8 6, c9 8, c12 10, prompt_q_vec 12,
;       sub_outval 14.
;   T3  Punteros (LD a una palabra que contiene una dirección: op_table_ads, swap_node_ads,
;       state_initial) -> LEA + LDW sobre una copia cercana.
;   T4  Índices en palabras -> bytes: ADD Rx, Rx, Ri se repite (2*i); LDR/STR #k -> #2k;
;       ADD R4, R4, #4 (palabras) -> dos ADD #4 (8 bytes); ADD R0, R0, #1 (cursor) -> #2.
;   T5  ADD R0, R0, #-16 -> dos ADD #-8.  PUTS -> TRAP x22.  RET -> JMP R7.
; =============================================================================
.EXTERNAL OUTVAL
.EXTERNAL CALCULAR_SENO
.EXTERNAL SQRT_NR
.EXTERNAL SQRT_NR_DQ16
.EXTERNAL POTENCIA
.EXTERNAL EXP_RAPIDA
.EXTERNAL MULTIPLICARSHIFTANDADD
.EXTERNAL CORDIC_MUL
.EXTERNAL MULT_BOOTH
.EXTERNAL SUB_BASE_HEX
.EXTERNAL SUB_BASE_BIN
.EXTERNAL DIV_LONG
.EXTERNAL DIV_NEWTON
.EXTERNAL CORDIC_DIV
.EXTERNAL MCD_G7
.EXTERNAL MCM
.EXTERNAL G15_Q312_Q78
.EXTERNAL Reduccion_Argumento
.EXTERNAL SENO_TABLA
.EXTERNAL COSENO_TABLA
.EXTERNAL SEN_CHEB_PADE
.EXTERNAL EXP_Q3_12
.EXTERNAL LN_GENERAL_Q8_7
.EXTERNAL CORDIC_LOG_BASE

; ---- Bloque de variables y constantes (base R7 = mm_base) ----
mm_op_verbose:          ; R7-16
    .FILL #0
mm_op_cursor:           ; R7-14
    .FILL #0
mm_state:               ; R7-12
    .FILL #0
mm_aux_0:               ; R7-10
    .FILL #0
mm_aux_1:               ; R7-8
    .FILL #0
mm_aux_2:               ; R7-6
    .FILL #0
mm_aux_3:               ; R7-4
    .FILL #0
mm_aux_4:               ; R7-2
    .FILL #0
mm_base:
mm_pend_cursor:         ; R7+0   (D1)
    .FILL #0
mm_0:                   ; R7+2
    .FILL #0
mm_neg_1:               ; R7+4
    .FILL #-1
mm_8:                   ; R7+6
    .FILL #8
mm_9:                   ; R7+8
    .FILL #9
mm_12:                  ; R7+10
    .FILL #12
mm_prompt_q_vec:        ; R7+12
    .FILL mm_prompt_q_text_vec
mm_sub_outval:          ; R7+14
    .FILL OUTVAL

;   ==- MENU_AUTO (MAIN_MENU) -==================================================
MENU_AUTO:
    ADD R6, R6, #-8
    ADD R6, R6, #-6         ; marco: R0 #0, R1 #2, R2 #4, R3 #6, R4 #8, R5 #10, R7 #12
    STW R0, R6, #0
    STW R1, R6, #2
    STW R2, R6, #4
    STW R3, R6, #6
    STW R4, R6, #8
    STW R5, R6, #10
    STW R7, R6, #12
    LEA R7, mm_base

    LEA R1, mm_p_pend_lista ; (D1) lista de pendientes vacía
    LDW R1, R1, #0
    STW R1, R7, #0

    ADD R0, R0, #0
    BRz mm_d2_mode          ; (D2) sin cursor: modo interactivo, no implementado

    LDW R1, R0, #0
    STW R1, R7, #-16        ; [verbose_op] = cursor_de_op.peek()
    ADD R4, R0, #2          ; cursor_de_op.incr()
    STW R4, R7, #-14        ; [cursor_de_op] = cursor_de_op

;   ==- Controlador de menús (solo la rama con cursor de operaciones) -==========
mm_show_menu:
    LDW R0, R4, #0          ; [R0] índice
    ADD R4, R4, #2
    STW R4, R7, #-14        ; [cursor_de_op].incr()

    LEA R5, mm_op_table_ads
    LDW R5, R5, #0
    SHL R0, R0, #1          ; (T4) índice en palabras -> bytes
    ADD R5, R5, R0
    LDW R5, R5, #0          ; [R5] nodo = tabla_de_nodos.peek(índice)

    LDW R0, R5, #0
    JMP R0                  ; goto nodo.controlador

mm_d2_mode:                 ; (D2) R0=0: inicializa estado como el original y vuelve
    AND R1, R1, #0
    ADD R1, R1, #1
    STW R1, R7, #-16        ; [verbose_op] = 1
    STW R0, R7, #-14        ; [cursor_de_op] = 0
    LEA R0, mm_state_initial
    LDW R0, R0, #0
    STW R0, R7, #-12        ; [estado] = mm_init
    ADD R0, R0, #0
    ADD R0, R0, #0
    ADD R0, R0, #0
    BR mm_return

;   ==- Return -=================================================================
mm_return:
    LDW R0, R6, #0
    LDW R1, R6, #2
    LDW R2, R6, #4
    LDW R3, R6, #6
    LDW R4, R6, #8
    LDW R5, R6, #10
    LDW R7, R6, #12
    ADD R6, R6, #7
    ADD R6, R6, #7          ; libera el marco (14 bytes)
    JMP R7

; ---- Copias de punteros (nunca se ejecutan) ----
mm_state_initial:
    .FILL mm_init
mm_op_table_ads:
    .FILL mm_op_table
mm_p_pend_lista:
    .FILL mm_pend_lista

;   ==- Controladores (D3: los de las operaciones integradas) -==================
mm_one_int_result_q12:      ; seno Taylor: (int) -> (Q3.12)
    LDW R0, R7, #2          ; main_menu_0
    LDW R1, R7, #4          ; main_menu_neg_1
    LDW R2, R7, #10         ; main_menu_12
    BR mm_call_op

mm_two_int:                 ; EXP_RAPIDA: (int, int) -> (int)
    LDW R0, R7, #2
    LDW R1, R7, #2
    LDW R2, R7, #2
    BR mm_call_op

mm_one_q8_result_q9:        ; SQRT_NR: (Q7.8) -> (Q6.9)
    LDW R0, R7, #6
    LDW R1, R7, #4
    LDW R2, R7, #8
    BR mm_call_op

mm_one_dq16:                ; SQRT_NR_DQ16: (Q15.16) -> (Q15.16)
    LDW R0, R7, #10         ; 12 ...
    ADD R0, R0, #4          ; ... + 4 = main_menu_16
    LDW R1, R7, #4          ; main_menu_neg_1
    ADD R2, R0, #0          ; main_menu_16
    BR mm_call_op

mm_q8_int_result_q8:        ; Mul_Sucesiva_POW: (Q7.8, int) -> (Q7.8)
    LDW R0, R7, #6
    LDW R1, R7, #2
    LDW R2, R7, #6
    BR mm_call_op

mm_two_q8:                  ; MULT_BOOTH: (Q7.8, Q7.8) -> (Q7.8)
    LDW R0, R7, #6
    LDW R1, R7, #6
    LDW R2, R7, #6
    BR mm_call_op

mm_two_q8_result_dq16:      ; MULTIPLICARSHIFTANDADD: (Q7.8, Q7.8) -> (Q15.16)
    LDW R0, R7, #6          ; main_menu_8
    LDW R1, R7, #6          ; main_menu_8
    LDW R2, R7, #10         ; 12 ...
    ADD R2, R2, #4          ; ... + 4 = main_menu_16 (el bloque de constantes está lleno)
    BR mm_call_op

mm_one_int_noresult:        ; SUB_BASE_HEX / SUB_BASE_BIN: (int) -> (sin resultado)
    LDW R0, R7, #2          ; main_menu_0
    LDW R1, R7, #4          ; main_menu_neg_1
    LDW R2, R7, #4          ; main_menu_neg_1
    BR mm_call_op

mm_one_q12_result_q14:      ; SENO_TABLA / COSENO_TABLA / SEN_CHEB_PADE: (Q3.12) -> (Q1.14)
    LDW R0, R7, #10         ; main_menu_12
    LDW R1, R7, #4          ; main_menu_neg_1
    LDW R2, R7, #10         ; 12 ...
    ADD R2, R2, #2          ; ... + 2 = main_menu_14 (el bloque de constantes está lleno)
    BR mm_call_op

mm_one_q12:                 ; Reduccion_Argumento: (Q3.12) -> (Q3.12)
    LDW R0, R7, #10         ; main_menu_12
    LDW R1, R7, #4          ; main_menu_neg_1
    LDW R2, R7, #10         ; main_menu_12
    BR mm_call_op

mm_one_q12_result_q8:       ; G15_Q312_Q78: (Q3.12) -> (Q7.8)
    LDW R0, R7, #10         ; main_menu_12
    LDW R1, R7, #4          ; main_menu_neg_1
    LDW R2, R7, #6          ; main_menu_8
    BR mm_call_op

mm_two_q15:                 ; CORDIC_DIV: (Q0.15, Q0.15) -> (Q0.15)
    LDW R0, R7, #10         ; 12 ...
    ADD R0, R0, #3          ; ... + 3 = main_menu_15
    ADD R1, R0, #0
    ADD R2, R0, #0
    BR mm_call_op

mm_one_q7:                  ; LN_GENERAL_Q8_7: (Q8.7) -> (Q8.7)
    LDW R0, R7, #6          ; 8 ...
    ADD R0, R0, #-1         ; ... - 1 = main_menu_7
    LDW R1, R7, #4          ; main_menu_neg_1
    ADD R2, R0, #0          ; main_menu_7
    BR mm_call_op

mm_p_base_1:
    .FILL mm_base

;   ==- Controlador subrutinas OPERACION -=======================================
mm_call_op:
    LDW R3, R7, #-16
    BRz mm_call_op_silent

    STW R0, R7, #-6         ; [aux_2] = n_entrada1
    STW R1, R7, #-4         ; [aux_3] = n_entrada2
    STW R2, R7, #-2         ; [aux_4] = n_salida

    LDW R0, R4, #0
    STW R0, R7, #-10        ; [aux_0] = var_a
    LDW R0, R4, #2
    STW R0, R7, #-8         ; [aux_1] = var_b

mm_call_op_show_title:
    LDW R0, R5, #2
    TRAP x22                ; print(nodo.texto)

mm_call_op_show1:
    LDW R2, R7, #-6         ; [R2] n_entrada1
    BRn mm_call_op_show2

    LDW R0, R7, #12
    SHL R1, R2, #1          ; (T4)
    ADD R0, R0, R1
    LDW R0, R0, #0
    TRAP x22                ; print("(Q3.12) ")

    LDW R0, R7, #-10
    LDW R1, R7, #-8         ; [R0, R1] (entero, fraccion)
    LDW R3, R7, #14
    JSRR R3                 ; outval(entero, fraccion, n)
    LEA R7, mm_p_base_1
    LDW R7, R7, #0          ; (T2) base otra vez en R7

mm_call_op_show2:
    LDW R2, R7, #-4         ; [R2] n_entrada2
    BRn mm_call_op_exec

    LDW R0, R7, #12
    SHL R1, R2, #1          ; (T4)
    ADD R0, R0, R1
    LDW R0, R0, #0
    TRAP x22                ; print("(Q3.12) ")

    LDW R0, R7, #-8
    AND R1, R1, #0          ; [R0, R1] (entero, 0)
    LDW R3, R7, #14
    JSRR R3                 ; outval(entero, 0, n)
    LEA R7, mm_p_base_2
    LDW R7, R7, #0

mm_call_op_exec:
    LDW R0, R7, #-10
    LDW R1, R7, #-8
    LDW R2, R5, #8
    JSRR R2
    LEA R7, mm_p_base_2
    LDW R7, R7, #0
    STW R0, R7, #-10
    STW R1, R7, #-8         ; [aux_0, aux_1] = node.subrutina(value_a, value_b)

mm_call_op_show_res:
    LDW R2, R7, #-2         ; [R2] n_salida
    BRn mm_call_op_save_result

    LDW R0, R7, #12
    SHL R1, R2, #1          ; (T4)
    ADD R0, R0, R1
    LDW R0, R0, #0
    TRAP x22                ; print("(Q3.12) ")

    LDW R0, R7, #-10
    LDW R1, R7, #-8         ; [R0, R1] resultado
    LDW R3, R7, #14
    JSRR R3                 ; outval(resultado, n_salida)
    LEA R7, mm_p_base_4
    LDW R7, R7, #0

mm_call_op_save_result:
    LDW R0, R7, #-10
    LDW R1, R7, #-8
    ADD R2, R2, #-8
    ADD R2, R2, #-8
    BRz mm_call_op_save_sk1
    AND R1, R1, #0

mm_call_op_save_sk1:
    STW R0, R4, #4
    STW R1, R4, #6

    ADD R4, R4, #4
    ADD R4, R4, #4          ; (T4) cursor_de_op.incr(4)
    STW R4, R7, #-14
    BR mm_go_menu

mm_call_op_silent:
    STW R2, R7, #-2         ; [aux_4] = n_salida
    LDW R0, R4, #0          ; var_a
    LDW R1, R4, #2          ; var_b
    LDW R2, R5, #8
    JSRR R2
    LEA R7, mm_p_base_4
    LDW R7, R7, #0

    LDW R2, R7, #-2
    ADD R2, R2, #-8
    ADD R2, R2, #-8
    BRz mm_silent_save
    AND R1, R1, #0
mm_silent_save:
    STW R0, R4, #4
    STW R1, R4, #6
    ADD R4, R4, #4
    ADD R4, R4, #4          ; (T4) cursor_de_op.incr(4)
    STW R4, R7, #-14

mm_go_menu:
    LEA R1, mm_p_show_menu
    LDW R1, R1, #0
    JMP R1

mm_p_base_2:
    .FILL mm_base
mm_p_base_4:
    .FILL mm_base
mm_p_show_menu:
    .FILL mm_show_menu
mm_p_pend_fin:
    .FILL mm_pend_fin

;   ==- (D1) Operación pendiente -===============================================
mm_pendiente:
    LDW R0, R4, #-2         ; índice de la operación
    LDW R1, R7, #0          ; [R1] mm_pend_cursor
    LEA R2, mm_p_pend_fin
    LDW R2, R2, #0          ; [R2] mm_pend_fin
    CMP R1, R2
    BRzp mm_pend_sin_lugar  ; lista llena: no se escribe
    STW R0, R1, #0          ; mm_pend_lista.append(índice)
mm_pend_sin_lugar:
    ADD R1, R1, #2          ; cuenta la pendiente aunque no tenga lugar
    STW R1, R7, #0
    ADD R4, R4, #4
    ADD R4, R4, #4          ; cursor_de_op.incr(4)
    STW R4, R7, #-14
    BR mm_go_menu

;   ==- Tabla del vector de operaciones (índices 0-23) -==========================
mm_op_table:
    .FILL mm_end                ; 0  salir
    .FILL mm_argrd              ; 1  REDUCCION DE ARGUMENTO (CORDIC)
    .FILL mm_sin_taylor         ; 2  SENO TRIGONOMETRICO (TAYLOR)
    .FILL mm_sin_table          ; 3  SENO TRIGONOMETRICO (TABLE)
    .FILL mm_sin_cheb           ; 4  SENO TRIGONOMETRICO (CHEVYSHEV-PADE)
    .FILL mm_cos                ; 5  COSENO TRIGONOMETRICO (TABLE)
    .FILL mm_base_hex           ; 6  EXPRESION CON BASE (HEX)
    .FILL mm_base_bin           ; 7  EXPRESION CON BASE (BIN)
    .FILL mm_sqrt_nonres        ; 8  RAIZ CUADRADA (NON RESTORING)
    .FILL mm_sqrt_nr            ; 9  RAIZ CUADRADA (NEWTON-RAPHSON)
    .FILL mm_exp                ; 10 EXPONENCIACION
    .FILL mm_pow_mults          ; 11 POTENCIACION (MULTIPLICACIONES SUCESIVAS)
    .FILL mm_pow_expbin         ; 12 POTENCIACION (EXPONENCIACION BINARIA)
    .FILL mm_mult_cordic        ; 13 MULTIPLICACION (CORDIC)
    .FILL mm_mult_basic         ; 14 MULTIPLICACION (BASIC)
    .FILL mm_mult_booth         ; 15 MULTIPLICACION (BOOTH)
    .FILL mm_div_long           ; 16 DIVISION (LONG DIVISION)
    .FILL mm_div_nr             ; 17 DIVISION (NEWTON-RAPHSON)
    .FILL mm_div_cordic         ; 18 DIVISION (CORDIC)
    .FILL mm_log_borch          ; 19 LOGARITMO (BORCHARDT)
    .FILL mm_log_cordic         ; 20 LOGARITMO (CORDIC)
    .FILL mm_mcd                ; 21 MAXIMO COMUN DIVISOR
    .FILL mm_mcm                ; 22 MINIMO COMUN MULTIPLO
    .FILL mm_qtoq               ; 23 Q3.12 -> Q7.8

;   ==- Nodos: controlador, texto, filtro, siguientes, subrutina -===============
mm_init:
    .FILL mm_show_menu
    .FILL #0
    .FILL #0
    .FILL mm_init_next
    .FILL #0
mm_init_next:
    .FILL mm_end
mm_end:
    .FILL mm_return
mm_vuelve_init:             ; "siguientes" de cada operación: vuelve a init
    .FILL mm_init

mm_nodo_pendiente:          ; (D1)
    .FILL mm_pendiente
    .FILL #0
    .FILL #0
    .FILL mm_vuelve_init
    .FILL #0

mm_sin_taylor:
    .FILL mm_one_int_result_q12
    .FILL mm_sin_taylor_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL CALCULAR_SENO
mm_sqrt_nonres:
    .FILL mm_one_q8_result_q9
    .FILL mm_sqrt_nonres_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL SQRT_NR
mm_sqrt_nr:
    .FILL mm_one_dq16
    .FILL mm_sqrt_nr_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL SQRT_NR_DQ16
mm_pow_mults:
    .FILL mm_q8_int_result_q8
    .FILL mm_pow_mults_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL POTENCIA
mm_pow_expbin:
    .FILL mm_two_int
    .FILL mm_pow_expbin_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL EXP_RAPIDA
mm_mult_cordic:
    .FILL mm_two_q8
    .FILL mm_mult_cordic_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL CORDIC_MUL
mm_mult_basic:
    .FILL mm_two_q8_result_dq16
    .FILL mm_mult_basic_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL MULTIPLICARSHIFTANDADD
mm_mult_booth:
    .FILL mm_two_q8
    .FILL mm_mult_booth_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL MULT_BOOTH
mm_base_hex:
    .FILL mm_one_int_noresult
    .FILL mm_base_hex_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL SUB_BASE_HEX
mm_base_bin:
    .FILL mm_one_int_noresult
    .FILL mm_base_bin_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL SUB_BASE_BIN
mm_div_long:
    .FILL mm_two_q8
    .FILL mm_div_long_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL DIV_LONG
mm_div_nr:
    .FILL mm_two_q8
    .FILL mm_div_nr_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL DIV_NEWTON
mm_div_cordic:
    .FILL mm_two_q15
    .FILL mm_div_cordic_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL CORDIC_DIV
mm_log_borch:
    .FILL mm_one_q7
    .FILL mm_log_borch_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL LN_GENERAL_Q8_7
mm_log_cordic:
    .FILL mm_one_q12
    .FILL mm_log_cordic_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL CORDIC_LOG_BASE
mm_mcd:
    .FILL mm_two_int
    .FILL mm_mcd_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL MCD_G7
mm_mcm:
    .FILL mm_two_int
    .FILL mm_mcm_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL MCM
mm_qtoq:
    .FILL mm_one_q12_result_q8
    .FILL mm_qtoq_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL G15_Q312_Q78
mm_argrd:
    .FILL mm_one_q12
    .FILL mm_argrd_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL Reduccion_Argumento
mm_sin_table:
    .FILL mm_one_q12_result_q14
    .FILL mm_sin_table_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL SENO_TABLA
mm_cos:
    .FILL mm_one_q12_result_q14
    .FILL mm_cos_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL COSENO_TABLA
mm_sin_cheb:
    .FILL mm_one_q12_result_q14
    .FILL mm_sin_cheb_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL SEN_CHEB_PADE
mm_exp:
    .FILL mm_one_q12_result_q8
    .FILL mm_exp_text
    .FILL #0
    .FILL mm_vuelve_init
    .FILL EXP_Q3_12

;   ==- Lista de operaciones pendientes encontradas (D1) -=======================
mm_pend_lista:
    .BLKW #24
mm_pend_fin:                ; primera dirección después de la lista (no se escribe)

;   ==- Prefijos de formato (main_menu_prompt_q*_text) -=========================
mm_prompt_q_text_vec:
    .FILL mm_prompt_q0_text
    .FILL mm_prompt_q1_text
    .FILL mm_prompt_q2_text
    .FILL mm_prompt_q3_text
    .FILL mm_prompt_q4_text
    .FILL mm_prompt_q5_text
    .FILL mm_prompt_q6_text
    .FILL mm_prompt_q7_text
    .FILL mm_prompt_q8_text
    .FILL mm_prompt_q9_text
    .FILL mm_prompt_q10_text
    .FILL mm_prompt_q11_text
    .FILL mm_prompt_q12_text
    .FILL mm_prompt_q13_text
    .FILL mm_prompt_q14_text
    .FILL mm_prompt_q15_text
    .FILL mm_prompt_q16_text

;   ==- Textos (los del original; un byte por carácter) -========================
mm_prompt_q0_text:
    .STRINGZ "(int) "
mm_prompt_q1_text:
    .STRINGZ "(Q14.1) "
mm_prompt_q2_text:
    .STRINGZ "(Q13.2) "
mm_prompt_q3_text:
    .STRINGZ "(Q12.3) "
mm_prompt_q4_text:
    .STRINGZ "(Q11.4) "
mm_prompt_q5_text:
    .STRINGZ "(Q10.5) "
mm_prompt_q6_text:
    .STRINGZ "(Q9.6) "
mm_prompt_q7_text:
    .STRINGZ "(Q8.7) "
mm_prompt_q8_text:
    .STRINGZ "(Q7.8) "
mm_prompt_q9_text:
    .STRINGZ "(Q6.9) "
mm_prompt_q10_text:
    .STRINGZ "(Q5.10) "
mm_prompt_q11_text:
    .STRINGZ "(Q4.11) "
mm_prompt_q12_text:
    .STRINGZ "(Q3.12) "
mm_prompt_q13_text:
    .STRINGZ "(Q2.13) "
mm_prompt_q14_text:
    .STRINGZ "(Q1.14) "
mm_prompt_q15_text:
    .STRINGZ "(Q0.15) "
mm_prompt_q16_text:
    .STRINGZ "(Q15.16) "
mm_sin_taylor_text:
    .STRINGZ "\n\n==SENO TRIGONOMETRICO (TAYLOR)==\n"
mm_sqrt_nonres_text:
    .STRINGZ "\n\n==RAIZ CUADRADA (NON RESTORING)==\n"
mm_sqrt_nr_text:
    .STRINGZ "\n\n==RAIZ CUADRADA (NEWTON-RAPHSON)==\n"
mm_pow_mults_text:
    .STRINGZ "\n\n==POTENCIACION (MULTIPLICACIONES SUCESIVAS)==\n"
mm_pow_expbin_text:
    .STRINGZ "\n\n==POTENCIACION (EXPONENCIACION BINARIA)==\n"
mm_mult_cordic_text:
    .STRINGZ "\n\n==MULTIPLICACION (CORDIC)==\n"
mm_mult_basic_text:
    .STRINGZ "\n\n==MULTIPLICACION (BASIC)==\n"
mm_mult_booth_text:
    .STRINGZ "\n\n==MULTIPLICACION (BOOTH)==\n"
mm_base_hex_text:
    .STRINGZ "\n\n==EXPRESION CON BASE (HEX)==\n"
mm_base_bin_text:
    .STRINGZ "\n\n==EXPRESION CON BASE (BIN)==\n"
mm_div_long_text:
    .STRINGZ "\n\n==DIVISION (LONG DIVISION)==\n"
mm_div_nr_text:
    .STRINGZ "\n\n==DIVISION (NEWTON-RAPHSON)==\n"
mm_div_cordic_text:
    .STRINGZ "\n\n==DIVISION (CORDIC)==\n"
mm_log_borch_text:
    .STRINGZ "\n\n==LOGARITMO== (BORCHARDT)\n"
mm_log_cordic_text:
    .STRINGZ "\n\n==LOGARITMO== (CORDIC)\n"
mm_mcd_text:
    .STRINGZ "\n\n==MAXIMO COMUN DIVISOR==\n"
mm_mcm_text:
    .STRINGZ "\n\n==MINIMO COMUN MULTIPLO==\n"
mm_qtoq_text:
    .STRINGZ "\n\n==Q3.12 -> Q7.8==\n"
mm_argrd_text:
    .STRINGZ "\n\n==REDUCCION DE ARGUMENTO (CORDIC)==\n"
mm_sin_table_text:
    .STRINGZ "\n\n==SENO TRIGONOMETRICO (TABLE)==\n"
mm_cos_text:
    .STRINGZ "\n\n==COSENO TRIGONOMETRICO (TABLE)==\n"
mm_sin_cheb_text:
    .STRINGZ "\n\n==SENO TRIGONOMETRICO (CHEVYSHEV-PADE)==\n"
mm_exp_text:
    .STRINGZ "\n\n==EXPONENCIACION==\n"
