# array: a[n]
def horner(a, n, x):
    r = 0
    i = n - 1
    while i >= 0:
        r = r * x + a[i]
        i = i - 1
    return r
