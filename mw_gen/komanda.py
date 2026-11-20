"""Šalje komandu generatoru (dok aplikacija nema dugmad).
Primeri:  python komanda.py kvar_v4a 1      python komanda.py senzor_skok Temp_5
          python komanda.py reprodukuj_v4a  python komanda.py normalno
          python komanda.py brzina_simulacije 0.02
"""
import sys
from jezgro import db

if len(sys.argv) < 2:
    print(__doc__)
    sys.exit(1)
db.posalji_komandu(db.konekcija(), sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
print("Poslato:", " ".join(sys.argv[1:]))
