# pre: n >= 0
def count_digits(n):
    c = 1
    while n >= 10:
        n = n // 10
        c = c + 1
    return c
