# pre: k >= 1
# array: a[n]
def max_window(a, n, k):
    if k > n:
        return 0
    s = 0
    i = 0
    while i < k:
        s = s + a[i]
        i = i + 1
    best = s
    while i < n:
        s = s + a[i] - a[i - k]
        if s > best:
            best = s
        i = i + 1
    return best
