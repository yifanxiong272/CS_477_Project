# pre: n >= 0
# array: a[n]
def count_pos(a, n):
    c = 0
    i = 0
    while i < n:
        if a[i] > 0:
            c = c + 1
        i = i + 1
    return c
