# array: a[n]
def count_eq(a, n, k):
    c = 0
    i = 0
    while i < n:
        if a[i] == k:
            c = c + 1
        i = i + 1
    return c
