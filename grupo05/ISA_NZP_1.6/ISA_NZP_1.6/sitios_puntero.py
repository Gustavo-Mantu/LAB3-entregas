"""Lista, por archivo, las lineas ADD que modifican un registro que dentro de las
proximas N lineas se usa como base de LDR/STR (candidatos a aritmetica de punteros)."""
import re, sys, glob, os
def limpio(l): return l.split(';')[0].strip()
def op(l):
    s = re.sub(r'^[A-Za-z_]\w*:?\s+(?=[A-Za-z])', '', l) if not re.match(r'^(ADD|AND|NOT|LDR|STR|LD|ST|LEA|BR|JSR|JSRR|RET|HALT|PUTS|GETC|OUT|IN|TRAP|JMP|NOP)\b', l, re.I) else l
    return s
total = 0
for f in sorted(glob.glob(sys.argv[1] + '/*.asm')):
    L = [limpio(x) for x in open(f, encoding='utf-8', errors='replace')]
    out = []
    for i, l in enumerate(L):
        s = op(l)
        m = re.match(r'^ADD\s+(R\d)\s*,?\s*(R\d)\s*,?\s*(#?-?\w+)$', s, re.I)
        if not m: continue
        d = m.group(1).upper()
        for j in range(i + 1, min(i + 14, len(L))):
            t = op(L[j])
            mm = re.match(r'^(LDR|STR)\s+R\d\s*,?\s*(R\d)', t, re.I)
            if mm and mm.group(2).upper() == d:
                out.append((i + 1, l)); break
            if re.match(r'^(ADD|AND|NOT|LD|LEA)\s+' + d + r'\b', t, re.I) and j > i + 1: break
    if out:
        print(f"== {os.path.basename(f)}  ({len(out)})")
        for n, l in out: print(f"   {n:4d}: {l}")
        total += len(out)
print("TOTAL", total)
