from ed import cambiar as c
c("g22_Tabla_SIN_y_COS.asm", 287, "ADD  R5, R5, R4", "ADD  R4, R4, R4\n        ADD  R5, R5, R4", "indice de tabla de palabras: *2 (R4 se reinicia justo despues)")
c("g12_subrutina_grupo_12.asm", 99, "ADD R4, R4, R3", "ADD R3, R3, R3\n    ADD R4, R4, R3", "indice de tabla de palabras: *2 (R3 se recarga despues)")
c("g11_CORDICLog.asm", 90, "ADD  R4, R4, #1", "ADD  R4, R4, #2", "R4 es el indice de las tablas SEQ_I y LUT_ATANH: avanza 1 palabra = 2 bytes")
