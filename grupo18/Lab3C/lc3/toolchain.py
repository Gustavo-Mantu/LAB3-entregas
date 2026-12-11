"""
toolchain.py - Construcción y ejecución de un programa LC-3 (fase 7, etapa 1).

Es la ÚNICA función de construcción que usan la línea de comandos (`python3 -m lc3`)
y, más adelante, el IDE. Solo coordina piezas que ya existen en lc3/:

    texto raíz --assemble_source--> ObjectModule
               --búsqueda bajo demanda en las carpetas de biblioteca (ModuleResolver)-->
               --assemble_file de cada módulo necesario-->
               --Linker.link--> LinkedImage --run_image--> ExecutionResult

No reimplementa nada del ensamblador, del linker ni de la CPU, y no depende de
benchmark_lc3 ni del sistema nativo.

API
---
    build(texto, ruta=None, library_dirs=(), root_name=None)   -> BuildOutcome
    build_file(ruta, library_dirs=None)                         -> BuildOutcome
    default_library_dirs(ruta)                                  -> carpetas por defecto
    library_catalog(library_dirs, exclude=None)                 -> LibraryCatalog
    run(outcome_o_imagen, input_text="", max_steps=...)         -> ExecutionResult

`build` recibe el TEXTO de la raíz (el IDE le pasa el contenido del editor, aunque no
esté guardado); `build_file` lo lee del disco y llama a `build`. Con el mismo texto y
las mismas carpetas, los dos dan exactamente el mismo resultado.

RESOLUCIÓN DE DEPENDENCIAS
--------------------------
1. Catálogo: los archivos `*.asm` de cada carpeta de biblioteca, SIN recorrer
   subcarpetas, en el orden en que se dan las carpetas. El nombre de módulo es el
   nombre del archivo sin extensión (igual que assemble_file). Se excluye el propio
   archivo raíz; un archivo distinto con el mismo nombre que la raíz queda tapado por
   ella (advertencia).
2. Se ensambla la raíz. Por cada referencia externa USADA (relocalización externa;
   las declaraciones .EXTERNAL sin usar no cargan nada, como en el linker) se busca el
   módulo con la política de alias del linker (ModuleResolver: nombre completo sin
   distinguir mayúsculas y, si no hay, nombre sin el prefijo gNN_).
3. Los módulos encontrados se ensamblan bajo demanda, en anchura, y se repite el paso
   2 con sus referencias (dependencias transitivas). Cada módulo se carga una vez.
   Los archivos que nada necesita NO se ensamblan: un error en ellos no afecta.
4. Ambigüedades: si el nombre corresponde a dos archivos del catálogo (mismo nombre
   en dos carpetas, o que solo difieren en mayúsculas) o el alias coincide con más de
   un módulo, se informa el conflicto con la ubicación de la referencia y no se enlaza.
   Nunca se elige uno en silencio.
5. Un módulo que no existe no se busca más: lo informa el linker (con archivo y línea
   de la referencia), que es quien conoce todas las reglas de enlace.

DIAGNÓSTICOS
------------
BuildDiagnostic: etapa (lectura, ensamblado, biblioteca, enlace), severidad, archivo,
línea, texto de la línea y mensaje. Si hay errores, no hay imagen.
"""

import os
from dataclasses import dataclass, field
from typing import Optional, Tuple

from lc3.assembler.assembler import assemble_file, assemble_source, module_name_for
from lc3.errors import AssemblyError, Stage
from lc3.isa import USER_SPACE_START
from lc3.linker import Linker, LinkError
from lc3.linker.resolver import ModuleResolver, canonical
from lc3.simulator.runner import DEFAULT_MAX_STEPS, run_image

__all__ = [
    "ASM_EXTENSION",
    "BuildDiagnostic",
    "BuildOutcome",
    "DEFAULT_LIBRARY_DIR_NAME",
    "DEFAULT_MAX_STEPS",
    "DEFAULT_ROOT_NAME",
    "LibraryCatalog",
    "STAGE_ASSEMBLY",
    "STAGE_LIBRARY",
    "STAGE_LINK",
    "STAGE_READ",
    "build",
    "build_file",
    "default_library_dirs",
    "library_catalog",
    "read_source",
    "run",
]

ASM_EXTENSION = ".asm"
DEFAULT_LIBRARY_DIR_NAME = "lib"
DEFAULT_ROOT_NAME = "programa"

STAGE_READ = "lectura"
STAGE_ASSEMBLY = "ensamblado"
STAGE_LIBRARY = "biblioteca"
STAGE_LINK = "enlace"

ERROR = "error"
WARNING = "advertencia"


# ======================================================================
# Resultados
# ======================================================================
@dataclass(frozen=True)
class BuildDiagnostic:
    """Un error o advertencia de la construcción.

    stage     STAGE_READ / STAGE_ASSEMBLY / STAGE_LIBRARY / STAGE_LINK
    severity  "error" o "advertencia"
    detail    sub-etapa o tipo (p. ej. "sintaxis", "etiqueta externa inexistente")
    """
    stage: str
    severity: str
    message: str
    filename: Optional[str] = None
    line: Optional[int] = None
    source: Optional[str] = None
    detail: Optional[str] = None

    @property
    def is_error(self):
        return self.severity == ERROR

    def __str__(self):
        where = self.filename or "<fuente>"
        if self.line is not None:
            where += f":{self.line}"
        return f"{where}: {self.stage}: {self.severity}: {self.message}"


@dataclass(frozen=True)
class LoadedModule:
    """Un módulo que participó en la construcción."""
    name: str
    path: Optional[str]          # None para la raíz construida desde un texto sin ruta
    is_root: bool = False


@dataclass(frozen=True)
class BuildOutcome:
    """Resultado de build(): imagen enlazada (o None) y diagnósticos."""
    root: str
    image: Optional[object] = None                   # LinkedImage
    modules: Tuple[LoadedModule, ...] = ()           # en orden de carga
    diagnostics: Tuple[BuildDiagnostic, ...] = ()
    library_dirs: Tuple[str, ...] = ()

    @property
    def ok(self):
        return self.image is not None

    @property
    def errors(self):
        return tuple(d for d in self.diagnostics if d.is_error)

    @property
    def warnings(self):
        return tuple(d for d in self.diagnostics if not d.is_error)

    @property
    def failed_stage(self):
        """Etapa del primer error, o None."""
        return self.errors[0].stage if self.errors else None


@dataclass(frozen=True)
class LibraryCatalog:
    """Archivos de biblioteca disponibles por nombre de módulo.

    files       nombre canónico -> tupla de rutas (más de una: ambiguo)
    names       nombre canónico -> nombre real del primer archivo (para el resolver)
    shadowed    archivos tapados por la raíz (mismo nombre que ella)
    """
    files: dict = field(default_factory=dict)
    names: dict = field(default_factory=dict)
    shadowed: Tuple[str, ...] = ()


# ======================================================================
# Catálogo
# ======================================================================
def default_library_dirs(root_path):
    """Carpetas por defecto: `lib/` junto al archivo raíz, si existe (convención del
    benchmark y del ensamblador de la cátedra). Lista vacía si no hay."""
    if not root_path:
        return []
    candidate = os.path.join(os.path.dirname(os.path.abspath(root_path)),
                             DEFAULT_LIBRARY_DIR_NAME)
    return [candidate] if os.path.isdir(candidate) else []


def _same_file(a, b):
    if a is None or b is None:
        return False
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def library_catalog(library_dirs, exclude=None, exclude_name=None):
    """Catálogo de los `*.asm` de `library_dirs` (sin subcarpetas).

    exclude       ruta del archivo raíz: nunca forma parte del catálogo
    exclude_name  nombre de módulo de la raíz: un archivo con ese nombre queda tapado
    Lanza NotADirectoryError si una carpeta no existe.
    """
    files, names, shadowed = {}, {}, []
    root_key = canonical(exclude_name) if exclude_name else None
    for directory in library_dirs:
        if not os.path.isdir(directory):
            raise NotADirectoryError(f"no existe la carpeta de biblioteca: {directory}")
        for entry in sorted(os.listdir(directory)):
            path = os.path.join(directory, entry)
            if not entry.lower().endswith(ASM_EXTENSION) or not os.path.isfile(path):
                continue
            if _same_file(path, exclude):
                continue
            name = module_name_for(path)
            key = canonical(name)
            if key == root_key:
                shadowed.append(path)
                continue
            files.setdefault(key, [])
            if not any(_same_file(path, other) for other in files[key]):
                files[key].append(path)
            names.setdefault(key, name)
    return LibraryCatalog({k: tuple(v) for k, v in files.items()}, names, tuple(shadowed))


# ======================================================================
# Construcción
# ======================================================================
def _from_assembly(diagnostic):
    stage = STAGE_READ if diagnostic.stage is Stage.READ else STAGE_ASSEMBLY
    return BuildDiagnostic(stage, ERROR if diagnostic.is_error else WARNING,
                           diagnostic.message, diagnostic.filename, diagnostic.line,
                           diagnostic.source, diagnostic.stage.value)


def _from_link(diagnostic, paths):
    """paths: nombre de módulo -> archivo, para los diagnósticos sin ubicación."""
    location = diagnostic.location
    filename = location.filename if location else paths.get(diagnostic.module)
    return BuildDiagnostic(STAGE_LINK, ERROR if diagnostic.is_error else WARNING,
                           diagnostic.message, filename,
                           location.line if location else None,
                           None, diagnostic.kind.value)


def _reference_diagnostic(reference, message):
    location = reference.location
    return BuildDiagnostic(STAGE_LIBRARY, ERROR, message,
                           location.filename if location else None,
                           location.line if location else None,
                           None, "módulo de biblioteca ambiguo")


class _Loader:
    """Carga bajo demanda de los módulos que la raíz necesita (ver el docstring)."""

    def __init__(self, root, catalog):
        self.catalog = catalog
        self.loaded = {canonical(root.name): root}
        self.order = [root]
        self.paths = {}
        self.diagnostics = []
        self.failed_keys = set()
        names = [root.name] + [n for k, n in catalog.names.items()
                               if k != canonical(root.name)]
        self.resolver = ModuleResolver(names)

    def resolve(self, reference):
        """Clave canónica del módulo de `reference`, o None (no se carga nada)."""
        wanted = reference.external.module
        try:
            name = self.resolver.find(wanted)
        except Exception as problem:           # alias ambiguo o módulo inexistente
            kind = getattr(getattr(problem, "kind", None), "name", "")
            if kind == "AMBIGUOUS_MODULE":
                self.diagnostics.append(_reference_diagnostic(
                    reference, getattr(problem, "message", str(problem))))
            return None                       # inexistente: lo informa el linker
        key = canonical(name)
        paths = self.catalog.files.get(key, ())
        if len(paths) > 1:
            self.diagnostics.append(_reference_diagnostic(
                reference, f"el módulo '{wanted}' es ambiguo: hay varios archivos "
                           f"'{name}': {', '.join(paths)}"))
            return None
        return key

    def run(self):
        queue = list(self.order)
        while queue:
            module = queue.pop(0)
            for reference in module.pending_references:
                key = self.resolve(reference)
                if key is None or key in self.loaded or key in self.failed_keys:
                    continue
                path = self.catalog.files[key][0]
                try:
                    obj = assemble_file(path)
                except AssemblyError as failure:
                    self.failed_keys.add(key)
                    self.diagnostics += [_from_assembly(d) for d in failure.diagnostics]
                    continue
                except OSError as failure:
                    self.failed_keys.add(key)
                    self.diagnostics.append(BuildDiagnostic(
                        STAGE_READ, ERROR, f"no se pudo leer {path!r}: "
                                           f"{failure.strerror or failure}", path))
                    continue
                self.diagnostics += [_from_assembly(d) for d in obj.warnings]
                self.loaded[key] = obj
                self.paths[obj.name] = path
                self.order.append(obj)
                queue.append(obj)


def build(text, path=None, library_dirs=(), root_name=None, default_origin=USER_SPACE_START):
    """Ensambla el texto raíz, carga sus dependencias bajo demanda y enlaza.

    text          contenido de la raíz (el IDE pasa el del editor)
    path          archivo de la raíz: nombre de los diagnósticos y del módulo, y archivo
                  que se excluye de las bibliotecas (None para un texto sin archivo)
    library_dirs  carpetas de biblioteca, en orden
    root_name     nombre de módulo de la raíz (por defecto, el del archivo o "programa")
    Devuelve un BuildOutcome; nunca lanza por errores del programa. Lanza TypeError si
    `text` no es str y NotADirectoryError si una carpeta no existe.
    """
    if not isinstance(text, str):
        raise TypeError(f"el fuente debe ser texto, se recibió {type(text).__name__}")
    library_dirs = tuple(os.fspath(d) for d in library_dirs)
    name = root_name or (module_name_for(path) if path else DEFAULT_ROOT_NAME)
    catalog = library_catalog(library_dirs, exclude=path, exclude_name=name)
    common = {"root": name, "library_dirs": library_dirs}
    shadow = [BuildDiagnostic(STAGE_LIBRARY, WARNING,
                              f"se ignora {p!r}: tiene el mismo nombre de módulo que la raíz",
                              p, detail="módulo tapado por la raíz")
              for p in catalog.shadowed]

    try:
        root = assemble_source(text, name, path)
    except AssemblyError as failure:
        diagnostics = tuple(shadow) + tuple(_from_assembly(d) for d in failure.diagnostics)
        return BuildOutcome(diagnostics=diagnostics,
                            modules=(LoadedModule(name, path, True),), **common)

    loader = _Loader(root, catalog)
    loader.run()
    diagnostics = shadow + [_from_assembly(d) for d in root.warnings] + loader.diagnostics
    modules = tuple([LoadedModule(name, path, True)] +
                    [LoadedModule(m.name, loader.paths[m.name]) for m in loader.order[1:]])
    if any(d.is_error for d in diagnostics):
        return BuildOutcome(diagnostics=tuple(diagnostics), modules=modules, **common)
    paths = {m.name: m.path for m in modules}

    try:
        image = Linker(default_origin=default_origin).link(loader.order, root=name)
    except LinkError as failure:
        diagnostics += [_from_link(d, paths) for d in failure.diagnostics]
        return BuildOutcome(diagnostics=tuple(diagnostics), modules=modules, **common)
    diagnostics += [_from_link(w, paths) for w in image.warnings]
    return BuildOutcome(image=image, modules=modules, diagnostics=tuple(diagnostics), **common)


def read_source(path):
    """Texto de un archivo con las reglas de assemble_file (UTF-8, BOM opcional).

    Lanza OSError (archivo inexistente, permisos) o UnicodeDecodeError.
    """
    with open(path, "rb") as handle:
        return handle.read().decode("utf-8-sig")


def build_file(path, library_dirs=None, default_origin=USER_SPACE_START):
    """Lee la raíz del disco y la construye con build().

    library_dirs  None usa default_library_dirs(path)
    Un archivo raíz ilegible da un BuildOutcome con un error de lectura.
    """
    path = os.fspath(path)
    dirs = default_library_dirs(path) if library_dirs is None else list(library_dirs)
    name = module_name_for(path)
    try:
        text = read_source(path)
    except OSError as failure:
        message = f"no se pudo leer {path!r}: {failure.strerror or failure}"
    except UnicodeDecodeError as failure:
        message = f"el archivo no es UTF-8 válido (byte {failure.start})"
    else:
        return build(text, path, dirs, default_origin=default_origin)
    return BuildOutcome(root=name, library_dirs=tuple(os.fspath(d) for d in dirs),
                        diagnostics=(BuildDiagnostic(STAGE_READ, ERROR, message, path),))


# ======================================================================
# Ejecución
# ======================================================================
def run(target, input_text="", max_steps=DEFAULT_MAX_STEPS, **options):
    """Ejecuta la imagen de un BuildOutcome correcto (o una LinkedImage) con run_image.

    `options` son los de lc3.simulator.runner.create_cpu. Lanza ValueError si la
    construcción falló.
    """
    image = target.image if isinstance(target, BuildOutcome) else target
    if image is None:
        raise ValueError("la construcción falló: no hay imagen para ejecutar")
    return run_image(image, input_text=input_text, max_steps=max_steps, **options)
