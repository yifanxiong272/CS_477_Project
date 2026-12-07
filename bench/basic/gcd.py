# pre: p >= 0 and q >= 0
def gcd(p, q):
    while q != 0:
        t = p % q
        p = q
        q = t
    return p
