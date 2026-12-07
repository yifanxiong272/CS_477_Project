# array: a[n]
def selection_sort(a, n):
    i = 0
    while i < n:
        k = i
        j = i + 1
        while j < n:
            if a[j] < a[k]:
                k = j
            j = j + 1
        t = a[i]
        a[i] = a[k]
        a[k] = t
        i = i + 1
    return 0
