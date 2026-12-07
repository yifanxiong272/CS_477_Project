# array: a[n]
def last_index(a, n, k):
    r = -1
    i = 0
    while i < n:
        if a[i] == k:
            r = i
        i = i + 1
    return r
