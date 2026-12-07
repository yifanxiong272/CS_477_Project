# array: a[n]
def insertion_sort(a, n):
    i = 1
    while i < n:
        x = a[i]
        j = i - 1
        while j >= 0 and a[j] > x:
            a[j + 1] = a[j]
            j = j - 1
        a[j + 1] = x
        i = i + 1
    return 0
