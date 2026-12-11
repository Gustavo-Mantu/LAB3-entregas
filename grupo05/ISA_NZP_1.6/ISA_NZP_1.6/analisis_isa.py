# Análisis dinámico del benchmark para estimar qué cambios de ISA reducirían instrucciones
import sys, re; sys.path.insert(0,'ENTREGA_LAB3')
import ensamblador, isa
from simulador import SimuladorLC3Exp
from collections import Counter
a=ensamblador.Ensamblador("nuevo")
b=a.ensamblar_archivos(["ENTREGA_LAB3/benchmark/main_grupo27.asm"])
sim=SimuladorLC3Exp(eco=False,max_instrucciones=10**8); sim.cargar_bytes(b)
tr=[]   # (pc, ins, tomado)
while sim.corriendo:
    pc=sim.pc; ins=isa.decodificar(sim.leer_palabra(pc)); sim.step()
    tr.append((pc,ins,sim.pc!=pc+2))
N=len(tr); print("total",N)
mapa={it.addr:it.linea for it in a.items if it.linea is not None and it.tipo!='pad'}
def f(i): return tr[i][1]
def es_cond(i): ins=f(i); return ins.mn=="BR" and ins.nzp!=7
c=Counter()
for i,(pc,ins,tom) in enumerate(tr):
    mn=ins.mn
    if mn=="ADD":
        if ins.imm is not None:
            if ins.imm==0 and ins.dr==ins.sr1: c["ADD Rx,Rx,#0 (solo fija CC)"]+=1
            elif ins.imm==0: c["ADD Rd,Rs,#0 (MOV)"]+=1
            elif ins.dr==ins.sr1 and ins.imm in(1,-1): c["ADD Rx,Rx,#±1"]+=1
            else: c["ADD con otro imm"]+=1
        else:
            c["ADD reg-reg"]+=1
            if ins.sr1==ins.sr2: c["  (ADD Rd,Rs,Rs = x2)"]+=1
    elif mn=="AND":
        if ins.imm==0: c["AND Rx,Rx,#0 (clear)"]+=1
        else: c["AND otro"]+=1
    elif mn=="BR":
        if ins.nzp==7: c["BR incondicional"]+=1
        else:
            c["BR condicional"]+=1
            c["  BR cond tomado"]+= 1 if tom else 0
    # pares
    if i+1<N:
        n=f(i+1)
        if mn=="ADD" and ins.imm==0 and ins.dr==ins.sr1 and es_cond(i+1): c["PAR test(ADD Rx,Rx,#0)+BRcond"]+=1
        if mn=="ADD" and ins.imm is not None and ins.imm!=0 and ins.dr==ins.sr1 and es_cond(i+1): c["PAR inc/dec(imm)+BRcond"]+=1
        if mn=="ADD" and ins.imm is None and es_cond(i+1): c["PAR ADD reg-reg+BRcond"]+=1
        if mn=="ADD" and ins.imm is not None and ins.imm!=0 and not (ins.dr==ins.sr1) and es_cond(i+1): c["PAR ADD imm(dr!=sr)+BRcond"]+=1
        if mn=="AND" and es_cond(i+1): c["PAR AND+BRcond"]+=1
        if mn in("LD","LDH","LDB") and es_cond(i+1): c["PAR LD+BRcond"]+=1
        if mn=="ADD" and ins.imm==-1 and ins.dr==ins.sr1 and n.mn=="BR" and n.nzp==7: c["PAR ADD#-1+BRnzp (decremento + salto)"]+=1
        if mn=="BR" and ins.nzp==7 and tom: pass
for k,v in sorted(c.items()): print(f"{v:8d}  {k}")
# regiones de g21 por etiqueta
pors=Counter()
for pc,ins,tom in tr:
    l=mapa.get(pc)
    if l: pors[(l.archivo.split('/')[-1], l.nro)]+=1
src=[l for l in mapa.values() if l.archivo.endswith("g21_senotaylor_subrutina.asm")]
lines={}
for l in src: lines[l.nro]=l
etqs=sorted((n for n,l in lines.items() if l.etiquetas))
regs=[]
for k,n in enumerate(etqs):
    fin=etqs[k+1] if k+1<len(etqs) else 10**9
    tot=sum(v for (ar,ln),v in pors.items() if ar.endswith("g21_senotaylor_subrutina.asm") and n<=ln<fin)
    regs.append((tot,lines[n].etiquetas[0] if lines[n].etiquetas else '?',n))
print("\nregiones g21 (instrucciones dinámicas):")
for t,e,n in sorted(regs,reverse=True)[:22]: print(f"  {t:7d}  {e}  (l.{n})")
print("suma g21 =", sum(v for (ar,ln),v in pors.items() if ar.endswith("g21_senotaylor_subrutina.asm")))

print("\n=== pares fusionables por módulo ===")
def arch(i):
    l=mapa.get(tr[i][0]); return l.archivo.split('/')[-1].replace('.asm','') if l else '?'
por=Counter()
for i in range(N-1):
    pc,ins,tom=tr[i]; n=f(i+1); m=arch(i)
    grupo = "g21" if m.startswith("g21") else ("sumover" if m=="g27_sumover" else ("todec" if m=="g27_todec" else "resto"))
    por[(grupo,"instr")]+=1
    if ins.mn=="ADD" and ins.imm==0 and ins.dr==ins.sr1 and es_cond(i+1): por[(grupo,"test+BR")]+=1
    if ins.mn=="ADD" and ins.imm is None and es_cond(i+1): por[(grupo,"ADDreg+BR")]+=1
    if ins.mn=="ADD" and ins.imm==-1 and ins.dr==ins.sr1 and n.mn=="BR": por[(grupo,"dec+BR")]+=1
    if ins.mn=="ADD" and ins.imm is not None and ins.dr==ins.sr1 and ins.imm!=0 and n.mn=="BR" and n.nzp!=7: por[(grupo,"incdec+BRcond")]+=1
    if ins.mn=="ADD" and ins.imm==0 and ins.dr!=ins.sr1: por[(grupo,"MOV")]+=1
    if ins.mn=="ADD" and ins.imm==0 and ins.dr==ins.sr1: por[(grupo,"ADD#0 test")]+=1
    if ins.mn=="LD": por[(grupo,"LD")]+=1
    if ins.mn=="BR" and ins.nzp==7: por[(grupo,"BRnzp")]+=1
for g in ("g21","sumover","todec","resto"):
    print(g, {k[1]:v for k,v in por.items() if k[0]==g})
# sumover: llamadas
llam=sum(1 for pc,ins,t in tr if ins.mn=="JSRR" and mapa.get(pc) and 'todec' in mapa[pc].archivo)
print("JSRR en todec:",llam)
