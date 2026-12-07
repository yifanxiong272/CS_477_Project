# pre: n >= 1
# array: a[n]
def longest_run(a, n):
    best = 1
    cur = 1
    i = 1
    while i < n:
        if a[i] == a[i - 1]:
            cur = cur + 1
        else:
            cur = 1
        if cur > best:
            best = cur
        i = i + 1
    return best
