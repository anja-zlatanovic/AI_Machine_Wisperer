"""Merenje parametara generatora iz V4_A (ništa se ne izmišlja).

Model normalnog rada za svaku veličinu:  vrednost = M + talas + šum
  M          = sredina normalnog opsega iz Faze 1 (podaci/granice.json)
  talas      = amp · sin(2π·n/P + faza), amp, P i faza fitovani metodom najmanjih kvadrata
  šum        = beli šum, σ = std(razlika uzastopnih vrednosti)/√2
Merimo na redovima normalnog rada: za Vibration_3, Temp_5, Torque_2 bez reda 630–1210 (kvar),
za Temp_8 bez reda 1500–1751 (skok senzora). Ostalo: svi redovi Production.
Dodatno se mere: šablon kvara (V3, T5, Tq2), veličina i trajanje skoka senzora (Temp_8),
pomak tokom Changeover-a i raspored ProductType / MachineState.

Pokretanje:  python -m jezgro.kalibracija   -> podaci/kalibracija.json
"""
import json
import pathlib

import numpy as np
import pandas as pd

POD = pathlib.Path(__file__).resolve().parents[1] / "podaci"
V4A = POD / "MachineWhisperer_V4A_2000Samples.xlsx"
TRI = ["Vibration_3", "Temp_5", "Torque_2"]
KVAR_OD, KVAR_DO = 630, 1201          # V3 počinje da raste ~03.01 04:30; nagli povratak 05.01 04:05 (red 1201)
SKOK_OD, SKOK_DO = 1500, 1751         # Temp_8 gore 06.01 05:00, nazad 07.01 01:55


def ucitaj_v4a() -> pd.DataFrame:
    return pd.read_excel(V4A)


def fit_talas(x: np.ndarray, n: np.ndarray):
    """Najbolji sinus (period 100–1500 očitavanja) + konstanta; vraća P, amp, faza, c0, ostatak σ."""
    najbolje = None
    for P in range(100, 1501, 5):
        X = np.c_[np.ones(len(n)), np.sin(2 * np.pi * n / P), np.cos(2 * np.pi * n / P)]
        c, *_ = np.linalg.lstsq(X, x, rcond=None)
        r = float(((x - X @ c) ** 2).sum())
        if najbolje is None or r < najbolje[0]:
            najbolje = (r, P, c)
    _, P, c = najbolje
    amp, faza = float(np.hypot(c[1], c[2])), float(np.arctan2(c[2], c[1]))
    return P, amp, faza, float(c[0])


def kalibrisi() -> dict:
    v = ucitaj_v4a()
    g = json.load(open(POD / "granice.json"))
    velicine = [c for c in v.columns if c not in ("Timestamp", "MachineState", "ProductType")]
    n_svi = np.arange(len(v))
    prod = (v.MachineState == "Production").values
    out = {"velicine": {}, "izvor": "MachineWhisperer_V4A_2000Samples.xlsx"}

    for s in velicine:
        maska = prod.copy()
        if s in TRI:
            maska[KVAR_OD:KVAR_DO + 10] = False
        if s == "Temp_8":
            maska[SKOK_OD - 2:SKOK_DO + 2] = False
        x = v[s].values
        P, amp, faza, c0 = fit_talas(x[maska], n_svi[maska])
        # šum: razlike uzastopnih vrednosti, samo parovi unutar maske
        par = maska[1:] & maska[:-1]
        sigma = float(np.std(np.diff(x)[par]) / np.sqrt(2))
        talas = c0 + amp * np.sin(2 * np.pi * n_svi / P + faza)
        co = (v.MachineState == "Changeover").values & np.r_[maska[:SKOK_OD], np.ones(len(v) - SKOK_OD, bool)] \
            if s != "Temp_8" else (v.MachineState == "Changeover").values & (n_svi > SKOK_DO + 2)
        ref = prod & (n_svi >= 1400) & maska
        pomak_co = float((x[co] - talas[co]).mean() - (x[ref] - talas[ref]).mean())
        out["velicine"][s] = dict(M=g[s]["M"], A=g[s]["A"], c0=c0, P=P, amp=amp, faza=faza, sigma=sigma,
                                 pomak_changeover=pomak_co)

    # šablon kvara: stvarna vrednost (x − M)/A iz tih sati, ZAJEDNO sa stvarnim talasom, izglađena
    # (prosek 6) da se ne prenosi šum. Talas se prenosi namerno: u V4_A je on uticao na trenutak upozorenja.
    sablon = {}
    for s in TRI:
        k = out["velicine"][s]
        d = pd.Series((v[s].values - k["M"]) / k["A"]).rolling(6, min_periods=1, center=True).mean().values
        sablon[s] = [round(float(z), 4) for z in d[KVAR_OD:KVAR_DO]]
    out["kvar_v4a"] = dict(od_reda=KVAR_OD, do_reda=KVAR_DO, duzina=KVAR_DO - KVAR_OD, odstupanje_A=sablon)

    t8 = v["Temp_8"].values
    skok = (t8[SKOK_OD:SKOK_DO].mean() - t8[SKOK_OD - 150:SKOK_OD].mean()) / g["Temp_8"]["A"]
    out["senzor_skok"] = dict(velicina_izvor="Temp_8", iznos_A=round(float(skok), 2), trajanje_ocitavanja=SKOK_DO - SKOK_OD)

    out["raspored"] = dict(ciklus=len(v), product=[["A", 0, 700], ["B", 700, 1400], ["C", 1400, 2000]],
                           changeover=[int(np.argmax(v.MachineState.values == "Changeover")), len(v)])
    return out


if __name__ == "__main__":
    k = kalibrisi()
    json.dump(k, open(POD / "kalibracija.json", "w"), ensure_ascii=False, indent=1)
    print("Snimljeno podaci/kalibracija.json")
    print("skok senzora:", k["senzor_skok"], "| šablon kvara:", k["kvar_v4a"]["duzina"], "očitavanja")
    for s in ["Temp_1", "Vibration_3", "Temp_5", "Torque_2"]:
        z = k["velicine"][s]
        print(f"{s}: P={z['P']} amp/A={z['amp']/z['A']:.2f} σ/A={z['sigma']/z['A']:.2f}")
