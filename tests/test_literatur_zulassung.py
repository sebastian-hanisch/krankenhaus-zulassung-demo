"""Literatur-Referenzwerte für Deferred Acceptance mit Kapazitäten (ORACLE-PLAYBOOK §5.1).

Quelle (eingesehen 2026-10-17, Werte aus der Quelle, nicht aus dem Code der Demo):

1. Dokumentation der Referenzsoftware `matching` (Python-Paket, Version 1.0.2), Abschnitt "Usage", "The hospital-resident assignment
   problem" der Paketbeschreibung (README), abgerufen über https://pypi.org/pypi/matching/1.0.2/json (Feld `description`):
   Bewerber A, S, D, L, J mit Listen A:[C], S:[C, M], D:[C, M, G], L:[M, C, G], J:[C, G, M]; Kliniken M:[D, L, J, S], C:[D, A, S, L, J],
   G:[D, J, L], jede mit Kapazität 2; Ausgabe von `HospitalResident(...).solve()` (das Paket liefert die bewerberoptimale Lösung):
   `{M: [L, S], C: [D, A], G: [J]}`. Das Paket liegt nicht im Test-venv; der Wert steht als Kommentar mit Version.
   Zuordnung für die Demo: A=0, S=1, D=2, L=3, J=4 und M=0, C=1, G=2.

Von Hand gerechnet (Zwischenschritte stehen im Docstring der jeweiligen Prüfung): dieselbe Instanz, klinikseitiges Vorschlagen.

Nicht eingesehen (kein Test): Gale & Shapley, "College Admissions and the Stability of Marriage", American Mathematical Monthly 69 (1962)
(Beispiel für Kapazitäten nicht eingesehen); Roth, "The Evolution of the Labor Market for Medical Interns and Residents" (1984); Sönmez
(1997, JET) mit seinen Zahlen; Manlove, Folien/Buch zu Hospitals/Residents (PDF-Text nicht lesbar abrufbar).
"""

import hr_admission as A

NAMES_R = "ASDLJ"
NAMES_H = "MCG"
PR = [[1], [1, 0], [1, 0, 2], [0, 1, 2], [1, 2, 0]]            # A:[C], S:[C,M], D:[C,M,G], L:[M,C,G], J:[C,G,M]
PH = [[2, 3, 4, 1], [2, 0, 1, 3, 4], [2, 4, 3]]                # M:[D,L,J,S], C:[D,A,S,L,J], G:[D,J,L]
CAP = [2, 2, 2]


def named(res):
    out = {NAMES_H[j]: [] for j in range(3)}
    for i, j in res.pairs:
        out[NAMES_H[j]].append(NAMES_R[i])
    return {h: sorted(v) for h, v in out.items()}


def test_matching_package_readme_example_resident_proposing():
    """`matching` 1.0.2 README: solve() = {M: [L, S], C: [D, A], G: [J]}."""
    res = A.run(PR, PH, CAP, proposer="R")
    assert named(res) == {"M": ["L", "S"], "C": ["A", "D"], "G": ["J"]}
    assert res.fill == (2, 2, 1) and res.unmatched == ()


def test_same_instance_hospital_proposing_by_hand():
    """Von Hand: M bietet D, L; C bietet D, A; G bietet D, J. D behält C (Liste C, M, G), lehnt M und G ab. A, L, J halten C, M, G. M bietet
    weiter J (J zieht G vor, lehnt ab), dann S (S nimmt an). G bietet weiter L (L zieht M vor, lehnt ab); G hat keine Liste mehr.
    Ergebnis wie bewerberseitig, also eindeutig stabil: M:{L,S}, C:{D,A}, G:{J}."""
    res = A.run(PR, PH, CAP, proposer="H")
    assert named(res) == {"M": ["L", "S"], "C": ["A", "D"], "G": ["J"]}
    assert res.pairs == A.run(PR, PH, CAP, proposer="R").pairs
