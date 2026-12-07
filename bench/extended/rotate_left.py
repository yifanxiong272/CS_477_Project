# pre: n >= 1
# array: a[n]
def rotate_left(a, n):
    t = a[0]
    i = 0
    while i + 1 < n:
        a[i] = a[i + 1]
        i = i + 1
    a[n - 1] = t
    return 0
