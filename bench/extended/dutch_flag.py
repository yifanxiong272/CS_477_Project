# array: a[n]
def dutch_flag(a, n):
    lo = 0
    mid = 0
    hi = n - 1
    while mid <= hi:
        if a[mid] < 0:
            t = a[lo]
            a[lo] = a[mid]
            a[mid] = t
            lo = lo + 1
            mid = mid + 1
        elif a[mid] == 0:
            mid = mid + 1
        else:
            t = a[mid]
            a[mid] = a[hi]
            a[hi] = t
            hi = hi - 1
    return 0
