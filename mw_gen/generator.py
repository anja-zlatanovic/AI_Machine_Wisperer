"""Generator: simulira rad mašine u strukturi V4_A i upisuje red po red u podaci/baza.db.

Pokretanje:   python generator.py            (novo: python generator.py --obrisi)
Komande:      python komanda.py kvar_v4a 3   |  senzor_skok Temp_5  |  reprodukuj_v4a  |  normalno
              python komanda.py brzina_simulacije 0.05
Jedan korak = 5 min simuliranog vremena; podrazumevano 0,1 s stvarnog vremena (1 dan ≈ 29 s).
"""
import argparse
import time

from jezgro import db
from jezgro.model import Masina


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--obrisi", action="store_true", help="obriši stara merenja pre početka")
    ap.add_argument("--seme", type=int, default=1)
    a = ap.parse_args()

    con = db.konekcija()
    if a.obrisi:
        con.execute("DELETE FROM merenja")
        con.execute("DELETE FROM komande")
        con.commit()
    m = Masina(seme=a.seme)
    pauza = 0.1
    print("Generator radi. Ctrl+C za kraj.")
    try:
        while True:
            for k, p in db.nove_komande(con):
                if k == "brzina_simulacije":
                    pauza = float(p)
                else:
                    try:
                        m.komanda(k, p)
                    except ValueError as e:
                        print("!", e)
                print(f">> komanda: {k} {p or ''}")
            red = m.korak()
            db.upisi_merenje(con, red)
            db.postavi_stanje(con, vreme=red["Timestamp"], scenario=m.scenario,
                              MachineState=red["MachineState"], ProductType=red["ProductType"])
            con.commit()
            if m.n % 12 == 0:      # jednom na sat simuliranog vremena
                print(f'{red["Timestamp"]} | {red["MachineState"]:<10} | tip {red["ProductType"]} | {m.scenario} '
                      f'| V3 {red["Vibration_3"]:.2f}  T5 {red["Temp_5"]:.2f}  Tq2 {red["Torque_2"]:.2f}')
            time.sleep(pauza)
    except KeyboardInterrupt:
        print("Kraj.")


if __name__ == "__main__":
    main()
