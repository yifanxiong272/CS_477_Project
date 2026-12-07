# pre: n >= 0
def factorial(n):
    r = 1
    i = 2
    while i <= n:
        r = r * i
        i = i + 1
    return r
