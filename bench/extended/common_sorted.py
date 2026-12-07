# array: a[n], b[m]
# sorted: a, b
def common_sorted(a, n, b, m):
    i = 0
    j = 0
    c = 0
    while i < n and j < m:
        if a[i] == b[j]:
            c = c + 1
            i = i + 1
            j = j + 1
        elif a[i] < b[j]:
            i = i + 1
        else:
            j = j + 1
    return c
