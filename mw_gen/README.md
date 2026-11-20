# Machine Whisperer – generator (Faza 1)

Simulira mašinu u TAČNOJ strukturi `MachineWhisperer_V4A_2000Samples.xlsx` i upisuje red po red u `podaci/baza.db`.
Svi parametri su izmereni iz V4_A (`jezgro/kalibracija.py` → `podaci/kalibracija.json`).

## Pokretanje (Windows)
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q testovi          # mora: 6 passed
python generator.py --obrisi         # konzola 1: mašina radi
python komanda.py kvar_v4a 1         # konzola 2: ubaci kvar kao u V4_A (1, 3 ili 10 puta sporije)
python komanda.py senzor_skok Temp_5
python komanda.py reprodukuj_v4a
python komanda.py normalno
python komanda.py brzina_simulacije 0.02
```

## Model (iz podataka)
- vrednost = M + spor talas + beli šum; M i A iz Faze 1, talas i šum izmereni na normalnom radu
- ProductType A/B/C u blokovima 700/700/600, Changeover poslednjih 299 očitavanja ciklusa (kao u V4_A)
- kvar_v4a: Vibration_3, Temp_5, Torque_2 prelaze na stvarni tok iz V4_A (redovi 630–1201), pa nagli povratak
- senzor_skok: +6,08·A u trajanju 251 očitavanja (kao Temp_8 u V4_A)
- brzine 3× i 10× su SIMULACIJA (u podacima postoji samo 1×)

## Normalne vrednosti
`podaci/normalne_vrednosti_svih_50.xlsx`: M, A, normalan opseg, upozorenje (±1,1·A), alarm (±1,3·A),
šum, talas i ponašanje u V4_A za svih 50 parametara.
