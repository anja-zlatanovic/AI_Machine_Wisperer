"""Korak 5 – stanje linije u izabranom trenutku (semafori po stanicama)."""
import pandas as pd

from . import izvor
from .linija import GRANICE, STANICE, tacke

UPOZORENJE, ALARM = 1.1, 1.3          # iste granice kao detektor (× A, prosek 30 min)


def stanje_u(trenutak):
    """Za svaku stanicu: nivo (normalno/upozorenje/alarm/bez senzora), najgora veličina i odstupanje.
    Gleda prosek poslednjih 30 min (6 merenja) do izabranog trenutka."""
    t = pd.Timestamp(trenutak)
    m = izvor._sql('SELECT * FROM merenja WHERE "Timestamp" > ? AND "Timestamp" <= ?',
                   (str(t - pd.Timedelta(minutes=30))[:16], str(t)[:16]))
    redovi = []
    for st, opis in STANICE.items():
        vel = tacke().get(st, [])
        if not vel or m.empty:
            redovi.append(dict(stanica=st, opis=opis, nivo="bez senzora", velicina="", odstupanje=None, vrednosti={}))
            continue
        z = {v: (m[v].mean() - GRANICE[v]["M"]) / GRANICE[v]["A"] for v in vel}
        najgora = max(z, key=lambda v: abs(z[v]))
        a = abs(z[najgora])
        nivo = "alarm" if a >= ALARM else "upozorenje" if a >= UPOZORENJE else "normalno"
        redovi.append(dict(stanica=st, opis=opis, nivo=nivo, velicina=najgora, odstupanje=round(z[najgora], 2),
                           vrednosti={v: (round(m[v].mean(), 2), round(z[v], 2)) for v in vel}))
    return pd.DataFrame(redovi)


def ekipa_u(trenutak):
    """Ekipa i smena u izabranom trenutku (iz loga)."""
    r = izvor._sql("SELECT Shift FROM log WHERE vreme <= ? AND Shift IS NOT NULL ORDER BY vreme DESC LIMIT 1",
                   (str(pd.Timestamp(trenutak))[:16],))
    sat = pd.Timestamp(trenutak).hour
    smena = "dnevna (06–18)" if 6 <= sat < 18 else "noćna (18–06)"
    return (r.Shift.iloc[0] if len(r) else "?"), smena


def poslednja_24h(trenutak):
    """Događaji detektora i zastoji iz loga u 24 h pre izabranog trenutka."""
    t = pd.Timestamp(trenutak)
    od = str(t - pd.Timedelta(hours=24))[:16]
    do = str(t)[:16]
    d = izvor._sql("SELECT vreme, tip, velicina, stanica, odstupanje_x FROM dogadjaji "
                   "WHERE vreme > ? AND vreme <= ? AND tip IN ('upozorenje','alarm','senzor','potvrda',"
                   "'zaustavljanje','povratak') ORDER BY vreme DESC", (od, do))
    z = izvor._sql('SELECT vreme, Shift, "Line Stops", "Time Stop (min)", T3, stanice FROM log '
                   'WHERE vreme > ? AND vreme <= ? AND "Line Stops" IS NOT NULL ORDER BY vreme DESC', (od, do))
    return d, z