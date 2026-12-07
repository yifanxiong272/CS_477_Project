# pre: n >= 0
# array: a[n]
def is_sorted(a, n):
    i = 1
    while i < n:
        if a[i - 1] > a[i]:
            return 0
        i = i + 1
    return 1
