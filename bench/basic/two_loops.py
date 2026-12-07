# pre: n >= 0
# array: a[n]
def two_loops(a, n):
    m = 0
    i = 0
    while i < n:
        if a[i] > m:
            m = a[i]
        i = i + 1
    c = 0
    i = 0
    while i < n:
        if a[i] == m:
            c = c + 1
        i = i + 1
    return c
