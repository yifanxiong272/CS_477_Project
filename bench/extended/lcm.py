# pre: a >= 1 and b >= 1
def lcm(a, b):
    m = a
    while m % b != 0:
        m = m + a
    return m
