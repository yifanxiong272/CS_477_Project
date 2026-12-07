# pre: n >= 0
# array: a[n]
# sorted: a
def lower_bound(a, n, k):
    lo = 0
    hi = n
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] < k:
            lo = mid + 1
        else:
            hi = mid
    return lo
