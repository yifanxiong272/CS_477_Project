# pre: n >= 0 and k >= 0 and k <= n
def binom(n, k):
    r = 1
    i = 0
    while i < k:
        r = r * (n - i) // (i + 1)
        i = i + 1
    return r
