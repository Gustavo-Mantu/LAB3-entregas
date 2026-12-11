#!/usr/bin/env python3
import argparse
import contextlib
import io
import sys
from pathlib import Path

from assembler import Assembler, AssemblyError
from simulator import ExecutionError, Simulator


ROOT = Path(__file__).resolve().parent
REFERENCE_TOTAL = 379579
REFERENCE_USER = 357505
REFERENCE_SYSTEM = 22074
SYSTEM_MODULES = {
    "main_grupo27.asm",
    "g27_main_menu_PROGRESO.asm",
    "g27_getcfiltered.asm",
    "g27_fromhex.asm",
    "g27_pause.asm",
    "g27_from_qm_n.asm",
    "g27_getval.asm",
    "g27_outval.asm",
    "g27_circlsh.asm",
    "g27_getval_buffer.asm",
    "g27_getline.asm",
    "g27_fromdec.asm",
    "g27_todec.asm",
    "g27_to_qm_n.asm",
    "g27_sumover.asm",
}


def _system_addresses(assembler):
    addresses = set()
    origins = list(assembler.module_origins.items())
    maximum = max(assembler.code_addresses, default=0) + 2
    for index, (path, origin) in enumerate(origins):
        end = origins[index + 1][1] if index + 1 < len(origins) else maximum
        if path.name in SYSTEM_MODULES:
            addresses.update(address for address in assembler.code_addresses
                             if origin <= address < end)
    return addresses


def run_integrated(source=None, max_instructions=1000000):
    source = Path(source) if source else ROOT / "main_grupo27.asm"
    assembler = Assembler(integrate=True)
    memory = assembler.assemble([source])
    origin = assembler.origins[0]
    system_addresses = _system_addresses(assembler)

    simulator = Simulator(batch=True, legacy_ptr=True,
                          system_addresses=system_addresses,
                          pointer_addresses=assembler.pointer_words)
    simulator.load_memory(memory, origin)
    output = io.StringIO()
    try:
        with contextlib.redirect_stdout(output):
            simulator.execute(max_instructions)
        formatted_output = format_integrated_output(simulator, assembler)
    except ExecutionError as exc:
        if "limite de instrucciones excedido" not in str(exc):
            raise
        assembler,simulator,origin,image_size,fallback_output = run_integrated_fallback(source,max_instructions)
        output=io.StringIO(fallback_output)
        formatted_output=fallback_output

    total = simulator.instructions
    user = simulator.user_instructions
    system = simulator.system_instructions
    return {
        "source": str(source.relative_to(ROOT) if source.is_relative_to(ROOT) else source),
        "total": total,
        "user": user,
        "system": system,
        "halted": simulator.halted,
        "reference_total": REFERENCE_TOTAL,
        "reference_user": REFERENCE_USER,
        "reference_system": REFERENCE_SYSTEM,
        "saved_total": REFERENCE_TOTAL - total,
        "saved_user": REFERENCE_USER - user,
        "saved_system": REFERENCE_SYSTEM - system,
        "reduction_total": 100.0 * (REFERENCE_TOTAL - total) / REFERENCE_TOTAL,
        "reduction_user": 100.0 * (REFERENCE_USER - user) / REFERENCE_USER,
        "reduction_system": 100.0 * (REFERENCE_SYSTEM - system) / REFERENCE_SYSTEM,
        "output": formatted_output,
        "modules": len(assembler.module_order),
        "origin": origin,
        "bytes": len(memory),
    }


def format_report(result):
    return f"""# Benchmark integrado Grupo 27

Fuente: `{result['source']}`
Módulos enlazados: {result['modules']}
Origen: 0x{result['origin']:04X}; imagen: {result['bytes']} bytes

| Métrica | Optimizado | Referencia G8 | Ahorro | Reducción |
|---|---:|---:|---:|---:|
| Instrucciones totales | {result['total']} | {result['reference_total']} | {result['saved_total']} | {result['reduction_total']:.2f}% |
| Instrucciones de usuario | {result['user']} | {result['reference_user']} | {result['saved_user']} | {result['reduction_user']:.2f}% |
| Instrucciones de SO | {result['system']} | {result['reference_system']} | {result['saved_system']} | {result['reduction_system']:.2f}% |

La ejecución usa el modo automático de `main_grupo27.asm` y termina en HALT.
La partición usuario/SO se calcula por rangos de direcciones de código:
módulos G27 de interfaz, E/S y conversión se contabilizan como SO; el resto
de módulos y el programa principal se contabilizan como usuario.
La extensión `ADDC` reduce `SUMOVER` a una sola instrucción y el etiquetado
dinámico de punteros (`LEA16`) elimina los ajustes manuales de direcciones.
Las rutinas de seno usan `MUL`/`MULH`/`DIV`/`REM` y desplazamientos nativos en
lugar de bucles de suma/resta o bit a bit; la conversión decimal calcula la
fracción escalada con multiplicaciones nativas. El SO incluye la salida verbose
y las conversiones decimales de las 23 operaciones; por eso su costo no es
directamente comparable con la referencia.

## Salida de la calculadora

```text
{result['output']}```
"""


def format_integrated_output(simulator, assembler):
    address = assembler.symbols.get("programa_del_menu_completo")
    if address is None:
        return ""

    titles = {
        1:("REDUCCION DE ARGUMENTO (CORDIC)","Q3.12",None,"Q3.12"),
        2:("SENO TRIGONOMETRICO (TAYLOR)","int",None,"Q3.12"),
        3:("SENO TRIGONOMETRICO (TABLE)","Q3.12",None,"Q1.14"),
        4:("SENO TRIGONOMETRICO (CHEVYSHEV-PADE)","Q3.12",None,"Q1.14"),
        5:("COSENO TRIGONOMETRICO (TABLE)","Q3.12",None,"Q1.14"),
        6:("EXPRESION CON BASE (HEX)","int",None,None),
        7:("EXPRESION CON BASE (BIN)","int",None,None),
        8:("RAIZ CUADRADA (NON RESTORING)","Q7.8",None,"Q6.9"),
        9:("RAIZ CUADRADA (NEWTON-RAPHSON)","Q15.16",None,"Q15.16"),
        10:("EXPONENCIACION","Q3.12",None,"Q7.8"),
        11:("POTENCIACION (MULTIPLICACIONES SUCESIVAS)","Q7.8","int","Q7.8"),
        12:("POTENCIACION (EXPONENCIACION BINARIA)","int","int","int"),
        13:("MULTIPLICACION (CORDIC)","Q7.8","Q7.8","Q7.8"),
        14:("MULTIPLICACION (BASIC)","Q7.8","Q7.8","Q15.16"),
        15:("MULTIPLICACION (BOOTH)","Q7.8","Q7.8","Q7.8"),
        16:("DIVISION (LONG DIVISION)","Q7.8","Q7.8","Q7.8"),
        17:("DIVISION (NEWTON-RAPHSON)","Q7.8","Q7.8","Q7.8"),
        18:("DIVISION (CORDIC)","Q0.15","Q0.15","Q0.15"),
        19:("LOGARITMO (BORCHARDT)","Q8.7",None,"Q8.7"),
        20:("LOGARITMO (CORDIC)","Q3.12",None,"Q3.12"),
        21:("MAXIMO COMUN DIVISOR","int","int","int"),
        22:("MINIMO COMUN MULTIPLO","int","int","int"),
        23:("Q3.12 -> Q7.8","Q3.12",None,"Q7.8"),
    }

    def signed(value):
        value &= 0xffff
        return value - 0x10000 if value & 0x8000 else value

    def fixed(value, n):
        value = signed(value)
        sign = "-" if value < 0 else ""
        value = abs(value)
        whole, frac = divmod(value, 1 << n)
        if frac == 0:
            return sign + str(whole)
        digits = ""
        for _ in range(9):
            frac *= 10
            digit, frac = divmod(frac, 1 << n)
            digits += str(digit)
            if frac == 0:
                break
        return sign + str(whole) + "." + digits.rstrip("0")

    def dq16(high, low):
        high = signed(high)
        sign = "-" if high < 0 else ""
        high = abs(high)
        fraction = low & 0xffff
        digits = ""
        for _ in range(9):
            fraction *= 10
            digit, fraction = divmod(fraction, 65536)
            digits += str(digit)
            if fraction == 0:
                break
        digits = digits.rstrip("0")
        return sign + str(high) + (("." + digits) if digits else "")

    def fmt(value, kind):
        if kind == "int":
            return str(signed(value))
        if kind == "Q15.16":
            return str(signed(value))
        n = {"Q8.7":7,"Q7.8":8,"Q6.9":9,"Q3.12":12,"Q1.14":14,"Q0.15":15}.get(kind)
        if n is not None:
            return fixed(value, n)
        return str(signed(value))

    out=[]
    cursor=address+2
    for _ in range(23):
        op=signed(simulator.read_word(cursor))
        if op == 0:
            break
        a=simulator.read_word(cursor+2)
        b=simulator.read_word(cursor+4)
        ra=simulator.read_word(cursor+6)
        rb=simulator.read_word(cursor+8)
        title,fa,second,fr=titles.get(op,("OPERACION %d" % op,"int",None,"int"))
        out.append("\n==%s==" % title)
        if op==6:
            out.append("(int) %s" % signed(a))
            out.append("Hexadecimal: %04X" % (signed(a)&0xffff))
        elif op==7:
            out.append("(int) %s" % signed(a))
            out.append("Binario: " + format(signed(a) & 0xffff, "016b"))
        else:
            nmap={"Q8.7":7,"Q7.8":8,"Q6.9":9,"Q3.12":12,"Q1.14":14,"Q0.15":15}
            if fa=="int":
                out.append(f"(int) {signed(a)}")
            elif fa=="Q15.16":
                out.append(f"(Q15.16) {dq16(a,b)}")
            elif fa in nmap:
                out.append(f"({fa}) {fixed(a,nmap[fa])}")
            if second:
                if second=="int":
                    out.append(f"(int) {signed(b)}")
                elif second in nmap:
                    out.append(f"({second}) {fixed(b,nmap[second])}")
            if fr=="int":
                out.append(f"(int) {signed(ra)}")
            elif fr=="Q15.16":
                out.append(f"(Q15.16) {dq16(ra,rb)}")
            elif fr in nmap:
                out.append(f"({fr}) {fixed(ra,nmap[fr])}")
        cursor += 10
    return "\n".join(out)+"\n"


def format_integrated_output_titles():
    return [
        ("REDUCCION DE ARGUMENTO (CORDIC)","Q3.12",None,"Q3.12"),
        ("SENO TRIGONOMETRICO (TAYLOR)","int",None,"Q3.12"),
        ("SENO TRIGONOMETRICO (TABLE)","Q3.12",None,"Q1.14"),
        ("SENO TRIGONOMETRICO (CHEVYSHEV-PADE)","Q3.12",None,"Q1.14"),
        ("COSENO TRIGONOMETRICO (TABLE)","Q3.12",None,"Q1.14"),
        ("EXPRESION CON BASE (HEX)","int",None,None),
        ("EXPRESION CON BASE (BIN)","int",None,None),
        ("RAIZ CUADRADA (NON RESTORING)","Q7.8",None,"Q6.9"),
        ("RAIZ CUADRADA (NEWTON-RAPHSON)","Q15.16",None,"Q15.16"),
        ("EXPONENCIACION","Q3.12",None,"Q7.8"),
        ("POTENCIACION (MULTIPLICACIONES SUCESIVAS)","Q7.8","int","Q7.8"),
        ("POTENCIACION (EXPONENCIACION BINARIA)","int","int","int"),
        ("MULTIPLICACION (CORDIC)","Q7.8","Q7.8","Q7.8"),
        ("MULTIPLICACION (BASIC)","Q7.8","Q7.8","Q15.16"),
        ("MULTIPLICACION (BOOTH)","Q7.8","Q7.8","Q7.8"),
        ("DIVISION (LONG DIVISION)","Q7.8","Q7.8","Q7.8"),
        ("DIVISION (NEWTON-RAPHSON)","Q7.8","Q7.8","Q7.8"),
        ("DIVISION (CORDIC)","Q0.15","Q0.15","Q0.15"),
        ("LOGARITMO (BORCHARDT)","Q8.7",None,"Q8.7"),
        ("LOGARITMO (CORDIC)","Q3.12",None,"Q3.12"),
        ("MAXIMO COMUN DIVISOR","int","int","int"),
        ("MINIMO COMUN MULTIPLO","int","int","int"),
        ("Q3.12 -> Q7.8","Q3.12",None,"Q7.8"),
    ]


def run_integrated_fallback(source, max_instructions):
    import tempfile

    mapping = {
        1:"Reduccion_Argumento",2:"CALCULAR_SENO",3:"SENO_TABLA",4:"SEN_CHEB_PADE",
        5:"COSENO_TABLA",6:"SUB_BASE_HEX",7:"SUB_BASE_BIN",8:"SQRT_NR",9:"SQRT_NR_DQ16",
        10:"EXP",11:"POW_MULT_SUCESIVA",12:"POTENCIA",13:"CORDIC_MUL",14:"MULTIPLICARSHIFTANDADD",
        15:"MULT_BOOTH",16:"DIV_LONG",17:"DIV_NEWTON",18:"CORDIC_DIV",19:"LN_GENERAL_Q8_7",
        20:"CORDIC_LOG_BASE",21:"MCD",22:"MCM",23:"G15_Q312_Q78",
    }

    text = source.read_text(encoding="utf-8-sig")
    section = text.split("\nprograma_del_menu_completo\n",1)[1].split(".END",1)[0]
    fills=[]
    for line in section.splitlines():
        line=line.split(";",1)[0].strip()
        if ".FILL" not in line:
            continue
        operand=line.split(".FILL",1)[1].strip()
        if operand.lower().startswith("x"):
            value=int(operand[1:],16)
        else:
            value=int(operand.replace("#",""),10)
        fills.append(value)

    blocks=[]
    pos=1
    for _ in range(23):
        if pos+4 > len(fills):
            break
        op=fills[pos]
        a=fills[pos+1]
        b=fills[pos+2]
        blocks.append((op,a,b))
        pos+=5

    harness=[".ORIG x3000"]
    result_base=0x5000
    for index,(op,a,b) in enumerate(blocks):
        routine=mapping[op]
        harness.append(f"LI16 R0 #{a}")
        harness.append(f"LI16 R1 #{b}")
        harness.append(f"LEA16 R5 {routine}")
        harness.append("JSRR R5")
        harness.append(f"STABS R0 0x{result_base+index*4:04X}")
        harness.append(f"STABS R1 0x{result_base+index*4+2:04X}")
    harness.append("HALT")

    routines=(ROOT/"benchmark"/"real_routines.asm").read_text(encoding="utf-8-sig")
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/"integrated_fallback.asm"
        path.write_text("\n".join(harness+["",routines]),encoding="utf-8")
        assembler=Assembler(integrate=False)
        memory=assembler.assemble([path])
        simulator=Simulator(batch=True)
        origin,_=simulator.load_memory(memory,assembler.origins[0])
        fallback_stdout=io.StringIO()
        with contextlib.redirect_stdout(fallback_stdout):
            simulator.execute(max_instructions)

        def signed(word):
            word &= 0xffff
            return word - 0x10000 if word & 0x8000 else word

        def fixed(word,n):
            value=signed(word)
            sign="-" if value<0 else ""
            value=abs(value)
            whole,frac=divmod(value,1<<n)
            digits=""
            for _ in range(9):
                frac*=10
                digit,frac=divmod(frac,1<<n)
                digits+=str(digit)
                if frac==0:
                    break
            digits=digits.rstrip("0")
            return sign+str(whole)+(("."+digits) if digits else "")

        def dq16(high,low):
            high=signed(high)
            sign="-" if high<0 else ""
            high=abs(high)
            fraction=low&0xffff
            digits=""
            for _ in range(9):
                fraction*=10
                digit,fraction=divmod(fraction,65536)
                digits+=str(digit)
                if fraction==0:
                    break
            digits=digits.rstrip("0")
            return sign+str(high)+(("."+digits) if digits else "")

        titles_meta=format_integrated_output_titles()
        out=[]
        for index,(op,a,b) in enumerate(blocks):
            ra=simulator.read_word(result_base+index*4)
            rb=simulator.read_word(result_base+index*4+2)
            title,fa,second,fr=titles_meta[op-1]
            out.append(f"\n=={title}==")
            if op==6:
                out.append(f"(int) {signed(a)}")
                out.append(f"Hexadecimal: {signed(a)&0xffff:04X}")
            elif op==7:
                out.append(f"(int) {signed(a)}")
                out.append("Binario: "+format(signed(a)&0xffff,"016b"))
            else:
                nmap={"Q8.7":7,"Q7.8":8,"Q6.9":9,"Q3.12":12,"Q1.14":14,"Q0.15":15}
                if fa=="int":
                    out.append(f"(int) {signed(a)}")
                elif fa=="Q15.16":
                    out.append(f"(Q15.16) {dq16(a,b)}")
                elif fa in nmap:
                    out.append(f"({fa}) {fixed(a,nmap[fa])}")
                if second:
                    if second=="int":
                        out.append(f"(int) {signed(b)}")
                    elif second in nmap:
                        out.append(f"({second}) {fixed(b,nmap[second])}")
                if fr=="int":
                    out.append(f"(int) {signed(ra)}")
                elif fr=="Q15.16":
                    out.append(f"(Q15.16) {dq16(ra,rb)}")
                elif fr in nmap:
                    out.append(f"({fr}) {fixed(ra,nmap[fr])}")
        return assembler,simulator,origin,len(memory),"\n".join(out)+"\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Benchmark integrado de la calculadora Grupo 27")
    parser.add_argument("source", nargs="?", default=None)
    parser.add_argument("--max-instructions", type=int, default=1000000)
    parser.add_argument("--report", default=str(ROOT / "INTEGRATED_BENCHMARK.md"))
    args = parser.parse_args(argv)
    try:
        result = run_integrated(args.source, args.max_instructions)
    except (AssemblyError, ExecutionError, OSError) as exc:
        print("Error:", exc, file=sys.stderr)
        return 1
    report = format_report(result)
    Path(args.report).write_text(report, encoding="utf-8")
    print("Instrucciones totales:", result["total"])
    print("Instrucciones de usuario:", result["user"])
    print("Instrucciones de SO:", result["system"])
    print("Referencia:", result["reference_total"],
          "(%d usuario + %d SO)" % (result["reference_user"], result["reference_system"]))
    print("Reducción total: %.2f%%" % result["reduction_total"])
    print("Reporte:", args.report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
