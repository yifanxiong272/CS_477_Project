# pre: n >= 0
# array: a[n]
def index_of(a, n, k):
    i = 0
    while i < n:
        if a[i] == k:
            return i
        i = i + 1
    return -1
