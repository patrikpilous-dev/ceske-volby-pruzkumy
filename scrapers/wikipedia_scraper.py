"""
wikipedia_scraper.py — Scraper pro historická data z Wikipedie (CS)
Doplňuje data od roku 2022, která nejsou dostupná přes primární scrapers.

Zdrojová stránka:
  https://cs.wikipedia.org/wiki/Průzkumy_před_volbami_do_Poslanecké_sněmovny_ČR_2025
  (a starší stránky pro roky 2021–2025)

Wiki tabulky mají sloupce: Agentura, Datum, Zveřejnění, ANO, ODS, STAN, Piráti, ...
"""

import re
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scraper_utils import MONTHS_CS, fetch_with_retry
from normalizer import (build_poll_record, save_poll, normalize_party_name, validate_percentage,
                        load_polls, poll_exists, find_duplicate)

# Kandidátní URL — Wikipedie mění názvy článků, zkusíme více variant
WIKI_URLS = [
    # Aktuální volební období (průzkumy po volbách 2025). Musí být první, bere se první funkční stránka.
    "https://cs.wikipedia.org/wiki/P%C5%99edvolebn%C3%AD_pr%C5%AFzkumy_k_volb%C3%A1m_do_Poslaneck%C3%A9_sn%C4%9Bmovny_Parlamentu_%C4%8Cesk%C3%A9_republiky_2029",
    # Minulé období
    "https://cs.wikipedia.org/wiki/P%C5%99edvolebn%C3%AD_pr%C5%AFzkumy_k_volb%C3%A1m_do_Poslaneck%C3%A9_sn%C4%9Bmovny_Parlamentu_%C4%8Cesk%C3%A9_republiky_2025",
    # Starší volebni období (2021)
    "https://cs.wikipedia.org/wiki/P%C5%99edvolebn%C3%AD_pr%C5%AFzkumy_k_volb%C3%A1m_do_Poslaneck%C3%A9_sn%C4%9Bmovny_Parlamentu_%C4%8Cesk%C3%A9_republiky_2021",
    # Fallback varianty
    "https://cs.wikipedia.org/wiki/Volby_do_Poslaneck%C3%A9_sn%C4%9Bmovny_Parlamentu_%C4%8Cesk%C3%A9_republiky_2025",
    "https://cs.wikipedia.org/wiki/Volby_do_Poslaneck%C3%A9_sn%C4%9Bmovny_Parlamentu_%C4%8Cesk%C3%A9_republiky_2021",
]

# Mapování názvů agentur z Wikipedie na naše identifikátory
AGENCY_MAP = {
    "stem":     "STEM",
    "median":   "Median",
    "kantar":   "Kantar",
    "ipsos":    "Ipsos",
    "cvvm":     "CVVM",
    "nms":      "NMS",
    "ppm":      "PPM",
    "sanep":    "SANEP",
    "phoenix":  "Phoenix",
    "focus":    "Focus",
    "data":     "Data",
}

# Mapování názvů stran z Wiki sloupců → naše ID
# Wiki používá různé zkratky a plné názvy
WIKI_PARTY_MAP = {
    "ano":          "ANO",
    "ano 2011":     "ANO",
    "ods":          "ODS",
    "stan":         "STAN",
    "starostové":   "STAN",
    "piráti":       "Piráti",
    "česká pirátská strana": "Piráti",
    "pirátská strana": "Piráti",
    "spd":          "SPD",
    "spd4k":        "SPD4K",
    "motoristé":    "Motoristé",
    "motoristé sobě": "Motoristé",
    "top 09":       "TOP09",
    "top09":        "TOP09",
    "kdu-čsl":      "KDUČSL",
    "kdu":          "KDUČSL",
    "kdučsl":       "KDUČSL",
    "ksčm":         "KSČM",
    "stačilo":      "Stačilo",
    "socdem":       "SOCDEM",
    "čssd":         "SOCDEM",
    "přísaha":      "Přísaha",
    "zelení":       "Zelení",
    "spolu":        "SPOLU",
    "svobodní":     "Svobodní",
    "trikolóra":    "Trikolora",
    "trikolora":    "Trikolora",
    "pro":          "PRO",
    "naše česko":   "NašeČesko",
    "nč":           "NašeČesko",
    "auto":         "Motoristé",
    "stačilo!":     "Stačilo",
    "přísaha":      "Přísaha",
    "piráti a starostové": "PirátéSTAN",
    "piráti+stan":  "PirátéSTAN",
    "koalice spolu": "SPOLU",
}


def find_wiki_page():
    """Zkusí najít funkční Wiki stránku s průzkumy."""
    for url in WIKI_URLS:
        print(f"[Wiki] Zkouším {url}")
        soup = fetch_with_retry(url)
        if soup:
            # Ověř, že stránka má tabulky s daty průzkumů
            tables = soup.find_all("table", class_=re.compile(r"wikitable"))
            if tables:
                print(f"[Wiki] Nalezena stránka s {len(tables)} tabulkami: {url}")
                return soup, url
        time.sleep(1.0)
    return None, None


def parse_date_cell(cell_text):
    """
    Parsuje datum ze Wiki buňky.
    Formáty: "1. – 7. 1. 2022", "leden 2022", "1.1.2022", "2022-01-15"
    Vrátí (date_from, date_to) nebo (None, None).
    """
    t = cell_text.strip()

    # ISO formát: 2022-01-15
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        return t[:10], t[:10]

    # "28. 12. 2026 – 3. 1. 2027" (přechod přes rok)
    m = re.match(
        r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})\s*[–\-]\s*(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})", t
    )
    if m:
        return (f"{int(m.group(3))}-{int(m.group(2)):02d}-{int(m.group(1)):02d}",
                f"{int(m.group(6))}-{int(m.group(5)):02d}-{int(m.group(4)):02d}")

    # "1.1.2022" nebo "1. 1. 2022"
    m = re.match(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})", t)
    if m:
        d = f"{int(m.group(3))}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
        return d, d

    # "1. – 7. 1. 2022" nebo "1.-7.1.2022"
    m = re.match(r"(\d{1,2})\.\s*[–\-]\s*(\d{1,2})\.\s+(\d{1,2})\.\s*(\d{4})", t)
    if m:
        y, mo = int(m.group(4)), int(m.group(3))
        d1 = f"{y}-{mo:02d}-{int(m.group(1)):02d}"
        d2 = f"{y}-{mo:02d}-{int(m.group(2)):02d}"
        return d1, d2

    # "1. 1. – 7. 1. 2022" (přechod přes měsíce)
    m = re.match(
        r"(\d{1,2})\.\s+(\d{1,2})\.\s*[–\-]\s*(\d{1,2})\.\s+(\d{1,2})\.\s*(\d{4})", t
    )
    if m:
        y = int(m.group(5))
        d1 = f"{y}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
        d2 = f"{y}-{int(m.group(4)):02d}-{int(m.group(3)):02d}"
        return d1, d2

    # Textový formát: "1. – 7. ledna 2022", "3.–10. února 2022"
    m = re.search(
        r"(\d{1,2})\.\s*[–\-]\s*(\d{1,2})\.\s+"
        r"(leden|února|března|dubna|května|června|července|srpna|září|října|listopadu|prosince|"
        r"únor|březen|duben|květen|červen|červenec|srpen|říjen|listopad|prosinec|ledna)\s+(\d{4})",
        t, re.I
    )
    if m:
        mon = MONTHS_CS.get(m.group(3).lower())
        if mon:
            y = int(m.group(4))
            return (f"{y}-{mon}-{int(m.group(1)):02d}",
                    f"{y}-{mon}-{int(m.group(2)):02d}")

    # Jen měsíc a rok: "leden 2022" nebo "1/2022"
    m = re.search(
        r"(leden|únor|březen|duben|květen|červen|červenec|srpen|září|říjen|listopad|prosinec)\s+(\d{4})",
        t, re.I
    )
    if m:
        mon = MONTHS_CS.get(m.group(1).lower())
        if mon:
            y = int(m.group(2))
            return f"{y}-{mon}-01", f"{y}-{mon}-28"

    m = re.match(r"(\d{1,2})/(\d{4})", t)
    if m:
        mo, y = int(m.group(1)), int(m.group(2))
        return f"{y}-{mo:02d}-01", f"{y}-{mo:02d}-28"

    return None, None


def normalize_agency(text):
    """Normalizuje název agentury z Wiki na naše ID."""
    t = text.lower().strip()
    for key, val in AGENCY_MAP.items():
        if key in t:
            return val
    return text.strip()


# Z Wikipedie bereme jen agentury, které web sleduje. Další (SANEP, Phoenix…) by se
# jinak samy dostaly do průměru na webu, to je rozhodnutí redakce, ne scraperu.
SLEDOVANE = {"STEM", "Median", "Kantar", "Ipsos", "CVVM", "NMS"}
# Tentýž průzkum má na Wikipedii přesný termín sběru, u agentury často jen konec měsíce
# (Kantar 23. 3. až 2. 4. je u nás kantar-2026-03-31). Konec sběru do 10 dnů = týž průzkum.
STEJNY_DNI = 10


def uz_mame(polls, rec):
    if poll_exists(polls, rec) or find_duplicate(polls, rec):
        return True
    t = date.fromisoformat(rec["date_fieldwork_to"])
    for p in polls:
        if p["agency"] == rec["agency"] and p.get("date_fieldwork_to"):
            if abs((date.fromisoformat(p["date_fieldwork_to"]) - t).days) <= STEJNY_DNI:
                return True
    return False


def table_grid(table):
    """
    Rozvine tabulku do mřížky podle colspan a rowspan.
    Buňka mřížky = (text, colspan, řádek_původu). Vrátí seznam řádků.
    """
    grid, carry = [], {}   # carry: sloupec → (buňka, kolik řádků ještě zabírá)
    for r_i, tr in enumerate(table.find_all("tr")):
        row, col = [], 0
        cells = tr.find_all(["th", "td"])
        ci = 0
        while ci < len(cells) or col in carry:
            if col in carry:
                cell, left = carry[col]
                row.append(cell)
                if left > 1:
                    carry[col] = (cell, left - 1)
                else:
                    del carry[col]
                col += 1
                continue
            c = cells[ci]
            ci += 1
            for sup in c.find_all("sup"):
                sup.decompose()          # odkazy na zdroje [2]
            try:
                cs = int(c.get("colspan") or 1)
                rs = int(c.get("rowspan") or 1)
            except ValueError:
                cs, rs = 1, 1
            cell = (c.get_text(" ", strip=True), cs, r_i, c.name)
            for k in range(cs):
                row.append(cell)
                if rs > 1:
                    carry[col + k] = (cell, rs - 1)
            col += cs
        grid.append(row)
    return grid


def parse_wiki_tables(soup, source_url):
    """
    Parsuje wikitable s průzkumy. Hlavička může mít víc řádků (koalice nad stranami),
    průzkum může zabírat dva řádky (Kantar: součet koalice a pod ním jednotlivé strany).
    Vrátí seznam poll recordů.
    """
    records = []
    for table in soup.find_all("table", class_=re.compile(r"wikitable")):
        nadpis = table.find_previous(["h2", "h3"])
        if nadpis and re.search(r"mandát", nadpis.get_text(" ", strip=True), re.I):
            continue      # tabulka přepočtu na mandáty, ne procenta
        grid = table_grid(table)
        if len(grid) < 3:
            continue

        # Řádky hlavičky = úvodní řádky jen z <th>
        n_hdr = 0
        for row in grid:
            if row and all(c[3] == "th" for c in row):
                n_hdr += 1
            else:
                break
        if not n_hdr:
            n_hdr = 1
        width = max(len(r) for r in grid[:n_hdr])
        # Název sloupce = nejnižší neprázdná buňka hlavičky (strana pod koalicí)
        headers = []
        for i in range(width):
            name = ""
            for row in grid[:n_hdr]:
                if i < len(row) and row[i][0].strip():
                    name = row[i][0]
            headers.append(name.lower().strip().rstrip("*†‡").strip())

        col_agency = _find_col(headers, ["agentura", "instituce", "společnost"])
        col_date   = _find_col(headers, ["datum", "data sb", "sběr", "sbír", "terén", "dotazování"])
        col_pub    = _find_col(headers, ["zveřejn", "publikov", "vydán"])
        if col_date is None or col_agency is None:
            continue

        party_cols = {}
        for i, h in enumerate(headers):
            if i in (col_agency, col_date, col_pub) or not h:
                continue
            canon = WIKI_PARTY_MAP.get(h) or normalize_party_name(h)
            if canon:
                party_cols[i] = canon
        if not party_cols:
            continue

        # Průzkum = skupina řádků, které sdílí buňku agentury (rowspan)
        groups = []
        for r_i in range(n_hdr, len(grid)):
            row = grid[r_i]
            if col_agency >= len(row):
                continue
            if row[col_agency][2] == r_i or not groups:
                groups.append([row])
            else:
                groups[-1].append(row)

        for rows in groups:
            first = rows[0]

            def cell(i):
                return first[i][0] if i is not None and i < len(first) else ""

            agency_raw = cell(col_agency)
            if not agency_raw or re.search(r"volby|výsled", agency_raw, re.I):
                continue      # řádek s výsledkem voleb není průzkum
            agency = normalize_agency(agency_raw)
            if agency not in SLEDOVANE:
                continue

            date_from, date_to = parse_date_cell(cell(col_date))
            if not date_to or date_to < "2022-01-01":
                continue
            date_pub, _ = parse_date_cell(cell(col_pub)) if col_pub is not None else (None, None)
            if not date_pub:
                date_pub = date_to  # Fallback

            parties = {}
            for col_i, party_id in party_cols.items():
                for row in rows:
                    if col_i >= len(row):
                        continue
                    text, colspan = row[col_i][0], row[col_i][1]
                    if colspan > 1:
                        continue      # součet koalice přes víc stran nepatří žádné z nich
                    val_text = text.replace(",", ".").replace("%", "").strip()
                    val_text = re.sub(r"[\[\]†‡*].*", "", val_text).strip()
                    v = validate_percentage(val_text)
                    if v is not None and party_id not in parties:
                        parties[party_id] = v
            if len(parties) < 3:
                continue

            rec = build_poll_record(
                agency=agency,
                date_published=date_pub,
                date_fieldwork_from=date_from or date_to,
                date_fieldwork_to=date_to,
                raw_parties=parties,
                poll_type="model",
                view="coalitions" if "SPOLU" in parties else "parties",
                source_url=source_url,
            )
            if rec:
                records.append(rec)

    return records


def _find_col(headers, keywords):
    """Najde index sloupce, jehož název obsahuje jedno z klíčových slov."""
    for i, h in enumerate(headers):
        if any(kw in h for kw in keywords):
            return i
    return None


def run_scraper(historical=False):
    """
    Stáhne historická data z Wikipedie.
    Vždy běží celé (wiki slouží jako záplata pro historická data).
    """
    print(f"[Wiki] start (historical={historical})")

    soup, url = find_wiki_page()
    if not soup:
        print("[Wiki] Nepodařilo se najít Wiki stránku s průzkumy.")
        return 0

    records = parse_wiki_tables(soup, url)
    print(f"[Wiki] Nalezeno {len(records)} záznamů z tabulek")

    new = 0
    polls = load_polls()
    for rec in records:
        # Průzkum, který už máme od agentury (i s jinak zapsaným termínem), Wikipedie nepřepisuje
        if uz_mame(polls, rec):
            continue
        if save_poll(rec):
            new += 1
            polls = load_polls()

    print(f"[Wiki] hotovo, přidáno {new}")
    return new


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--historical", action="store_true")
    run_scraper(historical=p.parse_args().historical)
