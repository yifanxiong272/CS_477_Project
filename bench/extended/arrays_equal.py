# array: a[n], b[n]
def arrays_equal(a, b, n):
    i = 0
    while i < n:
        if a[i] != b[i]:
            return 0
        i = i + 1
    return 1
