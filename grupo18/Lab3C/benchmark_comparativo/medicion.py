"""
medicion.py - Medición de programas LC-3 y de la ISA nativa Lab3C (benchmark comparativo, E1).

Construye y ejecuta un programa EN MEMORIA, instrucción por instrucción, con las APIs
existentes, sin modificarlas y sin escribir archivos:

  LC-3     lc3.toolchain.build(texto, None, library_dirs, root_name=...)  -> BuildOutcome
           lc3.simulator.runner.create_cpu(image, input_text=...)          -> LC3CPU
  nativa   assembler.assembler.assemble(texto)                             -> EncodedProgram
           assembler.parser.parse_program + assembler.symbols.build_symbol_table (etiquetas)
           simulator.cpu.CPU(io=ConsoleIO(...)) + load_program(data, origin)

Las dos CPU tienen un step() público que ejecuta UNA instrucción y devuelve la instrucción
decodificada. Este módulo llama a step() en un bucle y, alrededor de cada llamada, observa
el PC, la instrucción y las banderas. No cambia nada del comportamiento de las CPU.

QUÉ SE CUENTA
-------------
  total               instrucciones ejecutadas con éxito (igual que el contador de la CPU)
  por mnemónico       el `mnemonic` que devuelve step(). En LC-3, RET es JMP (alias) y
                      HALT es TRAP x25; en la nativa, HALT es una instrucción propia.
  saltos BR           BR ejecutados (incluido BRnzp) y BR tomados. Un BR está tomado si
                      su máscara nzp coincide con las banderas ANTES de ejecutarlo; eso se
                      calcula con el decodificador de cada ISA, no comparando PC. Después de
                      step() se comprueba que el PC sea el destino (tomado) o la instrucción
                      siguiente (no tomado); si no lo es, se lanza MedicionError. Un salto
                      tomado cuyo destino es la instrucción siguiente cuenta como tomado.
  lecturas/escrituras accesos a memoria de DATOS, derivados del mnemónico según la
                      semántica de cada CPU (ver ACCESOS). No incluyen la búsqueda de la
                      instrucción ni los accesos internos de los servicios TRAP.
  traps               TRAP ejecutados, por vector. HALT de LC-3 aparece acá como x25.

HALT Y TRAP
-----------
  - Las dos CPU cuentan HALT como una instrucción: LC-3 como TRAP x25 (mnemónico TRAP), la
    nativa como HALT (o TRAP x25).
  - Cada TRAP cuenta como UNA instrucción en las dos: el servicio se resuelve en Python.
    Lo que el servicio lee o escribe (por ejemplo PUTS) no se ve desde la instrucción y NO
    se suma a lecturas/escrituras.

ACCESOS (verificados en lc3/simulator/cpu.py y simulator/cpu.py)
---------------------------------------------------------------
  LC-3    LD, LDR: 1 lectura    LDI: 2 lecturas (puntero y dato)
          ST, STR: 1 escritura  STI: 1 lectura (puntero) + 1 escritura    LEA: ninguno
  nativa  LDW, LDBL, LDBH: 1 lectura    LDI: 2 lecturas (puntero y dato)
          STW, STBL, STBH: 1 escritura  STI: 1 lectura (puntero) + 1 escritura  LEA: ninguno
  Se cuentan OPERACIONES, no bytes: LDBL lee un byte y LDW una palabra, y las dos cuentan 1.
  No se usa memory_bytes_written de la nativa: mide bytes distintos e incluye la imagen.

VENTANAS DE MEDICIÓN
--------------------
Cada instrucción se asigna a "dentro" o "fuera" de la ventana según su PC inicial;
total = dentro + fuera, mnemónico por mnemónico.

  VentanaRangos(rangos)  dentro = el PC inicial está en alguno de los rangos [inicio, fin).
                         Si la rutina llama a un auxiliar fuera de su rango, hay que pasar
                         también el rango del auxiliar. Limitación: si el driver llama al
                         mismo auxiliar directamente, esas instrucciones también cuentan.
  VentanaLlamada(entrada) dentro = desde la primera instrucción en `entrada` hasta el
                         retorno al llamador, incluido. Incluye cualquier auxiliar que la
                         rutina llame, esté donde esté, y excluye las llamadas del driver
                         al mismo auxiliar. Requisitos: se entra con JSR o JSRR (si no,
                         MedicionError) y la rutina vuelve a la dirección que dejó en R7 la
                         llamada. Cada llamada suma; `llamadas` cuenta cuántas hubo.
                         Si la ejecución termina en HALT con la ventana todavía abierta (la
                         rutina volvió a otra dirección o no volvió), se lanza MedicionError.
                         Con LIMITE, ERROR o SIN_ENTRADA no: esos estados pueden cortar la
                         rutina legítimamente y la medición se devuelve como siempre.

Las direcciones están en las unidades de cada ISA: palabras en LC-3, bytes en la nativa.

ESTADO DE TERMINACIÓN
---------------------
  HALTED       se ejecutó HALT
  LIMITE       se ejecutaron `max_pasos` instrucciones sin HALT
  ERROR        la CPU lanzó un error de ejecución (instrucción inválida, acceso inválido...)
  SIN_ENTRADA  solo LC-3: GETC/IN sin entrada

Instrucciones no son ciclos de reloj ni tiempo: ninguno de los dos simuladores modela ciclos.
"""

import io
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, Mapping, Optional, Sequence, Tuple

__all__ = [
    "Contadores", "MedicionError", "Medicion", "ProgramaLC3", "ProgramaNativo",
    "VentanaLlamada", "VentanaRangos", "construir_lc3", "construir_nativo",
    "medir_lc3", "medir_nativo",
]

LC3 = "LC-3"
NATIVA = "nativa"

# Accesos a memoria de datos por mnemónico: (lecturas, escrituras).
ACCESOS_LC3 = {"LD": (1, 0), "LDR": (1, 0), "LDI": (2, 0),
               "ST": (0, 1), "STR": (0, 1), "STI": (1, 1)}
ACCESOS_NATIVA = {"LDW": (1, 0), "LDBL": (1, 0), "LDBH": (1, 0), "LDI": (2, 0),
                  "STW": (0, 1), "STBL": (0, 1), "STBH": (0, 1), "STI": (1, 1)}

LLAMADAS = ("JSR", "JSRR")


class MedicionError(Exception):
    """Error al construir o medir un programa, o inconsistencia detectada en la medición."""


# ======================================================================
# Ventanas
# ======================================================================
@dataclass(frozen=True)
class VentanaRangos:
    """Dentro: el PC inicial está en alguno de los rangos [inicio, fin)."""
    rangos: Tuple[Tuple[int, int], ...]

    def __post_init__(self):
        rangos = tuple((int(a), int(b)) for a, b in self.rangos)
        for a, b in rangos:
            if not 0 <= a < b <= 0x10000:
                raise ValueError(f"rango inválido [{a:#06x}, {b:#06x})")
        object.__setattr__(self, "rangos", rangos)

    def contiene(self, pc):
        return any(a <= pc < b for a, b in self.rangos)


@dataclass(frozen=True)
class VentanaLlamada:
    """Dentro: desde `entrada` hasta el retorno al llamador, incluidos los auxiliares."""
    entrada: int


# ======================================================================
# Resultados
# ======================================================================
@dataclass
class Contadores:
    instrucciones: int = 0
    por_mnemonico: Counter = field(default_factory=Counter)
    saltos_br: int = 0
    saltos_br_tomados: int = 0
    lecturas_datos: int = 0
    escrituras_datos: int = 0
    traps: Counter = field(default_factory=Counter)

    def sumar(self, mnemonico, es_br, tomado, accesos, vector):
        self.instrucciones += 1
        self.por_mnemonico[mnemonico] += 1
        if es_br:
            self.saltos_br += 1
            self.saltos_br_tomados += int(tomado)
        self.lecturas_datos += accesos[0]
        self.escrituras_datos += accesos[1]
        if vector is not None:
            self.traps[vector] += 1

    def como_dict(self):
        return {
            "instrucciones": self.instrucciones,
            "por_mnemonico": dict(sorted(self.por_mnemonico.items())),
            "saltos_br": self.saltos_br,
            "saltos_br_tomados": self.saltos_br_tomados,
            "lecturas_datos": self.lecturas_datos,
            "escrituras_datos": self.escrituras_datos,
            "traps": {f"x{v:02X}": n for v, n in sorted(self.traps.items())},
        }


@dataclass
class Medicion:
    arquitectura: str
    estado: str                      # HALTED, LIMITE, ERROR, SIN_ENTRADA
    error: Optional[str]
    pc_inicial: int
    pc_final: int
    registros: Tuple[int, ...]
    total: Contadores
    dentro: Optional[Contadores]     # None si no hay ventana
    fuera: Optional[Contadores]
    llamadas: int = 0                # solo VentanaLlamada


# ======================================================================
# Construcción en memoria
# ======================================================================
@dataclass(frozen=True)
class ProgramaLC3:
    image: object                    # LinkedImage
    raiz: str

    def direccion(self, etiqueta):
        return self.image.address_of(self.raiz, etiqueta)


@dataclass(frozen=True)
class ProgramaNativo:
    origin: int
    data: bytes
    simbolos: Mapping[str, int]

    def direccion(self, etiqueta):
        return self.simbolos[etiqueta]


def construir_lc3(texto, library_dirs=(), raiz="medido"):
    """Ensambla y enlaza `texto` con lc3.toolchain.build, sin escribir archivos."""
    from lc3.toolchain import build
    outcome = build(texto, None, tuple(library_dirs), root_name=raiz)
    if outcome.image is None:
        detalle = "; ".join(str(d) for d in outcome.diagnostics) or "sin diagnósticos"
        raise MedicionError(f"no se pudo construir el programa LC-3: {detalle}")
    return ProgramaLC3(outcome.image, raiz)


def construir_nativo(texto):
    """Ensambla `texto` con el ensamblador nativo, sin escribir archivos."""
    from assembler.assembler import ASSEMBLY_ERRORS, assemble
    from assembler.parser import parse_program
    from assembler.symbols import build_symbol_table
    try:
        encoded = assemble(texto)
        tabla = build_symbol_table(parse_program(texto))
    except ASSEMBLY_ERRORS as error:
        raise MedicionError(f"no se pudo ensamblar el programa nativo: {error}") from error
    return ProgramaNativo(encoded.origin, encoded.data, dict(tabla.symbols))


# ======================================================================
# Bucle de medición común
# ======================================================================
class _Ventana:
    """Estado de la ventana durante la ejecución."""

    def __init__(self, ventana):
        self.ventana = ventana
        self.activa = False
        self.retorno = None
        self.llamadas = 0

    def antes(self, pc, registros, ultimo_mnemonico):
        """Decide si la instrucción en `pc` cuenta dentro de la ventana."""
        v = self.ventana
        if v is None:
            return False
        if isinstance(v, VentanaRangos):
            return v.contiene(pc)
        if not self.activa and pc == v.entrada:
            if ultimo_mnemonico not in LLAMADAS:
                raise MedicionError(
                    f"se entró a x{pc:04X} sin JSR/JSRR (instrucción anterior: "
                    f"{ultimo_mnemonico}): no se puede saber la dirección de retorno")
            self.activa = True
            self.retorno = registros[7]
            self.llamadas += 1
        return self.activa

    def despues(self, pc_nuevo):
        if isinstance(self.ventana, VentanaLlamada) and self.activa and pc_nuevo == self.retorno:
            self.activa = False


def _medir(arquitectura, cpu, paso, leer_palabra, decodificar, br_tomado, destino_br,
           siguiente, accesos, registros, ventana, max_pasos, errores, error_entrada):
    total = Contadores()
    dentro = Contadores() if ventana is not None else None
    fuera = Contadores() if ventana is not None else None
    estado_ventana = _Ventana(ventana)
    pc_inicial = cpu.registers.pc
    estado, error, ultimo = "LIMITE", None, None
    ejecutadas = 0
    while not cpu.halted:
        if ejecutadas >= max_pasos:
            break
        pc = cpu.registers.pc
        # Predicción del BR con el decodificador de la ISA, ANTES de ejecutar.
        previo = None
        try:
            previo = decodificar(leer_palabra(pc))
        except Exception:                       # step() reportará el error real
            previo = None
        es_br = previo is not None and previo.mnemonic == "BR"
        tomado = br_tomado(previo, cpu) if es_br else False
        en_ventana = estado_ventana.antes(pc, registros(cpu), ultimo)
        try:
            decoded = paso()
        except error_entrada as exc:
            estado, error = "SIN_ENTRADA", f"{type(exc).__name__}: {exc}"
            break
        except errores as exc:
            estado, error = "ERROR", f"{type(exc).__name__}: {exc}"
            break
        ejecutadas += 1
        pc_nuevo = cpu.registers.pc
        if es_br:
            if decoded.mnemonic != "BR" or decoded.word != previo.word:
                raise MedicionError(f"x{pc:04X}: la instrucción predicha no coincide con la "
                                    f"ejecutada")
            esperado = destino_br(pc, previo) if tomado else siguiente(pc)
            if pc_nuevo != esperado:
                raise MedicionError(
                    f"x{pc:04X}: BR {'tomado' if tomado else 'no tomado'} debía dejar el PC "
                    f"en x{esperado:04X} y quedó en x{pc_nuevo:04X}")
        vector = decoded.vector if decoded.mnemonic == "TRAP" else None
        acceso = accesos.get(decoded.mnemonic, (0, 0))
        for contador in (total, (dentro if en_ventana else fuera) if ventana is not None else None):
            if contador is not None:
                contador.sumar(decoded.mnemonic, es_br, tomado, acceso, vector)
        estado_ventana.despues(pc_nuevo)
        ultimo = decoded.mnemonic
    if cpu.halted:
        estado = "HALTED"
    if total.instrucciones != cpu.instruction_count:
        raise MedicionError(f"el conteo propio ({total.instrucciones}) no coincide con el de "
                            f"la CPU ({cpu.instruction_count})")
    if estado == "HALTED" and isinstance(ventana, VentanaLlamada) and estado_ventana.activa:
        raise MedicionError(
            f"la ventana por llamada no se cerró: la rutina no volvió al driver (retorno "
            f"esperado x{estado_ventana.retorno:04X}, PC final x{cpu.registers.pc:04X})")
    return Medicion(arquitectura, estado, error, pc_inicial, cpu.registers.pc,
                    tuple(registros(cpu)), total, dentro, fuera, estado_ventana.llamadas)


# ======================================================================
# LC-3
# ======================================================================
def medir_lc3(programa, ventana=None, max_pasos=2_000_000, entrada=""):
    """Ejecuta un ProgramaLC3 (o su texto) en una CPU nueva de create_cpu y lo mide."""
    from lc3.errors import LC3ExecutionError
    from lc3.simulator.decoder import decode
    from lc3.simulator.errors import InputExhaustedError
    from lc3.simulator.runner import create_cpu
    if isinstance(programa, str):
        programa = construir_lc3(programa)
    cpu = create_cpu(programa.image, input_text=entrada)

    def br_tomado(d, c):
        return bool(d.nzp & c.registers.nzp)

    return _medir(
        LC3, cpu, cpu.step, cpu.memory.read, decode, br_tomado,
        destino_br=lambda pc, d: (pc + 1 + d.offset) & 0xFFFF,
        siguiente=lambda pc: (pc + 1) & 0xFFFF,
        accesos=ACCESOS_LC3, registros=lambda c: c.registers.values(),
        ventana=ventana, max_pasos=max_pasos,
        errores=(LC3ExecutionError,), error_entrada=InputExhaustedError)


# ======================================================================
# ISA nativa
# ======================================================================
def medir_nativo(programa, ventana=None, max_pasos=2_000_000, entrada=""):
    """Ejecuta un ProgramaNativo (o su texto) en una CPU nueva y lo mide."""
    from simulator.cpu import CPU, EXECUTION_ERRORS
    from simulator.decoder import decode
    from simulator.isa import NZP_N, NZP_P, NZP_Z
    from simulator.traps import ConsoleIO
    if isinstance(programa, str):
        programa = construir_nativo(programa)
    cpu = CPU(io=ConsoleIO(io.StringIO(entrada), io.StringIO()))
    cpu.load_program(programa.data, programa.origin)

    def br_tomado(d, c):
        n, z, p = c.registers.condition_codes
        return bool((d.nzp & NZP_N and n) or (d.nzp & NZP_Z and z) or (d.nzp & NZP_P and p))

    return _medir(
        NATIVA, cpu, cpu.step, cpu.memory.read_word, decode, br_tomado,
        destino_br=lambda pc, d: (pc + 2 + 2 * d.offset) & 0xFFFF,
        siguiente=lambda pc: (pc + 2) & 0xFFFF,
        accesos=ACCESOS_NATIVA, registros=lambda c: c.registers.values(),
        ventana=ventana, max_pasos=max_pasos,
        errores=EXECUTION_ERRORS, error_entrada=())
