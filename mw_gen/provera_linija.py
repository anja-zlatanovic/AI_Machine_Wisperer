"""Korak 1 – provera linija.json: svaka od 50 veličina ima stanicu (ili je rezerva)."""
import json
from collections import defaultdict

L = json.load(open("podaci/linija.json", encoding="utf-8"))
G = json.load(open("podaci/granice.json", encoding="utf-8"))


def stanica_od(velicina):
    """Temp_7 -> S09 (broj u imenu određuje stanicu)."""
    return L["indeks_stanica"][int(velicina.split("_")[1]) - 1]


po_stanici = defaultdict(list)
for v in G:
    s = stanica_od(v)
    assert s == "rezerva" or s in L["stanice"], f"{v} -> nepostojeća stanica {s}"
    po_stanici[s].append(v)

for s in list(L["stanice"]) + ["rezerva"]:
    opis = L["stanice"].get(s, "nije povezano, uvek normalno")
    print(f"{s:8} {opis[:45]:<45} {len(po_stanici[s]):2} veličina: {', '.join(po_stanici[s])}")
print("\nUkupno veličina:", sum(len(x) for x in po_stanici.values()), "(mora 50)")
assert all(len(po_stanici[s]) == 0 for s in L["bez_senzora"])
print("Korak 1 gotov.")