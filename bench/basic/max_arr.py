# pre: n >= 1
# array: a[n]
def max_arr(a, n):
    m = a[0]
    i = 1
    while i < n:
        if a[i] > m:
            m = a[i]
        i = i + 1
    return m
