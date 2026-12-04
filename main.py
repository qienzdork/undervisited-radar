"""Undervisited Radar: rank the Roblox games under 25k visits most likely to
pass 100k visits within the next 30 days.

Method (calibrated on the 12 public practice snapshots):
  * For each game, fit a log-linear trend to its 14 daily visit counts, with
    iterative removal of positive outliers (one-day spikes that fade).
  * The fitted level at the snapshot and the fitted daily growth rate (capped
    at 10%/day) project the next 30 days geometrically; a quality multiplier
    from the favorites share and the average session length nudges the
    projection up or down (staying power).
  * Rank eligible games by projected-30-day-visits / visits-still-needed.
    Only games whose projection is at least 1.3x the need are listed.
  * A snapshot-wide "climate" gate (median and 90th percentile of all games'
    growth rates) detects the nothing-broke-out weeks and answers [] there.

Deterministic, no network, stdlib only. Reads /input/<id>.in, writes
/output/<id>.out. Never deletes /output.
"""

import json
import math
import os
import statistics

INPUT_DIR = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
OUTPUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"

ELIGIBLE_MAX = 25000
BREAKOUT_TARGET = 100000
HORIZON_DAYS = 30

R_CAP = 0.10          # max daily growth rate used in the projection
R_FLOOR = -0.05       # min daily growth rate used in the projection
QUALITY_W = 0.4       # weight of the favorites/session quality multiplier
PICK_MIN_RATIO = 1.3  # list only games projected >= 1.3x the visits needed
TOP_MIN_RATIO = 1.0   # list nothing at all unless the best game clears this
MAX_PICKS = 10

# Climate gate: a week where nothing broke out is slower and weaker still.
CLIMATE_MED_R = -0.015
CLIMATE_P90_R = 0.045

SPIKE_LOG_RESID = 0.7  # drop points this far above the fitted log-trend


def _ols(pts):
    """Least-squares line through (t, log visits); returns (slope, intercept)."""
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    den = sum((p[0] - mx) ** 2 for p in pts)
    if den == 0:
        return 0.0, my
    slope = sum((p[0] - mx) * (p[1] - my) for p in pts) / den
    return slope, my - slope * mx


def game_features(game):
    """Robust trend fit for one game. Returns (growth_rate, level, need)."""
    dv = game.get("daily_visits") or []
    n = len(dv)
    age = game.get("days_since_release") or n
    start = max(0, n - age)
    pts = [(t, math.log(dv[t])) for t in range(start, n) if dv[t] > 0]
    # Iteratively drop one-day spikes (points far above the fitted trend).
    for _ in range(3):
        if len(pts) < 4:
            break
        r, b = _ols(pts)
        kept = [p for p in pts if p[1] - (r * p[0] + b) <= SPIKE_LOG_RESID]
        if len(kept) == len(pts) or len(kept) < 3:
            break
        pts = kept
    if len(pts) >= 2:
        r, b = _ols(pts)
        level = math.exp(r * (n - 1) + b)
    elif pts:
        r, level = 0.0, float(dv[pts[0][0]])
    else:
        r, level = 0.0, 0.0
    visits = game.get("visits") or 0
    return r, level, BREAKOUT_TARGET - visits


def quality_multiplier(game):
    """Staying-power nudge from favorites share and session length."""
    visits = game.get("visits") or 0
    fav_share = (game.get("favorites") or 0) / visits if visits > 0 else 0.0
    fav_part = min(fav_share, 0.15) / 0.15
    sess_part = min(game.get("avg_session_min") or 0.0, 30.0) / 30.0
    return 1.0 + QUALITY_W * ((fav_part + sess_part) / 2.0 - 0.5)


def projected_visits(r, level, quality):
    """Geometric 30-day projection from the fitted level and growth rate."""
    r = min(max(r, R_FLOOR), R_CAP)
    total = 0.0
    daily = level
    for _ in range(HORIZON_DAYS):
        daily *= 1.0 + r
        total += daily
    return total * quality

def rank_snapshot(snapshot):
    """Return the ranked list of game ids (at most 10), or [] for a dead week."""
    games = snapshot.get("games") or []

    # Snapshot climate: growth rates across ALL games, established ones too.
    all_rates = [game_features(g)[0] for g in games]
    climate_dead = False
    if all_rates:
        ordered = sorted(all_rates)
        med = statistics.median(all_rates)
        p90 = ordered[int(0.90 * len(ordered))]
        climate_dead = med < CLIMATE_MED_R and p90 < CLIMATE_P90_R

    scored = []
    for game in games:
        visits = game.get("visits") or 0
        if visits >= ELIGIBLE_MAX:
            continue
        r, level, need = game_features(game)
        if level <= 0 or need <= 0:
            continue
        proj = projected_visits(r, level, quality_multiplier(game))
        scored.append((proj / need, game["id"]))
    scored.sort(key=lambda s: (-s[0], s[1]))

    if not scored or scored[0][0] < TOP_MIN_RATIO or climate_dead:
        return []
    return [gid for score, gid in scored if score >= PICK_MIN_RATIO][:MAX_PICKS]


def main():
    inputs = sorted(
        f for f in os.listdir(INPUT_DIR) if f.endswith(".in")
    ) if os.path.isdir(INPUT_DIR) else []
    ranked = []
    case_id = None
    if inputs:
        case_id = inputs[0][:-3]  # strip ".in"
        try:
            with open(os.path.join(INPUT_DIR, inputs[0]), "r", encoding="utf-8") as fh:
                snapshot = json.load(fh)
            ranked = rank_snapshot(snapshot)
        except Exception:
            ranked = []
    if case_id is not None:
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        out_path = os.path.join(OUTPUT_DIR, case_id + ".out")
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump({"ranked": ranked}, fh)
            fh.write("\n")


if __name__ == "__main__":
    main()
