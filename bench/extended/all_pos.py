# array: a[n]
def all_pos(a, n):
    i = 0
    while i < n:
        if a[i] <= 0:
            return 0
        i = i + 1
    return 1
