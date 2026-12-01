"""Conversor de ensamblador y código máquina para Lab 3c y LC-3."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from assembler import assemble, write_map
from disassembler import disassemble
from simulator import TARGETS


def read_map(path: Path, image: bytes, target: str | None):
    metadata = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError("El mapa debe ser un objeto JSON.")
    mapped_target = metadata.get("target")
    if mapped_target not in TARGETS:
        raise ValueError("El mapa no indica una ISA válida.")
    if target is not None and target != mapped_target:
        raise ValueError(f"El mapa corresponde a {mapped_target}; el destino indicado es {target}.")
    if metadata.get("sha256") != sha256(image).hexdigest():
        raise ValueError("El mapa no corresponde a este binario. Usá el mapa generado al ensamblarlo.")
    addresses = metadata.get("instruction_addresses")
    if not isinstance(addresses, list) or any(type(address) is not int for address in addresses):
        raise ValueError("El mapa no contiene una lista válida de direcciones de instrucciones.")
    return mapped_target, addresses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    encode = commands.add_parser("ensamblar", help="Convierte un fuente ASM a código máquina.")
    decode = commands.add_parser("desensamblar", help="Convierte código máquina a un fuente ASM.")
    for command in (encode, decode):
        command.add_argument("source", type=Path)
        command.add_argument("-o", "--output", type=Path, required=True)
        command.add_argument("--target", choices=TARGETS, help="ISA del programa.")
    encode.add_argument("-I", "--module-dir", action="append", type=Path, default=[])
    encode.add_argument("--alias", action="append", default=[], metavar="NOMBRE=MÓDULO")
    encode.add_argument("--map", type=Path, help="Escribe el mapa de código y datos en JSON.")
    decode.add_argument("--map", type=Path, help="Lee el mapa JSON generado al ensamblar.")
    args = parser.parse_args()

    try:
        paths = [args.source.resolve(), args.output.resolve()]
        if args.map:
            paths.append(args.map.resolve())
        if len(paths) != len(set(paths)):
            raise ValueError("Usá rutas distintas para el archivo de entrada, la salida y el mapa.")
        if args.command == "ensamblar":
            target = args.target or "lab3c"
            aliases = dict(item.split("=", 1) for item in args.alias)
            result = assemble(args.source, target=target, module_dirs=tuple(args.module_dir), aliases=aliases)
            args.output.write_bytes(result.image)
            if args.map:
                write_map(args.map, result, target)
        else:
            image = args.source.read_bytes()
            target, addresses = read_map(args.map, image, args.target) if args.map else (args.target or "lab3c", None)
            assembly = disassemble(image, target=target, instruction_addresses=addresses)
            args.output.write_text(assembly, encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")
    print(args.output)


if __name__ == "__main__":
    main()
