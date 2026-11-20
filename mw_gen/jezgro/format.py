"""ZAJEDNIČKI FORMAT (dogovor oba člana). Menja se samo zajedničkim dogovorom.

Član 1 PRAVI Dogadjaj i Prognozu, Član 2 ih ČITA.
Član 2 PRAVI Intervenciju i PotrebuZaDelom.
"""
from dataclasses import dataclass, field, asdict
from typing import Optional

TRI = ["Vibration_3", "Temp_5", "Torque_2"]          # veličine koje prati demo (mentor)
VITALNE_TACKE = {"VT-1": TRI}                         # pretpostavka: iste tačke; potvrditi sa Stefanom
KRATKO = {"Vibration_3": "V3", "Temp_5": "T5", "Torque_2": "Tq2"}
GRANE_6M = ["Mašina", "Materijal", "Metoda", "Čovek", "Merenje", "Okruženje"]
AKCIJE = ["podmazivanje", "čišćenje", "zatezanje trake", "podešavanje", "zamena dela",
          "provera senzora", "ništa nije nađeno"]


@dataclass
class Dogadjaj:
    vreme: str                    # "2026-01-03 09:15"
    tip: str                      # brz_rast | upozorenje | alarm | senzor | povratak | potvrda | zaustavljanje | smireno
    velicina: Optional[str] = None
    tacka: Optional[str] = None
    nivo: str = ""                # Brz rast | Upozorenje | Alarm | ""
    odstupanje_x: Optional[float] = None   # koliko A od sredine M
    velicine: list = field(default_factory=list)

    def recnik(self):
        return asdict(self)


@dataclass
class Prognoza:
    velicina: str
    rani_signal_dan: Optional[float]       # dan kada je EWMA dao rani signal
    brzina_po_danu: Optional[float]        # rast odstupanja (× A) po danu
    dana_do_kvara: Optional[tuple]         # (donja, gornja) granica, od danas
    brz_kvar: bool = False                 # rast u satima: nema vremena za narudžbinu


@dataclass
class Intervencija:
    lanac: str                    # npr. "V3" ili "V3>T5" ili "senzor"
    akcija: str                   # iz AKCIJE
    uzrok_6m: str                 # iz GRANE_6M
    deo: str                      # naziv dela ili ""
    pomoglo: str                  # da | ne | delimično
    napomena: str = ""


@dataclass
class PotrebaZaDelom:             # isti format za svaki Whisperer modul (Machine, Helisa ...)
    modul: str
    deo: str
    naruciti_do_dan: float
    prognoza_dana: tuple
    hitno: bool
