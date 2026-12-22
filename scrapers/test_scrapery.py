"""Testy na chyby z auditu 22. 12. 2026. Bez sítě a bez zápisu do data/. Spuštění: python test_scrapery.py"""

import copy
import unittest
from unittest import mock

import median_scraper
import normalizer
import stem_scraper
from scraper_utils import extract_fieldwork_dates, extract_parties_nearest


def zaznam(agentura="Kantar", od="2026-11-16", do="2026-12-04", url=None, **strany):
    strany = strany or {"ANO": 29.0, "STAN": 24.5, "ODS": 11.5, "Piráti": 7.5, "SPD": 6.0, "KDUČSL": 5.0}
    return {"id": f"{agentura.lower()}-{do}", "agency": agentura, "date_published": do, "date_fieldwork_from": od,
            "date_fieldwork_to": do, "type": "model", "view": "parties", "sample_size": None, "method": None,
            "client": None, "parties": strany, "coalition_notes": {},
            "source_url": url or "https://cs.wikipedia.org/wiki/X", "scraped_at": "2026-12-08T00:00:00Z"}


class Duplicity(unittest.TestCase):
    def test_kantar_z_grafu_je_tentyz_pruzkum(self):
        graf = zaznam(od="2026-11-01", do="2026-11-30", url="https://e.infogram.com/x")
        self.assertEqual(normalizer.find_duplicate([zaznam()], graf)["id"], "kantar-2026-12-04")

    def test_jina_cisla_pri_malem_prekryvu_nejsou_duplicita(self):
        graf = zaznam(od="2026-11-01", do="2026-11-30", url="https://e.infogram.com/x")
        graf["parties"] = dict(graf["parties"], ANO=30.0)
        self.assertIsNone(normalizer.find_duplicate([zaznam()], graf))

    def test_dalsi_mesic_se_stejnymi_cisly_projde(self):
        self.assertIsNone(normalizer.find_duplicate([zaznam()], zaznam(od="2027-01-02", do="2027-01-20")))


class Doplneni(unittest.TestCase):
    def test_agentura_doplni_zaznam_z_wikipedie(self):
        stary = zaznam()
        novy = zaznam(url="https://ct24.ceskatelevize.cz/x")
        novy.update(sample_size=1200, client="Česká televize", date_published="2026-12-13")
        novy["parties"] = dict(novy["parties"], TOP09=2.0)
        polls = [stary]
        self.assertTrue(normalizer.dopln_zaznam(polls, stary, novy))
        self.assertEqual((stary["parties"]["TOP09"], stary["sample_size"], stary["date_published"]), (2.0, 1200, "2026-12-13"))
        self.assertEqual(stary["id"], "kantar-2026-12-04")
        self.assertFalse(normalizer.dopln_zaznam(polls, stary, novy))      # podruhé už nic

    def test_jina_hodnota_se_neprepise(self):
        stary = zaznam()
        pred = copy.deepcopy(stary)
        novy = zaznam(url="https://ct24.ceskatelevize.cz/x")
        novy["parties"] = dict(novy["parties"], ANO=31.0, TOP09=2.0)
        self.assertFalse(normalizer.dopln_zaznam([stary], stary, novy))
        self.assertEqual(stary, pred)


class Skok(unittest.TestCase):
    def test_velky_skok_se_dal_zadrzi(self):
        pred = zaznam("NMS", "2026-10-30", "2026-11-03", ANO=29.9, STAN=17.8, ODS=10.5, SPD=7.0)
        ted = zaznam("NMS", "2026-12-02", "2026-12-06", ANO=31.7, STAN=20.9, ODS=9.9, SPD=7.2)
        self.assertEqual(len(normalizer.month_jumps([pred], ted)), 1)


class Cteni(unittest.TestCase):
    def test_median_popisek_jina_strana(self):
        strany = median_scraper._party_names_line("ANO STAN ODS SPD Piráti Motoristé KDU-ČSL KSČM TOP 09 SOCDEM Jiná strana")
        self.assertEqual(strany[-4:], ["KSČM", "TOP09", "SOCDEM", "_jine"])

    def test_vycet_s_cisly_a_spojkou(self):
        s = extract_parties_nearest("Nejsilnější podporu mají Svobodní s 1,7 % hlasů, Přísaha s 1,6 % a PRO s 1,5 % hlasů.")
        self.assertEqual(s, {"Svobodní": 1.7, "Přísaha": 1.6, "PRO": 1.5})

    def test_termin_pres_mesice(self):
        self.assertEqual(extract_fieldwork_dates("dotázaných v době od 23. listopadu do 1. prosince 2026."),
                         ("2026-11-23", "2026-12-01"))
        self.assertEqual(extract_fieldwork_dates("od 28. prosince do 4. ledna 2027"), ("2026-12-28", "2027-01-04"))

    def test_stem_slouci_vypis_a_rest(self):
        from bs4 import BeautifulSoup
        a = "https://www.stem.cz/volebni-tendence-ceske-verejnosti-zacatek-rijna-2026/"
        b = "https://www.stem.cz/volebni-tendence-ceske-verejnosti-konec-listopadu-2026/"
        vypis = BeautifulSoup(f'<a href="{a}">x</a>', "html.parser")
        with mock.patch.object(stem_scraper, "fetch_with_retry", return_value=vypis), \
                mock.patch.object(stem_scraper, "fetch_json", return_value=[{"link": b}]), \
                mock.patch.object(stem_scraper.time, "sleep"):
            self.assertEqual(stem_scraper.get_article_urls(), [a, b])


if __name__ == "__main__":
    unittest.main()
