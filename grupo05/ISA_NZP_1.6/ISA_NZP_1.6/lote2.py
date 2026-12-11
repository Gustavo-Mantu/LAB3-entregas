from ed import cambiar as c
F = "g27_main_menu_PROGRESO.asm"
# de abajo hacia arriba
c(F, 460, "ADD R4 R4 #4", "ADD R4 R4 #8", "cursor_de_op.incr(4 palabras) = 8 bytes")
for n in (437, 409, 393, 299, 275, 259):
    c(F, n, "ADD R0 R0 R1", "ADD R1 R1 R1\n    ADD R0 R0 R1", "indice en vector de punteros: *2 (palabras de 2 bytes)")
c(F, 109, "ADD R5 R5 R0", "ADD R0 R0 R0\n    ADD R5 R5 R0", "indice en tabla de nodos: *2")
c(F, 105, "ADD R1 R1 #1", "ADD R1 R1 #2", "cursor_de_op.incr(): 1 palabra = 2 bytes")
c(F, 81, "ADD R1 R1 R0", "ADD R0 R0 R0\n    ADD R1 R1 R0", "indice en vector de nodos siguientes: *2")
c(F, 65, "ADD R0 R0 #1", "ADD R0 R0 #2", "cursor_de_op.incr()")
