# array: a[n]
# sorted: a
def two_sum_sorted(a, n, t):
    i = 0
    j = n - 1
    while i < j:
        s = a[i] + a[j]
        if s == t:
            return 1
        if s < t:
            i = i + 1
        else:
            j = j - 1
    return 0
