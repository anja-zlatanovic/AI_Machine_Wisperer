"""Struktura linije iz podaci/linija.json (korak 1). Koriste je i učitavanje i aplikacija."""
import json
import pathlib

POD = pathlib.Path(__file__).resolve().parents[1] / "podaci"
with open(POD / "linija.json", encoding="utf-8") as f:
    LINIJA = json.load(f)
with open(POD / "granice.json", encoding="utf-8") as f:
    GRANICE = json.load(f)
STANICE = LINIJA["stanice"]


def stanica_od(velicina: str) -> str:
    """Temp_7 -> S09. Broj u imenu određuje stanicu; _9 i _10 su 'rezerva'."""
    return LINIJA["indeks_stanica"][int(velicina.split("_")[1]) - 1]


def tacke() -> dict:
    """Vitalne tačke za detektor: svaka stanica je jedna tačka sa svojih 5 veličina."""
    out = {}
    for v in GRANICE:
        s = stanica_od(v)
        if s != "rezerva":
            out.setdefault(s, []).append(v)
    return out