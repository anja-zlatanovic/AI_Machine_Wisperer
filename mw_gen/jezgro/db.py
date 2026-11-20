"""SQLite baza podaci/baza.db (WAL: generator piše, aplikacija i detektor čitaju istovremeno)."""
import json
import pathlib
import sqlite3

POD = pathlib.Path(__file__).resolve().parents[1] / "podaci"
BAZA = POD / "baza.db"
VELICINE = list(json.load(open(POD / "granice.json")))


def konekcija(putanja=BAZA) -> sqlite3.Connection:
    con = sqlite3.connect(putanja, timeout=10, check_same_thread=False)
    con.execute("PRAGMA journal_mode=WAL")
    kolone = ", ".join(f'"{s}" REAL' for s in VELICINE)
    con.executescript(f"""
      CREATE TABLE IF NOT EXISTS merenja(id INTEGER PRIMARY KEY, Timestamp TEXT, MachineState TEXT,
        ProductType TEXT, {kolone});
      CREATE TABLE IF NOT EXISTS komande(id INTEGER PRIMARY KEY, kada TEXT DEFAULT CURRENT_TIMESTAMP,
        komanda TEXT, parametar TEXT, obradjeno INTEGER DEFAULT 0);
      CREATE TABLE IF NOT EXISTS stanje(kljuc TEXT PRIMARY KEY, vrednost TEXT);
    """)
    return con


def upisi_merenje(con, red: dict):
    kol = ["Timestamp", "MachineState", "ProductType"] + VELICINE
    con.execute(f'INSERT INTO merenja({",".join(chr(34) + k + chr(34) for k in kol)}) VALUES({",".join("?" * len(kol))})',
                [red[k] for k in kol])


def posalji_komandu(con, komanda: str, parametar=None):
    con.execute("INSERT INTO komande(komanda, parametar) VALUES(?, ?)", (komanda, None if parametar is None else str(parametar)))
    con.commit()


def nove_komande(con):
    redovi = con.execute("SELECT id, komanda, parametar FROM komande WHERE obradjeno=0 ORDER BY id").fetchall()
    for i, _, _ in redovi:
        con.execute("UPDATE komande SET obradjeno=1 WHERE id=?", (i,))
    return [(k, p) for _, k, p in redovi]


def postavi_stanje(con, **kv):
    for k, v in kv.items():
        con.execute("INSERT OR REPLACE INTO stanje VALUES(?, ?)", (k, str(v)))


def nova_merenja(con, posle_id=0, limit=None):
    q = "SELECT * FROM merenja WHERE id > ? ORDER BY id" + (f" LIMIT {int(limit)}" if limit else "")
    cur = con.execute(q, (posle_id,))
    imena = [d[0] for d in cur.description]
    return [dict(zip(imena, r)) for r in cur.fetchall()]
