"""Model mašine: pravi jedan red u strukturi V4_A. Bez baze, da bi se lako testirao.

Normala:  vrednost = c0 + amp·sin(2π·n/P + faza) + šum(σ)      (sve iz podaci/kalibracija.json)
Kvar V4_A: Vibration_3, Temp_5, Torque_2 prelaze (blago, 3 h) na stvarni tok iz V4_A redova 630–1201,
           razvučen 'brzina' puta; posle toga nagli povratak na normalu, kao u podacima.
Skok senzora: +iznos_A·A na izabranoj veličini, traje kao Temp_8 u V4_A (251 očitavanje · brzina skoka 1).
"""
import json
import pathlib
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

POD = pathlib.Path(__file__).resolve().parents[1] / "podaci"
KORAK = timedelta(minutes=5)


class Masina:
    def __init__(self, seme: int = 1, pocetak: datetime = datetime(2026, 1, 1)):
        self.k = json.load(open(POD / "kalibracija.json", encoding="utf-8"))
        self.vel = list(self.k["velicine"])
        self.rng = np.random.default_rng(seme)
        self.n = 0                       # broj očitavanja od početka (pokreće talas)
        self.vreme = pocetak
        self.scenario = "normalno"
        self.kvar = None                 # dict(korak, brzina)
        self.skok = None                 # dict(velicina, korak)
        self.reprodukcija = None         # (DataFrame, indeks)

    # ---------------- komande ----------------
    def komanda(self, ime: str, param=None):
        if ime == "normalno":
            self.kvar = self.skok = self.reprodukcija = None
            self.scenario = "normalno"
        elif ime == "kvar_v4a":
            self.kvar = dict(korak=0, brzina=float(param or 1))
            self.scenario = f"kvar_v4a ×{self.kvar['brzina']:g}"
        elif ime == "senzor_skok":
            self.skok = dict(velicina=param or "Temp_8", korak=0)
            self.scenario = f"senzor_skok {self.skok['velicina']}"
        elif ime == "reprodukuj_v4a":
            df = pd.read_excel(POD / "MachineWhisperer_V4A_2000Samples.xlsx")
            self.reprodukcija = [df, 0]
            self.scenario = "reprodukuj_v4a"
        else:
            raise ValueError(f"nepoznata komanda: {ime}")

    # ---------------- jedan korak ----------------
    def _raspored(self):
        r = self.k["raspored"]
        i = self.n % r["ciklus"]
        tip = next(t for t, od, do in r["product"] if od <= i < do)
        stanje = "Changeover" if r["changeover"][0] <= i < r["changeover"][1] else "Production"
        return stanje, tip

    def korak(self) -> dict:
        if self.reprodukcija is not None:
            df, i = self.reprodukcija
            red = df.iloc[i]
            out = {"Timestamp": pd.Timestamp(red["Timestamp"]).strftime("%Y-%m-%d %H:%M"),
                   "MachineState": red["MachineState"], "ProductType": red["ProductType"],
                   **{s: float(red[s]) for s in self.vel}}
            self.reprodukcija[1] += 1
            self.vreme = pd.Timestamp(red["Timestamp"]).to_pydatetime() + KORAK
            if self.reprodukcija[1] >= len(df):
                self.komanda("normalno")
            self.n += 1
            return out

        stanje, tip = self._raspored()
        out = {"Timestamp": self.vreme.strftime("%Y-%m-%d %H:%M"), "MachineState": stanje, "ProductType": tip}
        for s in self.vel:
            z = self.k["velicine"][s]
            x = z["c0"] + z["amp"] * np.sin(2 * np.pi * self.n / z["P"] + z["faza"]) + self.rng.normal(0, z["sigma"])
            if stanje == "Changeover":
                x += z["pomak_changeover"]
            out[s] = x

        if self.kvar is not None:
            sab = self.k["kvar_v4a"]
            t = self.kvar["korak"] / self.kvar["brzina"]          # pozicija u šablonu (razvučeno)
            if t < sab["duzina"] - 1:
                w = min(1.0, self.kvar["korak"] / (36 * self.kvar["brzina"]))   # 3 h blagog prelaza, bez skoka
                for s, niz in sab["odstupanje_A"].items():
                    z = self.k["velicine"][s]
                    stv = z["M"] + float(np.interp(t, np.arange(len(niz)), niz)) * z["A"] + self.rng.normal(0, z["sigma"])
                    out[s] = (1 - w) * out[s] + w * stv
                self.kvar["korak"] += 1
            else:                                                 # nagli povratak, kao u podacima
                self.kvar = None
                self.scenario = "normalno (posle kvara)"

        if self.skok is not None:
            sk = self.k["senzor_skok"]
            s = self.skok["velicina"]
            out[s] += sk["iznos_A"] * self.k["velicine"][s]["A"]
            self.skok["korak"] += 1
            if self.skok["korak"] >= sk["trajanje_ocitavanja"]:
                self.skok = None
                self.scenario = "normalno (posle skoka)"

        for s in self.vel:
            out[s] = round(float(out[s]), 3)
        self.n += 1
        self.vreme += KORAK
        return out
