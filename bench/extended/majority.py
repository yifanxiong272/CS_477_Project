# array: a[n]
def majority(a, n):
    cand = 0
    cnt = 0
    i = 0
    while i < n:
        if cnt == 0:
            cand = a[i]
            cnt = 1
        elif a[i] == cand:
            cnt = cnt + 1
        else:
            cnt = cnt - 1
        i = i + 1
    return cand
