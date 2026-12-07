# pre: n >= 0
def popcount(n):
    c = 0
    while n > 0:
        c = c + n % 2
        n = n // 2
    return c
