"""Eigenschaftstests (metamorph) für Deferred Acceptance mit Kapazitäten (ORACLE-PLAYBOOK §5.2, Verfahrenstyp Matching/Mechanismus).
Die vorhandenen Tests prüfen gegen Brute Force (n <= 7), Landklinikensatz (n = 6) und Manipulation; hier gelten Aussagen, die ohne
Kenntnis der richtigen Zulassung folgen müssen, auch auf größeren Instanzen (n bis 30), die kein Brute Force mehr schafft:

1. Umnummerieren der Bewerber und Kliniken (Listen und Kapazitäten mitgeführt) permutiert die Zulassung nur; beide Vorschlagsrichtungen.
   Das ist zugleich die Unabhängigkeit von der Bewerbungsreihenfolge: die bewerber- bzw. klinikoptimale stabile Zulassung ist eindeutig
   (Gale & Shapley 1962).
2. Gültigkeit, Stabilität (keine blockierende Paarung), Kapazität, gegenseitige Zulässigkeit und Maximalität auf größeren Instanzen,
   mit einer eigenen, vom Zertifikat und vom Orakel unabhängigen Prüfung.
3. Optimalitätsband: jeder Bewerber steht bei bewerberseitigem Vorschlagen weakly besser als bei klinikseitigem; jede Klinik hält bei
   klinikseitigem Vorschlagen elementweise (sortierte Ränge) weakly bessere Bewerber, bei gleicher Füllzahl.
4. Landklinikensatz in voller Form: gleiche Füllzahl, gleiche Menge unversorgter Bewerber, nicht volle Kliniken halten dieselben Bewerber.
5. Mehr Kapazität einer Klinik stellt bei bewerberseitigem Vorschlagen keinen Bewerber schlechter (vergleichende Statik, Crawford 1991 /
   Gale-Sotomayor) und senkt keine Füllzahl.
6. Ein zusätzlicher Bewerber stellt keinen anderen Bewerber besser (Populationsmonotonie der bewerberoptimalen Zulassung).
7. Gemeinsame Rangfolge (Modell `dist`: beide Seiten ordnen nach der Fahrzeit): die stabile Zulassung ist eindeutig und gleich der
   Greedy-Zulassung nach aufsteigender Fahrzeit; Skalieren oder Verschieben aller Fahrzeiten ändert die Listen und damit die Zulassung nicht.
8. Invarianten in jedem Schnappschuss des Ablaufs: Belegung <= Kapazität, kein Bewerber doppelt, gehaltene Mengen einer Klinik werden nur
   besser (bewerberseitig), das Angebot eines Bewerbers wird nur besser (klinikseitig), Bewerbungszähler steigt.
9. Randfälle: keine Bewerber, keine Kliniken, Kapazität 0, leere Listen, ein Bewerber, Kapazität über dem Bedarf.

Annahme: Listen sind strikt und gegenseitig (j in pr[i] <=> i in ph[j]), wie sie `hr_preferences` erzeugt.
"""

import random
from dataclasses import replace

import pytest

import hr_admission as A
import hr_preferences as P
import hr_scenario as S

BIG = 10 ** 6


# --- Hilfsfunktionen ----------------------------------------------------------------------------------------------------------


def rand_instance(rng, n, m, p, max_cap, min_cap=0):
    pr = [[] for _ in range(n)]
    ph = [[] for _ in range(m)]
    for i in range(n):
        for j in range(m):
            if rng.random() < p:
                pr[i].append(j)
                ph[j].append(i)
    for lst in pr + ph:
        rng.shuffle(lst)
    cap = [rng.randint(min_cap, max_cap) for _ in range(m)]
    return pr, ph, cap


def instances(seed, count, nmax=24, mmax=6, min_cap=0):
    rng = random.Random(seed)
    for _ in range(count):
        n, m = rng.randint(1, nmax), rng.randint(1, mmax)
        yield rand_instance(rng, n, m, rng.choice([0.3, 0.6, 1.0]), rng.choice([1, 2, 4]), min_cap) + (n, m)


def partner(pairs):
    return dict(pairs)


def rank_of(pr, pairs, i):
    return {x: k for k, x in enumerate(pr[i])}.get(partner(pairs).get(i), BIG)


def by_hospital(pairs, m):
    out = {j: [] for j in range(m)}
    for i, j in pairs:
        out[j].append(i)
    return out


def blocking_pairs(pr, ph, cap, pairs):
    """Eigene Definition: (i, j) blockiert, wenn i j lieber hat als sein Ergebnis und j einen freien Platz hat oder i dem Schlechtesten vorzieht."""
    n, m = len(pr), len(ph)
    mate = partner(pairs)
    held = by_hospital(pairs, m)
    rank_h = [{x: k for k, x in enumerate(lst)} for lst in ph]
    out = []
    for i in range(n):
        cur = {x: k for k, x in enumerate(pr[i])}.get(mate.get(i), BIG)
        for k, j in enumerate(pr[i]):
            if k >= cur or cap[j] == 0:
                continue
            if len(held[j]) < cap[j] or rank_h[j][i] < max(rank_h[j][x] for x in held[j]):
                out.append((i, j))
    return out


def relabel(pr, ph, cap, sigma, tau):
    """Bewerber i -> sigma[i], Klinik j -> tau[j]."""
    n, m = len(pr), len(ph)
    pr2, ph2, cap2 = [None] * n, [None] * m, [None] * m
    for i in range(n):
        pr2[sigma[i]] = [tau[j] for j in pr[i]]
    for j in range(m):
        ph2[tau[j]] = [sigma[i] for i in ph[j]]
        cap2[tau[j]] = cap[j]
    return pr2, ph2, cap2


def sorted_ranks(ph, j, members):
    rank = {x: k for k, x in enumerate(ph[j])}
    return sorted(rank[i] for i in members)


# --- 1. Umnummerieren ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("proposer", ["R", "H"])
def test_relabeling_only_permutes_the_admission(proposer):
    count = 0
    rng = random.Random(1)
    for pr, ph, cap, n, m in instances(101, 50):
        sigma, tau = list(range(n)), list(range(m))
        rng.shuffle(sigma)
        rng.shuffle(tau)
        base = A.run(pr, ph, cap, proposer=proposer, record=False)
        pr2, ph2, cap2 = relabel(pr, ph, cap, sigma, tau)
        moved = A.run(pr2, ph2, cap2, proposer=proposer, record=False)
        expected = tuple(sorted((sigma[i], tau[j]) for i, j in base.pairs))
        assert moved.pairs == expected
        assert all(moved.fill[tau[j]] == base.fill[j] for j in range(m))
        assert sorted(moved.unmatched) == sorted(sigma[i] for i in base.unmatched)
        count += 1
    assert count == 50


# --- 2. Gültigkeit, Stabilität, Maximalität auf größeren Instanzen ----------------------------------------------------------


@pytest.mark.parametrize("proposer", ["R", "H"])
def test_admission_is_valid_stable_and_maximal_on_larger_instances(proposer):
    for pr, ph, cap, n, m in instances(202, 50, nmax=30, mmax=7):
        res = A.run(pr, ph, cap, proposer=proposer, record=False)
        mates = [i for i, _ in res.pairs]
        assert len(mates) == len(set(mates))                                           # jeder Bewerber höchstens einmal
        for i, j in res.pairs:
            assert j in pr[i] and i in ph[j]                                            # gegenseitig zulässig
        held = by_hospital(res.pairs, m)
        assert all(len(held[j]) <= cap[j] for j in range(m))                           # Kapazität nie überschritten
        assert tuple(len(held[j]) for j in range(m)) == res.fill
        assert blocking_pairs(pr, ph, cap, res.pairs) == []                            # stabil
        # Maximalität: wer unversorgt ist, kennt keine Klinik mit freiem Platz
        for i in res.unmatched:
            assert all(len(held[j]) >= cap[j] for j in pr[i])
        assert sorted(mates + list(res.unmatched)) == list(range(n))


# --- 3. Optimalitätsband ------------------------------------------------------------------------------------------------------


def test_resident_proposing_is_best_for_residents_and_hospital_proposing_best_for_hospitals():
    strict = 0
    rng = random.Random(303)
    cases = []
    for _ in range(150):                         # dichte Listen und knappe Kapazität: dort gibt es mehrere stabile Zulassungen
        n, m = rng.randint(4, 22), rng.randint(2, 6)
        cases.append(rand_instance(rng, n, m, rng.choice([0.8, 1.0]), 4, 1) + (n, m))
    for pr, ph, cap, n, m in cases:
        r = A.run(pr, ph, cap, proposer="R", record=False)
        h = A.run(pr, ph, cap, proposer="H", record=False)
        for i in range(n):
            assert rank_of(pr, r.pairs, i) <= rank_of(pr, h.pairs, i)
        hr, hh = by_hospital(r.pairs, m), by_hospital(h.pairs, m)
        for j in range(m):
            assert len(hr[j]) == len(hh[j])                                            # Landklinikensatz: gleiche Füllzahl
            a, b = sorted_ranks(ph, j, hr[j]), sorted_ranks(ph, j, hh[j])
            assert all(y <= x for x, y in zip(a, b))                                   # klinikseitig elementweise weakly besser
        strict += r.pairs != h.pairs
    assert strict >= 5                                                                   # nicht trivial: die Extreme unterscheiden sich in etwa 10 % der Fälle


# --- 4. Landklinikensatz ------------------------------------------------------------------------------------------------------


def test_rural_hospitals_full_statement_on_larger_instances():
    for pr, ph, cap, n, m in instances(404, 50, nmax=24, mmax=6):
        r = A.run(pr, ph, cap, proposer="R", record=False)
        h = A.run(pr, ph, cap, proposer="H", record=False)
        assert r.fill == h.fill
        assert set(r.unmatched) == set(h.unmatched)                                    # dieselben Bewerber bleiben unversorgt
        hr, hh = by_hospital(r.pairs, m), by_hospital(h.pairs, m)
        for j in range(m):
            if r.fill[j] < cap[j]:
                assert set(hr[j]) == set(hh[j])                                        # nicht volle Klinik: genau dieselben Bewerber


# --- 5. Kapazitätsmonotonie ---------------------------------------------------------------------------------------------------


def test_more_capacity_never_hurts_a_resident_or_lowers_its_own_fill():
    checked = 0
    for pr, ph, cap, n, m in instances(505, 50, nmax=20, mmax=5):
        j = random.Random(n * 31 + m).randrange(m)
        cap2 = list(cap)
        cap2[j] += random.Random(n + m).randint(1, 2)
        a = A.run(pr, ph, cap, proposer="R", record=False)
        b = A.run(pr, ph, cap2, proposer="R", record=False)
        for i in range(n):
            assert rank_of(pr, b.pairs, i) <= rank_of(pr, a.pairs, i)
        assert b.fill[j] >= a.fill[j]                                                 # die größere Klinik füllt nie weniger (andere dürfen verlieren)
        assert len(b.pairs) >= len(a.pairs)
        checked += a.pairs != b.pairs
    assert checked >= 5


# --- 6. Populationsmonotonie ------------------------------------------------------------------------------------------------


def test_an_additional_resident_never_helps_the_others():
    changed = 0
    rng = random.Random(606)
    for pr, ph, cap, n, m in instances(606, 50, nmax=18, mmax=5, min_cap=1):
        acceptable = [j for j in range(m) if rng.random() < 0.7] or [0]
        new = list(acceptable)
        rng.shuffle(new)
        pr2 = [list(x) for x in pr] + [new]
        ph2 = [list(x) for x in ph]
        for j in acceptable:
            ph2[j].insert(rng.randint(0, len(ph2[j])), n)
        a = A.run(pr, ph, cap, proposer="R", record=False)
        b = A.run(pr2, ph2, cap, proposer="R", record=False)
        for i in range(n):
            assert rank_of(pr, b.pairs, i) >= rank_of(pr, a.pairs, i)
        changed += any(rank_of(pr, b.pairs, i) != rank_of(pr, a.pairs, i) for i in range(n))
    assert changed >= 3


# --- 7. Gemeinsame Rangfolge: Modell `dist` ----------------------------------------------------------------------------------


def greedy_by_cost(sc):
    """Dritter Rechenweg: Kanten aufsteigend nach (Fahrzeit, Bewerber, Klinik); nehmen, wenn Bewerber frei und Klinik nicht voll."""
    left = list(sc.cap)
    taken = set()
    pairs = []
    for _c, i, j in sc.edges():
        if i not in taken and left[j] > 0:
            taken.add(i)
            left[j] -= 1
            pairs.append((i, j))
    return tuple(sorted(pairs))


def test_common_ranking_gives_unique_stable_admission_equal_to_greedy():
    for seed in range(40):
        n, m = 6 + seed % 15, 2 + seed % 5
        sc = S.generate(n, m, 25 + (seed * 7) % 60, 0, 60 + (seed * 13) % 140, 9000 + seed)
        pr, ph = P.preferences(sc, "dist")
        r = A.run(pr, ph, sc.cap, proposer="R", record=False)
        h = A.run(pr, ph, sc.cap, proposer="H", record=False)
        assert r.pairs == h.pairs == greedy_by_cost(sc)


def test_scaling_or_shifting_all_travel_times_keeps_the_ordinal_preferences():
    for seed in range(30):
        sc = S.generate(12, 4, 40, 0, 120, 9500 + seed)
        base = P.preferences(sc, "dist")
        for c, k in ((3, 0), (1, 17), (5, 2)):
            sc2 = replace(sc, cost=sc.cost * c + k)
            assert P.preferences(sc2, "dist") == base
            assert A.run(*base, sc.cap, proposer="R", record=False).pairs == A.run(*P.preferences(sc2, "dist"), sc2.cap, proposer="R", record=False).pairs


# --- 8. Invarianten in jedem Schnappschuss ----------------------------------------------------------------------------------


def test_resident_proposing_snapshots_only_improve():
    for pr, ph, cap, n, m in instances(808, 40, nmax=20, mmax=5):
        res = A.run(pr, ph, cap, proposer="R", record=True)
        assert len(res.snapshots) == len(res.events) + 1
        total_prop = sum(len(x) for x in pr)
        prev_held = [() for _ in range(m)]
        prev_prop = 0
        for ev, snap in zip(res.events, res.snapshots[1:]):
            assert ev.proposals >= prev_prop and ev.proposals <= total_prop
            prev_prop = ev.proposals
            seen = [i for h in snap.held for i in h]
            assert len(seen) == len(set(seen))                                          # kein Bewerber doppelt gehalten
            for j in range(m):
                assert len(snap.held[j]) <= cap[j] and snap.fill[j] == len(snap.held[j])
                old = sorted_ranks(ph, j, prev_held[j])
                new = sorted_ranks(ph, j, snap.held[j])
                assert len(new) >= len(old) and all(y <= x for x, y in zip(old, new))   # eine Klinik hält nur Besseres oder mehr
            prev_held = list(snap.held)
        assert prev_held == [tuple(sorted(h)) for h in (by_hospital(res.pairs, m)[j] for j in range(m))]


def test_hospital_proposing_events_name_real_residents_and_hospitals():
    """Jede Bewerbung im klinikseitigen Protokoll ist ein Vorschlag (Klinik h an Bewerber r) mit h in pr[r] und r in ph[h]."""
    for pr, ph, cap, n, m in instances(809, 40, nmax=18, mmax=5):
        res = A.run(pr, ph, cap, proposer="H", record=True)
        assert len(res.snapshots) == len(res.events) + 1
        for ev in res.events:
            assert 0 <= ev.r < n and 0 <= ev.h < m
            if ev.kind == "propose":
                assert ev.h in pr[ev.r] and ev.r in ph[ev.h]
        # letzter Schnappschuss == Ergebnis, in echten Klinik-Identitäten
        last = res.snapshots[-1]
        assert last.fill == res.fill
        assert [list(h) for h in last.held] == [sorted(v) for v in (res.pairs_by_hospital()[j] for j in range(m))]


def test_hospital_proposing_final_state_does_not_depend_on_recording():
    for pr, ph, cap, n, m in instances(810, 40, nmax=14, mmax=4, min_cap=1):
        a = A.run(pr, ph, cap, proposer="H", record=True)
        b = A.run(pr, ph, cap, proposer="H", record=False)
        assert a.pairs == b.pairs and a.fill == b.fill and a.proposals == b.proposals and a.rejections == b.rejections


# --- 9. Randfälle -------------------------------------------------------------------------------------------------------------


def test_edge_cases():
    r = A.run([], [[], []], [2, 1])
    assert r.pairs == () and r.unmatched == () and r.fill == (0, 0)
    assert A.run([[], []], [], []).unmatched == (0, 1)
    assert A.run([[0], [0]], [[0, 1]], [0], proposer="R").pairs == ()                   # Kapazität 0
    assert A.run([[0], [0]], [[0, 1]], [0], proposer="H").pairs == ()
    assert A.run([[0]], [[0]], [1]).pairs == ((0, 0),)
    assert A.run([[0]], [[0]], [1], proposer="H").pairs == ((0, 0),)
    big = A.run([[0], [0], [0]], [[2, 0, 1]], [10])                                   # Kapazität über dem Bedarf: alle werden aufgenommen
    assert big.pairs == ((0, 0), (1, 0), (2, 0)) and big.fill == (3,)
    two = A.run([[0], [0], [0]], [[2, 0, 1]], [2])                                     # knapp: der Bewerber auf Rang 3 der Klinik bleibt draußen
    assert two.pairs == ((0, 0), (2, 0)) and two.unmatched == (1,)
    empty_list = A.run([[], [0]], [[1]], [1])                                           # Bewerber 0 ohne Liste
    assert empty_list.pairs == ((1, 0),) and empty_list.unmatched == (0,)
