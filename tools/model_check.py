from collections import deque

USERS = (0, 1, 2)


# (status, capacity, active, reserved, FIFO waiting)
def promote(s):
    status, cap, active, reserved, queue = s
    n = min(len(queue), cap - len(active) - len(reserved)) if status == "open" else 0
    return status, cap, active, reserved.union(queue[:n]), queue[n:]


def successors(s):
    status, cap, active, reserved, queue = s
    for u in USERS:
        if status == "open" and u not in active:
            if u in reserved or len(active) + len(reserved) < cap:
                yield (
                    "acquire",
                    (status, cap, active | {u}, reserved - {u}, tuple(x for x in queue if x != u)),
                )
            elif u not in reserved and u not in queue:
                yield "wait", (status, cap, active, reserved, queue + (u,))
        if u in active:
            yield "release/expire", promote((status, cap, active - {u}, reserved, queue))
        if u in reserved or u in queue:
            yield (
                "cancel/lapse",
                promote((status, cap, active, reserved - {u}, tuple(x for x in queue if x != u))),
            )
    for c in (1, 2):
        if c >= len(active) + len(reserved):
            yield "capacity", promote((status, c, active, reserved, queue))
    if status == "open":
        yield "pause", ("paused", cap, frozenset(), frozenset(), ())
        yield "license-expire", ("expired", cap, frozenset(), frozenset(), ())
    if status == "paused":
        yield "resume", ("open", cap, active, reserved, queue)
    if status in ("pending", "expired"):
        yield "activate/update", ("open", cap, active, reserved, queue)


def safe(s):
    status, cap, a, r, q = s
    return (
        len(a) + len(r) <= cap
        and not a & r
        and not (a | r) & set(q)
        and len(set(q)) == len(q)
        and (status == "open" or not (a or r or q))
        and (not q or len(a) + len(r) == cap)
    )


initial = ("pending", 1, frozenset(), frozenset(), ())
seen = {initial}
pending = deque([initial])
edges = 0
while pending:
    state = pending.popleft()
    assert safe(state), state
    for action, next_state in successors(state):
        assert safe(next_state), (state, action, next_state)
        edges += 1
        if next_state not in seen:
            seen.add(next_state)
            pending.append(next_state)
print("states", len(seen), "transitions", edges, "violations 0")
