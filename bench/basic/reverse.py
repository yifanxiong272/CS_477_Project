# array: a[n]
def reverse(a, n):
    i = 0
    j = n - 1
    while i < j:
        t = a[i]
        a[i] = a[j]
        a[j] = t
        i = i + 1
        j = j - 1
    return 0
