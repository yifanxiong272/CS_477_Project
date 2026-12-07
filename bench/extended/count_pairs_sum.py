# array: a[n]
def count_pairs_sum(a, n, t):
    c = 0
    i = 0
    while i < n:
        j = i + 1
        while j < n:
            if a[i] + a[j] == t:
                c = c + 1
            j = j + 1
        i = i + 1
    return c
