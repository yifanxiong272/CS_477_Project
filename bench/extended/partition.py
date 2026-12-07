# pre: n >= 1
# array: a[n]
def partition(a, n):
    p = a[n - 1]
    s = 0
    i = 0
    while i < n - 1:
        if a[i] < p:
            t = a[i]
            a[i] = a[s]
            a[s] = t
            s = s + 1
        i = i + 1
    t = a[s]
    a[s] = a[n - 1]
    a[n - 1] = t
    return s
