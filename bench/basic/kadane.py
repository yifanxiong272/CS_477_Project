# pre: n >= 0
# array: a[n]
def kadane(a, n):
    best = 0
    cur = 0
    i = 0
    while i < n:
        cur = cur + a[i]
        if cur < 0:
            cur = 0
        if cur > best:
            best = cur
        i = i + 1
    return best
