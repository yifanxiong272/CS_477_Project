# pre: n >= 0
# array: a[n]
def naive_match(a, n, k):
    i = 0
    while i + 1 < n:
        j = 0
        hit = 1
        while j < 2:
            if a[i + j] != k + j:
                hit = 0
            j = j + 1
        if hit == 1:
            return i
        i = i + 1
    return -1
