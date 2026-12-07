# pre: e >= 0 and m >= 2
def mod_pow(b, e, m):
    r = 1
    while e > 0:
        if e % 2 == 1:
            r = r * b % m
        b = b * b % m
        e = e // 2
    return r
