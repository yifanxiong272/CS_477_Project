def mid3(x, y, z):
    if x <= y:
        if y <= z:
            return y
        if x <= z:
            return z
        return x
    if x <= z:
        return x
    if y <= z:
        return z
    return y
