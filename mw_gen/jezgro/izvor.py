"""JEDINO mesto odakle aplikacija čita podatke (sada: podaci/istorija.db).
Kad budemo dodavali podatke uživo, menjamo samo ovaj fajl – ekrani ostaju isti.
"""
import sqlite3
from functools import lru_cache
from contextlib import closing

import pandas as pd

from .linija import POD

BAZA = POD / "istorija.db"


def _sql(upit, parametri=()):
    with closing(sqlite3.connect(BAZA)) as con:
        return pd.read_sql_query(upit, con, params=parametri)


@lru_cache(maxsize=1)
def period():
    """(prvi, poslednji) trenutak merenja, kao tekst 'YYYY-MM-DD HH:MM'."""
    return tuple(_sql('SELECT MIN("Timestamp") od, MAX("Timestamp") do FROM merenja').iloc[0])


def log_zastoja(od, do, stanica=None):
    df = _sql("SELECT * FROM log WHERE Data BETWEEN ? AND ? ORDER BY vreme", (od, do))
    if stanica:
        df = df[df.stanice.str.contains(stanica, na=False)]
    return df


def dnevna_lista(stanica, godina, mesec):
    """Tabela kao u Excelu: redovi = stavke, kolone = dani (1..31)."""
    df = _sql("SELECT * FROM dnevne_liste WHERE stanica = ? AND substr(datum, 1, 7) = ?",
              (stanica, f"{godina}-{mesec:02d}"))
    if df.empty:
        return df, df
    df["dan"] = df.datum.str[8:].astype(int)
    df = df.fillna("")
    tabela = df.pivot(index=["br", "stavka", "ucestalost"], columns="dan", values="vrednost").reset_index()
    tabela.columns = [str(c) for c in tabela.columns]
    dani = df.drop_duplicates("dan").set_index("dan")[["komentar", "potpis"]].T
    dani.columns = [str(c) for c in dani.columns]
    return tabela, dani


def godisnja_lista(stanica):
    df = _sql("SELECT * FROM godisnje_liste WHERE stanica = ?", (stanica,))
    if df.empty:
        return df
    df = df.fillna("").drop_duplicates(["br", "stavka", "nedelja"])
    t = df.pivot(index=["br", "stavka", "ucestalost"], columns="nedelja", values="vrednost").reset_index()
    t.columns = [str(c) for c in t.columns]
    return t


def history_wi():
    return _sql("SELECT rev, datum, izmena, ime FROM history_wi")


def pdca(lista=None, stanica=None):
    df = _sql("SELECT * FROM pdca ORDER BY datum, br")
    if lista:
        df = df[df.list == lista]
    if stanica:
        df = df[df.stanice.str.contains(stanica, na=False)]
    return df


def dogadjaji(od, do):
    return _sql("SELECT * FROM dogadjaji WHERE vreme BETWEEN ? AND ? ORDER BY vreme", (od, do + " 23:59"))