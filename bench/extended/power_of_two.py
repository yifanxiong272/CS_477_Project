# pre: n >= 1
def power_of_two(n):
    while n % 2 == 0:
        n = n // 2
    if n == 1:
        return 1
    return 0
