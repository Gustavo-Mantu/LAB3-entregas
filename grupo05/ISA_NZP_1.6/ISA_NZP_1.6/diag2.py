import sys, os, re
sys.path.insert(0, ".")
import ensamblador as E
for f in sys.argv[1:]:
    a = E.Ensamblador("nuevo", ["lc3_fuente"])
    try: a.ensamblar_archivos([os.path.join("lc3_fuente", f)])
    except E.ErrorEnsamblador as e:
        print("==", f)
        for x in e.errores[:400]:
            m = re.search(r"'(\w+)' queda a (-?\d+) palabras", x)
            first = x.split("\n")
            if m: print("  far", m.group(1), m.group(2), "|", first[1].strip()[:50])
            else: print("  ", first[0].split("error: ")[1][:80], "|", first[1].strip()[:50])
