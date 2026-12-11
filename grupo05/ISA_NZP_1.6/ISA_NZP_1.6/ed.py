# -*- coding: utf-8 -*-
"""Helper de edicion segura para el port: cada cambio verifica el texto original."""
import io, os, sys
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nzp", "lib")
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nzp", "cambios.log")

def _leer(f):
    with io.open(os.path.join(BASE, f), encoding="utf-8", errors="replace", newline="") as h:
        return h.read().split("\n")

def _guardar(f, lineas):
    with io.open(os.path.join(BASE, f), "w", encoding="utf-8", newline="") as h:
        h.write("\n".join(lineas))

def cambiar(f, nro, viejo, nuevo, nota=""):
    """Reemplaza `viejo` por `nuevo` dentro de la linea `nro` (1-based).
    `nuevo` puede contener '\\n' para insertar lineas extra."""
    L = _leer(f)
    assert viejo in L[nro - 1], f"{f}:{nro}: no encuentro {viejo!r} en {L[nro-1]!r}"
    crlf = "\r" if L[nro - 1].endswith("\r") else ""
    linea = L[nro - 1].rstrip("\r")
    nueva = linea.replace(viejo, nuevo, 1)
    partes = nueva.split("\n")
    L[nro - 1:nro] = [p + crlf for p in partes]
    _guardar(f, L)
    with io.open(LOG, "a", encoding="utf-8") as h:
        h.write(f"{f}:{nro}\n   - {linea.strip()}\n   + {' / '.join(p.strip() for p in partes)}"
                + (f"\n   # {nota}" if nota else "") + "\n")


import re as _re

def sub_all(f, patron, repl, nota="", solo_lineas=None):
    """Reemplaza por regex en todas las lineas (o solo en `solo_lineas`), con log."""
    L = _leer(f)
    n = 0
    for i, lin in enumerate(L, 1):
        if solo_lineas is not None and i not in solo_lineas:
            continue
        nueva = _re.sub(patron, repl, lin, count=1)
        if nueva != lin:
            n += 1
            with io.open(LOG, "a", encoding="utf-8") as h:
                h.write(f"{f}:{i}\n   - {lin.strip()}\n   + {nueva.strip()}"
                        + (f"\n   # {nota}" if nota else "") + "\n")
            L[i - 1] = nueva
    _guardar(f, L)
    return n
