# pre: n >= 1
def int_log2(n):
    r = 0
    while n > 1:
        n = n // 2
        r = r + 1
    return r
