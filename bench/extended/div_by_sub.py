# pre: a >= 0 and b >= 1
def div_by_sub(a, b):
    q = 0
    while a >= b:
        a = a - b
        q = q + 1
    return q
