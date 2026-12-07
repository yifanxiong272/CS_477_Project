# array: a[n]
def move_zeros(a, n):
    w = 0
    i = 0
    while i < n:
        if a[i] != 0:
            a[w] = a[i]
            w = w + 1
        i = i + 1
    while w < n:
        a[w] = 0
        w = w + 1
    return 0
