# pre: n >= 1
# array: a[n]
def range_width(a, n):
    lo = a[0]
    hi = a[0]
    i = 1
    while i < n:
        if a[i] < lo:
            lo = a[i]
        if a[i] > hi:
            hi = a[i]
        i = i + 1
    return hi - lo
