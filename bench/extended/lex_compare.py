# array: a[n], b[n]
def lex_compare(a, b, n):
    i = 0
    while i < n:
        if a[i] < b[i]:
            return -1
        if a[i] > b[i]:
            return 1
        i = i + 1
    return 0
