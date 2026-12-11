from ed import cambiar as c
# --- pilas: R6 apunta a bytes, cada palabra apilada ocupa 2 bytes ---
c("g18_booth.asm", 46, "#-7", "#-14", "marco de pila de 7 palabras = 14 bytes")
c("g18_booth.asm", 145, "#7", "#14")
c("g23_modulo_sqrt_nr.asm", 33, "#-4", "#-8", "apila 4 palabras = 8 bytes")
c("g23_modulo_sqrt_nr.asm", 99, "#4", "#8")
c("g5_Mul_Sucesiva_POW.asm", 27, "#-4", "#-8")
c("g5_Mul_Sucesiva_POW.asm", 60, "#4", "#8")
c("g5_Mul_Sucesiva_POW.asm", 88, "#-5", "#-10")
c("g5_Mul_Sucesiva_POW.asm", 180, "#5", "#10")
for n in (11, 19, 21, 43, 45, 47, 49, 51, 53, 197, 199, 201, 203, 205, 207):
    c("g22_Tabla_SIN_y_COS.asm", n, "#-1", "#-2", "push de 1 palabra = 2 bytes")
for n in (15, 27, 29, 176, 178, 180, 182, 184, 186, 411, 413, 415, 417, 419, 421):
    c("g22_Tabla_SIN_y_COS.asm", n, "#1", "#2", "pop de 1 palabra = 2 bytes")
# --- g19: puntero a la tabla de pesos (avanza una palabra = 2 bytes) ---
c("g19_cordic_multiplicacion.asm", 349, "#1", "#2", "puntero a CM_TABLA_Z avanza 1 palabra = 2 bytes")
# --- g6_EXP (de abajo hacia arriba para no correr los numeros de linea) ---
c("g6_EXP.asm", 365, "LDR R7, R5, #16", "LD R7, TRABAJO+32")
c("g6_EXP.asm", 346, "#-1", "#-2", "puntero retrocede 1 palabra = 2 bytes")
c("g6_EXP.asm", 345, "LDR R3, R5, #17", "LD R3, TRABAJO+34")
c("g6_EXP.asm", 312, "STR R3, R5, #17", "ST R3, TRABAJO+34", "idem offset 17")
c("g6_EXP.asm", 310, "ADD R3, R5, #15", "ADD R3, R5, #15\n        ADD R3, R3, #15", "&TRABAJO+15 palabras = +30 bytes")
c("g6_EXP.asm", 301, "STR R7, R5, #16", "ST R7, TRABAJO+32", "offset 16 palabras no entra en LDH/STH (5 bits): acceso PC-relativo")
c("g6_EXP.asm", 263, "ADD R0, R0, #4 ", "ADD R0, R0, #15\n        ADD R0, R0, #15\n        ADD R0, R0, #8 ", "fila de 17x2 palabras = 68 bytes (antes 34 palabras)")
c("g6_EXP.asm", 196, "#-2", "#-4", "tabla de pares de palabras: paso de 2 palabras = 4 bytes")
