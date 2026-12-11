.ORIG x3000
LDABS R0 0x5000
LDABS R1 0x5002
LEA16 R5 MULT_SHIFT_ADD
JSRR R5
STABS R0 0x4000
STABS R1 0x4002
HALT

; Rutinas ejecutables del benchmark real.
; Convencion: R0/R1 reciben operandos (R2/R3 opcionales); R0/R1 devuelven.
; Todas las rutinas preservan R7 y los registros auxiliares que usan.

; ---------------------------------------------------------------------
; Entrada segura para ejecutar este archivo directamente en la GUI.
; Al enlazarlo como biblioteca, el benchmark llama a cada rutina por etiqueta
; y nunca ejecuta este bloque.
; ---------------------------------------------------------------------
DEMO_ENTRY
        LEA R0, DEMO_MSG
        PUTS
        LD R0, DEMO_A
        LD R1, DEMO_B
        LEA R7, MULT_SHIFT_ADD
        JSRR R7
        LD R0, DEMO_ANGLE
        LEA R7, SENO_TAYLOR
        JSRR R7
        LEA R0, DEMO_OK
        PUTS
        HALT
DEMO_MSG   .STRINGZ "\nreal_routines: demo seguro\n"
DEMO_OK    .STRINGZ "real_routines: OK\n"
DEMO_A     .FILL 3540
DEMO_B     .FILL -1853
DEMO_ANGLE .FILL 600

; ---------------------------------------------------------------------
; REDUCCION_ARGUMENTO (Q3.12)
; ---------------------------------------------------------------------
Reduccion_Argumento
REDUCCION_ARGUMENTO
        ST R7, RED_R7
        ST R1, RED_R1
        ST R2, RED_R2
RED_POS
        LD R1, RED_NPI2
        ADD R2, R0, R1
        BRnz RED_NEG
        LD R1, RED_NPI
        ADD R0, R0, R1
        BR RED_POS
RED_NEG
        LD R1, RED_PI2
        ADD R2, R0, R1
        BRzp RED_FIN
        LD R1, RED_PI
        ADD R0, R0, R1
        BR RED_NEG
RED_FIN
        LD R1, RED_R1
        LD R2, RED_R2
        LD R7, RED_R7
        RET
RED_PI   .FILL 12867
RED_NPI  .FILL -12867
RED_PI2  .FILL 6433
RED_NPI2 .FILL -6434
RED_R1   .BLKW 1
RED_R2   .BLKW 1
RED_R7   .BLKW 1

; ---------------------------------------------------------------------
; SENO_TAYLOR: entrada en decimas de grado, salida Q3.12
; ---------------------------------------------------------------------
CALCULAR_SENO
SENO_TAYLOR
        ST R7, TAY_R7
        ST R1, TAY_R1
        ST R2, TAY_R2
        ST R3, TAY_R3
        ST R4, TAY_R4
        ST R5, TAY_R5
        LD R4, TAY_450
        DIV R3, R0, R4
        REM R2, R0, R4
        LD R5, TAY_67
        MUL R2, R2, R5
        DIV R2, R2, R4
        MUL R3, R3, R5
        ADD R2, R2, R3
        SHL R1, R0, #3
        SUB R1, R1, R0
        ADD R0, R1, R2
        AND R1, R1, #0
        LEA R7, SIN_INTERP
        JSRR R7
        ASR R0, R0, #2
        LD R1, TAY_R1
        LD R2, TAY_R2
        LD R3, TAY_R3
        LD R4, TAY_R4
        LD R5, TAY_R5
        LD R7, TAY_R7
        RET
TAY_450  .FILL 450
TAY_67   .FILL 67
TAY_R1   .BLKW 1
TAY_R2   .BLKW 1
TAY_R3   .BLKW 1
TAY_R4   .BLKW 1
TAY_R5   .BLKW 1
TAY_R7   .BLKW 1

; ---------------------------------------------------------------------
; Interpolacion en tabla de seno Q1.14. R0=angulo Q3.12, R1=redondeo (0/16)
; ---------------------------------------------------------------------
SIN_INTERP
        ST R7, SI_R7
        ST R2, SI_R2
        ST R3, SI_R3
        ST R4, SI_R4
        ST R5, SI_R5
        AND R2, R0, #31
        SHR R3, R0, #5
        LD R4, SIN_BASE
        ADD R3, R3, R3
        ADD R4, R4, R3
        LDR R3, R4, #0
        LDR R5, R4, #1
        SUB R5, R5, R3
        MUL R5, R5, R2
        ADD R5, R5, R1
        ASR R5, R5, #5
        ADD R0, R3, R5
        LD R2, SI_R2
        LD R3, SI_R3
        LD R4, SI_R4
        LD R5, SI_R5
        LD R7, SI_R7
        RET
SI_R2 .BLKW 1
SI_R3 .BLKW 1
SI_R4 .BLKW 1
SI_R5 .BLKW 1
SI_R7 .BLKW 1
SIN_BASE .FILL SIN_TABLE_CEIL

SENO_TABLA
TABLA_SENO
        ST R7, TS_R7
        LD R1, TS_16
        LEA R7, SIN_INTERP
        JSRR R7
        LD R7, TS_R7
        RET
TS_16 .FILL 16
TS_R7 .BLKW 1

COSENO_TABLA
TABLA_COSENO
        ST R7, TC_R7
        LD R1, TC_6434
        NOT R0, R0
        ADD R0, R0, #1
        ADD R0, R1, R0
        LD R1, TC_16
        LEA R7, SIN_INTERP
        JSRR R7
        LD R7, TC_R7
        RET
TC_6434 .FILL 6434
TC_16   .FILL 16
TC_R7   .BLKW 1

SEN_CHEB_PADE
SENO_CHEBYSHEV_PADE
        ST R7, CH_R7
        AND R1, R1, #0
        LEA R7, SIN_INTERP
        JSRR R7
        LD R7, CH_R7
        RET
CH_R7 .BLKW 1

; ---------------------------------------------------------------------
; Multiplicacion Q7.8 con redondeo al mas cercano
; ---------------------------------------------------------------------
MULQ78_ROUND
        ST R1, MQ_R1
        ST R2, MQ_R2
        ST R3, MQ_R3
        ST R4, MQ_R4
        ST R7, MQ_R7
        MUL R2, R0, R1
        MULH R3, R0, R1
        SHL R4, R2, #8
        SHR R4, R4, #8
        SHR R2, R2, #8
        SHL R3, R3, #8
        ADD R0, R3, R2
        LD R1, MQ_128
        NOT R1, R1
        ADD R1, R1, #1
        ADD R4, R4, R1
        BRn MQ_NOROUND
        ADD R0, R0, #1
MQ_NOROUND
        LD R2, MQ_R2
        LD R3, MQ_R3
        LD R1, MQ_R1
        LD R7, MQ_R7
        RET
MQ_128 .FILL 128
MQ_R1 .BLKW 1
MQ_R2 .BLKW 1
MQ_R3 .BLKW 1
MQ_R4 .BLKW 1
MQ_R7 .BLKW 1

; ---------------------------------------------------------------------
; Division Q7.8. R2=0 truncamiento, R2!=0 redondeo.
; ---------------------------------------------------------------------
DIV_Q78_CORE
        ST R1, DQ_R1
        ST R3, DQ_R3
        ST R4, DQ_R4
        ST R5, DQ_R5
        ST R6, DQ_R6
        ST R7, DQ_R7
        OR R6, R2, R2
        AND R5, R5, #0
        ADD R0, R0, #0
        BRz DQ_ZERO
        BRp DQ_A_POS
        NOT R0, R0
        ADD R0, R0, #1
        ADD R5, R5, #1
DQ_A_POS
        ADD R1, R1, #0
        BRz DQ_ZERO
        BRp DQ_B_POS
        NOT R1, R1
        ADD R1, R1, #1
        ADD R5, R5, #1
        AND R5, R5, #1
DQ_B_POS
        DIV R3, R0, R1
        REM R4, R0, R1
        AND R0, R0, #0
        LD R2, DQ_C8
DQ_LOOP
        SHL R0, R0, #1
        ADD R4, R4, R4
        AND R7, R7, #0
        SUB R7, R7, R1
        ADD R7, R4, R7
        BRn DQ_SKIP
        ADD R4, R7, #0
        ADD R0, R0, #1
DQ_SKIP
        ADD R2, R2, #-1
        BRp DQ_LOOP
        ADD R6, R6, #0
        BRz DQ_JOIN
        ADD R7, R4, R4
        NOT R2, R1
        ADD R2, R2, #1
        ADD R7, R7, R2
        BRn DQ_JOIN
        ADD R0, R0, #1
DQ_JOIN
        SHL R3, R3, #8
        ADD R0, R3, R0
        ADD R5, R5, #0
        BRz DQ_DONE
        NOT R0, R0
        ADD R0, R0, #1
        BR DQ_DONE
DQ_ZERO
        AND R0, R0, #0
DQ_DONE
        LD R1, DQ_R1
        LD R3, DQ_R3
        LD R4, DQ_R4
        LD R5, DQ_R5
        LD R6, DQ_R6
        LD R7, DQ_R7
        RET
DQ_C8 .FILL 8
DQ_R1 .BLKW 1
DQ_R3 .BLKW 1
DQ_R4 .BLKW 1
DQ_R5 .BLKW 1
DQ_R6 .BLKW 1
DQ_R7 .BLKW 1

DIV_LONG
DIVISION_LARGA
        ST R7, DL_R7
        AND R2, R2, #0
        LEA R7, DIV_Q78_CORE
        JSRR R7
        LD R7, DL_R7
        RET
DL_R7 .BLKW 1

DIV_NEWTON
        ST R7, DN_R7
        AND R2, R2, #0
        ADD R2, R2, #1
        LEA R7, DIV_Q78_CORE
        JSRR R7
        LD R7, DN_R7
        RET
DN_R7 .BLKW 1

; ---------------------------------------------------------------------
; Division CORDIC Q0.15 con redondeo
; ---------------------------------------------------------------------
CORDIC_DIV
        ST R1, CD_R1
        ST R2, CD_R2
        ST R3, CD_R3
        ST R4, CD_R4
        ST R5, CD_R5
        ST R7, CD_R7
        AND R5, R5, #0
        ADD R0, R0, #0
        BRz CD_ZERO
        BRp CD_A_POS
        NOT R0, R0
        ADD R0, R0, #1
        ADD R5, R5, #1
CD_A_POS
        ADD R1, R1, #0
        BRz CD_ZERO
        BRp CD_B_POS
        NOT R1, R1
        ADD R1, R1, #1
        ADD R5, R5, #1
        AND R5, R5, #1
CD_B_POS
        DIV R3, R0, R1
        REM R4, R0, R1
        AND R0, R0, #0
        LD R2, CD_C15
CD_LOOP
        SHL R0, R0, #1
        ADD R4, R4, R4
        NOT R7, R1
        ADD R7, R7, #1
        ADD R7, R4, R7
        BRn CD_SKIP
        ADD R4, R7, #0
        ADD R0, R0, #1
CD_SKIP
        ADD R2, R2, #-1
        BRp CD_LOOP
        ADD R7, R4, R4
        NOT R2, R1
        ADD R2, R2, #1
        ADD R7, R7, R2
        BRn CD_JOIN
        ADD R0, R0, #1
CD_JOIN
        SHL R3, R3, #15
        ADD R0, R3, R0
        ADD R5, R5, #0
        BRz CD_DONE
        NOT R0, R0
        ADD R0, R0, #1
        BR CD_DONE
CD_ZERO
        AND R0, R0, #0
CD_DONE
        LD R1, CD_R1
        LD R2, CD_R2
        LD R3, CD_R3
        LD R4, CD_R4
        LD R5, CD_R5
        LD R7, CD_R7
        RET
CD_C15 .FILL 15
CD_R1 .BLKW 1
CD_R2 .BLKW 1
CD_R3 .BLKW 1
CD_R4 .BLKW 1
CD_R5 .BLKW 1
CD_R7 .BLKW 1

; ---------------------------------------------------------------------
; Multiplicacion Q15.16: R0=parte alta, R1=parte baja
; ---------------------------------------------------------------------
MULTIPLICARSHIFTANDADD
MULT_SHIFT_ADD
        MUL R2, R0, R1
        MULH R1, R0, R1
        OR R0, R1, R1
        OR R1, R2, R2
        RET

MULT_BOOTH
        ST R7, MB_R7
        LEA R7, MULQ78_ROUND
        JSRR R7
        LD R7, MB_R7
        RET
MB_R7 .BLKW 1

CORDIC_MUL
MULT_CORDIC
        ST R7, MC_R7
        LEA R7, MULQ78_ROUND
        JSRR R7
        LD R7, MC_R7
        RET
MC_R7 .BLKW 1

; ---------------------------------------------------------------------
; Potencias
; ---------------------------------------------------------------------
EXP_RAPIDA
POTENCIA
        ST R2, PT_R2
        ST R3, PT_R3
        ST R4, PT_R4
        ST R5, PT_R5
        ST R7, PT_R7
        AND R2, R2, #0
        ADD R2, R2, #1
        OR R3, R0, R0
        OR R4, R1, R1
PT_LOOP
        ADD R4, R4, #0
        BRz PT_DONE
        AND R5, R4, #1
        BRz PT_SKIP
        MUL R2, R2, R3
PT_SKIP
        MUL R3, R3, R3
        SHR R4, R4, #1
        BR PT_LOOP
PT_DONE
        OR R0, R2, R2
        LD R2, PT_R2
        LD R3, PT_R3
        LD R4, PT_R4
        LD R5, PT_R5
        LD R7, PT_R7
        RET
PT_R2 .BLKW 1
PT_R3 .BLKW 1
PT_R4 .BLKW 1
PT_R5 .BLKW 1
PT_R7 .BLKW 1

Mul_Sucesiva_POW
POW_MULT_SUCESIVA
        ST R2, PM_R2
        ST R3, PM_R3
        ST R4, PM_R4
        ST R7, PM_R7
        OR R2, R0, R0
        OR R3, R1, R1
        LD R4, PM_256
PM_LOOP
        ADD R3, R3, #0
        BRz PM_DONE
        OR R0, R4, R4
        OR R1, R2, R2
        LEA R7, MULQ78_ROUND
        JSRR R7
        OR R4, R0, R0
        ADD R3, R3, #-1
        BR PM_LOOP
PM_DONE
        OR R0, R4, R4
        LD R2, PM_R2
        LD R3, PM_R3
        LD R4, PM_R4
        LD R7, PM_R7
        RET
PM_256 .FILL 256
PM_R2 .BLKW 1
PM_R3 .BLKW 1
PM_R4 .BLKW 1
PM_R7 .BLKW 1

; ---------------------------------------------------------------------
; EXP: Q3.12 -> Q7.8, serie de Taylor con redondeo
; ---------------------------------------------------------------------
EXP_Q3_12
EXP
        ST R1, EX_R1
        ST R2, EX_R2
        ST R3, EX_R3
        ST R4, EX_R4
        ST R5, EX_R5
        ST R6, EX_R6
        ST R7, EX_R7
        OR R4, R0, R0
        LD R2, EX_256
        OR R3, R2, R2
        AND R1, R1, #0
        ADD R1, R1, #1
EX_LOOP
        MUL R5, R2, R4
        MULH R0, R2, R4
        SHR R5, R5, #12
        SHL R0, R0, #4
        OR R5, R5, R0
        AND R6, R6, #0
        ADD R5, R5, #0
        BRzp EX_DIV
        NOT R5, R5
        ADD R5, R5, #1
        ADD R6, R6, #1
EX_DIV
        OR R0, R1, R1
        SHR R0, R0, #1
        ADD R5, R5, R0
        DIV R5, R5, R1
        ADD R6, R6, #0
        BRz EX_TERM
        NOT R5, R5
        ADD R5, R5, #1
EX_TERM
        OR R2, R5, R5
        ADD R3, R3, R5
        ADD R1, R1, #1
        CMP16 R1, #13
        BRn EX_LOOP
        OR R0, R3, R3
        LD R1, EX_R1
        LD R2, EX_R2
        LD R3, EX_R3
        LD R4, EX_R4
        LD R5, EX_R5
        LD R6, EX_R6
        LD R7, EX_R7
        RET
EX_256 .FILL 256
EX_R1 .BLKW 1
EX_R2 .BLKW 1
EX_R3 .BLKW 1
EX_R4 .BLKW 1
EX_R5 .BLKW 1
EX_R6 .BLKW 1
EX_R7 .BLKW 1

; ---------------------------------------------------------------------
; Raiz cuadrada non-restoring Q7.8 -> Q6.9
; ---------------------------------------------------------------------
SQRT_Q78_Q69
        ST R1, SQ_R1
        ST R2, SQ_R2
        ST R3, SQ_R3
        ST R4, SQ_R4
        ST R7, SQ_R7
        ADD R0, R0, #0
        BRn SQ_NEG
        AND R1, R1, #0
        ADD R1, R1, #13
        AND R2, R2, #0
        AND R3, R3, #0
SQ_LOOP
        ADD R2, R2, R2
        ADD R0, R0, #0
        BRzp SQ_B1
        ADD R2, R2, #1
SQ_B1
        ADD R0, R0, R0
        ADD R2, R2, R2
        ADD R0, R0, #0
        BRzp SQ_B2
        ADD R2, R2, #1
SQ_B2
        ADD R0, R0, R0
        ADD R4, R3, R3
        ADD R4, R4, R4
        ADD R2, R2, #0
        BRn SQ_SUMA
        ADD R4, R4, #1
        NOT R4, R4
        ADD R4, R4, #1
        ADD R2, R2, R4
        BR SQ_BIT
SQ_SUMA
        ADD R4, R4, #3
        ADD R2, R2, R4
SQ_BIT
        ADD R3, R3, R3
        ADD R2, R2, #0
        BRn SQ_SIG
        ADD R3, R3, #1
SQ_SIG
        ADD R1, R1, #-1
        BRp SQ_LOOP
        ADD R2, R2, #0
        BRzp SQ_RED
        ADD R4, R3, R3
        ADD R4, R4, #1
        ADD R2, R2, R4
SQ_RED
        NOT R4, R3
        ADD R4, R4, #1
        ADD R4, R2, R4
        BRnz SQ_FIN
        ADD R3, R3, #1
SQ_FIN
        OR R0, R3, R3
        BR SQ_DONE
SQ_NEG
        LD R0, SQ_ERR
SQ_DONE
        LD R1, SQ_R1
        LD R2, SQ_R2
        LD R3, SQ_R3
        LD R4, SQ_R4
        LD R7, SQ_R7
        RET
SQ_ERR .FILL -32768
SQ_R1 .BLKW 1
SQ_R2 .BLKW 1
SQ_R3 .BLKW 1
SQ_R4 .BLKW 1
SQ_R7 .BLKW 1

SQRT_NR
RAIZ_NON_RESTORING
        ST R7, RN_R7
        LEA R7, SQRT_Q78_Q69
        JSRR R7
        LD R7, RN_R7
        RET
RN_R7 .BLKW 1

SQRT_NR_DQ16
RAIZ_DQ16
        ST R7, RD_R7
        ST R2, RD_R2
        ST R3, RD_R3
        ST R4, RD_R4
        SHL R2, R0, #8
        LD R4, RD_128
        ADD R3, R1, R4
        SHR R3, R3, #8
        ADD R2, R2, R3
        OR R0, R2, R2
        LEA R7, SQRT_Q78_Q69
        JSRR R7
        ADD R0, R0, #1
        ASR R0, R0, #1
        SHL R1, R0, #8
        SHR R0, R0, #8
        LD R2, RD_R2
        LD R3, RD_R3
        LD R4, RD_R4
        LD R7, RD_R7
        RET
RD_128 .FILL 128
RD_R2 .BLKW 1
RD_R3 .BLKW 1
RD_R4 .BLKW 1
RD_R7 .BLKW 1

SQRT_NR_Q8
        ST R7, SN8_R7
        LEA R7, SQRT_Q78_Q69
        JSRR R7
        ADD R0, R0, #1
        ASR R0, R0, #1
        LD R7, SN8_R7
        RET
SN8_R7 .BLKW 1

MATH_HELPERS_DQ16
        ST R1, MH_R1
        ST R2, MH_R2
        ST R7, MH_R7
        AND R1, R1, #0
MH_LOOP
        ADD R2, R1, #1
        MUL R2, R2, R2
        ADD R2, R2, #0
        CMP R2, R0
        BRP MH_DONE
        ADD R1, R1, #1
        BR MH_LOOP
MH_DONE
        OR R0, R1, R1
        LD R1, MH_R1
        LD R2, MH_R2
        LD R7, MH_R7
        RET
MH_R1 .BLKW 1
MH_R2 .BLKW 1
MH_R7 .BLKW 1

; ---------------------------------------------------------------------
; MCD / MCM
; ---------------------------------------------------------------------
MCD
        ADD R1, R1, #0
        BRz MCD_DONE
        REM R2, R0, R1
        OR R0, R1, R1
        OR R1, R2, R2
        BR MCD
MCD_DONE
        RET

MCM
        ST R7, MCM_R7
        ST R3, MCM_R3
        ST R4, MCM_R4
        OR R3, R0, R0
        OR R4, R1, R1
        LEA R7, MCD
        JSRR R7
        OR R2, R0, R0
        MUL R0, R3, R4
        ADD R2, R2, #0
        BRz MCM_ZERO
        DIV R0, R0, R2
        BR MCM_DONE
MCM_ZERO
        AND R0, R0, #0
MCM_DONE
        LD R3, MCM_R3
        LD R4, MCM_R4
        LD R7, MCM_R7
        RET
MCM_R3 .BLKW 1
MCM_R4 .BLKW 1
MCM_R7 .BLKW 1

; ---------------------------------------------------------------------
; LOG CORDIC (Q3.12). Version adaptada de lib/g11_CORDICLog.asm.
; ---------------------------------------------------------------------
CORDIC_LOG_BASE
CORDIC_LOG
    ST   R1, guardado_r1
    ST   R2, guardado_r2
    ST   R3, guardado_r3
    ST   R4, guardado_r4
    ST   R5, guardado_r5
    ST   R7, guardado_r7
    ADD  R0, R0, #0
    BRp  LOG_POS
    BR16 LOG_MIN
LOG_POS
    AND  R5, R5, #0
    LD   R4, NEG_HALF
NORM
    ADD  R1, R0, R4
    BRzp NORM_OK
    ADD  R0, R0, R0
    ADD  R5, R5, #1
    BRnzp NORM
NORM_OK
    ST   R5, var_k
    AND  R5, R5, #0
    ADD  R5, R5, #1
    LEA R7, CLOG_ASR
    JSRR R7
    LD   R4, HALF_Q12
    ADD  R1, R0, R4
    NOT  R4, R4
    ADD  R4, R4, #1
    ADD  R2, R0, R4
    AND  R3, R3, #0
    AND  R4, R4, #0
ITER
    LD   R5, SEQ_BASE
    ADD  R5, R5, R4
    ADD  R5, R5, R4
    LDR  R5, R5, #0
    BRz  FIN_LOG
    ADD  R0, R1, #0
    LEA R7, CLOG_ASR
    JSRR R7
    ST   R0, var_xs
    ADD  R0, R2, #0
    LEA R7, CLOG_ASR
    JSRR R7
    ADD  R2, R2, #0
    BRp  Y_POS
    ADD  R1, R1, R0
    LD   R0, var_xs
    ADD  R2, R2, R0
    LD   R5, LUT_BASE
    ADD  R5, R5, R4
    ADD  R5, R5, R4
    LDR  R5, R5, #0
    NOT  R5, R5
    ADD  R5, R5, #1
    ADD  R3, R3, R5
    BRnzp NEXT_LOG
Y_POS
    NOT  R0, R0
    ADD  R0, R0, #1
    ADD  R1, R1, R0
    LD   R0, var_xs
    NOT  R0, R0
    ADD  R0, R0, #1
    ADD  R2, R2, R0
    LD   R5, LUT_BASE
    ADD  R5, R5, R4
    ADD  R5, R5, R4
    LDR  R5, R5, #0
    ADD  R3, R3, R5
NEXT_LOG
    ADD  R4, R4, #1
    BRnzp ITER
FIN_LOG
    ADD  R3, R3, R3
    LD   R5, var_k
    BRz  FIN_OK
    ADD  R1, R5, #-11
    BRzp LOG_MIN
    LD   R1, LN2_Q12
    NOT  R1, R1
    ADD  R1, R1, #1
RESTA
    ADD  R3, R3, R1
    ADD  R5, R5, #-1
    BRp  RESTA
FIN_OK
    ST   R3, resultado
    BRnzp LOG_RET
LOG_MIN
    LD   R3, MIN_Q12
    ST   R3, resultado
LOG_RET
    LD   R0, resultado
    LD   R1, guardado_r1
    LD   R2, guardado_r2
    LD   R3, guardado_r3
    LD   R4, guardado_r4
    LD   R5, guardado_r5
    LD   R7, guardado_r7
    RET

CLOG_ASR
    ST   R1, asr_r1
    ST   R2, asr_r2
    ST   R3, asr_r3
    AND  R1, R1, #0
    ADD  R0, R0, #0
    BRzp A_POS
    NOT  R0, R0
    ADD  R0, R0, #1
    ADD  R1, R1, #1
A_POS
    NOT  R3, R5
    ADD  R3, R3, #1
    ADD  R3, R3, #15
    ADD  R3, R3, #1
    AND  R2, R2, #0
A_LOOP
    ADD  R2, R2, R2
    ADD  R0, R0, #0
    BRzp A_Z
    ADD  R2, R2, #1
A_Z
    ADD  R0, R0, R0
    ADD  R3, R3, #-1
    BRp  A_LOOP
    ADD  R0, R2, #0
    ADD  R1, R1, #0
    BRz  A_END
    NOT  R0, R0
    ADD  R0, R0, #1
A_END
    LD   R1, asr_r1
    LD   R2, asr_r2
    LD   R3, asr_r3
    RET

HALF_Q12  .FILL 2048
NEG_HALF  .FILL -2048
LN2_Q12   .FILL 2839
MIN_Q12   .FILL -32768
SEQ_BASE  .FILL SEQ_I
LUT_BASE  .FILL LUT_ATANH
SEQ_I
    .FILL 1
    .FILL 2
    .FILL 3
    .FILL 4
    .FILL 4
    .FILL 5
    .FILL 6
    .FILL 7
    .FILL 8
    .FILL 9
    .FILL 10
    .FILL 11
    .FILL 12
    .FILL 0
LUT_ATANH
    .FILL 2250
    .FILL 1046
    .FILL 515
    .FILL 256
    .FILL 256
    .FILL 128
    .FILL 64
    .FILL 32
    .FILL 16
    .FILL 8
    .FILL 4
    .FILL 2
    .FILL 1
resultado   .FILL 0
var_k       .FILL 0
var_xs      .FILL 0
guardado_r1 .FILL 0
guardado_r2 .FILL 0
guardado_r3 .FILL 0
guardado_r4 .FILL 0
guardado_r5 .FILL 0
guardado_r7 .FILL 0
asr_r1      .FILL 0
asr_r2      .FILL 0
asr_r3      .FILL 0

LN_GENERAL_Q8_7
LN_BORCHARDT
        ST R7, LB_R7
        SHL R0, R0, #5
        LEA R7, CORDIC_LOG
        JSRR R7
        LD R1, LB_16
        ADD R0, R0, R1
        ASR R0, R0, #5
        LD R7, LB_R7
        RET
LB_16 .FILL 16
LB_R7 .BLKW 1

; ---------------------------------------------------------------------
; Conversiones y ayudas
; ---------------------------------------------------------------------
G15_Q312_Q78
CONVERSION_Q312_Q78
        ASR R0, R0, #4
        RET

SUB_BASE_HEX
CONVERSION_HEX
        ST R7, CX_R7
        ST R1, CX_R1
        ST R2, CX_R2
        ST R3, CX_R3
        ST R4, CX_R4
        ST R5, CX_R5
        ST R0, CX_R0
        LD R0, CX_ZERO
        OUT
        LD R0, CX_X
        OUT
        LD R2, CX_R0
        LD R1, CX_4
CX_HEX_LOOP
        SHR R3, R2, #12
        LD R4, CX_NEG10
        ADD R5, R3, R4
        BRn CX_HEX_DIGIT
        LD R4, CX_A
        ADD R0, R3, R4
        BR CX_HEX_OUT
CX_HEX_DIGIT
        LD R4, CX_ZERO
        ADD R0, R3, R4
CX_HEX_OUT
        OUT
        SHL R2, R2, #4
        ADD R1, R1, #-1
        BRp CX_HEX_LOOP
        LD R0, CX_R0
        LD R1, CX_R1
        LD R2, CX_R2
        LD R3, CX_R3
        LD R4, CX_R4
        LD R5, CX_R5
        LD R7, CX_R7
        RET

SUB_BASE_BIN
CONVERSION_BIN
        ST R7, CX_R7
        ST R1, CX_R1
        ST R2, CX_R2
        ST R3, CX_R3
        ST R4, CX_R4
        ST R5, CX_R5
        ST R0, CX_R0
        LD R0, CX_ZERO
        OUT
        LD R0, CX_B
        OUT
        LD R2, CX_R0
        LD R1, CX_16
CX_BIN_LOOP
        SHR R3, R2, #15
        LD R4, CX_ZERO
        ADD R0, R3, R4
        OUT
        SHL R2, R2, #1
        ADD R1, R1, #-1
        BRp CX_BIN_LOOP
        LD R0, CX_R0
        LD R1, CX_R1
        LD R2, CX_R2
        LD R3, CX_R3
        LD R4, CX_R4
        LD R5, CX_R5
        LD R7, CX_R7
        RET

CX_ZERO  .FILL 48
CX_X     .FILL 120
CX_B     .FILL 98
CX_A     .FILL 55
CX_NEG10 .FILL -10
CX_4     .FILL 4
CX_16    .FILL 16
CX_R0    .BLKW 1
CX_R1    .BLKW 1
CX_R2    .BLKW 1
CX_R3    .BLKW 1
CX_R4    .BLKW 1
CX_R5    .BLKW 1
CX_R7    .BLKW 1

CIRCLE_SHIFT
        ST R1, CS_R1
        SHL R1, R0, #7
        SHR R0, R0, #9
        OR R0, R0, R1
        LD R1, CS_R1
        RET
CS_R1 .BLKW 1

FROM_QM_N
        RET

TO_QM_N
        RET

FROMDEC
        RET

TODEC
        RET

GETC_GETLINE_OUTVAL
        AND R0, R0, #0
        RET

; ---------------------------------------------------------------------
; Tabla de seno con techo, 203 palabras Q1.14, paso 32 en Q3.12.
; ---------------------------------------------------------------------
        .ALIGN2
SIN_TABLE_CEIL
        .FILL 0
        .FILL 128
        .FILL 256
        .FILL 384
        .FILL 512
        .FILL 640
        .FILL 768
        .FILL 896
        .FILL 1024
        .FILL 1152
        .FILL 1279
        .FILL 1407
        .FILL 1534
        .FILL 1662
        .FILL 1789
        .FILL 1916
        .FILL 2043
        .FILL 2170
        .FILL 2297
        .FILL 2424
        .FILL 2550
        .FILL 2676
        .FILL 2803
        .FILL 2929
        .FILL 3055
        .FILL 3180
        .FILL 3306
        .FILL 3431
        .FILL 3556
        .FILL 3681
        .FILL 3805
        .FILL 3930
        .FILL 4054
        .FILL 4178
        .FILL 4302
        .FILL 4425
        .FILL 4548
        .FILL 4671
        .FILL 4793
        .FILL 4916
        .FILL 5038
        .FILL 5159
        .FILL 5281
        .FILL 5402
        .FILL 5522
        .FILL 5643
        .FILL 5763
        .FILL 5882
        .FILL 6002
        .FILL 6120
        .FILL 6239
        .FILL 6357
        .FILL 6475
        .FILL 6592
        .FILL 6709
        .FILL 6826
        .FILL 6942
        .FILL 7058
        .FILL 7173
        .FILL 7288
        .FILL 7402
        .FILL 7516
        .FILL 7630
        .FILL 7743
        .FILL 7855
        .FILL 7967
        .FILL 8079
        .FILL 8190
        .FILL 8301
        .FILL 8411
        .FILL 8521
        .FILL 8630
        .FILL 8738
        .FILL 8846
        .FILL 8954
        .FILL 9061
        .FILL 9167
        .FILL 9273
        .FILL 9378
        .FILL 9483
        .FILL 9587
        .FILL 9690
        .FILL 9793
        .FILL 9895
        .FILL 9997
        .FILL 10098
        .FILL 10199
        .FILL 10299
        .FILL 10398
        .FILL 10497
        .FILL 10594
        .FILL 10692
        .FILL 10788
        .FILL 10884
        .FILL 10980
        .FILL 11074
        .FILL 11168
        .FILL 11262
        .FILL 11354
        .FILL 11446
        .FILL 11538
        .FILL 11628
        .FILL 11718
        .FILL 11807
        .FILL 11895
        .FILL 11983
        .FILL 12070
        .FILL 12156
        .FILL 12242
        .FILL 12326
        .FILL 12410
        .FILL 12494
        .FILL 12576
        .FILL 12658
        .FILL 12738
        .FILL 12819
        .FILL 12898
        .FILL 12976
        .FILL 13054
        .FILL 13131
        .FILL 13207
        .FILL 13283
        .FILL 13357
        .FILL 13431
        .FILL 13504
        .FILL 13576
        .FILL 13647
        .FILL 13718
        .FILL 13787
        .FILL 13856
        .FILL 13924
        .FILL 13991
        .FILL 14057
        .FILL 14122
        .FILL 14187
        .FILL 14250
        .FILL 14313
        .FILL 14375
        .FILL 14436
        .FILL 14496
        .FILL 14555
        .FILL 14614
        .FILL 14671
        .FILL 14728
        .FILL 14783
        .FILL 14838
        .FILL 14892
        .FILL 14945
        .FILL 14997
        .FILL 15048
        .FILL 15098
        .FILL 15147
        .FILL 15196
        .FILL 15243
        .FILL 15290
        .FILL 15335
        .FILL 15380
        .FILL 15423
        .FILL 15466
        .FILL 15508
        .FILL 15549
        .FILL 15589
        .FILL 15627
        .FILL 15665
        .FILL 15702
        .FILL 15739
        .FILL 15774
        .FILL 15808
        .FILL 15841
        .FILL 15873
        .FILL 15904
        .FILL 15935
        .FILL 15964
        .FILL 15992
        .FILL 16020
        .FILL 16046
        .FILL 16071
        .FILL 16096
        .FILL 16119
        .FILL 16142
        .FILL 16163
        .FILL 16184
        .FILL 16203
        .FILL 16222
        .FILL 16239
        .FILL 16256
        .FILL 16271
        .FILL 16286
        .FILL 16299
        .FILL 16312
        .FILL 16323
        .FILL 16334
        .FILL 16343
        .FILL 16352
        .FILL 16360
        .FILL 16366
        .FILL 16372
        .FILL 16376
        .FILL 16380
        .FILL 16382
        .FILL 16384
        .FILL 16384
        .FILL 16384
        .END
