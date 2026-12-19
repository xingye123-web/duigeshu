def count(rows, params):
    min_steps = params["min_steps"]
    gap = params["gap"]
    total = 0
    in_segment = False
    segment_steps = 0
    active_count = 0
    last_active_index = -1
    for i in range(len(rows)):
        steps = rows[i]["steps"]
        if steps >= min_steps:
            if in_segment and (i - last_active_index - 1) <= gap:
                segment_steps += steps
                active_count += 1
                last_active_index = i
            else:
                if in_segment and active_count >= 2:
                    total += segment_steps
                in_segment = True
                segment_steps = steps
                active_count = 1
                last_active_index = i
    if in_segment and active_count >= 2:
        total += segment_steps
    return total
