# pre: n >= 1
# array: a[n]
def max_profit(a, n):
    lo = a[0]
    best = 0
    i = 1
    while i < n:
        if a[i] - lo > best:
            best = a[i] - lo
        if a[i] < lo:
            lo = a[i]
        i = i + 1
    return best
