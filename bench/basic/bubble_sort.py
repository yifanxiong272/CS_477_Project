# array: a[n]
def bubble_sort(a, n):
    i = 0
    while i < n:
        j = 0
        while j + 1 < n - i:
            if a[j] > a[j + 1]:
                t = a[j]
                a[j] = a[j + 1]
                a[j + 1] = t
            j = j + 1
        i = i + 1
    return 0
