# array: a[n]
def has_duplicate(a, n):
    i = 0
    while i < n:
        j = i + 1
        while j < n:
            if a[i] == a[j]:
                return 1
            j = j + 1
        i = i + 1
    return 0
