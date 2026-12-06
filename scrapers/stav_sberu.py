"""
stav_sberu.py — Zdraví sběru průzkumů.

Po každém běhu run_all.py zapíše data/stav_sberu.json:
  - které zdroje neodpověděly (ochrana proti botům vrací HTTP 202 nebo 403) a od kdy,
  - který scraper spadl výjimkou,
  - poslední průzkum každé sledované agentury.

Běh na GitHubu končí úspěchem i tehdy, když agentura sběr zablokuje. Bez tohoto
souboru si toho nikdo nevšimne (STEM vracel HTTP 202 několik týdnů). Soubor čte
rutina na NUC (automatika/pruzkumy.py) a při potíži pošle upozornění.

V souboru jsou jen data, žádný čas běhu, aby se necommitoval při každém spuštění.
"""

import json
from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
STAV_FILE = BASE_DIR / "data" / "stav_sberu.json"
POLLS_FILE = BASE_DIR / "data" / "polls.json"

SLEDOVANE = ["STEM", "Median", "Kantar", "Ipsos", "CVVM", "NMS"]
OKNO_DNI = 60   # průměr na webu bere agentury se sběrem za posledních 60 dní


def _nacti(cesta, vychozi):
    try:
        with open(cesta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return vychozi


def sestav(nedostupne: dict, chyby: dict) -> dict:
    """nedostupne = {host: důvod} z tohoto běhu, chyby = {scraper: text výjimky}."""
    dnes = date.today().isoformat()
    stary = _nacti(STAV_FILE, {})
    stare_zdroje = stary.get("zdroje_nedostupne") or {}
    stare_chyby = stary.get("scrapery_s_chybou") or {}

    zdroje = {}
    for host, duvod in sorted(nedostupne.items()):
        od = (stare_zdroje.get(host) or {}).get("od") or dnes
        zdroje[host] = {"duvod": duvod, "od": od}

    spadle = {}
    for jmeno, text in sorted(chyby.items()):
        od = (stare_chyby.get(jmeno) or {}).get("od") or dnes
        spadle[jmeno] = {"chyba": str(text)[:200], "od": od}

    agentury = {}
    for p in _nacti(POLLS_FILE, []):
        a = p.get("agency")
        if a not in SLEDOVANE or p.get("type") != "model" or not p.get("date_fieldwork_to"):
            continue
        if a not in agentury or p["date_fieldwork_to"] > agentury[a]["posledni_sber"]:
            agentury[a] = {"posledni_sber": p["date_fieldwork_to"], "id": p.get("id")}

    return {
        "okno_prumeru_dni": OKNO_DNI,
        "zdroje_nedostupne": zdroje,
        "scrapery_s_chybou": spadle,
        "agentury": {a: agentury.get(a) for a in SLEDOVANE},
    }


def zapis(nedostupne: dict, chyby: dict) -> dict:
    stav = sestav(nedostupne, chyby)
    for host, z in stav["zdroje_nedostupne"].items():
        # GitHub Actions ukáže varování v přehledu běhu
        print(f"::warning::Zdroj {host} neodpovídá ({z['duvod']}) od {z['od']}")
    for jmeno, z in stav["scrapery_s_chybou"].items():
        print(f"::warning::Scraper {jmeno} spadl od {z['od']}: {z['chyba']}")
    if stav != _nacti(STAV_FILE, None):
        with open(STAV_FILE, "w", encoding="utf-8") as f:
            json.dump(stav, f, ensure_ascii=False, indent=2)
            f.write("\n")
    return stav
