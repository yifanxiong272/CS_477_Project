# pre: n >= 0
def sum_odd(n):
    s = 0
    i = 1
    while i <= n:
        if i % 2 == 1:
            s = s + i
        i = i + 1
    return s
