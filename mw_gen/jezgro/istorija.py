"""Korak 4 – incidenti iz događaja detektora i lanac tragova iz svih dokumenata.
Ne koristi fajl sa odgovorima: sve se izvodi iz istorija.db.
"""
import re
from datetime import date

import pandas as pd

from . import izvor
from .linija import GRANICE, tacke

SIGNALI = ("brz_rast", "upozorenje", "alarm", "senzor")
SPOJI_SATI = 24
PLANIRANI = ("Pauza PP", "Timski sastanak PP", "Preventivno odrzavanje PP", "Promena tipa proizvoda")
INTERVAL = {  # učestalost iz godišnje liste -> najviše nedelja između dva izvršenja
    "nedeljno": 1, "na dve nedelje": 2, "na dve nedelja": 2, "na tri nedelje": 3, "na pet nedelja": 5,
    "mesečno": 5, "na deset nedelja": 10, "na dva meseca": 9, "na šest meseci": 26,
}


def epizode():
    """Jedan incident = period kada je na stanici bar jedna veličina van normale
    (od prvog signala do povratka svih veličina)."""
    d = izvor.dogadjaji("2000-01-01", "2100-01-01")
    kraj_podataka = izvor.period()[1]
    out = []
    for st, g in d.groupby("stanica"):
        aktivne, tek = set(), None
        for _, e in g.sort_values("vreme").iterrows():
            if e.tip in SIGNALI:
                if tek is None:
                    tek = dict(stanica=st, pocetak=e.vreme, signali=[])
                aktivne.add(e.velicina)
                tek["signali"].append((e.vreme, e.tip, e.velicina, e.odstupanje_x))
            elif e.tip == "povratak" and tek is not None:
                aktivne.discard(e.velicina)
                if not aktivne:
                    tek["kraj"] = e.vreme
                    out.append(tek)
                    tek = None
        if tek is not None:
            tek["kraj"], tek["traje"] = kraj_podataka, True
            out.append(tek)
    # delovi istog problema (vrednost osciluje oko granice) – spajamo ako je pauza < SPOJI_SATI
    spojeno = []
    for ep in sorted(out, key=lambda x: (x["stanica"], x["pocetak"])):
        p = spojeno[-1] if spojeno else None
        if p and p["stanica"] == ep["stanica"] and \
                pd.Timestamp(ep["pocetak"]) - pd.Timestamp(p["kraj"]) < pd.Timedelta(hours=SPOJI_SATI):
            p["kraj"], p["signali"] = ep["kraj"], p["signali"] + ep["signali"]
            p["traje"] = ep.get("traje", False)
        else:
            spojeno.append(ep)
    rez = []
    for ep in sorted(spojeno, key=lambda x: x["pocetak"]):
        tipovi = {s[1] for s in ep["signali"]}
        if not tipovi & {"upozorenje", "alarm", "senzor"}:
            continue                                   # samo "brz rast" bez potvrde – preskačemo
        prvi = next(s for s in ep["signali"] if s[1] != "brz_rast") if tipovi - {"brz_rast"} else ep["signali"][0]
        vel = sorted({s[2] for s in ep["signali"]})
        rez.append(dict(stanica=ep["stanica"], pocetak=ep["pocetak"], kraj=ep["kraj"],
                        traje=ep.get("traje", False), prvi_tip=prvi[1], prvi_signal=prvi[2],
                        velicine=vel, samo_senzor=tipovi <= {"senzor"},
                        sati=round((pd.Timestamp(ep["kraj"]) - pd.Timestamp(ep["pocetak"])).total_seconds() / 3600, 1)))
    df = pd.DataFrame(rez)
    df.insert(0, "id", [f"I{i:02d}" for i in range(1, len(df) + 1)])
    df["pre_kraj"] = df.groupby("stanica").kraj.shift(1)      # kraj prethodnog incidenta na istoj stanici
    return df


def zadaci_koji_kasne(stanica, trenutak):
    """Zadaci iz godišnje liste koji su u datom trenutku kasnili (prošla nedelja je bila rok, a nisu urađeni)."""
    g = izvor._sql("SELECT * FROM godisnje_liste WHERE stanica = ?", (stanica,))
    if g.empty:
        return []
    ned = pd.Timestamp(trenutak).isocalendar().week
    out = []
    for (br, stavka, uc), z in g.groupby(["br", "stavka", "ucestalost"]):
        n = INTERVAL.get(str(uc).strip().lower())
        if not n:
            continue
        urađeno = [w for w in z[z.vrednost.notna()].nedelja if w < ned]
        poslednja = max(urađeno, default=35)            # podaci počinju 36. nedelje
        kasni = (ned - 1) - poslednja
        if kasni >= n:
            out.append(dict(stavka=stavka, ucestalost=uc, poslednja=int(poslednja), kasni=int(kasni),
                            od=str(date.fromisocalendar(2026, int(poslednja) + n, 1))))
    return out


def lanac(ep, dana_pre=14, dana_posle=7):
    """Svi tragovi za jedan incident, poređani po vremenu."""
    st, t0, t1 = ep["stanica"], pd.Timestamp(ep["pocetak"]), pd.Timestamp(ep["kraj"])
    od, do = t0 - pd.Timedelta(days=dana_pre), t1 + pd.Timedelta(days=dana_posle)
    if isinstance(ep.get("pre_kraj"), str):          # ne uzimamo tragove prethodnog incidenta
        od = max(od, pd.Timestamp(ep["pre_kraj"]))
    r = []

    for z in zadaci_koji_kasne(st, t0):
        poslednje = f"poslednji put ned. {z['poslednja']}" if z["poslednja"] >= 36 else "nije urađeno od početka perioda"
        r.append((z["od"] + " 00:00", "Godišnja lista",
                  f"kasni „{z['stavka']}“ ({z['ucestalost']}): {poslednje}, kasni {z['kasni']} ned.", "propust", ""))

    dn = izvor._sql("SELECT * FROM dnevne_liste WHERE stanica = ? AND datum BETWEEN ? AND ?",
                    (st, str(od.date()), str(do.date())))
    kraj_podataka = pd.Timestamp(izvor.period()[1])
    for datum, g in dn.groupby("datum"):
        if pd.Timestamp(datum) > kraj_podataka:
            continue
        if g.vrednost.isna().all():
            r.append((datum + " 06:30", "Dnevna lista", "lista nije popunjena", "propust", ""))
        for _, x in g[g.vrednost == "NOK"].iterrows():
            r.append((datum + " 06:30", "Dnevna lista",
                      f"NOK „{x.stavka}“" + (f" – {x.komentar}" if x.komentar else ""), "nalaz", ""))

    dog = izvor.dogadjaji(str(t0.date()), str(t1.date()))
    dog = dog[(dog.stanica == st) & (dog.vreme >= ep["pocetak"]) & (dog.vreme <= ep["kraj"])]
    vidjeno = set()
    for _, e in dog.iterrows():
        if e.tip in ("upozorenje", "alarm", "senzor") and (e.tip, e.velicina) not in vidjeno:
            vidjeno.add((e.tip, e.velicina))
            r.append((e.vreme, "Detektor", f"{e.tip} {e.velicina} ({e.odstupanje_x:.1f}×A)", "signal", ""))
        elif e.tip in ("potvrda", "zaustavljanje"):
            r.append((e.vreme, "Detektor", f"{e.tip} na stanici ({e.velicine})", "signal", ""))

    log = izvor._sql("SELECT vreme, Shift, \"Line Stops\", \"Time Stop (min)\", T3 FROM log "
                     "WHERE vreme BETWEEN ? AND ? AND stanice LIKE ?",
                     (str(max(od, t0 - pd.Timedelta(days=1)))[:16], str(t1 + pd.Timedelta(days=1))[:16], f"%{st}%"))
    for _, x in log.iterrows():
        delovi = [d.strip() for d in re.split(r"(?<=\.)\s*(?=S\d\d)|;\s*|,\s*(?=S\d\d)", str(x.T3)) if st in d]
        r.append((x.vreme, "Log zastoja", f"{x['Line Stops']}, ekipa {x.Shift}: {' '.join(delovi) or x.T3}",
                  "zastoj", x["Line Stops"]))

    p = izvor._sql("SELECT * FROM pdca WHERE stanice LIKE ? AND datum BETWEEN ? AND ?",
                   (f"%{st}%", str(t0.date()), str(do.date())))
    for _, x in p.iterrows():
        status = "" if pd.isna(x.status) else f", status {x.status:.0%}"
        r.append((x.datum + " 12:00", f"PDCA ({x.list})",
                  f"br. {x.br}: {x.opis} → uzrok: {x.uzrok}; akcija: {x.akcija}{status}", "pdca", ""))

    for _, x in izvor.history_wi().iterrows():
        if st in str(x.izmena) and re.match(r"\d{4}-\d\d-\d\d", str(x.datum)) and t0 <= pd.Timestamp(x.datum) <= do + pd.Timedelta(days=7):
            r.append((x.datum + " 00:00", "History of WI", f"Rev {x.rev}: {x.izmena}", "standard", ""))

    df = pd.DataFrame(r, columns=["vreme", "izvor", "trag", "vrsta", "kategorija"]).sort_values("vreme", kind="stable")
    return df.reset_index(drop=True)


def prednost(ep, tragovi):
    """Koliko sati je prvo upozorenje detektora stiglo pre prvog zastoja u logu."""
    zastoji = tragovi[(tragovi.vrsta == "zastoj") & (tragovi.vreme >= ep["pocetak"])
                      & ~tragovi.kategorija.isin(PLANIRANI)]
    if zastoji.empty:
        return None
    return round((pd.Timestamp(zastoji.vreme.iloc[0]) - pd.Timestamp(ep["pocetak"])).total_seconds() / 3600, 1)


def merenja_stanice(ep, sati_pre=48, sati_posle=24):
    """Merenja veličina stanice oko incidenta, kao odstupanje od sredine u jedinicama A."""
    od = pd.Timestamp(ep["pocetak"]) - pd.Timedelta(hours=sati_pre)
    do = pd.Timestamp(ep["kraj"]) + pd.Timedelta(hours=sati_posle)
    vel = tacke()[ep["stanica"]]
    m = izvor._sql(f'SELECT "Timestamp", {", ".join(chr(34) + v + chr(34) for v in vel)} FROM merenja '
                   'WHERE "Timestamp" BETWEEN ? AND ?', (str(od)[:16], str(do)[:16]))
    m["Timestamp"] = pd.to_datetime(m["Timestamp"])
    for v in vel:
        m[v] = ((m[v] - GRANICE[v]["M"]) / GRANICE[v]["A"]).rolling(6, min_periods=1).mean()
    return m.set_index("Timestamp")