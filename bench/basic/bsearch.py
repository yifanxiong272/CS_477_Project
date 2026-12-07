# pre: n >= 0
# array: a[n]
# sorted: a
def bsearch(a, n, k):
    lo = 0
    hi = n - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if a[mid] == k:
            return mid
        if a[mid] < k:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1
