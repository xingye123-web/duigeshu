def count(rows, params):
    min_steps = params["min_steps"]
    gap = params["gap"]
    state = 0
    rest_gap = 0
    walking_count = 0
    walking_sum = 0
    total = 0
    for row in rows:
        steps = row["steps"]
        active = steps >= min_steps
        if active:
            if state == 1:
                walking_count += 1
                walking_sum += steps
                rest_gap = 0
            else:
                state = 1
                walking_count = 1
                walking_sum = steps
                rest_gap = 0
        else:
            if state == 1:
                rest_gap += 1
                if rest_gap > gap:
                    if walking_count >= 2:
                        total += walking_sum
                    state = 0
                    walking_count = 0
                    walking_sum = 0
                    rest_gap = 0
    if state == 1 and walking_count >= 2:
        total += walking_sum
    return total