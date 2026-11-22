"""Korak 6 – rang uzroka (bez fajla sa odgovorima)."""
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from jezgro import istorija, uzrok


def test_svaki_incident_ima_rang():
    for ep in istorija.epizode().to_dict("records"):
        R, _ = uzrok.rangiraj(ep, "naknadno")
        assert len(R) >= 1 and R.poeni.iloc[0] > 0


def test_s12_novembar_zaprljanje():
    E = istorija.epizode()
    ep = E[(E.stanica == "S12") & (E.pocetak >= "2026-11-01")].iloc[0].to_dict()
    R, _ = uzrok.rangiraj(ep, "rano")
    assert R.uzrok.iloc[0] == "zaprljanje"