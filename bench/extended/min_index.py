# pre: n >= 1
# array: a[n]
def min_index(a, n):
    k = 0
    i = 1
    while i < n:
        if a[i] < a[k]:
            k = i
        i = i + 1
    return k
