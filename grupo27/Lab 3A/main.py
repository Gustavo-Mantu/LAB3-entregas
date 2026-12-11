

def sext(b, val):
    val = val & ((1 << b) - 1)
    return val - (1 << b) if val & (1 << b - 1) else val


def main():
    num_A = float(input("num_A > "))
    num_B = float(input("num_B > "))

    # num_A (float -> Q3.12)
    num_A = sext(16, round(num_A * 2**12))
    print(f"Q12: {num_A = } ({num_A * 2**-12})")

    # num_B (float -> Q7.8)
    num_B = sext(16, round(num_B * 2**8))
    print(f"Q8: {num_B = } ({num_B * 2**-8})")

    # num_A (Q3.12 -> Q7.8)
    num_A = num_A >> (12 - 8)
    print(f"Q8: {num_A = } ({num_A * 2**-8})")

    # num_A * num_B
    # 
    # a * 2**-8 * b * 2**-8
    # (a * b) * 2**-16
    # (a * b * 2**-8) * 2**-8
    # res * 2**-8
    #
    # (puede tomar mas de 16 bits)
    res_mul = (num_A * num_B) >> 8
    print(f"Q8: {res_mul = } ({res_mul * 2**-8})")

    # num_A / num_B
    #
    # (a * 2**-8) / (b * 2**-8)
    # (a / b)
    # (a * 2**8 / b) * 2**-8
    # res * 2**-8
    #
    # (num_A va a usar temporalmente mas de 16 bits)
    res_div = (num_A << 8) // num_B
    print(f"Q8: {res_div = } ({res_div * 2**-8})")

    # para no usar temporalmente mas de 16 bits se tiene que obtener la parte decimal con otro metodo


if __name__ == "__main__":
    main()
