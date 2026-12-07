# pre: n >= 0
def digital_root(n):
    while n >= 10:
        s = 0
        while n > 0:
            s = s + n % 10
            n = n // 10
        n = s
    return n
