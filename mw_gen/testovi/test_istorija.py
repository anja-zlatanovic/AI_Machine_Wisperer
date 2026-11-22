"""Korak 4 – incidenti iz detektora i lanac tragova."""
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from jezgro import istorija


def test_25_incidenata():
    E = istorija.epizode()
    assert len(E) == 25
    assert set(E.stanica) <= {"S01", "S03", "S04", "S06", "S07", "S08", "S09", "S12"}


def test_lanac_s12_novembar():
    E = istorija.epizode()
    ep = E[(E.stanica == "S12") & (E.pocetak >= "2026-11-01")].iloc[0].to_dict()
    L = istorija.lanac(ep)
    assert {"Detektor", "Log zastoja", "History of WI"} <= set(L.izvor)
    assert L.trag.str.contains("Rev 3").any()