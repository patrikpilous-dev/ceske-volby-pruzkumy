# -*- coding: utf-8 -*-
"""Stránka /politici/ (ID 5072): mřížka všech zveřejněných profilů z data/*.json a předsedové stran z web/hlavy/hlavy.json.

  python rozcestnik.py            vyrenderuje vystup/politici.html
  python rozcestnik.py --zapsat   zapíše na web
"""
import html
import importlib.util
import json
import os
import sys

ZDE = os.path.dirname(os.path.abspath(__file__))
FOTO = 'https://patrikpilous-dev.github.io/ceske-volby-pruzkumy/web/'
WEB = os.path.join(ZDE, '..', 'web')
PRIJMENI = lambda d: d['jmeno'].split()[-1]


def e(t):
    return html.escape(t, quote=True)


def karta(foto, jmeno, popis, url, barva, velka=False):
    v = 120 if velka else 96
    jm = f'<a href="{url}" style="color:#2A2E4A;text-decoration:none">{e(jmeno)}</a>' if url else e(jmeno)
    img = (f'<img src="{FOTO}{e(foto)}" alt="{e(jmeno)}" width="{v}" height="{v}" loading="lazy" '
           f'style="width:{v}px;height:{v}px;border-radius:50%;object-fit:cover;border:4px solid {barva};margin:0 auto 10px!important;display:block">')
    if url:
        img = f'<a href="{url}">{img}</a>'
    return (f'<div style="border:1px solid #D8DAEA;padding:16px 12px;text-align:center;background:#fff">{img}'
            f'<div style="font-family:Merriweather,Georgia,serif;font-size:16px;line-height:1.3">{jm}</div>'
            f'<div style="font-size:13px;color:#8890B0;margin-top:4px;line-height:1.4">{e(popis)}</div></div>')


def mrizka(karty, min_sirka):
    return (f'<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax({min_sirka}px,1fr));gap:14px;margin:0 0 24px">'
            + ''.join(karty) + '</div>')


KLUBY = [('ANO 2011', '#7B2D8B'), ('ODS', '#034FA0'), ('STAN', '#1A9CD8'), ('Piráti', '#1A1A2E'), ('KDU-ČSL', '#D4A000'),
         ('SPD', '#E07000'), ('Motoristé sobě', '#C8102E'), ('TOP 09', '#CF0080')]
JS = ('<script>(function(){var w=document.getElementById("cvpos");if(!w)return;var q=w.querySelector("input"),b=w.querySelectorAll("button"),k="";'
      'function f(){var t=q.value.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"");'
      'w.querySelectorAll(".pk").forEach(function(c){var ok=(!k||c.dataset.k===k)&&(!t||c.dataset.j.indexOf(t)>-1);c.style.display=ok?"":"none";});'
      'w.querySelectorAll(".pg").forEach(function(g){g.style.display=g.querySelector(".pk:not([style*=none])")?"":"none";});}'
      'b.forEach(function(x){x.addEventListener("click",function(){k=x.dataset.k;b.forEach(function(y){y.className=y===x?"on":"";});f();});});'
      'q.addEventListener("input",f);})();</script>')
CSS = ('<style>#cvpos .fl{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 12px}#cvpos button{font:inherit;font-size:13px;padding:5px 11px;border:1px solid #D8DAEA;background:#fff;color:#3D4263;cursor:pointer}'
       '#cvpos button.on{background:#3D4263;border-color:#3D4263;color:#fff}#cvpos input{font:inherit;width:100%;max-width:360px;padding:8px 10px;border:1px solid #D8DAEA;margin:0 0 16px}'
       '#cvpos .pg h3{font-family:Merriweather,Georgia,serif;font-weight:400;font-size:20px;color:#2A2E4A;margin:18px 0 10px;padding:0 0 6px;border-bottom:3px solid var(--b)}'
       '#cvpos .gr{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:8px}'
       '#cvpos .pk{display:flex;align-items:center;gap:10px;padding:8px;border:1px solid #EEF0F6;background:#fff;text-decoration:none;color:#1E2240}'
       '#cvpos .pk:hover{border-color:#3D4263}#cvpos .pk img,#cvpos .pk i{width:48px;height:48px;border-radius:50%;object-fit:cover;flex-shrink:0;border:3px solid var(--b);margin:0!important}'
       '#cvpos .pk i{display:flex;align-items:center;justify-content:center;font-style:normal;font-family:Merriweather,Georgia,serif;font-size:16px;color:var(--b)}'
       '#cvpos .pk .tx,#cvpos .pk .tx span{display:block}#cvpos .pk b{display:block;font-weight:600;font-size:14.5px;line-height:1.25}#cvpos .pk span{font-size:12px;color:#8890B0}</style>')


def poslanci():
    p = json.load(open(os.path.join(ZDE, 'poslanci-data.json'), encoding='utf-8'))
    barvy = dict(KLUBY)
    tl = ''.join(f'<button data-k="{e(k)}">{e(k)} ({sum(1 for d in p if d["klub"] == k)})</button>' for k, _ in KLUBY)
    skup = []
    for k, b in KLUBY:
        lide = sorted((d for d in p if d['klub'] == k), key=lambda d: (d['prijmeni'], d['jmeno']))
        karty = []
        for d in lide:
            jm = d['cele_jmeno']
            import unicodedata
            hled = ''.join(c for c in unicodedata.normalize('NFD', (jm + ' ' + d['kraj']).lower()) if unicodedata.category(c) != 'Mn')
            img = (f'<img src="{FOTO}{e(d["foto"])}" alt="{e(jm)}" width="48" height="48" loading="lazy">' if d['foto']
                   else f'<i aria-hidden="true">{e(d["jmeno"][0] + d["prijmeni"][0])}</i>')
            fce = [f['text'] for f in d['funkce'] if f['typ'] in ('vlada', 'vedeni_snemovny')]
            pod = html.unescape(fce[0]) if fce else d['kraj']
            karty.append(f'<a class="pk" data-k="{e(k)}" data-j="{e(hled)}" href="https://www.ceske-volby.cz/politici/{d["slug"]}/">{img}<span class="tx"><b>{e(jm)}</b><span>{e(pod)}</span></span></a>')
        skup.append(f'<div class="pg" style="--b:{b}"><h3>{e(k)}, {len(lide)} poslanců</h3><div class="gr">{"".join(karty)}</div></div>')
    return (CSS + f'<div id="cvpos"><div class="fl"><button data-k="" class="on">Všichni (200)</button>{tl}</div>'
            '<input type="search" placeholder="Hledat poslance podle jména nebo kraje" aria-label="Hledat poslance">' + ''.join(skup) + '</div>' + JS)


def render():
    profily = []
    for f in sorted(os.listdir(os.path.join(ZDE, 'data'))):
        d = json.load(open(os.path.join(ZDE, 'data', f), encoding='utf-8'))
        if d.get('status', 'publish') == 'publish' and d.get('id'):
            profily.append((f[:-5], d))
    profily.sort(key=lambda x: PRIJMENI(x[1]))
    slugy = {d['jmeno']: s for s, d in profily}
    k1 = [karta(d['foto'], d['jmeno'], d['funkce'], f'https://www.ceske-volby.cz/politici/{s}/', d['barva'], True) for s, d in profily]

    hlavy = json.load(open(os.path.join(WEB, 'hlavy', 'hlavy.json'), encoding='utf-8'))
    nazvy = {'ANO': 'ANO', 'STAN': 'STAN', 'ODS': 'ODS', 'SPD': 'SPD', 'Piráti': 'Piráti', 'Motoristé': 'Motoristé sobě',
             'KDUČSL': 'KDU-ČSL', 'KSČM': 'KSČM', 'NašeČesko': 'Naše Česko', 'SOCDEM': 'SOCDEM', 'Zelení': 'Zelení',
             'PRO': 'PRO', 'Přísaha': 'Přísaha', 'Svobodní': 'Svobodní'}
    k2 = []
    for k, h in hlavy.items():
        jm = h['jmeno'].split(' (')[0]
        s = slugy.get(jm)
        k2.append(karta('hlavy/' + h['soubor'], jm, 'předseda, ' + nazvy.get(k, k),
                        f'https://www.ceske-volby.cz/politici/{s}/' if s else '', '#D8DAEA'))
    return ('Profily českých politiků na jednom místě. U nejsledovanějších najdete životopis, kariéru, rodinu, majetek, kauzy, spojence a rivaly, '
            'nejznámější citáty a to, co lidé o politikovi nejčastěji hledají. Všech 200 poslanců má profil s údaji ze Sněmovny a z voleb. '
            'Každý údaj vychází z ověřených zdrojů.\n\n'
            f'<h2>Podrobné profily politiků</h2>\n{mrizka(k1, 190)}\n\n'
            f'<h2>Všichni poslanci podle klubů</h2>\n{poslanci()}\n\n'
            f'<h2>Předsedové politických stran</h2>\n{mrizka(k2, 150)}\n\n'
            'Aktuální síla stran je na stránce <a href="https://www.ceske-volby.cz/preference/">aktuální preference</a> s průměrem průzkumů '
            'a přepočtem na mandáty. Fotografie Wikimedia Commons a Evropský parlament, autoři a licence jsou uvedeni v profilech a u grafů průzkumů.')


def main():
    obsah = render()
    os.makedirs(os.path.join(ZDE, 'vystup'), exist_ok=True)
    open(os.path.join(ZDE, 'vystup', 'politici.html'), 'w', encoding='utf-8').write(obsah)
    print('politici', len(obsah))
    if '--zapsat' in sys.argv:
        spec = importlib.util.spec_from_file_location('wpapi', r'C:\Users\patri\.claude\projects\meta-dashboard\nastroje\wp-api.py')
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        web = m.nacti_weby()['ceske-volby']
        kod, r = m.zavolej(web, '/wp/v2/pages/5072', 'POST', {'content': obsah}, web_id='ceske-volby')
        print('zapis', kod, r.get('link'))


if __name__ == '__main__':
    main()
