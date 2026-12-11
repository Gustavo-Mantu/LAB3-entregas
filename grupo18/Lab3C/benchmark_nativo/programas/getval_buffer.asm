; =============================================================================
; BUFFER - ISA nativa Lab3C. Benchmark nativo, N4 (cadena de impresión).
; Equivalente de lib/g27_getval_buffer.asm (benchmark original, que no se modifica): el
; buffer compartido por las subrutinas del grupo 27.
;
; Módulo de benchmark_nativo.construir: sin .ORIG ni .END. Exporta BUFFER (dato).
;
; El original reserva 32 palabras (.BLKW #32) y una palabra final. Se reserva lo mismo: en el
; ensamblador nativo .BLKW #32 son 64 bytes. TODEC nativo escribe un carácter por BYTE (el
; PUTS nativo lee bytes), así que la cadena más larga que escribe (17 caracteres con el
; terminador) ocupa 17 bytes.
; =============================================================================
BUFFER:
    .BLKW #32
BUFFER_END:
    .FILL #0
