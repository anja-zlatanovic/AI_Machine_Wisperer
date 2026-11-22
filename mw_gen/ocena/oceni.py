"""OCENA – jedini kod koji čita fajl sa odgovorima. Aplikacija ga nikad ne čita.
Upoređuje rang uzroka iz aplikacije sa pravim uzrocima i sa polaznim testom.
Upisuje samo zbirne brojeve u ocena/rezultat.csv (bez pojedinačnih odgovora).

Pokretanje iz foldera mw_gen:   py ocena/oceni.py
"""
import glob
import pathlib
import sys

import pandas as pd

KOREN = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOREN))
from jezgro import istorija, uzrok  # noqa: E402

fajl = glob.glob(str(KOREN / "ocena" / "*ODGOVORI*.xlsx"))
assert fajl, "Stavite fajl ODGOVORI_... u folder mw_gen/ocena/"
U = pd.read_excel(fajl[0], sheet_name="Pravi uzroci")
P = pd.read_excel(fajl[0], sheet_name="Polazni test uzroka")


def pravi_za(ep):
    m = U[(U.Stanica == ep["stanica"])
          & (pd.to_datetime(U.Pocetak) <= pd.Timestamp(ep["pocetak"]) + pd.Timedelta(hours=2))
          & (pd.to_datetime(U["Kraj (popravka)"]) >= pd.Timestamp(ep["pocetak"]))]
    return (m.iloc[0].ID, m.iloc[0]["Pravi uzrok"]) if len(m) else (None, None)


REZIMI = {"senzori": "Uzrok: samo senzori tacno", "rano": "Uzrok: rano (senzori+log+liste) tacno",
          "naknadno": "Uzrok: naknadno (+PDCA) tacno"}
E = istorija.epizode()
tacno = {r: 0 for r in REZIMI}
top3 = {r: 0 for r in REZIMI}
print(f"{'inc':4} {'U':4} {'pravi uzrok':16} | " + " | ".join(f"{r:18}" for r in REZIMI))
for ep in E.to_dict("records"):
    uid, pravi = pravi_za(ep)
    red = []
    for r in REZIMI:
        R, _ = uzrok.rangiraj(ep, r)
        prvi = R.uzrok.iloc[0] if len(R) else "-"
        tacno[r] += prvi == pravi
        top3[r] += pravi in list(R.uzrok.head(3))
        red.append(("OK " if prvi == pravi else "XX ") + prvi[:15])
    print(f"{ep['id']:4} {uid or '?':4} {str(pravi)[:16]:16} | " + " | ".join(f"{x:18}" for x in red))

rez = pd.DataFrame([dict(rezim=r, polazni=int((P[k] == "da").sum()), aplikacija=tacno[r], u_prva_tri=top3[r],
                         ukupno=len(U)) for r, k in REZIMI.items()])
rez.to_csv(KOREN / "ocena" / "rezultat.csv", index=False)
print("\n", rez.to_string(index=False))
print(f"\nIncidenata koje je aplikacija našla: {len(E)} od {len(U)} pravih problema.")