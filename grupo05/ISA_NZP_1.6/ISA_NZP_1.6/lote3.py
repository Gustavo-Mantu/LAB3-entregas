from ed import cambiar as c, sub_all as s
NOTA = "texto en memoria = cadena de bytes (STB/LDB, cursor +1)"
# --- todec: escribe la cadena de salida ---
n = s("g27_todec.asm", r"\bSTR R0 R1 #0", "STB R0 R1 #0", NOTA)
print("todec STB:", n)
# tabla de expresiones: avanza de a 2 palabras = 4 bytes; el offset inicial de 8 palabras = 16 bytes
n = s("g27_todec.asm", r"ADD R5 R5 #2( +;.*expresiones\.incr)", r"ADD R5 R5 #4\1", "tabla de pares de palabras: incr(2 palabras) = 4 bytes")
print("todec incr:", n)
c("g27_todec.asm", 73, "ADD R5 R5 #8", "", "offset de 8 palabras (16 bytes) pasa al LEA de la linea anterior")
c("g27_todec.asm", 72, "LEA R5 todec_expr_vec", "LEA R5 todec_expr_vec+16")
# --- getline: guarda lo tipeado ---
print("getline STB:", s("g27_getline.asm", r"\bSTR R0 R2 #0", "STB R0 R2 #0", NOTA))
# --- fromdec / fromhex: leen el texto ---
print("fromdec LDB:", s("g27_fromdec.asm", r"\bLDR (R0 R4 #0)", r"LDB \1", NOTA))
print("fromhex LDB:", s("g27_fromhex.asm", r"\bLDR (R[23] R1 #0)", r"LDB \1", NOTA))
# --- getcfiltered: el filtro es un .STRINGZ de pares de caracteres ---
print("getcf LDB:", s("g27_getcfiltered.asm", r"\bLDR (R[23] R1 #[01])", r"LDB \1", "el filtro es un .STRINGZ (bytes)"))
# --- menu: buffer char+'\0' para fromhex ---
print("menu STB:", s("g27_main_menu_PROGRESO.asm", r"\bSTR (R0 R1 #[01])", r"STB \1", NOTA))
