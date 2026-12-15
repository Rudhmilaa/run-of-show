# Run of Show

[Open the live demo](https://rudhmilaa-run-of-show.onrender.com/)

Close Main Hall to run a fresh CP-SAT repair. Compare the schedules, publish a version and test a stale publish. Your changes stay in a temporary SQLite database scoped to your session.

The server may take a moment to wake up. The [original GitHub Pages link](https://rudhmilaa.github.io/run-of-show/) redirects here.

A conference organizer already published the day. A room closes. This app repairs the schedule in place, shows the original and the repair side by side, and publishes the repair only when someone asks.

No account and no upload. Open the app and run the seeded Northline Forum.

## Start

Python 3.11 and Node are required.

```bash
./scripts/dev.sh
```

The script creates `.venv`, installs the API dependencies, installs the frontend, and starts both processes. The schedule is at [http://127.0.0.1:5173](http://127.0.0.1:5173). The API is at [http://127.0.0.1:8000](http://127.0.0.1:8000).

## Benchmark

```bash
./scripts/benchmark.sh
```

That is `python -m app.benchmark` from `backend/`, using the project virtualenv. It prints the seed, the closure, hard-constraint violations from an independent checker, unplaced sessions, changed assignments, and elapsed time for CP-SAT and for a greedy first-fit packer. The same numbers are written to `backend/benchmarks/last_result.json`.

Tests:

```bash
cd backend && ../.venv/bin/pytest
```

## What the repair optimizes

Slots are integers. Slot 0 is 9:00 a.m. and a slot is 15 minutes. The CP-SAT model is solved five times. Each solve pins the previous result with an equality, so a later goal cannot make an earlier one worse.

1. Place as many unlocked sessions as possible.
2. Change as few published assignments as possible. Leaving a session unplaced counts as a change.
3. Minimize the total absolute shift in start slot.
4. Keep the published room when that does not cost a placement, a change, or a minute.
5. A deterministic room-and-start key, only after those four are fixed, so the result does not flicker.

A repair is a proven optimum only when every stage returns optimal. A stage that stops at a feasible incumbent is pinned anyway and reported as a feasible repair, not an optimum. Infeasible and unknown stay those words. There is no weighted blend. Each stage has its own time limit (2 seconds from the app, 5 in tests). Search uses one worker and the scenario seed.

Sessions that started before the 1:00 p.m. cutoff keep their room and their interval. If the closure overlaps one of those sessions, it stays and the response names it as an operator decision.

## The tradeoff

Live Editorial Desk can sit in only one legal place once the closure, the speaker window, and room features are applied: Lecture B at 3:30 p.m. Atlas Migration Stories would start sooner, at 4:00 p.m. in Main Hall, but Field Notes is still published there. Moving Field Notes would change an extra assignment, and fewer changes outrank a shorter delay. The repair leaves Atlas in Main Hall and starts it at 5:00 p.m.

The greedy packer takes Lecture B at 3:30 p.m. for Atlas, because that is the first seat that fits, and then cannot place the desk.

Checked alternatives are labeled only from those checks: chosen assignment, constraint violation, or candidate considered.

## Rehearse the demo

Close Main Hall in Northline Forum. Inspect Live Editorial Desk, Atlas Migration Stories and Sponsor Showcase in the change list. Publish the repair, then choose **Test stale publish**. The server rejects the old preview and keeps v2 published. Switch to **Not enough seats** and close Hall. Town Hall should be unplaced. Reset the demo to restore the selected scenario.

## Live server

Build with `docker build -t run-of-show .` and run `docker run --rm -p 10000:10000 run-of-show`. Open http://localhost:10000/ and check /api/health. The same container serves the UI and FastAPI. Each repair runs CP-SAT on demand. A browser session uses a private temporary SQLite database, reclaimed after 30 idle minutes on a subsequent request. Restarting the single instance clears demo state. The Render blueprint uses the Dockerfile and the free instance plan.
