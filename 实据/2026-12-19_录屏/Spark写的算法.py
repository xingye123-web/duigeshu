def count(rows, params):
    min_steps = params["min_steps"]
    gap = params["gap"]
    walking = 0
    seg_sum = 0
    rest = 0
    total = 0
    for row in rows:
        if row["steps"] >= min_steps:
            walking = walking + 1
            seg_sum = seg_sum + row["steps"]
            rest = 0
        else:
            rest = rest + 1
            if rest > gap:
                if walking >= 2:
                    total = total + seg_sum
                walking = 0
                seg_sum = 0
                rest = 0
    if walking >= 2:
        total = total + seg_sum
    return total
