def count(rows, params):
    min_steps = params["min_steps"]
    gap = params["gap"]
    total = 0
    in_seg = 0
    rest_count = 0
    seg_walk_count = 0
    seg_steps = 0
    n = len(rows)
    for i in range(n):
        steps = rows[i]["steps"]
        if steps >= min_steps:
            if in_seg == 0:
                in_seg = 1
                rest_count = 0
                seg_walk_count = 1
                seg_steps = steps
            else:
                seg_walk_count += 1
                seg_steps += steps
                rest_count = 0
        else:
            if in_seg == 1:
                rest_count += 1
                if rest_count > gap:
                    if seg_walk_count >= 2:
                        total += seg_steps
                    in_seg = 0
                    rest_count = 0
                    seg_walk_count = 0
                    seg_steps = 0
    if in_seg == 1 and seg_walk_count >= 2:
        total += seg_steps
    return total