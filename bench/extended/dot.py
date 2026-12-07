# array: a[n], b[n]
def dot(a, b, n):
    s = 0
    i = 0
    while i < n:
        s = s + a[i] * b[i]
        i = i + 1
    return s
