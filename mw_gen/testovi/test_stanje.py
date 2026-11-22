"""Korak 5 – stanje linije u trenutku."""
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from jezgro import stanje


def test_s12_u_alarmu_4_novembra():
    S = stanje.stanje_u("2026-11-04 15:30").set_index("stanica")
    assert S.loc["S12", "nivo"] == "alarm"
    assert S.loc["S00", "nivo"] == "bez senzora"
    assert (S.drop(["S00", "S12"]).nivo == "normalno").all()


def test_mirna_linija():
    S = stanje.stanje_u("2026-09-02 12:00")
    assert set(S.nivo) == {"normalno", "bez senzora"}