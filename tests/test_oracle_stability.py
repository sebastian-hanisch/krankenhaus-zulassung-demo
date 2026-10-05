"""Unabhängiges Orakel: Stabilität nach Definition (eigene Schleife, nicht hr_oracle/hr_admission), alle stabilen Zulassungen durch Aufzählen aller
kapazitätsverträglichen Zuordnungen (eigener Generator), bewerberoptimal / klinikoptimal (Rangvektoren je Klinik), Landklinikensatz (gleiche zugelassene
Bewerber, gleiche Belegung je Klinik, unterbelegte Kliniken mit derselben Menge) und zwei eigene, anders geschriebene Deferred-Acceptance-Läufe
(bewerberseitig mit Zufallsreihenfolge, klinikseitig ohne Klone) auf zufälligen Instanzen mit n <= 6, m <= 3, Kapazität 0 bis 3."""

import random

from hr_admission import certificate, run


def _blocking(pr, ph, cap, matching):
    asg, held = dict(matching), {j: [] for j in range(len(ph))}
    for i, j in matching:
        held[j].append(i)
    out = set()
    for i in range(len(pr)):
        for j in pr[i]:
            if asg.get(i) == j or i not in ph[j]:
                continue
            if i in asg and pr[i].index(j) > pr[i].index(asg[i]):
                continue
            if len(held[j]) < cap[j] or any(ph[j].index(i) < ph[j].index(x) for x in held[j]):
                out.add((i, j))
    return out


def _assignments(pr, ph, cap, i=0, fill=None):
    fill = fill or [0] * len(ph)
    if i == len(pr):
        yield []
        return
    yield from _assignments(pr, ph, cap, i + 1, fill)
    for j in pr[i]:
        if i in ph[j] and fill[j] < cap[j]:
            f2 = list(fill)
            f2[j] += 1
            for rest in _assignments(pr, ph, cap, i + 1, f2):
                yield [(i, j)] + rest


def _own_resident_da(pr, ph, cap, rng):
    nxt, held, free = [0] * len(pr), {j: [] for j in range(len(ph))}, list(range(len(pr)))
    while free:
        r = free.pop(rng.randrange(len(free)))
        while nxt[r] < len(pr[r]):
            j = pr[r][nxt[r]]
            nxt[r] += 1
            if cap[j] == 0:
                continue
            held[j].append(r)
            if len(held[j]) > cap[j]:
                worst = max(held[j], key=lambda x: ph[j].index(x))
                held[j].remove(worst)
                if worst == r:
                    continue
                free.append(worst)
            break
    return tuple(sorted((r, j) for j in held for r in held[j]))


def _own_hospital_da(pr, ph, cap, rng):
    nxt, asg, cnt, queue = [0] * len(ph), {}, [0] * len(ph), list(range(len(ph)))
    while queue:
        j = queue.pop(rng.randrange(len(queue)))
        while cnt[j] < cap[j] and nxt[j] < len(ph[j]):
            r = ph[j][nxt[j]]
            nxt[j] += 1
            if r not in asg:
                asg[r] = j
                cnt[j] += 1
            elif pr[r].index(j) < pr[r].index(asg[r]):
                old, asg[r] = asg[r], j
                cnt[j] += 1
                cnt[old] -= 1
                if old not in queue:
                    queue.append(old)
    return tuple(sorted(asg.items()))


def _instance(rng):
    n, m = rng.randint(1, 6), rng.randint(1, 3)
    p = rng.choice([0.5, 1.0])
    edges = [(i, j) for i in range(n) for j in range(m) if rng.random() < p]
    pr = [[j for a, j in edges if a == i] for i in range(n)]
    ph = [[i for i, b in edges if b == j] for j in range(m)]
    for lst in pr + ph:
        rng.shuffle(lst)
    return pr, ph, tuple(rng.randint(0, 3) for _ in range(m))


def test_admissions_against_brute_force_by_definition():
    rng = random.Random(20261004)
    multi = 0
    for _ in range(250):
        pr, ph, cap = _instance(rng)
        n, m = len(pr), len(ph)
        stable = {tuple(sorted(mm)) for mm in _assignments(pr, ph, cap) if not _blocking(pr, ph, cap, mm)}
        assert stable
        multi += len(stable) > 1
        by_r, by_h = run(pr, ph, cap, "R", record=False), run(pr, ph, cap, "H", record=False)
        assert tuple(by_r.pairs) in stable and tuple(by_h.pairs) in stable
        assert tuple(by_r.pairs) == _own_resident_da(pr, ph, cap, rng) and tuple(by_h.pairs) == _own_hospital_da(pr, ph, cap, rng)
        rank = lambda i, j: pr[i].index(j) if j is not None else 10 ** 6
        for i in range(n):
            partners = [rank(i, dict(mm).get(i)) for mm in stable]
            assert rank(i, dict(by_r.pairs).get(i)) == min(partners) and rank(i, dict(by_h.pairs).get(i)) == max(partners)
        for j in range(m):
            hosp = sorted(ph[j].index(i) for i, h in by_h.pairs if h == j)
            for mm in stable:
                other = sorted(ph[j].index(i) for i, h in mm if h == j)
                assert len(other) == len(hosp) and all(a <= b for a, b in zip(hosp, other))        # klinikoptimal; Landklinikensatz: gleiche Belegung
            if len(hosp) < cap[j]:
                assert len({frozenset(i for i, h in mm if h == j) for mm in stable}) == 1          # unterbelegte Klinik: immer dieselben Bewerber
        assert len({frozenset(i for i, _ in mm) for mm in stable}) == 1                              # dieselben Bewerber werden zugelassen
        assert certificate(pr, ph, by_r.pairs, cap, n, m, hospital_optimal_pairs=by_h.pairs)["all_ok"]
        mm = rng.choice(list(_assignments(pr, ph, cap)))
        assert certificate(pr, ph, tuple(sorted(mm)), cap, n, m)["s2_no_blocking"] == (not _blocking(pr, ph, cap, mm))
    assert multi >= 5                                                                                # das Orakel ist nicht leer
