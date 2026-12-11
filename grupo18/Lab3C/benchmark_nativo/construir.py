"""
construir.py - Constructor de imágenes nativas a partir de módulos (benchmark nativo, etapa N1).

El ensamblador nativo no tiene enlazador: cada fuente tiene un solo .ORIG y el simulador carga
un solo binario. Este módulo arma un programa de varios módulos sin modificar el ensamblador:

  1. calcula el tamaño real de cada módulo con la primera pasada del ensamblador;
  2. le asigna un origen PAR (consecutivo, o el que pida el módulo);
  3. ensambla cada módulo POR SEPARADO, con su propio .ORIG, pasando a assemble() la dirección
     de cada símbolo que el módulo declara con .EXTERNAL;
  4. une los bytes de todos los módulos en una sola imagen con UN solo origen.

Como cada módulo se ensambla solo, sus etiquetas locales no chocan con las de otros módulos.

Convención de los fuentes de módulo
-----------------------------------
- Un módulo NO tiene .ORIG ni .END: el constructor agrega ".ORIG xNNNN" como línea anterior a
  la primera del fuente. Los mensajes de error usan los números de línea del fuente del módulo.
- Lo que un módulo usa de otro lo declara con ".EXTERNAL NOMBRE". NOMBRE es un nombre GLOBAL:
  el que otro módulo exporta (ver Exportacion). Un módulo no puede importar lo que él mismo
  exporta.
- Para llamar a una rutina de otro módulo sin depender de la distancia:

      .EXTERNAL RUTINA
          LEA R2, P_RUTINA
          LDW R2, R2, #0          ; R2 = dirección de RUTINA
          JSRR R2
      P_RUTINA:
          .FILL RUTINA

  JSR RUTINA también funciona, pero solo si el destino está a ±1024 palabras: si no, el
  ensamblador rechaza la construcción (no se descubre al ejecutar). Lo mismo con BR y LEA.
- El primer módulo de la lista se ubica en la dirección más baja: la imagen empieza a ejecutarse
  en su primera instrucción.

ABI de llamadas
---------------
- R0-R5: registros generales. Cada rutina exportada declara cuáles PRESERVA (al volver tienen el
  valor de entrada) y cuáles DESTRUYE; entre las dos listas tienen que estar los seis, sin
  repetir. Los resultados se devuelven en registros destruidos (en general R0 y R1).
- R6: puntero de pila. La pila crece hacia direcciones menores: se reserva con
  ADD R6, R6, #-n y se libera con el ADD opuesto. Toda rutina DEBE devolver R6 con el valor
  de entrada. La pila usa la zona ZonaPila: R6 empieza en `tope` y no puede bajar de `base`.
- R7: dirección de retorno. JSR y JSRR la escriben; la rutina vuelve con JMP R7 y al volver R7
  contiene la dirección de retorno. Una rutina que llama a otra pierde R7 en esa llamada: tiene
  que guardarlo (en la pila o en memoria) y restaurarlo antes de volver. Guardar en memoria los
  datos del llamador no lo exime de esto.
- Banderas N/Z/P al volver: no forman parte de ningún contrato.

llamar() ejecuta una rutina exportada en el simulador y comprueba esta ABI: que vuelva por R7 a
la dirección de retorno, que R6 vuelva igual y que los registros declarados como preservados no
cambien. El constructor no puede comprobarlo sin ejecutar.
"""

import io
import os
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping, Optional, Tuple

from assembler.assembler import ASSEMBLY_ERRORS, assemble
from assembler.encoder import EncodedProgram
from assembler.parser import EndDirective, OrigDirective, ParseErrors, parse_program
from assembler.symbols import SymbolErrors, build_symbol_table
from assembler.writer import serialize_binary
from simulator.cpu import CPU, EXECUTION_ERRORS
from simulator.loader import LoadedProgram
from simulator.traps import ConsoleIO

__all__ = [
    "ConstruccionError", "Exportacion", "Imagen", "Modulo", "ModuloUbicado", "ResultadoLlamada",
    "ZonaPila", "construir", "dato", "llamar", "rutina",
    "MEMORIA", "ORIGEN_PREDETERMINADO", "PILA_PREDETERMINADA", "REGISTROS_GENERALES",
]

MEMORIA = 0x10000                       # 64 KiB direccionables por byte
ORIGEN_PREDETERMINADO = 0x3000
REGISTROS_GENERALES = ("R0", "R1", "R2", "R3", "R4", "R5")
HALT = 0xC000                           # codificación de HALT (ver docs/ISA.md)


class ConstruccionError(Exception):
    """La construcción falló. `problemas` tiene todos los motivos encontrados en la etapa."""

    def __init__(self, problemas):
        self.problemas = tuple(problemas)
        detalle = "\n".join(f"  - {p}" for p in self.problemas)
        super().__init__(f"{len(self.problemas)} problema(s) de construcción:\n{detalle}")


# ======================================================================
# Declaraciones
# ======================================================================
@dataclass(frozen=True)
class Exportacion:
    """Un símbolo que un módulo ofrece a los demás.

    etiqueta  etiqueta local del módulo
    tipo      "rutina" (se llama con JSR/JSRR y cumple la ABI) o "dato"
    preserva  registros de R0-R5 que la rutina devuelve intactos
    destruye  registros de R0-R5 que la rutina puede cambiar (incluidos los de resultado)
    """
    etiqueta: str
    tipo: str = "rutina"
    preserva: Tuple[str, ...] = ()
    destruye: Tuple[str, ...] = ()

    def problemas(self, nombre):
        p = []
        if self.tipo not in ("rutina", "dato"):
            p.append(f"{nombre}: tipo {self.tipo!r} desconocido (rutina o dato)")
            return p
        registros = list(self.preserva) + list(self.destruye)
        if self.tipo == "dato":
            if registros:
                p.append(f"{nombre}: un dato no declara registros")
            return p
        for r in registros:
            if r not in REGISTROS_GENERALES:
                p.append(f"{nombre}: {r!r} no es un registro declarable (R0-R5; R6 y R7 los "
                         f"fija la ABI)")
        repetidos = sorted({r for r in registros if registros.count(r) > 1})
        if repetidos:
            p.append(f"{nombre}: registros declarados dos veces: {', '.join(repetidos)}")
        faltan = [r for r in REGISTROS_GENERALES if r not in registros]
        if faltan:
            p.append(f"{nombre}: falta declarar si preserva o destruye {', '.join(faltan)}")
        return p


def rutina(etiqueta, preserva=(), destruye=()):
    return Exportacion(etiqueta, "rutina", tuple(preserva), tuple(destruye))


def dato(etiqueta):
    return Exportacion(etiqueta, "dato")


@dataclass(frozen=True)
class Modulo:
    """Un fuente de módulo (sin .ORIG ni .END) y lo que exporta.

    nombre   identificador único del módulo (solo para mensajes e informes)
    fuente   texto Assembly del módulo
    exporta  nombre global -> Exportacion
    origen   dirección fija (par) o None para ubicarlo a continuación del anterior
    ruta     archivo de donde salió el fuente, si salió de uno (solo para mensajes)
    """
    nombre: str
    fuente: str
    exporta: Mapping[str, Exportacion] = field(default_factory=dict)
    origen: Optional[int] = None
    ruta: Optional[str] = None

    @classmethod
    def desde_archivo(cls, nombre, ruta, exporta=None, origen=None):
        with open(ruta, encoding="utf-8") as archivo:
            fuente = archivo.read()
        return cls(nombre, fuente, dict(exporta or {}), origen, os.fspath(ruta))


@dataclass(frozen=True)
class ZonaPila:
    """Zona reservada para la pila: [base, tope). R6 empieza en `tope`."""
    base: int
    tope: int

    def __post_init__(self):
        if not (0 <= self.base < self.tope <= MEMORIA) or self.base % 2 or self.tope % 2:
            raise ValueError(f"zona de pila inválida: [x{self.base:04X}, x{self.tope:04X})")


PILA_PREDETERMINADA = ZonaPila(0xF600, 0xFE00)      # 2 KiB; R6 inicial = xFE00, como en LC-3


# ======================================================================
# Resultado
# ======================================================================
@dataclass(frozen=True)
class ModuloUbicado:
    nombre: str
    origen: int
    fin: int                             # primera dirección libre (exclusiva)
    datos: bytes
    simbolos: Mapping[str, int]          # etiquetas locales -> dirección
    externos: Mapping[str, int]          # .EXTERNAL usados -> dirección resuelta
    exporta: Mapping[str, Exportacion]


@dataclass(frozen=True)
class Imagen:
    """Programa nativo de varios módulos, listo para cargar en el simulador.

    origen / datos  la imagen fusionada: un solo origen y los bytes de todos los módulos
                    (con ceros en los huecos de alineación)
    modulos         ModuloUbicado de cada módulo, en el orden de la construcción
    exportados      nombre global -> dirección
    contratos       nombre global -> Exportacion
    pila            zona reservada para la pila (no se solapa con la imagen)
    """
    origen: int
    datos: bytes
    modulos: Tuple[ModuloUbicado, ...]
    exportados: Mapping[str, int]
    contratos: Mapping[str, Exportacion]
    pila: ZonaPila

    @property
    def fin(self):
        return self.origen + len(self.datos)

    @property
    def entrada(self):
        return self.origen

    def modulo(self, nombre):
        for m in self.modulos:
            if m.nombre == nombre:
                return m
        raise KeyError(nombre)

    def direccion(self, modulo, etiqueta):
        return self.modulo(modulo).simbolos[etiqueta]

    def programa(self):
        """LoadedProgram para CPU.load_program o simulator.runner.run_program."""
        return LoadedProgram(self.origen, self.datos)

    def binario(self):
        """Contenido del archivo .bin (formato del ensamblador: origen y bytes)."""
        return serialize_binary(EncodedProgram(self.origen, self.datos))

    def escribir_bin(self, ruta):
        """Escribe la imagen en `ruta` para usarla con python3 -m simulator."""
        with open(ruta, "wb") as archivo:
            archivo.write(self.binario())


# ======================================================================
# Construcción
# ======================================================================
def _con_origen(fuente, origen):
    return f".ORIG x{origen:04X}\n{fuente}"


def _errores_del_ensamblador(modulo, error, desplazamiento):
    """Mensajes del ensamblador con el nombre del módulo y las líneas de SU fuente."""
    mensajes = []
    for e in getattr(error, "errors", (error,)):
        linea = getattr(e, "line_number", None)
        texto = getattr(e, "message", str(e))
        if linea is None:
            mensajes.append(f"{modulo}: {texto}")
        elif linea - desplazamiento < 1:
            mensajes.append(f"{modulo}: (línea .ORIG agregada por el constructor) {texto}")
        else:
            mensajes.append(f"{modulo}:{linea - desplazamiento}: {texto}")
    return mensajes


def _par(valor):
    return valor + (valor % 2)


def construir(modulos, origen=ORIGEN_PREDETERMINADO, pila=PILA_PREDETERMINADA):
    """Arma una Imagen con `modulos` (secuencia de Modulo). Lanza ConstruccionError."""
    modulos = tuple(modulos)
    if not modulos:
        raise ConstruccionError(["no hay módulos"])
    if not isinstance(origen, int) or origen % 2 or not 0 <= origen < MEMORIA:
        texto = f"x{origen:04X}" if isinstance(origen, int) else repr(origen)
        raise ConstruccionError([f"origen inválido {texto}: tiene que ser par y estar en "
                                 f"x0000-xFFFE"])
    if not isinstance(pila, ZonaPila):
        raise TypeError("pila debe ser un ZonaPila")

    # 1. Declaraciones: nombres, fuentes sin .ORIG/.END y exportaciones.
    problemas = []
    vistos = set()
    globales = {}                                   # nombre global -> módulo
    for m in modulos:
        if not isinstance(m, Modulo):
            raise TypeError(f"se esperaba un Modulo, se recibió {type(m).__name__}")
        if not m.nombre or m.nombre in vistos:
            problemas.append(f"nombre de módulo vacío o repetido: {m.nombre!r}")
        vistos.add(m.nombre)
        try:
            for linea in parse_program(m.fuente).lines:
                if isinstance(linea.statement, (OrigDirective, EndDirective)):
                    directiva = ".ORIG" if isinstance(linea.statement, OrigDirective) else ".END"
                    problemas.append(f"{m.nombre}:{linea.line_number}: un módulo no lleva "
                                     f"{directiva} (lo agrega el constructor)")
        except ParseErrors as error:
            problemas += _errores_del_ensamblador(m.nombre, error, 0)
        for nombre, exportacion in m.exporta.items():
            if not isinstance(exportacion, Exportacion):
                problemas.append(f"{m.nombre}: la exportación {nombre!r} no es una Exportacion")
                continue
            if nombre in globales:
                problemas.append(f"nombre global {nombre!r} exportado por {globales[nombre]} y "
                                 f"por {m.nombre}")
            globales[nombre] = m.nombre
            problemas += [f"{m.nombre}: {p}" for p in exportacion.problemas(nombre)]
        if m.origen is not None and (not isinstance(m.origen, int) or m.origen % 2
                                     or not 0 <= m.origen < MEMORIA):
            texto = f"x{m.origen:04X}" if isinstance(m.origen, int) else repr(m.origen)
            problemas.append(f"{m.nombre}: origen fijo inválido {texto} (par, x0000-xFFFE)")
    if problemas:
        raise ConstruccionError(problemas)

    # 2. Tamaños reales (primera pasada) y orígenes pares.
    ubicacion = []                                  # (módulo, origen, fin)
    cursor = origen
    for m in modulos:
        inicio = cursor if m.origen is None else m.origen
        if inicio >= MEMORIA:
            problemas.append(f"{m.nombre}: no queda lugar: empezaría en x{inicio:X}, fuera de "
                             f"los 64 KiB")
            continue
        try:
            tabla = build_symbol_table(parse_program(_con_origen(m.fuente, inicio)))
        except (ParseErrors, SymbolErrors) as error:
            problemas += _errores_del_ensamblador(m.nombre, error, 1)
            continue
        fin = tabla.end_address
        if fin > MEMORIA:
            problemas.append(f"{m.nombre}: ocupa x{inicio:04X}-x{fin - 1:X} y se sale de los "
                             f"64 KiB")
        ubicacion.append((m, inicio, fin))
        cursor = _par(fin)
    if problemas:
        raise ConstruccionError(problemas)

    if ubicacion[0][1] != min(inicio for _m, inicio, _f in ubicacion):
        problemas.append(f"{ubicacion[0][0].nombre} es el primer módulo y tiene que quedar en la "
                         f"dirección más baja (es la entrada de la imagen)")
    ordenados = sorted(ubicacion, key=lambda u: u[1])
    for (a, ia, fa), (b, ib, _fb) in zip(ordenados, ordenados[1:]):
        if ib < fa:
            problemas.append(f"{a.nombre} [x{ia:04X}, x{fa:04X}) se solapa con {b.nombre} "
                             f"(empieza en x{ib:04X})")
    for m, inicio, fin in ubicacion:
        if inicio < pila.tope and pila.base < fin:
            problemas.append(f"{m.nombre} [x{inicio:04X}, x{fin:04X}) se solapa con la zona de "
                             f"pila [x{pila.base:04X}, x{pila.tope:04X})")
    if problemas:
        raise ConstruccionError(problemas)

    # 3. Símbolos locales en el origen definitivo, exportaciones y externos.
    tablas = {}
    exportados = {}
    contratos = {}
    for m, inicio, _fin in ubicacion:
        tabla = build_symbol_table(parse_program(_con_origen(m.fuente, inicio)))
        tablas[m.nombre] = tabla
        for nombre, exportacion in m.exporta.items():
            if exportacion.etiqueta not in tabla.symbols:
                problemas.append(f"{m.nombre}: exporta {nombre} como la etiqueta "
                                 f"{exportacion.etiqueta!r}, que no existe en el módulo")
                continue
            direccion = tabla.symbols[exportacion.etiqueta]
            if exportacion.tipo == "rutina" and direccion % 2:
                problemas.append(f"{m.nombre}: la rutina {nombre} está en una dirección impar "
                                 f"(x{direccion:04X})")
            exportados[nombre] = direccion
            contratos[nombre] = exportacion
    for m, _inicio, _fin in ubicacion:
        for externo in sorted(tablas[m.nombre].externals):
            if externo in m.exporta:
                problemas.append(f"{m.nombre}: importa {externo}, que exporta él mismo")
            elif externo not in globales:
                problemas.append(f"{m.nombre}: .EXTERNAL {externo} no lo exporta ningún módulo")
    if problemas:
        raise ConstruccionError(problemas)

    # 4. Ensamblado de cada módulo con sus externos resueltos.
    ubicados = []
    for m, inicio, fin in ubicacion:
        externos = {n: exportados[n] for n in tablas[m.nombre].externals}
        try:
            codificado = assemble(_con_origen(m.fuente, inicio), externos)
        except ASSEMBLY_ERRORS as error:
            problemas += _errores_del_ensamblador(m.nombre, error, 1)
            continue
        if (codificado.origin, codificado.origin + len(codificado.data)) != (inicio, fin):
            problemas.append(f"{m.nombre}: el tamaño ensamblado no coincide con el calculado")
            continue
        ubicados.append(ModuloUbicado(
            m.nombre, inicio, fin, bytes(codificado.data),
            MappingProxyType(dict(tablas[m.nombre].symbols)), MappingProxyType(externos),
            MappingProxyType(dict(m.exporta))))
    if problemas:
        raise ConstruccionError(problemas)

    # 5. Fusión: un solo origen; cada módulo en su desplazamiento; ceros en los huecos.
    base = min(u.origen for u in ubicados)
    tope = max(u.fin for u in ubicados)
    datos = bytearray(tope - base)
    for u in ubicados:
        datos[u.origen - base:u.fin - base] = u.datos
    return Imagen(base, bytes(datos), tuple(ubicados), MappingProxyType(exportados),
                  MappingProxyType(contratos), pila)


# ======================================================================
# Comprobación de la ABI en el simulador
# ======================================================================
@dataclass(frozen=True)
class ResultadoLlamada:
    """Lo que pasó al ejecutar una rutina exportada con llamar()."""
    rutina: str
    entrada: Tuple[int, ...]             # R0-R7 al entrar
    salida: Tuple[int, ...]              # R0-R7 al terminar
    instrucciones: int                   # incluye el HALT de la dirección de retorno
    r6_minimo: int                       # valor más bajo que tomó R6 durante la llamada
    salida_texto: str
    problemas: Tuple[str, ...]
    cpu: object = field(repr=False, compare=False)

    @property
    def ok(self):
        return not self.problemas


def llamar(imagen, rutina_global, registros=None, max_pasos=1_000_000, entrada_texto=""):
    """Ejecuta la rutina exportada `rutina_global` en una CPU nueva y comprueba la ABI.

    registros  dict índice -> valor para R0-R5 (los demás empiezan en 0); R6 = pila.tope y
               R7 = dirección de retorno los pone esta función.
    La dirección de retorno es una palabra HALT escrita en la primera dirección par después
    de la imagen (en la CPU de la prueba, no en la imagen). Devuelve un ResultadoLlamada.
    """
    contrato = imagen.contratos.get(rutina_global)
    if contrato is None or contrato.tipo != "rutina":
        raise KeyError(f"{rutina_global} no es una rutina exportada")
    retorno = _par(imagen.fin)
    if retorno + 2 > MEMORIA or (retorno < imagen.pila.tope and imagen.pila.base < retorno + 2):
        raise ValueError("no hay lugar para la dirección de retorno entre la imagen y la pila")

    salida = io.StringIO()
    cpu = CPU(io=ConsoleIO(io.StringIO(entrada_texto), salida))
    cpu.load_program(imagen.datos, imagen.origen)
    cpu.memory.write_word(retorno, HALT)
    for indice, valor in (registros or {}).items():
        if not 0 <= indice <= 5:
            raise ValueError("solo se pueden fijar R0-R5")
        cpu.registers.write(indice, valor & 0xFFFF)
    cpu.registers.write(6, imagen.pila.tope)
    cpu.registers.write(7, retorno)
    cpu.registers.pc = imagen.exportados[rutina_global]
    antes = tuple(cpu.registers.read(i) for i in range(8))

    problemas = []
    r6_minimo = antes[6]
    try:
        for _ in range(max_pasos):
            if cpu.halted:
                break
            cpu.step()
            r6_minimo = min(r6_minimo, cpu.registers.read(6))
        else:
            if not cpu.halted:
                problemas.append(f"no terminó en {max_pasos} instrucciones")
    except EXECUTION_ERRORS as error:
        problemas.append(f"error de ejecución: {type(error).__name__}: {error}")
    despues = tuple(cpu.registers.read(i) for i in range(8))
    if r6_minimo < imagen.pila.base:
        problemas.append(f"la pila bajó hasta x{r6_minimo:04X}, debajo de la zona reservada "
                         f"(base x{imagen.pila.base:04X})")

    if cpu.halted and cpu.registers.pc != retorno + 2:
        problemas.append(f"terminó con un HALT propio en x{cpu.registers.pc - 2:04X}, no volvió "
                         f"por R7")
    if cpu.halted and cpu.registers.pc == retorno + 2:
        if despues[6] != antes[6]:
            problemas.append(f"R6 no se restauró: x{antes[6]:04X} -> x{despues[6]:04X}")
        if despues[7] != retorno:
            problemas.append(f"R7 al volver es x{despues[7]:04X}, no la dirección de retorno "
                             f"x{retorno:04X}")
        for registro in contrato.preserva:
            i = int(registro[1])
            if despues[i] != antes[i]:
                problemas.append(f"{registro} se declara preservado y cambió: "
                                 f"x{antes[i]:04X} -> x{despues[i]:04X}")
    return ResultadoLlamada(rutina_global, antes, despues, cpu.instruction_count, r6_minimo,
                            salida.getvalue(), tuple(problemas), cpu)
