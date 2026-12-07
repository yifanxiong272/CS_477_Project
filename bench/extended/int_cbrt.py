# pre: n >= 0
def int_cbrt(n):
    r = 0
    while (r + 1) * (r + 1) * (r + 1) <= n:
        r = r + 1
    return r
