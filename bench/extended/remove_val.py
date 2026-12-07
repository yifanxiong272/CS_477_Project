# array: a[n]
def remove_val(a, n, k):
    w = 0
    i = 0
    while i < n:
        if a[i] != k:
            a[w] = a[i]
            w = w + 1
        i = i + 1
    return w
