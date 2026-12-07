# pre: n >= 1
def is_perfect(n):
    s = 0
    d = 1
    while d * 2 <= n:
        if n % d == 0:
            s = s + d
        d = d + 1
    if s == n:
        return 1
    return 0
