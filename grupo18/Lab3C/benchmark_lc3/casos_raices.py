"""
casos_raices.py - g19 y g21 como raíces independientes.

Los dos archivos empiezan con .ORIG x3000 y traen su propio programa de prueba (entrada
por teclado, llamada a su subrutina y HALT). Como dependencias del menú, el linker
ignora ese .ORIG (advertencia) y su programa nunca se ejecuta. Acá se enlaza CADA UNO
COMO RAÍZ: queda en x3000, su .ORIG se respeta, la entrada es la primera instrucción
del archivo y no se mezcla con main_grupo27.

De dónde sale cada expectativa:
  g19  encabezado del archivo, líneas 8-12 y 43: "512 x 768 -> 1536 (= 6.0)"; "si |a*b|
       no entra en Q7.8 se muestra DESBORDAMIENTO"; ESTADO 0 = ok / 1 = desbordamiento.
  g21  sin contrato escrito: solo se comprueba que termine (N4) y que su subrutina dé
       lo mismo como raíz que llamada desde el menú (op. 2, misma entrada 600).
"""

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

G19 = "g19_cordic_multiplicacion"
G21 = "g21_senotaylor_subrutina"


@dataclass(frozen=True)
class RootCase:
    id: str
    root: str
    title: str
    input_text: str
    source: str
    expect_symbols: Dict[str, int] = field(default_factory=dict)     # etiqueta de la raíz -> valor
    expect_output: Optional[str] = None                               # expresión regular (search)
    informative: Tuple[str, ...] = ()                                 # etiquetas a informar
    scope: str = "total"
    note: str = ""


ROOT_CASES = [
    RootCase("R-g19-1", G19, "512 x 768 -> 1536 (ejemplo del encabezado)", "512\n768\n",
             "lib/g19_cordic_multiplicacion.asm:8-10, 43",
             expect_symbols={"RESULTADO_Q78": 1536, "ESTADO": 0},
             expect_output=r"Resultado en formato Q7\.8: 1536\n"),
    RootCase("R-g19-2", G19, "32767 x 512 no entra en Q7.8 -> DESBORDAMIENTO", "32767\n512\n",
             "lib/g19_cordic_multiplicacion.asm:11-12, 43",
             expect_symbols={"ESTADO": 1}, expect_output=r"DESBORDAMIENTO"),
    RootCase("R-g19-3", G19, "-640 x 832 (-2.5 x 3.25)", "-640\n832\n",
             "lib/g19_cordic_multiplicacion.asm:8-9",
             expect_symbols={"ESTADO": 0}, informative=("RESULTADO_Q78",), scope="parcial",
             note="el valor no está documentado (CORDIC es aproximado): solo N4 y ESTADO"),
    RootCase("R-g21-1", G21, "60 grados (entrada \"60\\n\" -> 600 décimas)", "60\n",
             "lib/g21_senotaylor_subrutina.asm:1-91", informative=("RESULTADO",),
             scope="parcial",
             note="sin contrato de precisión; se compara con la op. 2 del menú (misma entrada)"),
    RootCase("R-g21-2", G21, "90.0 grados", "90.0\n", "lib/g21_senotaylor_subrutina.asm:1-91",
             informative=("RESULTADO",), scope="parcial", note="sin contrato de precisión"),
    RootCase("R-g21-3", G21, "45.5 grados (un decimal)", "45.5\n",
             "lib/g21_senotaylor_subrutina.asm:1-91", informative=("RESULTADO",),
             scope="parcial", note="sin contrato de precisión"),
]
