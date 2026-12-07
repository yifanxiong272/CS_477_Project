# pre: e >= 0
def power(b, e):
    r = 1
    i = 0
    while i < e:
        r = r * b
        i = i + 1
    return r
