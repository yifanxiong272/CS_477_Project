# array: a[n]
def prefix_sum(a, n):
    i = 1
    while i < n:
        a[i] = a[i] + a[i - 1]
        i = i + 1
    return 0
