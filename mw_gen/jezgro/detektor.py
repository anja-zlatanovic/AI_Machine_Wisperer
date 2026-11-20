"""ČLAN 1 – Detekcija po pravilima Faze 1 (bez AI-ja).

Isti algoritam kao u Excelu Faze 1 i u n8n demou; testovi/test_detektor.py proverava vremena na V4_A.
Koraci: 30-min prosek (6 očitavanja) -> odstupanje od M u jedinicama A -> upozorenje 1,1·A, alarm 1,3·A,
brz rast (rast za 2 h > G) -> potvrda 12 uzastopnih očitavanja (60 min) -> skok >= 6·K bez lanca = senzor
-> vitalna tačka: potvrda (>=1 alarm i >=2 upozorenja), zaustavljanje (>=2 alarma i jedan raste).
"""
from collections import deque
from .format import Dogadjaj

RANG = {"": 0, "Brz rast": 1, "Upozorenje": 2, "Alarm": 3}
P = dict(prozor_proseka=6, prozor_rasta=24, potvrda=12, rez_upozorenje=0.10, rez_alarm=0.30,
         stanje_rada="Production", prag_skoka=6, prozor_skoka=24)


class Detektor:
    def __init__(self, granice: dict, tacke: dict, velicine=None):
        self.g = granice
        self.tacke = tacke
        self.ser = velicine or list(granice)
        self.tacka_od = {s: t for t, ss in tacke.items() for s in ss}
        self.st = {s: dict(sir=deque(maxlen=P["prozor_proseka"]), pros=deque(maxlen=P["prozor_rasta"] + 1),
                           kU=0, kA=0, kG=0, kIn=0, nivo="", skok=-10**9, preth=None, senzor=False,
                           p=None, raste=False, odst_x=0.0) for s in self.ser}
        self.pt = {t: dict(potvrda=False, stop=False) for t in tacke}
        self.red = 0

    def korak(self, r: dict) -> list:
        dog, skokovi = [], []
        radi = r.get("MachineState", "Production") == P["stanje_rada"]
        for s in self.ser:
            g, z = self.g[s], self.st[s]
            try:
                v = float(r[s])
            except (KeyError, TypeError, ValueError):
                continue
            if z["preth"] is not None and abs(v - z["preth"]) >= P["prag_skoka"] * g["K"]:
                z["skok"] = self.red
                skokovi.append(s)
            z["preth"] = v
            z["sir"].append(v)
            p = sum(z["sir"]) / len(z["sir"])
            z["pros"].append(p)
            rast = max(0.0, p - z["pros"][0]) if len(z["pros"]) > P["prozor_rasta"] else None
            odst = abs(p - g["M"])
            vanU = radi and odst > g["A"] * (1 + P["rez_upozorenje"])
            vanA = radi and odst > g["A"] * (1 + P["rez_alarm"])
            brz = radi and rast is not None and rast > g["G"]
            z["kU"] = z["kU"] + 1 if vanU else 0
            z["kA"] = z["kA"] + 1 if vanA else 0
            z["kG"] = z["kG"] + 1 if brz else 0
            z["p"], z["raste"], z["odst_x"] = p, rast is not None and rast > 0, odst / g["A"]
            novi = ("Alarm" if z["kA"] >= P["potvrda"] else "Upozorenje" if z["kU"] >= P["potvrda"]
                    else "Brz rast" if z["kG"] >= P["potvrda"] else "")
            if RANG[novi] > RANG[z["nivo"]]:
                z["nivo"], z["kIn"] = novi, 0
                t = self.tacka_od.get(s)
                sam = (t is None) or all(o == s or RANG[self.st[o]["nivo"]] < 2 for o in self.tacke[t])
                senz = RANG[novi] >= 2 and self.red - z["skok"] <= P["prozor_skoka"] and sam
                vec = z["senzor"]
                if senz:
                    z["senzor"] = True
                if not (senz and vec):
                    tip = "senzor" if senz else {"Alarm": "alarm", "Upozorenje": "upozorenje"}.get(novi, "brz_rast")
                    dog.append(Dogadjaj(r["Timestamp"], tip, s, t, novi, round(odst / g["A"], 2)))
            if z["nivo"] != "" and radi:
                z["kIn"] = z["kIn"] + 1 if (not vanU and not brz) else 0
                if z["kIn"] >= P["potvrda"]:
                    dog.append(Dogadjaj(r["Timestamp"], "povratak", s, self.tacka_od.get(s), ""))
                    z["nivo"], z["kIn"], z["senzor"] = "", 0, False
        for t, clanovi in self.tacke.items():
            q = self.pt[t]
            cl = [s for s in clanovi if s in self.st and not self.st[s]["senzor"]]
            alarmi = [s for s in cl if self.st[s]["nivo"] == "Alarm"]
            upoz = [s for s in cl if RANG[self.st[s]["nivo"]] >= 2]
            if not q["potvrda"] and len(alarmi) >= 1 and len(upoz) >= 2:
                q["potvrda"] = True
                dog.append(Dogadjaj(r["Timestamp"], "potvrda", tacka=t, velicine=upoz))
            if q["potvrda"] and not q["stop"] and len(alarmi) >= 2 and any(self.st[s]["raste"] for s in alarmi):
                q["stop"] = True
                dog.append(Dogadjaj(r["Timestamp"], "zaustavljanje", tacka=t, velicine=alarmi))
            if q["potvrda"] and all(self.st[s]["nivo"] == "" for s in clanovi if s in self.st):
                q["potvrda"] = q["stop"] = False
                dog.append(Dogadjaj(r["Timestamp"], "smireno", tacka=t))
        self.red += 1
        return dog

    def stanje(self, s):
        """Trenutno stanje veličine za ekran: nivo, 30-min prosek, odstupanje u A."""
        z = self.st[s]
        nivo = "Senzor" if z["senzor"] else (z["nivo"] or "Normalno")
        return dict(nivo=nivo, prosek=z["p"], odst_x=z["odst_x"])


def pokreni(redovi, granice, tacke, velicine=None):
    """Pusti detektor kroz sve redove. Vraća (detektor, događaji, odstupanja po redu)."""
    d = Detektor(granice, tacke, velicine)
    dog, trag = [], []
    for r in redovi:
        dog += d.korak(r)
        trag.append({s: d.st[s]["odst_x"] for s in d.ser})
    return d, dog, trag
