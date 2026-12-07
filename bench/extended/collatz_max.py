# pre: n >= 1
def collatz_max(n):
    m = n
    c = 0
    while n != 1 and c < 100:
        if n % 2 == 0:
            n = n // 2
        else:
            n = 3 * n + 1
        if n > m:
            m = n
        c = c + 1
    return m
