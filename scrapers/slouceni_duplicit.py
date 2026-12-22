"""
slouceni_duplicit.py — Sloučí tentýž průzkum uložený v polls.json dvakrát (22. 12. 2026).

Kantar je na Wikipedii s přesným termínem sběru a v grafu agentury s celým měsícem, proto
vznikaly dva záznamy. Zůstane ten z Wikipedie (přesný termín), doplní se z druhého a druhý
se přesune do data/karantena.json (nesmaže se).

  python slouceni_duplicit.py            jen vypíše, co by sloučil
  python slouceni_duplicit.py --zapsat   zapíše
"""

import sys

from normalizer import load_polls, write_polls, find_duplicate, stejna_cisla, dopln_zaznam, quarantine


def presny_termin(p):
    """Termín od prvního do posledního dne měsíce je jen odhad z popisku grafu."""
    return not (p["date_fieldwork_from"].endswith("-01") and p["date_fieldwork_to"][8:] in ("28", "29", "30", "31"))


def main(zapsat=False):
    polls = load_polls()
    vyrazene = []
    for rec in sorted(polls, key=presny_termin):      # nejdřív záznamy s odhadnutým termínem
        zbytek = [p for p in polls if p["id"] not in vyrazene and p["id"] != rec["id"]]
        dup = find_duplicate(zbytek, rec)
        if not dup or not stejna_cisla(dup, rec) or presny_termin(rec) or not presny_termin(dup):
            if dup:
                print(f"[NECHÁVÁM] {rec['id']} a {dup['id']} (stejný termín, jiná čísla nebo obojí přesný termín)")
            continue
        doplneno = dopln_zaznam(polls, dup, rec)
        vyrazene.append(rec["id"])
        print(f"[SLOUČENO] {rec['id']} do {dup['id']}" + (" (doplněno)" if doplneno else ""))
        if zapsat:
            quarantine(rec, [f"duplicita s {dup['id']} (stejná čísla, překrytý termín sběru)"])
    if zapsat and vyrazene:
        write_polls([p for p in polls if p["id"] not in vyrazene], new_count=0)
    print(f"Sloučeno {len(vyrazene)}, záznamů {len(polls)} -> {len(polls) - len(vyrazene)}")


if __name__ == "__main__":
    main("--zapsat" in sys.argv)
