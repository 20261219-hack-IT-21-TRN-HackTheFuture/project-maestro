"""Night shift: 100 robots, one human. Seeded discrete-event simulation (not 3D physics) used for statistics.
Compares how often each policy wakes the supervisor, and checks every real hazard against ground truth."""
import numpy as np

ROBOTS, AISLES = 100, 12
RATE = dict(person=40.0, spill=1.2, glitch=0.8, hazard=0.8)  # mean events per night (Poisson)
P_DETECT, P_RESTART_FAILS = 0.95, 0.1
HAZARD_KINDS = ["hanging cable", "blocked fire door", "fallen box"]


def _loc(rng):
    return f"A{rng.integers(1, AISLES + 1)}-{rng.integers(1, 31):02d}"


def one_night(rng):
    robots_handled, needs_you, handled_items, needs_items = set(), set(), [], []
    sightings_all = sightings_hazard = alerts = 0
    real = detected = 0
    n_person = rng.poisson(RATE["person"])
    sightings_all += n_person  # naive: every person in the way wakes the human; Maestro: yield and reroute
    for _ in range(rng.poisson(RATE["spill"])):
        r, loc = int(rng.integers(ROBOTS)), _loc(rng)
        k = 1 + rng.poisson(1.5)
        sightings_all += k
        sightings_hazard += k
        robots_handled.add(r)
        handled_items.append(f"robot {r:03d} rerouted around a spill at {loc}")
    for _ in range(rng.poisson(RATE["glitch"])):
        r = int(rng.integers(ROBOTS))
        sightings_all += 1
        sightings_hazard += 1
        if rng.random() < P_RESTART_FAILS:
            needs_you.add(r)
            alerts += 1
            needs_items.append(f"robot {r:03d} sensor failed after restart · swap the unit")
        else:
            robots_handled.add(r)
            handled_items.append(f"robot {r:03d} restarted its LiDAR and finished")
    new_hazards = []
    for _ in range(rng.poisson(RATE["hazard"])):
        real += 1
        kind, loc = HAZARD_KINDS[rng.integers(len(HAZARD_KINDS))], _loc(rng)
        passes = 1 + rng.poisson(6)  # robots pass the same spot many times a night
        seen = int(np.sum(rng.random(passes) < P_DETECT))
        sightings_all += seen
        sightings_hazard += seen
        if seen:
            detected += 1
            alerts += 1  # Maestro: all sightings of one hazard -> one alert
            r = int(rng.integers(ROBOTS))
            needs_you.add(r)
            needs_items.append(f"{kind} at {loc} · seen {seen}× · blocks robot {r:03d}")
            new_hazards.append(f"+ {kind} at {loc}")
    moved = [f"pallet moved {_loc(rng)} → {_loc(rng)}" for _ in range(rng.poisson(2))]
    robots_handled -= needs_you
    done = ROBOTS - len(robots_handled) - len(needs_you)
    return dict(done=done, handled=len(robots_handled), needs_you=len(needs_you), alerts=alerts,
                naive_all=sightings_all, naive_hazards=sightings_hazard, persons=n_person, real=real,
                detected=detected, handled_items=handled_items, needs_items=needs_items,
                changed=new_hazards + moved)


def run(nights=200, seed=42, live_items=()):
    """live_items: unresolved hazards from the live 3D session, added to tonight's brief."""
    rng = np.random.default_rng(seed)
    res = [one_night(rng) for _ in range(nights)]
    col = lambda k: np.array([r[k] for r in res], float)
    m, nh, na = col("alerts"), col("naive_hazards"), col("naive_all")
    real, det = int(col("real").sum()), int(col("detected").sum())
    tonight = dict(res[-1])
    if live_items:
        tonight["needs_you"] += len(live_items)
        tonight["done"] -= len(live_items)
        tonight["needs_items"] = list(live_items) + tonight["needs_items"]
        tonight["changed"] = ["+ hanging cable across A4-18 at 2.6 m (live session)"] + tonight["changed"]
    return {
        "nights": nights, "robots": ROBOTS, "seed": seed,
        "tonight": {"brief": f"{tonight['done']} done · {tonight['handled']} handled · {tonight['needs_you']} needs you",
                    "done": tonight["done"], "handled": tonight["handled"], "needs_you": tonight["needs_you"],
                    "needs_you_items": tonight["needs_items"], "handled_items": tonight["handled_items"],
                    "changed_since_yesterday": tonight["changed"] or ["no layout changes"],
                    "people_yielded_to": tonight["persons"]},
        "interruptions_per_shift": {
            "naive_every_sighting": round(na.mean(), 1),
            "naive_hazards_no_grouping": round(nh.mean(), 1),
            "maestro": round(m.mean(), 2), "maestro_p95": float(np.percentile(m, 95))},
        "reduction_vs_naive_pct": round(100 * (1 - m.mean() / na.mean()), 1),
        "hazards": {"real": real, "alerted": det, "missed_never_sensed": real - det,
                    "missed_by_grouping": 0,
                    "note": "a miss = a real hazard no robot sensed; naive policies miss the same ones"},
    }


if __name__ == "__main__":
    import json
    print(json.dumps(run(), indent=2, ensure_ascii=False))
