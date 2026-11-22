"""Korak 6 – rang mogućih uzroka za jedan incident, sa dokazima.

Dva izvora dokaza:
  1. potpis na senzorima (koje veličine su se pomerile, koliko, kada je počelo),
  2. tekst iz dokumenata (log, dnevne liste, beleške tehničara, PDCA, zakasneli zadaci).
Tri režima, kao polazni test:
  "senzori"  – samo potpis,
  "rano"     – + log, liste i beleške tehničara do 24 h posle početka,
  "naknadno" – + sve do kraja incidenta i PDCA (Stator).
Ne koristi fajl sa odgovorima.
"""
import re

import pandas as pd

from . import istorija as ist
from .linija import LINIJA

UZROCI = {  # kod: (naziv, 4M)
    "covek_smena": ("Nepoštovan standard u smeni (isključena stanica/robot)", "Čovek"),
    "los_parametar": ("Pogrešan parametar ili program", "Metod"),
    "zaprljanje": ("Zaprljanje (filter, sočivo, opiljci) – preskočeno čišćenje", "Metod"),
    "materijal_lot": ("Loš lot materijala", "Materijal"),
    "habanje_lezaja": ("Habanje ležaja / mehaničkog dela", "Mašina"),
    "hladjenje": ("Problem sa hlađenjem (ciler)", "Mašina"),
    "curenje_vazduha": ("Curenje vazduha / pad pritiska", "Mašina"),
    "napajanje": ("Električni problem (napajanje, kontakti)", "Mašina"),
    "kvar_senzora": ("Neispravan senzor – mašina je ispravna", "Merenje"),
}

KLJUCNE = {  # reči koje u tekstu ukazuju na uzrok (bez rutinskih zapisa)
    "habanje_lezaja": ["lezaj", "ležaj", "zvuk", "vibrac", "zaglavljuje", "remenic"],
    "hladjenje": ["ciler", "hladnjak", "rashladn", "visoka temperatura", "tecnost", "tečnost"],
    "kvar_senzora": ["senzor", "nerealn", "lazn", "lažn", "ocitavanj", "očitavanj"],
    "napajanje": ["napajanj", "kontakat", "kontakt", "ozicenj", "ožičenj", "otpornost", "gresku pogona",
                  "greske pogona", "termoviz"],
    "zaprljanje": ["ciscenj", "čišćenj", "naslag", "opilj", "prljav", "zaprljan", "sociv", "sočiv"],
    "curenje_vazduha": ["pritis", "vazduh", "pneumat", "curenje", "buster"],
    "los_parametar": ["parametar", "parametr", "program", "hmi", "recept"],
    "materijal_lot": ["lot ", "lota", "raspadanj", "pucanje lamin", "van specifikacije"],
    "covek_smena": ["deaktiviran", "predaj", "prethodnoj smeni", "nepostovanj", "nepoštovanj"],
}
ZADATAK = {"rashlad": "hladjenje", "ožičenj": "napajanje", "ozicenj": "napajanje", "podmaz": "habanje_lezaja",
           "čišćenj": "zaprljanje", "ciscenj": "zaprljanje"}   # redosled je bitan: prvo najodređenije
POMERENO, JAKO = 1.8, 3.0          # promena proseka 30 min u odnosu na period pre incidenta (× A)


# ---------------- 1. potpis na senzorima ----------------
def potpis(ep):
    m = ist.merenja_stanice(ep, sati_pre=54, sati_posle=0)
    t0, t1 = pd.Timestamp(ep["pocetak"]), pd.Timestamp(ep["kraj"])
    osnova = m[m.index < t0 - pd.Timedelta(hours=6)].mean()
    tokom = m[(m.index >= t0 - pd.Timedelta(hours=2)) & (m.index <= t1)]
    d = {v.split("_")[0]: round(float((tokom[v] - osnova[v]).abs().max()), 1) for v in m.columns}
    return dict(d=d, sat=t0.hour, stanica=ep["stanica"])


def poeni_potpisa(p):
    d, sat, st = p["d"], p["sat"], p["stanica"]
    T, V, Tq, C, CT = (d.get(k, 0) for k in ("Temp", "Vibration", "Torque", "Current", "CycleTime"))
    pom = [k for k, x in d.items() if x >= POMERENO]
    r = []                                            # (uzrok, poeni, objašnjenje)
    if V >= JAKO:
        r.append(("habanje_lezaja", 4, f"vibracija porasla {V}×A"))
    smena = sat in (6, 7, 18, 19)
    if CT >= 6.5 and smena:
        r += [("covek_smena", 4, f"nagli skok vremena ciklusa ({CT}×A) odmah posle predaje smene ({sat}h)"),
              ("los_parametar", 1, "skok ciklusa može biti i posle izmene programa")]
    elif CT >= 6.5:
        r += [("curenje_vazduha", 3, f"veliki skok vremena ciklusa ({CT}×A), nije vezan za predaju smene"),
              ("los_parametar", 2, "skok ciklusa može biti i pogrešan program")]
    elif CT >= 4.5:
        r += [("los_parametar", 3, f"vreme ciklusa poraslo {CT}×A uz promenu momenta/temperature"),
              ("curenje_vazduha", 1, "sporiji ciklus može biti i pad pritiska")]
    if Tq >= 1.9 and 2 <= CT < 4.5:
        r.append(("materijal_lot", 3, f"porastao obrtni moment ({Tq}×A) i ciklus ({CT}×A) – materijal se teže obrađuje"))
    if 2 <= CT < 4.5 and Tq < 1.9 and T < 2.5:
        r += [("curenje_vazduha", 2, f"umereno sporiji ciklus ({CT}×A) bez promene momenta"),
              ("los_parametar", 1, "")]
    if C >= 3.5 and all(d[k] < POMERENO for k in d if k not in ("Current", "Temp")):
        r += [("napajanje", 3, f"porasla samo struja motora ({C}×A)"),
              ("kvar_senzora", 2, "ako se pomerio samo jedan senzor, moguć je i kvar senzora")]
    if T >= JAKO and C < POMERENO and CT < POMERENO and V < POMERENO:
        if st in LINIJA.get("stanice_sa_cilerom", []):
            r += [("hladjenje", 3, f"porasla samo temperatura ({T}×A) na stanici sa cilerom"),
                  ("kvar_senzora", 2, "samo jedna veličina – proveriti i senzor")]
        else:
            r += [("kvar_senzora", 3, f"porasla samo temperatura ({T}×A), proces (ciklus, struja) nepromenjen"),
                  ("hladjenje", 1, "")]
    elif T >= 2.5 and (CT >= POMERENO or C >= POMERENO):
        r += [("zaprljanje", 3, f"postepeno rastu temperatura ({T}×A) i ciklus/struja – mašina radi teže"),
              ("habanje_lezaja", 1, "trenje može biti i od ležaja")]
    if len(pom) == 1 and not r:
        r.append(("kvar_senzora", 2, f"pomerila se samo {pom[0]}"))
    return r


# ---------------- 2. dokazi iz dokumenata ----------------
def _uzroci_u_tekstu(tekst):
    t = " " + str(tekst).lower() + " "
    return [u for u, reci in KLJUCNE.items() if any(r in t for r in reci)]


def dokazi_iz_dokumenata(ep, rezim):
    tragovi = ist.lanac(ep)
    t0 = pd.Timestamp(ep["pocetak"])
    if rezim == "rano":
        tragovi = tragovi[(pd.to_datetime(tragovi.vreme) <= t0 + pd.Timedelta(hours=24))
                          & (tragovi.izvor != "PDCA (Stator)")]
    out = []
    for r in tragovi.itertuples():
        if r.izvor == "Detektor" or r.kategorija in ist.PLANIRANI:
            continue
        if r.izvor == "Godišnja lista":
            for k, u in ZADATAK.items():
                if k in r.trag.lower():
                    out.append((u, 0.5, f"{r.vreme[:10]} godišnja lista: {r.trag}"))
                    break
            continue
        tezina = 4 if r.izvor == "PDCA (Stator)" else 1.5
        for u in _uzroci_u_tekstu(r.trag):
            out.append((u, tezina, f"{r.vreme[:16]} {r.izvor.lower()}: {r.trag[:140]}"))
    return out


# ---------------- 3. rang ----------------
def rangiraj(ep, rezim="naknadno"):
    poeni = {u: 0.0 for u in UZROCI}
    dokazi = {u: [] for u in UZROCI}
    p = potpis(ep)
    for u, x, obj in poeni_potpisa(p):
        poeni[u] += x
        if obj:
            dokazi[u].append(f"senzori: {obj}")
    if rezim != "senzori":
        po_izvoru = {}
        for u, x, obj in dokazi_iz_dokumenata(ep, rezim):
            kljuc = (u, "pdca" if x >= 4 else "ostalo")
            if po_izvoru.get(kljuc, 0) >= (8 if x >= 4 else 4.5):   # gornja granica po izvoru
                continue
            po_izvoru[kljuc] = po_izvoru.get(kljuc, 0) + x
            poeni[u] += x
            dokazi[u].append(obj)
    ukupno = sum(poeni.values()) or 1
    rang = sorted(poeni, key=lambda u: -poeni[u])
    return pd.DataFrame([dict(uzrok=u, naziv=UZROCI[u][0], m4=UZROCI[u][1], poeni=poeni[u],
                              udeo=poeni[u] / ukupno, dokazi=dokazi[u]) for u in rang if poeni[u] > 0]), p