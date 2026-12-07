# pre: n >= 2
# array: a[n]
def second_max(a, n):
    m1 = a[0]
    m2 = a[1]
    if m2 > m1:
        t = m1
        m1 = m2
        m2 = t
    i = 2
    while i < n:
        if a[i] > m1:
            m2 = m1
            m1 = a[i]
        elif a[i] > m2:
            m2 = a[i]
        i = i + 1
    return m2
