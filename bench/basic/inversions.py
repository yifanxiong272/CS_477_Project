# pre: n >= 0
# array: a[n]
def inversions(a, n):
    c = 0
    i = 0
    while i < n:
        j = i + 1
        while j < n:
            if a[i] > a[j]:
                c = c + 1
            j = j + 1
        i = i + 1
    return c
