"""
ide - Entorno de desarrollo (IDE) para la ISA de Lab 3c.

CAPAS
-----
    ide/ui    interfaz gráfica (PySide6). Solo dibuja y reenvía acciones.
    ide/core  lógica del IDE en Python puro, SIN Qt: ensamblar, ejecutar y, más
              adelante, depurar. Se prueba con unittest aunque PySide6 no esté instalado.

Las dependencias van en un solo sentido:

    ide/ui  ──►  ide/core  ──►  assembler/, simulator/

`assembler/` y `simulator/` no conocen al IDE y no se modifican: el núcleo solo usa sus
funciones públicas. La ejecución por terminal (`python3 -m assembler`,
`python3 -m simulator`) sigue funcionando igual.

Punto de entrada: `python3 -m ide` (ver ide/__main__.py).
"""
