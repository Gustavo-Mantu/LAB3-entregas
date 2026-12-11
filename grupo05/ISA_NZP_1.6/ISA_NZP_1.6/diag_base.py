import sys, os, re, collections
sys.path.insert(0, ".")
import ensamblador as E
cat = collections.Counter(); por = {}
for f in sorted(os.listdir("lc3_fuente")):
    if not f.endswith(".asm"): continue
    a = E.Ensamblador("nuevo", ["lc3_fuente"])
    try:
        a.ensamblar_archivos([os.path.join("lc3_fuente", f)]); por[f] = (0, [])
    except E.ErrorEnsamblador as e:
        errs = [x.split("error: ",1)[1].split("\n")[0] for x in e.errores]
        por[f] = (len(errs), errs)
    except Exception as e:
        por[f] = (-1, [repr(e)])
tot = 0
for f, (n, errs) in por.items():
    print(f"{f:42s} {n:4d}")
    for e in errs:
        k = re.sub(r"[-\d]+", "N", e)[:60]; cat[k] += 1
print()
for k, v in cat.most_common(25): print(v, k)
