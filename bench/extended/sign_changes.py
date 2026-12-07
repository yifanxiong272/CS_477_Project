# array: a[n]
def sign_changes(a, n):
    c = 0
    i = 1
    while i < n:
        if a[i - 1] < 0 and a[i] >= 0 or a[i - 1] >= 0 and a[i] < 0:
            c = c + 1
        i = i + 1
    return c
