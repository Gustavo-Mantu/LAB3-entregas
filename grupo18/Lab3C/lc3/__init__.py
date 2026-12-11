"""
lc3 - Modo LC-3 de Lab3C.

Paquete independiente del modo nativo (assembler/, simulator/), que no lo conoce.
Reproduce la ISA LC-3 original: palabras de 16 bits, memoria de 65.536 palabras,
PC + 1 y desplazamientos en palabras. Ver docs del diseño (fases 2 a 8).

Del paquete nativo solo se reutilizan utilidades genéricas, sin modificarlas; la
lista exacta la verifica tests/test_lc3_structure.py.
"""
