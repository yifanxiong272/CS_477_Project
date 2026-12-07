# pre: lo <= hi
# array: a[n]
def clamp_all(a, n, lo, hi):
    i = 0
    while i < n:
        if a[i] < lo:
            a[i] = lo
        elif a[i] > hi:
            a[i] = hi
        i = i + 1
    return 0
