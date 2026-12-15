# Repair objective

Slots are integers. Slot 0 is 9:00 a.m. and each slot is 15 minutes. Every constraint and cost uses those integers.

Unlocked sessions are the ones whose published start is at or after the planning cutoff. Earlier sessions are locked: their room and interval stay exactly as published, including when a closure overlaps them. That overlap is an operator decision, not a move.

The solver rebuilds the model once per stage. Each stage pins the previous value with an equality.

1. Maximize the number of unlocked sessions that receive a room and start.
2. Minimize how many unlocked sessions differ from their published room and start. An unplaced session counts as a change. A locked session does not.
3. Minimize the sum of absolute start-slot shifts over placed sessions. Unplaced sessions add nothing here.
4. Minimize how many placed sessions use a different room than the one that was published.
5. Stability only, and only after 1–4 are fixed: minimize the sum of `room_index * 100 + start_slot` over placed sessions so one optimum is chosen.

If a stage is optimal, the next stage pins that value. If a stage is only feasible, the next stage still pins the incumbent so later objectives cannot make an earlier one worse, and the repair is not claimed as a proven optimum. Infeasible and unknown are reported as those statuses. There is no weighted blend.

Runtime is capped per stage (`time_limit_seconds`, default 2). `random_seed` is the scenario seed. `num_search_workers` is 1.

Hard constraints, for unlocked sessions: the room exists, capacity and required features are met, the interval lies inside the day and inside every speaker's availability, the interval does not overlap the room closure, and neither the room nor a speaker is double-booked. Locked sessions keep their published intervals and are obstacles for everyone else.

# Northline packing note

Field Notes is published in Main Hall at 4:00 p.m., and Live Editorial Desk is published immediately before it, at 3:30–4:00 p.m. A 90-minute desk from 3:30 to 5:00 would overlap Field Notes in the same room, so the published schedule would already be illegal before the closure. The desk is 30 minutes so the grid is valid, the desk still has one legal repair seat (Lecture B at 3:30 p.m.), and Atlas still returns to Main Hall at 5:00 p.m.

Lecture B has whiteboards and power in addition to slides and recording. Hands-on Index Surgery is published there, and that assignment has to be legal. The Workshop Loft is the only other room with both whiteboards and power, and the locked Binding Lab occupies it through the surgery.
