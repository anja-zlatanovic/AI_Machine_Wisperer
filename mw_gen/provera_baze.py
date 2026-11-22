"""KORAK 2 – provera podaci/istorija.db."""
import sqlite3

con = sqlite3.connect("podaci/istorija.db")
q = lambda s: con.execute(s).fetchall()

print("Tabele i broj redova:")
for (t,) in q("SELECT name FROM sqlite_master WHERE type='table'"):
    print(f"  {t:15} {q(f'SELECT COUNT(*) FROM {t}')[0][0]:>8}")

print("\nMerenja od–do:", q('SELECT MIN("Timestamp"), MAX("Timestamp") FROM merenja')[0])
print("Dnevne liste, broj NOK:", q("SELECT COUNT(*) FROM dnevne_liste WHERE vrednost='NOK'")[0][0])
print("Godišnje liste, urađeno (X/V):", q("SELECT vrednost, COUNT(*) FROM godisnje_liste WHERE vrednost IS NOT NULL GROUP BY vrednost"))
print("History of WI, poslednja revizija:", q("SELECT rev, datum, izmena FROM history_wi ORDER BY rev DESC LIMIT 1")[0])
print("PDCA po listovima:", q("SELECT list, COUNT(*) FROM pdca GROUP BY list"))

print("\nDetektor – događaji po vrsti:")
for tip, n in q("SELECT tip, COUNT(*) FROM dogadjaji GROUP BY tip ORDER BY 2 DESC"):
    print(f"  {tip:14} {n}")
print("\nPrvih 5 upozorenja/alarma:")
for r in q("SELECT vreme, tip, velicina, stanica, odstupanje_x FROM dogadjaji "
           "WHERE tip IN ('upozorenje','alarm','senzor') ORDER BY vreme LIMIT 5"):
    print("  ", r)

ok = (q("SELECT COUNT(*) FROM merenja")[0][0] == 23328
      and q("SELECT COUNT(*) FROM log")[0][0] == 2996
      and q("SELECT COUNT(*) FROM dogadjaji WHERE tip='upozorenje'")[0][0] > 0)
print("\nKorak 2 gotov." if ok else "\nNEŠTO NIJE U REDU – pošaljite ovaj ispis.")