# array: a[n], b[n]
def prefix_into(a, b, n):
    s = 0
    i = 0
    while i < n:
        s = s + a[i]
        b[i] = s
        i = i + 1
    return s
