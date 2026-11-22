"""KORAK 2 – učitava 7 simuliranih fajlova iz podaci/sim/ u podaci/istorija.db
i pušta detektor kroz sva merenja (tabela dogadjaji). Pokreće se JEDNOM (traje 1–3 min).

Pokretanje:  python ucitaj.py
"""
import glob
import re
import sqlite3
import time
from datetime import date, datetime, timedelta

import openpyxl
import pandas as pd

from jezgro.detektor import pokreni
from jezgro.linija import GRANICE, POD, stanica_od, tacke

SIM = POD / "sim"
BAZA = POD / "istorija.db"
STANICA = re.compile(r"\bS\d\d\b")


def fajl(deo):
    f = glob.glob(str(SIM / f"*{deo}*.xlsx"))
    assert f, f"Nema fajla *{deo}*.xlsx u {SIM}"
    return f[0]


def t(poruka, t0):
    print(f"  {poruka} ({time.time() - t0:.0f} s)")


# ---------------- 1. senzori ----------------
def merenja():
    df = pd.read_excel(fajl("1_Senzori"))
    df["Timestamp"] = pd.to_datetime(df["Timestamp"]).dt.strftime("%Y-%m-%d %H:%M")
    return df


# ---------------- 2. log linije ----------------
def log_linije():
    df = pd.read_excel(fajl("2_Log"))
    df["vreme"] = pd.to_datetime(df["TimeStamp"]).dt.strftime("%Y-%m-%d %H:%M")
    df["Data"] = pd.to_datetime(df["Data"]).dt.strftime("%Y-%m-%d")
    df["stanice"] = df["T3"].fillna("").astype(str).map(lambda s: ",".join(sorted(set(STANICA.findall(s)))))
    return df


# ---------------- 3. dnevne liste ----------------
def dnevne_liste():
    redovi = []
    for f in sorted(glob.glob(str(SIM / "*Dnevne*.xlsx"))):
        god, mes = map(int, re.search(r"(\d{4})-(\d{2})", f).groups())
        wb = openpyxl.load_workbook(f, data_only=True, read_only=True)
        for ws in wb.worksheets:
            sve = list(ws.iter_rows(values_only=True))
            stanica = "S00" if ws.title == "Conveyor" else ws.title
            kom = next(r for r in sve if str(r[0]).startswith("Komentar"))
            pot = next(r for r in sve if str(r[0]).startswith("Potpis"))
            stavke = [r for r in sve[6:] if isinstance(r[0], (int, float)) and r[1]]
            for dan in range(1, 32):
                try:
                    d = date(god, mes, dan)
                except ValueError:
                    continue
                k = 4 + dan                                   # kolona F = dan 1
                for r in stavke:
                    redovi.append(dict(datum=str(d), stanica=stanica, list=ws.title, br=int(r[0]),
                                       stavka=str(r[1]).strip(), ucestalost=r[3], vrednost=r[k],
                                       komentar=kom[k], potpis=pot[k]))
    return pd.DataFrame(redovi)


# ---------------- 4. godišnje liste + History of WI ----------------
def godisnje_liste():
    wb = openpyxl.load_workbook(fajl("4_Godisnje"), data_only=True, read_only=True)
    redovi, istorija = [], []
    for ws in wb.worksheets:
        sve = list(ws.iter_rows(values_only=True))
        if ws.title == "History of WI":
            for r in sve[3:]:
                if r[0]:
                    istorija.append(dict(izmena=r[0], rev=str(r[1]), ime=r[3],
                                      datum=r[2].strftime("%Y-%m-%d") if isinstance(r[2], datetime) else str(r[2])))
            continue
        for r in sve[6:]:
            if str(r[0]).startswith("Komentar"):
                break
            if not isinstance(r[0], (int, float)) or not r[1]:
                continue
            for ned in range(1, 53):
                ponedeljak = date.fromisocalendar(2026, ned, 1)
                redovi.append(dict(nedelja=ned, od=str(ponedeljak), stanica=ws.title, br=int(r[0]),
                                   stavka=str(r[1]).strip(), ucestalost=r[3], vrednost=r[4 + ned]))
    return pd.DataFrame(redovi), pd.DataFrame(istorija)


# ---------------- 5. PDCA ----------------
DATUM = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")


def pdca():
    wb = openpyxl.load_workbook(fajl("5_PDCA"), data_only=True, read_only=True)
    redovi = []
    for ime in ("Stator", "Tehnicari"):
        for r in wb[ime].iter_rows(min_row=8, values_only=True):
            m = DATUM.match(str(r[0] or ""))
            if not m or r[1] is None:
                continue
            opis = str(r[2] or "")
            redovi.append(dict(list=ime, datum=f"{m[3]}-{m[2]}-{m[1]}", br=int(float(r[1])), opis=opis,
                               uzrok=r[3], akcija=r[4], ko=r[5], planirano=r[6], sati=r[7],
                               status=None if r[8] in (None, "") else float(r[8]),
                               stanice=",".join(sorted(set(STANICA.findall(opis))))))
    return pd.DataFrame(redovi)


# ---------------- 6. detektor ----------------
def dogadjaji(df_mer):
    _, dog, _ = pokreni(df_mer.to_dict("records"), GRANICE, tacke())
    d = pd.DataFrame([e.recnik() for e in dog])
    d["stanica"] = [stanica_od(v) if isinstance(v, str) else tk for v, tk in zip(d.velicina, d.tacka)]
    d["velicine"] = d.velicine.map(lambda x: ",".join(x))
    return d


def main():
    t0 = time.time()
    print("Učitavam iz", SIM)
    mer = merenja();               t(f"senzori: {len(mer)} redova", t0)
    log = log_linije();            t(f"log linije: {len(log)} redova", t0)
    dn = dnevne_liste();           t(f"dnevne liste: {len(dn)} polja", t0)
    god, hist = godisnje_liste();  t(f"godišnje liste: {len(god)} polja, History of WI: {len(hist)} redova", t0)
    pd_ = pdca();                  t(f"PDCA: {len(pd_)} stavki", t0)
    dog = dogadjaji(mer);          t(f"detektor: {len(dog)} događaja", t0)

    BAZA.unlink(missing_ok=True)
    with sqlite3.connect(BAZA) as con:
        for ime, df in [("merenja", mer), ("log", log), ("dnevne_liste", dn), ("godisnje_liste", god),
                        ("history_wi", hist), ("pdca", pd_), ("dogadjaji", dog)]:
            df.to_sql(ime, con, index=False)
        con.execute('CREATE INDEX i_mer ON merenja("Timestamp")')
        con.execute("CREATE INDEX i_log ON log(vreme)")
        con.execute("CREATE INDEX i_dog ON dogadjaji(vreme)")
    print(f"Gotovo: {BAZA} ({BAZA.stat().st_size / 1e6:.0f} MB, ukupno {time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()