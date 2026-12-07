# array: a[n]
# sorted: a
def dedup_sorted(a, n):
    if n == 0:
        return 0
    w = 1
    i = 1
    while i < n:
        if a[i] != a[w - 1]:
            a[w] = a[i]
            w = w + 1
        i = i + 1
    return w
