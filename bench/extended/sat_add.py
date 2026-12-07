def sat_add(x, y):
    r = x + y
    if r > 1000:
        return 1000
    if r < -1000:
        return -1000
    return r
