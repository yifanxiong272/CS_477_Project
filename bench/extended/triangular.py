# pre: n >= 0
def triangular(n):
    s = 0
    i = 0
    while i < n:
        i = i + 1
        s = s + i
    return s
