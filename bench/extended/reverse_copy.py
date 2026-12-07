# array: a[n], b[n]
def reverse_copy(a, b, n):
    i = 0
    while i < n:
        b[i] = a[n - 1 - i]
        i = i + 1
    return 0
