"""Provera da generator liči na stvarne podatke V4_A i da detektor Faze 1 na njemu radi isto."""
import json
import pathlib
import sys
from datetime import datetime

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from jezgro.model import Masina
from jezgro.detektor import pokreni
from jezgro.format import VITALNE_TACKE

POD = pathlib.Path(__file__).resolve().parents[1] / "podaci"
G = json.load(open(POD / "granice.json"))
V4A = pd.read_excel(POD / "MachineWhisperer_V4A_2000Samples.xlsx")


def _generisi(n, komande=(), seme=1):
    m = Masina(seme=seme)
    redovi = []
    for i in range(n):
        for (kada, k, p) in komande:
            if kada == i:
                m.komanda(k, p)
        redovi.append(m.korak())
    return redovi


def _prvi(dog, v, t):
    return next((datetime.strptime(e.vreme, "%Y-%m-%d %H:%M") for e in dog if e.velicina == v and e.tip == t), None)


def test_normala_lici_na_v4a():
    gen = pd.DataFrame(_generisi(2000))
    n = np.arange(2000)
    for s in G:
        maska = (V4A.MachineState == "Production").to_numpy().copy()
        if s in ("Vibration_3", "Temp_5", "Torque_2"):
            maska &= ~((n >= 630) & (n < 1215))
        if s == "Temp_8":
            maska &= ~((n >= 1498) & (n < 1755))
        A = G[s]["A"]
        stv, sim = V4A[s][maska], gen[s][gen.MachineState == "Production"]
        assert abs(stv.mean() - sim.mean()) / A < 0.2, (s, stv.mean(), sim.mean())
        assert 0.8 < sim.std() / stv.std() < 1.25, (s, stv.std(), sim.std())


def test_normala_bez_lazinih_dogadjaja():
    _, dog, _ = pokreni(_generisi(2000), G, VITALNE_TACKE)
    assert len([e for e in dog if e.tip in ("upozorenje", "alarm", "senzor")]) == 0, [(e.vreme, e.tip, e.velicina) for e in dog]


def test_kvar_1x_isti_lanac_i_kasnjenja():
    _, dog, _ = pokreni(_generisi(1500, [(300, "kvar_v4a", 1)]), G, VITALNE_TACKE)
    v3, t5, tq2 = (_prvi(dog, s, "upozorenje") for s in ("Vibration_3", "Temp_5", "Torque_2"))
    assert v3 < t5 < tq2
    h1, h2 = (t5 - v3).total_seconds() / 3600, (tq2 - t5).total_seconds() / 3600
    assert abs(h1 - 7.17) < 1.5 and abs(h2 - 11.42) < 2.0, (h1, h2)   # V4_A: 7 h 10 min i 11 h 25 min


def test_kvar_3x_sporiji_tri_puta():
    _, dog, _ = pokreni(_generisi(3000, [(300, "kvar_v4a", 3)]), G, VITALNE_TACKE)
    v3, t5 = _prvi(dog, "Vibration_3", "upozorenje"), _prvi(dog, "Temp_5", "upozorenje")
    assert 15 < (t5 - v3).total_seconds() / 3600 < 28


def test_skok_senzora_prepoznat():
    _, dog, _ = pokreni(_generisi(900, [(300, "senzor_skok", "Temp_5")]), G, VITALNE_TACKE)
    assert any(e.tip == "senzor" and e.velicina == "Temp_5" for e in dog)
    assert not any(e.tip in ("upozorenje", "alarm") and e.velicina == "Temp_5" for e in dog)


def test_reprodukcija_ista_vremena_kao_faza1():
    _, dog, _ = pokreni(_generisi(2000, [(0, "reprodukuj_v4a", None)]), G, VITALNE_TACKE)
    assert _prvi(dog, "Vibration_3", "upozorenje") == datetime(2026, 1, 3, 9, 15)
    assert _prvi(dog, "Temp_5", "upozorenje") == datetime(2026, 1, 3, 16, 25)
    assert _prvi(dog, "Torque_2", "upozorenje") == datetime(2026, 1, 4, 3, 50)
