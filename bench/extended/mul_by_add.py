# pre: b >= 0
def mul_by_add(a, b):
    r = 0
    i = 0
    while i < b:
        r = r + a
        i = i + 1
    return r
