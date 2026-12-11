"""
arnes.py - Arnés diferencial LC-3 / ISA nativa (benchmark nativo, etapa N2).

Ejecuta un programa LC-3 y su equivalente en la ISA nativa, cada uno en su simulador y de forma
independiente, y compara lo que hicieron:

    programa LC-3 ---ejecutar_lc3----> Ejecucion --+
                                                    +--comparar--> Comparacion
    programa nativo --ejecutar_nativo--> Ejecucion -+

No reimplementa ninguno de los dos simuladores: usa sus API públicas.

  LC-3     lc3.toolchain.build (construcción) y lc3.simulator.runner.create_cpu +
           LC3CPU.run + LC3CPU.result() (ejecución; es exactamente lo que hace run_image, pero
           conservando la CPU por si el simulador lanza una excepción).
  nativa   assembler.assemble (o la Imagen de benchmark_nativo.construir) y
           simulator.runner.run_program.

Uso
---
    from benchmark_nativo.arnes import (construir_lc3, ensamblar_nativo,
                                        ejecutar_y_comparar)

    lc3 = construir_lc3(texto_lc3)                 # LinkedImage
    nativo = ensamblar_nativo(texto_nativo)        # LoadedProgram (o una Imagen de N1)
    comparacion = ejecutar_y_comparar(lc3, nativo, entrada_lc3="", max_instrucciones=10_000)
    comparacion.coinciden                          # True / False
    print(comparacion.informe())

Estado de una ejecución (Estado)
--------------------------------
  HALTED                 terminó con HALT (o TRAP x25). Es el ÚNICO estado exitoso.
  LIMITE_INSTRUCCIONES   ejecutó `max_instrucciones` sin terminar: ejecución interrumpida.
  ERROR                  el simulador detectó un fallo del programa (instrucción inválida, TRAP
                         desconocido, dirección impar, RTI...). Se conserva su tipo y su mensaje.
  ENTRADA_AGOTADA        solo LC-3: GETC/IN pidió un carácter y no quedaba entrada (el simulador
                         nativo, en cambio, entrega EOF = xFFFF y sigue).
  EXCEPCION              el simulador lanzó una excepción que no es un fallo del programa (por
                         ejemplo, un defecto interno). Se conserva la excepción.

Contadores de instrucciones
---------------------------
Los dos simuladores cuentan las instrucciones del programa ejecutadas con éxito: HALT cuenta, la
instrucción que falla no, cada TRAP es UNA instrucción y no se ejecutan instrucciones de sistema
operativo. LC-3: ExecutionResult.instruction_count. Nativa: RunResult.instruction_count. Al
alcanzar el límite, el contador vale exactamente `max_instrucciones`.

La diferencia de instrucciones NO es una diferencia de tiempo ni de ciclos: cuenta instrucciones
de dos ISA distintas, sin modelo temporal.

Salida
------
Los dos simuladores escriben caracteres de 8 bits (LC-3: bits 7..0 de cada palabra; nativa: un
byte por carácter), así que cada salida se convierte a bytes con latin-1 sin pérdida (cada
carácter de código 0..255 es ese mismo byte). La comparación es byte por byte, sin normalizar
espacios, saltos de línea ni ningún carácter.

Entrada
-------
Cada arquitectura recibe su propia entrada (str o bytes). Se rechazan los caracteres de código
mayor que 255 antes de ejecutar: LC-3 los trata como error y la ISA nativa los reemplaza por
'?', así que el mismo texto daría resultados distintos por una razón ajena al programa.

PC final
--------
Se informa tal como lo da cada simulador: en LC-3 es una dirección de PALABRA, en la ISA nativa
una dirección de BYTE. No son comparables entre sí.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, Sequence, Tuple, Union

from assembler.assembler import ASSEMBLY_ERRORS, assemble
from benchmark_nativo.construir import Imagen
from lc3.linker.image import LinkedImage
from lc3.simulator.result import StopReason
from lc3.simulator.runner import create_cpu
from lc3.toolchain import BuildOutcome, build
from simulator.loader import LoadedProgram
from simulator.runner import RunStatus, run_program

__all__ = [
    "ARQUITECTURA_LC3",
    "ARQUITECTURA_NATIVA",
    "Comparacion",
    "Ejecucion",
    "ErrorDeConstruccion",
    "Estado",
    "MAX_INSTRUCCIONES_PREDETERMINADO",
    "comparar",
    "construir_lc3",
    "ejecutar_lc3",
    "ejecutar_nativo",
    "ejecutar_y_comparar",
    "ensamblar_nativo",
]

ARQUITECTURA_LC3 = "LC-3"
ARQUITECTURA_NATIVA = "nativa"

# Coincide con el límite predeterminado del simulador LC-3. El nativo usa 100 000 por defecto,
# que no alcanza para el recorrido completo del benchmark.
MAX_INSTRUCCIONES_PREDETERMINADO = 2_000_000

_MAXIMO_CARACTER = 0xFF

Entrada = Union[str, bytes, bytearray]


class Estado(Enum):
    """Cómo terminó (o se interrumpió) una ejecución. Solo HALTED es exitoso."""
    HALTED = "HALTED"
    LIMITE_INSTRUCCIONES = "LIMITE_INSTRUCCIONES"
    ERROR = "ERROR"
    ENTRADA_AGOTADA = "ENTRADA_AGOTADA"
    EXCEPCION = "EXCEPCION"


class ErrorDeConstruccion(Exception):
    """El fuente no se pudo construir (LC-3) o ensamblar (nativo).

    diagnosticos  mensajes de error, uno por problema
    """

    def __init__(self, arquitectura: str, diagnosticos: Sequence[str]):
        self.arquitectura = arquitectura
        self.diagnosticos = tuple(diagnosticos)
        detalle = "\n  ".join(self.diagnosticos) or "(sin detalle)"
        super().__init__(f"no se pudo construir el programa {arquitectura}:\n  {detalle}")


# ======================================================================
# Resultado de una ejecución
# ======================================================================
@dataclass(frozen=True)
class Ejecucion:
    """Lo que hizo un programa en una arquitectura.

    arquitectura       ARQUITECTURA_LC3 o ARQUITECTURA_NATIVA
    estado             Estado
    salida             todo lo escrito por los TRAP de salida, en bytes (también si falló)
    instrucciones      instrucciones ejecutadas con éxito; None si el simulador lanzó una
                       excepción y no hay forma de conocerlas (EXCEPCION en la ISA nativa)
    max_instrucciones  límite con el que se ejecutó
    pc                 PC final según el simulador (ver unidad_pc), o None si no se conoce
    unidad_pc          "palabra" (LC-3) o "byte" (nativa)
    error_tipo         nombre de la clase de la excepción (ERROR, EXCEPCION y, en LC-3,
                       ENTRADA_AGOTADA); si no, None
    error_mensaje      texto de esa excepción; si no, None
    resultado          resultado original del simulador (ExecutionResult o RunResult), o None
    excepcion          la excepción capturada (solo EXCEPCION)
    """
    arquitectura: str
    estado: Estado
    salida: bytes
    instrucciones: Optional[int]
    max_instrucciones: int
    pc: Optional[int]
    unidad_pc: str
    error_tipo: Optional[str] = None
    error_mensaje: Optional[str] = None
    resultado: Any = None
    excepcion: Optional[BaseException] = None

    def __post_init__(self):
        if self.arquitectura not in (ARQUITECTURA_LC3, ARQUITECTURA_NATIVA):
            raise ValueError(f"arquitectura desconocida: {self.arquitectura!r}")
        if not isinstance(self.estado, Estado):
            raise TypeError(f"estado debe ser un Estado, se recibió {self.estado!r}")
        if not isinstance(self.salida, bytes):
            raise TypeError(f"salida debe ser bytes, se recibió {type(self.salida).__name__}")
        if (self.estado is Estado.EXCEPCION) != (self.excepcion is not None):
            raise ValueError("excepcion debe existir solo con el estado EXCEPCION")
        tiene_error = self.error_tipo is not None
        if self.estado in (Estado.ERROR, Estado.EXCEPCION) and not tiene_error:
            raise ValueError(f"el estado {self.estado.value} requiere error_tipo")
        if self.estado in (Estado.HALTED, Estado.LIMITE_INSTRUCCIONES) and tiene_error:
            raise ValueError(f"el estado {self.estado.value} no admite error_tipo")

    @property
    def ok(self) -> bool:
        """True exclusivamente si el programa terminó con HALT."""
        return self.estado is Estado.HALTED

    @property
    def longitud_salida(self) -> int:
        return len(self.salida)

    def describir(self) -> str:
        """Una línea legible con el estado, las instrucciones y el error, si lo hay."""
        instrucciones = "desconocidas" if self.instrucciones is None else f"{self.instrucciones}"
        texto = (f"{self.arquitectura}: {self.estado.value}, instrucciones {instrucciones} "
                 f"(límite {self.max_instrucciones}), salida {len(self.salida)} bytes")
        if self.pc is not None:
            texto += f", PC x{self.pc:04X} ({self.unidad_pc})"
        if self.error_tipo is not None:
            texto += f", {self.error_tipo}: {self.error_mensaje}"
        return texto


# ======================================================================
# Validaciones comunes
# ======================================================================
def _validar_max(max_instrucciones: int) -> None:
    if isinstance(max_instrucciones, bool) or not isinstance(max_instrucciones, int):
        raise TypeError(f"max_instrucciones debe ser un entero, se recibió {max_instrucciones!r}")
    if max_instrucciones < 1:
        raise ValueError(f"max_instrucciones debe ser al menos 1, se recibió {max_instrucciones}")


def _entrada_como_texto(entrada: Entrada, nombre: str) -> str:
    """Convierte la entrada a str (bytes: latin-1) y rechaza caracteres de más de 8 bits."""
    if isinstance(entrada, (bytes, bytearray)):
        return bytes(entrada).decode("latin-1")
    if not isinstance(entrada, str):
        raise TypeError(f"{nombre} debe ser str o bytes, se recibió {type(entrada).__name__}")
    for posicion, caracter in enumerate(entrada):
        if ord(caracter) > _MAXIMO_CARACTER:
            raise ValueError(f"{nombre}: el carácter {caracter!r} (posición {posicion}, código "
                             f"{ord(caracter)}) no cabe en 8 bits")
    return entrada


def _salida_como_bytes(texto: str) -> bytes:
    """Salida del simulador -> bytes, sin pérdida (todos los caracteres son de 8 bits)."""
    try:
        return texto.encode("latin-1")
    except UnicodeEncodeError as error:       # ningún simulador produce esto
        raise ValueError(f"el simulador escribió un carácter de más de 8 bits: "
                         f"{error}") from None


# ======================================================================
# Construcción
# ======================================================================
def construir_lc3(fuente: str, *, ruta: Optional[str] = None,
                  carpetas_biblioteca: Sequence[str] = (),
                  nombre_raiz: Optional[str] = None) -> LinkedImage:
    """Construye un programa LC-3 con lc3.toolchain.build y devuelve su LinkedImage.

    Lanza ErrorDeConstruccion con los diagnósticos de error si la construcción falla.
    """
    resultado = build(fuente, ruta, tuple(carpetas_biblioteca), root_name=nombre_raiz)
    if not resultado.ok:
        raise ErrorDeConstruccion(ARQUITECTURA_LC3, [str(d) for d in resultado.errors])
    return resultado.image


def ensamblar_nativo(fuente: str, simbolos_externos=None) -> LoadedProgram:
    """Ensambla un fuente nativo completo (con .ORIG) y devuelve su LoadedProgram.

    Para programas de varios módulos, usar benchmark_nativo.construir.construir: su Imagen se
    puede pasar directamente a ejecutar_nativo.
    Lanza ErrorDeConstruccion si el ensamblador rechaza el fuente.
    """
    try:
        programa = assemble(fuente, simbolos_externos)
    except ASSEMBLY_ERRORS as error:
        errores = getattr(error, "errors", None) or (error,)
        raise ErrorDeConstruccion(ARQUITECTURA_NATIVA, [str(e) for e in errores]) from error
    return LoadedProgram(programa.origin, programa.data)


# ======================================================================
# Ejecución
# ======================================================================
_ESTADOS_LC3 = {
    StopReason.HALTED: Estado.HALTED,
    StopReason.STEP_LIMIT: Estado.LIMITE_INSTRUCCIONES,
    StopReason.ERROR: Estado.ERROR,
    StopReason.INPUT_EXHAUSTED: Estado.ENTRADA_AGOTADA,
}

_ESTADOS_NATIVOS = {
    RunStatus.HALTED: Estado.HALTED,
    RunStatus.INSTRUCTION_LIMIT: Estado.LIMITE_INSTRUCCIONES,
    RunStatus.ERROR: Estado.ERROR,
}


def ejecutar_lc3(programa: Union[LinkedImage, BuildOutcome], entrada: Entrada = "",
                 max_instrucciones: int = MAX_INSTRUCCIONES_PREDETERMINADO) -> Ejecucion:
    """Ejecuta un programa LC-3 en una CPU nueva y devuelve su Ejecucion.

    programa  LinkedImage, o BuildOutcome de una construcción correcta
    entrada   texto que leerán GETC/IN; si se agota, el estado es ENTRADA_AGOTADA

    El estado inicial es el de lc3.simulator.runner.create_cpu (PC en la entrada de la imagen,
    R6 = xFE00, el resto en 0) y no se escribe ninguna leyenda al hacer HALT.
    Los errores de uso (tipos o límite inválidos) se lanzan antes de ejecutar.
    """
    if isinstance(programa, BuildOutcome):
        if not programa.ok:
            raise ValueError("la construcción LC-3 falló: no hay imagen para ejecutar")
        programa = programa.image
    if not isinstance(programa, LinkedImage):
        raise TypeError(f"se esperaba un LinkedImage o un BuildOutcome, se recibió "
                        f"{type(programa).__name__}")
    _validar_max(max_instrucciones)
    texto = _entrada_como_texto(entrada, "entrada")

    cpu = None
    try:
        cpu = create_cpu(programa, input_text=texto)
        cpu.run(max_instrucciones)
        resultado = cpu.result()
    except Exception as error:               # noqa: BLE001 - se informa, no se oculta
        return Ejecucion(
            arquitectura=ARQUITECTURA_LC3, estado=Estado.EXCEPCION,
            salida=_salida_como_bytes(cpu.output) if cpu is not None else b"",
            instrucciones=cpu.instruction_count if cpu is not None else None,
            max_instrucciones=max_instrucciones,
            pc=cpu.registers.pc if cpu is not None else None, unidad_pc="palabra",
            error_tipo=type(error).__name__, error_mensaje=str(error), excepcion=error)

    estado = _ESTADOS_LC3.get(resultado.stop_reason)
    if estado is None:                        # PAUSED: run() nunca lo deja
        raise RuntimeError(f"estado LC-3 inesperado después de run(): {resultado.stop_reason}")
    error_tipo = error_mensaje = None
    if resultado.error is not None:
        error_tipo, error_mensaje = resultado.error.type, resultado.error.message
    elif estado is Estado.ENTRADA_AGOTADA:
        error_tipo = "InputExhaustedError"
        error_mensaje = f"el programa pide entrada en x{resultado.pc:04X} y no hay más"
    return Ejecucion(
        arquitectura=ARQUITECTURA_LC3, estado=estado, salida=_salida_como_bytes(resultado.output),
        instrucciones=resultado.instruction_count, max_instrucciones=max_instrucciones,
        pc=resultado.pc, unidad_pc="palabra", error_tipo=error_tipo,
        error_mensaje=error_mensaje, resultado=resultado)


def ejecutar_nativo(programa: Union[LoadedProgram, Imagen], entrada: Entrada = "",
                    max_instrucciones: int = MAX_INSTRUCCIONES_PREDETERMINADO) -> Ejecucion:
    """Ejecuta un programa nativo con simulator.runner.run_program y devuelve su Ejecucion.

    programa  LoadedProgram, o Imagen de benchmark_nativo.construir (se usa Imagen.programa())
    entrada   texto que leerá GETC; al agotarse, GETC entrega EOF (xFFFF) y el programa sigue

    Los errores de uso (tipos o límite inválidos) se lanzan antes de ejecutar.
    """
    if isinstance(programa, Imagen):
        programa = programa.programa()
    if not isinstance(programa, LoadedProgram):
        raise TypeError(f"se esperaba un LoadedProgram o una Imagen, se recibió "
                        f"{type(programa).__name__}")
    _validar_max(max_instrucciones)
    texto = _entrada_como_texto(entrada, "entrada")

    try:
        resultado = run_program(programa, stdin=texto, max_steps=max_instrucciones)
    except Exception as error:               # noqa: BLE001 - se informa, no se oculta
        # run_program crea su CPU adentro: si lanza, no hay salida ni contador que conservar.
        return Ejecucion(
            arquitectura=ARQUITECTURA_NATIVA, estado=Estado.EXCEPCION, salida=b"",
            instrucciones=None, max_instrucciones=max_instrucciones, pc=None, unidad_pc="byte",
            error_tipo=type(error).__name__, error_mensaje=str(error), excepcion=error)

    return Ejecucion(
        arquitectura=ARQUITECTURA_NATIVA, estado=_ESTADOS_NATIVOS[resultado.status],
        salida=_salida_como_bytes(resultado.output), instrucciones=resultado.instruction_count,
        max_instrucciones=max_instrucciones, pc=resultado.pc, unidad_pc="byte",
        error_tipo=resultado.error_type, error_mensaje=resultado.error_message,
        resultado=resultado)


# ======================================================================
# Comparación
# ======================================================================
def _primera_diferencia(a: bytes, b: bytes) -> Optional[int]:
    """Primera posición en la que difieren `a` y `b`; None si son iguales.

    Si una es prefijo de la otra, la posición es la longitud de la más corta.
    """
    for posicion, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return posicion
    if len(a) != len(b):
        return min(len(a), len(b))
    return None


def _byte(datos: bytes, posicion: Optional[int]) -> Optional[int]:
    if posicion is None or posicion >= len(datos):
        return None
    return datos[posicion]


def _mostrar_byte(valor: Optional[int]) -> str:
    if valor is None:
        return "(no hay: la salida terminó)"
    caracter = chr(valor)
    visible = repr(caracter) if caracter.isprintable() or caracter in "\n\r\t" else "no imprimible"
    return f"x{valor:02X} {visible}"


@dataclass(frozen=True)
class Comparacion:
    """Comparación de una ejecución LC-3 con una nativa.

    coinciden           True solo si las dos terminaron con HALT y sus salidas son idénticas
                        byte por byte
    motivos             por qué no coinciden (vacío si coinciden)
    primera_diferencia  primera posición (en bytes) donde difieren las salidas; None si son
                        idénticas. Si una es prefijo de la otra, es la longitud de la más corta
    byte_lc3            byte de la salida LC-3 en esa posición (None si la salida ya terminó)
    byte_nativo         byte de la salida nativa en esa posición (None si la salida ya terminó)
    """
    lc3: Ejecucion
    nativa: Ejecucion
    coinciden: bool
    motivos: Tuple[str, ...]
    primera_diferencia: Optional[int]
    byte_lc3: Optional[int]
    byte_nativo: Optional[int]

    @property
    def salidas_iguales(self) -> bool:
        return self.primera_diferencia is None

    @property
    def longitud_lc3(self) -> int:
        return len(self.lc3.salida)

    @property
    def longitud_nativa(self) -> int:
        return len(self.nativa.salida)

    @property
    def diferencia_instrucciones(self) -> Optional[int]:
        """Instrucciones nativas menos instrucciones LC-3 (con signo); None si falta un contador."""
        if self.lc3.instrucciones is None or self.nativa.instrucciones is None:
            return None
        return self.nativa.instrucciones - self.lc3.instrucciones

    @property
    def diferencia_absoluta(self) -> Optional[int]:
        """Valor absoluto de diferencia_instrucciones; None si falta un contador.

        Si alguna ejecución no terminó con HALT, su contador es parcial y la diferencia también.
        """
        diferencia = self.diferencia_instrucciones
        return None if diferencia is None else abs(diferencia)

    @property
    def diferencia_porcentual(self) -> Optional[float]:
        """(nativa - LC-3) / LC-3 x 100, con signo.

        Solo tiene sentido si las dos ejecuciones son equivalentes (coinciden: las dos terminaron
        y produjeron la misma salida) y LC-3 ejecutó al menos una instrucción; si no, None.
        Es una relación entre cantidades de instrucciones, no entre tiempos ni ciclos.
        """
        if not self.coinciden or not self.lc3.instrucciones:
            return None
        return self.diferencia_instrucciones / self.lc3.instrucciones * 100.0

    def informe(self) -> str:
        """Texto legible con el resultado de la comparación. No escribe ningún archivo."""
        lineas = [f"Resultado: {'COINCIDEN' if self.coinciden else 'NO COINCIDEN'}"]
        for motivo in self.motivos:
            lineas.append(f"  - {motivo}")
        lineas.append(self.lc3.describir())
        lineas.append(self.nativa.describir())
        lineas.append(f"Longitud de la salida: LC-3 {self.longitud_lc3} bytes, "
                      f"nativa {self.longitud_nativa} bytes")
        if self.primera_diferencia is None:
            lineas.append("Salidas idénticas byte por byte.")
        else:
            lineas.append(f"Primera diferencia en el byte {self.primera_diferencia}: "
                          f"LC-3 {_mostrar_byte(self.byte_lc3)}, "
                          f"nativa {_mostrar_byte(self.byte_nativo)}")
        if self.diferencia_instrucciones is None:
            lineas.append("Diferencia de instrucciones: no disponible (falta un contador).")
        else:
            parcial = "" if self.lc3.ok and self.nativa.ok else " (contadores parciales)"
            lineas.append(f"Diferencia de instrucciones (nativa - LC-3): "
                          f"{self.diferencia_instrucciones:+d}, absoluta "
                          f"{self.diferencia_absoluta}{parcial}")
        if self.diferencia_porcentual is not None:
            lineas.append(f"Diferencia porcentual respecto de LC-3: "
                          f"{self.diferencia_porcentual:+.2f} %")
        lineas.append("Nota: son cantidades de instrucciones ejecutadas, no tiempos ni ciclos.")
        return "\n".join(lineas)


def comparar(lc3: Ejecucion, nativa: Ejecucion) -> Comparacion:
    """Compara dos ejecuciones ya hechas: la primera LC-3, la segunda nativa."""
    if not isinstance(lc3, Ejecucion) or not isinstance(nativa, Ejecucion):
        raise TypeError("comparar() recibe dos Ejecucion")
    if lc3.arquitectura != ARQUITECTURA_LC3 or nativa.arquitectura != ARQUITECTURA_NATIVA:
        raise ValueError("comparar() recibe primero la ejecución LC-3 y después la nativa")

    posicion = _primera_diferencia(lc3.salida, nativa.salida)
    motivos = []
    for ejecucion in (lc3, nativa):
        if not ejecucion.ok:
            motivos.append(f"{ejecucion.arquitectura} no terminó con HALT "
                           f"({ejecucion.estado.value})")
    if posicion is not None:
        motivos.append(f"las salidas difieren desde el byte {posicion}")
    return Comparacion(lc3=lc3, nativa=nativa, coinciden=not motivos, motivos=tuple(motivos),
                       primera_diferencia=posicion, byte_lc3=_byte(lc3.salida, posicion),
                       byte_nativo=_byte(nativa.salida, posicion))


def ejecutar_y_comparar(programa_lc3: Union[LinkedImage, BuildOutcome],
                        programa_nativo: Union[LoadedProgram, Imagen], *,
                        entrada_lc3: Entrada = "", entrada_nativa: Optional[Entrada] = None,
                        max_instrucciones: int = MAX_INSTRUCCIONES_PREDETERMINADO
                        ) -> Comparacion:
    """Ejecuta los dos programas por separado y compara sus ejecuciones.

    entrada_nativa  por defecto, la misma que entrada_lc3
    max_instrucciones se aplica a cada arquitectura por separado
    """
    if entrada_nativa is None:
        entrada_nativa = entrada_lc3
    return comparar(ejecutar_lc3(programa_lc3, entrada_lc3, max_instrucciones),
                    ejecutar_nativo(programa_nativo, entrada_nativa, max_instrucciones))
