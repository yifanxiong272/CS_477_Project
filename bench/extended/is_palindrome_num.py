# pre: n >= 0
def is_palindrome_num(n):
    m = n
    r = 0
    while m > 0:
        r = r * 10 + m % 10
        m = m // 10
    if r == n:
        return 1
    return 0
