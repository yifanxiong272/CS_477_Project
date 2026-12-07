# array: a[n]
def sum_arr(a, n):
    s = 0
    i = 0
    while i < n:
        s = s + a[i]
        i = i + 1
    return s
