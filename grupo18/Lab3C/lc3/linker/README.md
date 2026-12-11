# Linker LC-3 (fase 4)

Combina los `ObjectModule` que produce el ensamblador LC-3 (`lc3/assembler`) en una
imagen de memoria contigua y completamente resuelta (`LinkedImage`). No ejecuta
nada, no escribe archivos y no depende del ensamblador ni del simulador nativos de
Lab3C: su única entrada es el contrato de `lc3/object_module.py`.

## API

```python
from lc3.assembler.assembler import assemble_file
from lc3.linker import Linker, LinkError

modules = [assemble_file(p) for p in paths]
image = Linker(default_origin=0x3000).link(modules, root="main_grupo27")
```

- `Linker(default_origin=0x3000)`: dirección de la raíz cuando la raíz no tiene
  `.ORIG`. Si la tiene, se respeta el `.ORIG`.
- `link(modules, root)`: `modules` es un iterable de `ObjectModule`; `root` se resuelve
  sin distinguir mayúsculas, pero debe ser el nombre completo del módulo; no se aplican
  alias `gNN_`. Devuelve una `LinkedImage` o lanza `LinkError`. Los argumentos de tipo
  incorrecto dan `TypeError`; un `default_origin` fuera de x0000–xFFFF da `ValueError`
  al crear el `Linker`.

`LinkedImage` (inmutable):

| Atributo / método | Contenido |
|---|---|
| `root`, `origin`, `end`, `size`, `entry` | raíz, primera dirección, final exclusivo, palabras, inicio de ejecución |
| `words` | palabras finales desde `origin` |
| `modules`, `module_map` | `PlacedModule` (nombre, base, tamaño, `end`, `orig_ignored`, objeto original) |
| `symbols` | `(módulo, etiqueta) -> dirección` de todos los módulos enlazados |
| `dependencies` | módulo -> módulos de los que depende |
| `relocations` | `AppliedRelocation`: dirección, tipo, destino, valor anterior y final, archivo y línea |
| `local_relocations`, `external_relocations` | las relocalizaciones aplicadas de tipo `LOCAL_ABSOLUTE` y `EXTERNAL_ABSOLUTE`, respectivamente |
| `resolved_references` | nombre externo tal como se escribió -> (módulo, etiqueta, dirección) |
| `unreachable`, `warnings` | módulos recibidos no alcanzables; advertencias |
| `word_at`, `address_of`, `module_at`, `source_location` | consultas |

## Resolución de módulos y alias

Una referencia `MODULO-ETIQUETA` se separa por el primer guion. El módulo se busca:

1. por nombre completo, sin distinguir mayúsculas;
2. si no aparece, contra el nombre de cada módulo sin su prefijo `gNN_`;
3. más de un candidato en el paso 2 es un alias ambiguo; ninguno, un módulo inexistente.

El nombre completo siempre gana sobre un alias. La etiqueta se busca con coincidencia
exacta (distingue mayúsculas). Los símbolos se identifican por `(módulo, etiqueta)`,
así que dos módulos pueden usar el mismo nombre de etiqueta. Dos módulos cuyos
nombres solo difieren en mayúsculas son un módulo duplicado.

Las dependencias salen de las relocalizaciones externas (los usos). El grafo se
recorre desde la raíz; cada módulo se incorpora una vez, los ciclos no son un
problema y los módulos no alcanzables no se ubican (advertencia).

## Distribución de memoria

1. La raíz primero, en su `.ORIG` o en `default_origin`.
2. El resto de los módulos alcanzables a continuación, sin huecos, ordenados por
   nombre canónico (minúsculas).
3. El `.ORIG` de un módulo dependiente se toma como base de ensamblado, no como
   dirección obligatoria: el módulo se reubica y, si queda en otra dirección, se emite
   `ORIG_IGNORED`.
4. El final es exclusivo: terminar exactamente en x10000 es válido; pasarlo es
   `MEMORY_OVERFLOW`. Se controla además el solapamiento entre módulos. Ocupar
   xFE00–xFFFF produce la advertencia `DEVICE_REGION`: el linker solo la diagnostica;
   el simulador rechaza cargar esa imagen con su política de dispositivos por defecto.

En el benchmark: `main_grupo27` en x3000 y final exclusivo x4ED8 (7896 palabras);
`g19` y `g21` tienen `.ORIG x3000` y se reubican.

## Relocalizaciones

Cada relocalización se aplica una sola vez (dos sobre la misma palabra son
`INVALID_RELOCATION`):

- `LOCAL_ABSOLUTE`: `valor_final = valor_inicial + (base_final - assembled_base)`.
- `EXTERNAL_ABSOLUTE`: `valor_final = base(destino) + desplazamiento(etiqueta)`.

El resultado se calcula sin módulo 2^16 y debe estar en x0000–xFFFF
(`ADDRESS_OUT_OF_RANGE` si no). Los campos PC-relativos no se tocan: apuntan
dentro del mismo módulo, que se mueve entero.

## Errores

`LinkError` reúne todos los diagnósticos de la etapa que falló: `diagnostics` (todos,
errores y advertencias, en orden), `errors`, `warnings` y `kinds`. Cada `LinkDiagnostic`
tiene tipo, mensaje, módulo y, cuando existe, el archivo y la línea de la relocalización. Tipos: `ROOT_NOT_FOUND`, `DUPLICATE_MODULE`,
`MODULE_NOT_FOUND`, `AMBIGUOUS_MODULE`, `LABEL_NOT_FOUND`, `INVALID_RELOCATION`,
`ADDRESS_OUT_OF_RANGE`, `OVERLAP`, `MEMORY_OVERFLOW`, `UNRESOLVED_REFERENCES`,
`INVALID_MODULE`. Advertencias: `ORIG_IGNORED`, `UNREACHABLE_MODULE`, `DEVICE_REGION`.

## Limitaciones actuales

- El linker no busca archivos: recibe los `ObjectModule`. La búsqueda en `lib/` o en las
  carpetas de `--lib`, la carga bajo demanda y la ambigüedad entre carpetas son
  responsabilidad del toolchain (`lc3/toolchain.py`; ver `docs/LC3.md`). El linker puede
  advertir `UNREACHABLE_MODULE` cuando recibe todos los objetos (como en la validación
  del benchmark); la CLI y el IDE usan la carga bajo demanda del toolchain y le pasan
  solo los módulos alcanzados.
- No escribe archivos (`.obj`, `.sym`) ni carga la imagen en memoria: la carga la hace
  `lc3/simulator/runner.py`.
- Solo relocaliza `.FILL` (absolutas). Una referencia externa como operando
  PC-relativo la rechaza el ensamblador.
- No hay ubicación fija para módulos dependientes: todo `.ORIG` que no sea de la raíz
  se ignora; se advierte (`ORIG_IGNORED`) cuando el módulo queda en otra dirección.
- Las referencias externas resuelven primero el nombre completo del módulo, sin
  distinguir mayúsculas; si no existe, prueban sin el prefijo `gNN_`. Esta convención de
  alias se infirió del benchmark y falta confirmarla con la cátedra. No se aplica a
  `root`, que debe ser el nombre completo del módulo.
