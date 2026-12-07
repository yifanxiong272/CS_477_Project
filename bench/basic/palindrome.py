# pre: n >= 0
# array: a[n]
def palindrome(a, n):
    i = 0
    j = n - 1
    while i < j:
        if a[i] != a[j]:
            return 0
        i = i + 1
        j = j - 1
    return 1
