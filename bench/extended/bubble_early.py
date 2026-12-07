# array: a[n]
def bubble_early(a, n):
    i = 0
    swapped = 1
    while i < n and swapped == 1:
        swapped = 0
        j = 0
        while j + 1 < n - i:
            if a[j] > a[j + 1]:
                t = a[j]
                a[j] = a[j + 1]
                a[j + 1] = t
                swapped = 1
            j = j + 1
        i = i + 1
    return 0
