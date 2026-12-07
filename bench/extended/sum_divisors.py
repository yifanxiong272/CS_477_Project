# pre: n >= 1
def sum_divisors(n):
    s = 0
    d = 1
    while d < n:
        if n % d == 0:
            s = s + d
        d = d + 1
    return s
