"""Korak 3 – aplikacija se pokreće bez greške i svaka vrsta dokumenta se prikazuje."""
import pathlib

from streamlit.testing.v1 import AppTest

APP = str(pathlib.Path(__file__).resolve().parents[1] / "app.py")


def test_svi_dokumenti():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception, at.exception
    for vrsta in ["Log zastoja", "Dnevne liste", "Godišnje liste", "PDCA", "History of WI"]:
        at.radio(key="dok_vrsta").set_value(vrsta).run()
        assert not at.exception, (vrsta, at.exception)
        assert len(at.dataframe) >= 1, vrsta


def test_istorija_svaki_incident():
    at = AppTest.from_file(APP, default_timeout=120).run()
    for inc in [f"I{i:02d}" for i in range(1, 26)]:
        at.radio(key="ist_inc").set_value(inc).run()
        assert not at.exception, (inc, at.exception)


def test_linija_dugmad_i_skok():
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception, at.exception
    for kljuc in ["lin_-24", "lin_-6", "lin_1", "lin_24"]:
        at.button(key=kljuc).click().run()
        assert not at.exception, (kljuc, at.exception)
    prvi = at.selectbox(key="lin_skok").options[1]
    at.selectbox(key="lin_skok").select_index(1).run()
    assert not at.exception, (prvi, at.exception)


def test_uzrok_svi_incidenti_i_rezimi():
    at = AppTest.from_file(APP, default_timeout=120).run()
    for rezim in ["senzori", "rano", "naknadno"]:
        at.radio(key="uz_rez").set_value(rezim).run()
        for inc in ["I01", "I08", "I22"]:
            at.selectbox(key="uz_inc").set_value(inc).run()
            assert not at.exception, (rezim, inc, at.exception)