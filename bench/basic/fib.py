# pre: n >= 0
def fib(n):
    x = 0
    y = 1
    i = 0
    while i < n:
        t = x + y
        x = y
        y = t
        i = i + 1
    return x
