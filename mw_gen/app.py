"""Machine Whisperer – aplikacija (korak 3: kostur + kartica Dokumenti).
Pokretanje:  py -m streamlit run app.py
"""
import io
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

import altair as alt

from jezgro import istorija as ist
from jezgro import izvor
from jezgro import stanje as stn
from jezgro import uzrok as uz
from jezgro.linija import STANICE

st.set_page_config(page_title="Machine Whisperer", layout="wide")

od, do = izvor.period()
st.title("Machine Whisperer")
st.caption(f"Stator linija · simulirani podaci · {od} – {do}")

# ---------- kratak pregled na vrhu ----------
log_sve = izvor.log_zastoja(od[:10], do[:10])
log_sve = log_sve[log_sve["Line Stops"].notna()]
dog_sve = izvor.dogadjaji(od[:10], do[:10])
k1, k2, k3, k4 = st.columns(4)
k1.metric("Dana podataka", round((pd.Timestamp(do) - pd.Timestamp(od)) / pd.Timedelta(days=1)))
k2.metric("Zapisa o zastojima", len(log_sve))
k3.metric("Minuta zastoja", f"{log_sve['Time Stop (min)'].sum():,.0f}".replace(",", "."))
k4.metric("Upozorenja i alarma", int(dog_sve.tip.isin(["upozorenje", "alarm"]).sum()))

linija, istorija, uzrok, dokumenti = st.tabs(["Linija", "Istorija", "Uzrok", "Dokumenti"])

def tekst(df, osim=()):
    """Za prikaz: prazno umesto None, bez mešanja brojeva i teksta u istoj koloni."""
    df = df.copy()
    for c in df.columns:
        if c not in osim:
            df[c] = df[c].map(lambda v: "" if pd.isna(v) else (f"{v:g}" if isinstance(v, float) else str(v)))
    return df


@st.cache_data(persist="disk", show_spinner="Pronalazim incidente (samo prvi put)…")
def incidenti(verzija_baze):
    """verzija_baze = vreme izmene istorija.db; kad ponovo pokrenete ucitaj.py, računa se iznova."""
    E = ist.epizode()
    E["prednost"] = [ist.prednost(ep, ist.lanac(ep)) for ep in E.to_dict("records")]
    return E


SEMAFOR = {"normalno": ("#EAF3DE", "#27500A", "#639922"), "upozorenje": ("#FAEEDA", "#633806", "#BA7517"),
           "alarm": ("#FCEBEB", "#791F1F", "#E24B4A"), "bez senzora": ("#F1EFE8", "#444441", "#B4B2A9")}
T_MIN = datetime.fromisoformat(od) + timedelta(minutes=30)
T_MAX = datetime.fromisoformat(do)


def pomeri(sati):
    t = st.session_state.lin_t + timedelta(hours=sati)
    st.session_state.lin_t = min(max(t, T_MIN), T_MAX)


def na_incident():
    izbor = st.session_state.lin_skok
    if izbor:
        st.session_state.lin_t = min(datetime.fromisoformat(izbor) + timedelta(minutes=30), T_MAX)


with linija:
    E_lin = incidenti(izvor.BAZA.stat().st_mtime)
    if "lin_t" not in st.session_state:
        st.session_state.lin_t = datetime(2026, 11, 4, 15, 30)
    c1, c2 = st.columns([1, 2])
    c1.selectbox("Skoči na početak incidenta", [""] + list(E_lin.pocetak), key="lin_skok", on_change=na_incident,
                 format_func=lambda p: "izaberite…" if not p else
                 " · ".join(E_lin[E_lin.pocetak == p][["id", "stanica"]].iloc[0]) + f" · {p[8:10]}.{p[5:7]}. {p[11:]}")
    with c2:
        st.slider("Trenutak", T_MIN, T_MAX, key="lin_t", step=timedelta(minutes=30), format="DD.MM. HH:mm")
    b = st.columns(6)
    for kol, (natpis, h) in zip(b, [("−24 h", -24), ("−6 h", -6), ("−1 h", -1), ("+1 h", 1), ("+6 h", 6), ("+24 h", 24)]):
        kol.button(natpis, on_click=pomeri, args=(h,), width="stretch", key=f"lin_{h}")

    t = st.session_state.lin_t
    S = stn.stanje_u(t)
    ekipa, smena = stn.ekipa_u(t)
    dog24, zas24 = stn.poslednja_24h(t)
    nedavno = zas24[zas24.vreme > str(t - timedelta(hours=1))[:16]]
    st.markdown(f"**{t:%d.%m.%Y. %H:%M}** · smena {smena} · ekipa **{ekipa}**")

    kartice = []
    for r in S.itertuples():
        poz, txt, ivica = SEMAFOR[r.nivo]
        zastoj = (nedavno.stanice.fillna("").str.contains(r.stanica)).any()
        detalj = "samo log zastoja" if r.nivo == "bez senzora" else f"{r.velicina} {r.odstupanje:+.1f}×A"
        kartice.append(
            f'<div style="flex:1;min-width:110px;background:{poz};border:1.5px solid {ivica};border-radius:10px;'
            f'padding:8px 10px;color:{txt}">'
            f'<div style="font-weight:600;font-size:17px">● {r.stanica}</div>'
            f'<div style="font-size:12px;line-height:1.3;min-height:32px">{r.opis[:38]}</div>'
            f'<div style="font-size:12px;margin-top:4px">{r.nivo} · {detalj}</div>'
            + ('<div style="font-size:12px;font-weight:600;margin-top:2px">⏸ zastoj u poslednjih 60 min</div>' if zastoj else "")
            + "</div>")
    st.markdown('<div style="display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 4px">' + "".join(kartice) + "</div>",
                unsafe_allow_html=True)
    st.caption("Prosek poslednjih 30 min. Žuto: odstupanje ≥ 1,1 A · crveno: ≥ 1,3 A · "
               "sivo: konvejer S00 nema senzore, njegovi zastoji vide se samo u logu.")

    levo, desno = st.columns([1.4, 1], gap="large")
    with levo:
        sa_senz = S[S.nivo != "bez senzora"].copy()
        sa_senz["red"] = sa_senz.odstupanje.abs()
        najgora = sa_senz.sort_values("red", ascending=False).stanica.iloc[0]
        izabrana = st.selectbox("Detalj stanice", list(sa_senz.stanica), index=list(sa_senz.stanica).index(najgora),
                                format_func=lambda s: f"{s} – {STANICE[s]}", key="lin_st")
        vr = S[S.stanica == izabrana].vrednosti.iloc[0]
        st.dataframe(pd.DataFrame([dict(Veličina=v, Vrednost=x, Odstupanje=f"{z:+.2f} × A",
                                        Stanje="alarm" if abs(z) >= 1.3 else "upozorenje" if abs(z) >= 1.1 else "normalno")
                                   for v, (x, z) in vr.items()]), hide_index=True, width="stretch")
        m = ist.merenja_stanice(dict(stanica=izabrana, pocetak=str(t)[:16], kraj=str(t)[:16]),
                                sati_pre=24, sati_posle=0).reset_index().melt(
            "Timestamp", var_name="veličina", value_name="odstupanje")
        graf = alt.Chart(m).mark_line(strokeWidth=1.3).encode(
            x=alt.X("Timestamp:T", title=None), y=alt.Y("odstupanje:Q", title="× A"),
            color=alt.Color("veličina:N", legend=alt.Legend(orient="bottom", title=None)))
        gr = alt.Chart(pd.DataFrame({"y": [1.1, 1.3, -1.1, -1.3]})).mark_rule(
            strokeDash=[4, 3], opacity=0.6).encode(y="y:Q", color=alt.value("#BA7517"))
        st.altair_chart((gr + graf).properties(height=220, title="Poslednja 24 h"), width="stretch")
    with desno:
        st.markdown("**Detektor – poslednja 24 h**")
        if dog24.empty:
            st.caption("Nema događaja.")
        else:
            st.dataframe(tekst(dog24.rename(columns={"vreme": "Vreme", "tip": "Događaj", "velicina": "Veličina",
                                               "stanica": "Stanica", "odstupanje_x": "× A"})),
                         hide_index=True, width="stretch", height=200)
        st.markdown("**Zastoji – poslednja 24 h**")
        if zas24.empty:
            st.caption("Nema zastoja.")
        else:
            st.dataframe(tekst(zas24[["vreme", "Shift", "Line Stops", "Time Stop (min)", "T3"]].rename(columns={
                "vreme": "Vreme", "Shift": "Ekipa", "Line Stops": "Vrsta", "Time Stop (min)": "Min", "T3": "Opis"}),
                osim=("Min",)), hide_index=True, width="stretch", height=260)


BOJE = {"signal": "#FAEEDA", "zastoj": "#FCEBEB", "propust": "#F1EFE8", "nalaz": "#FBEAF0",
        "pdca": "#E6F1FB", "standard": "#EAF3DE"}

with istorija:
    E = incidenti(izvor.BAZA.stat().st_mtime)
    pre = E.prednost.dropna()
    m1, m2, m3 = st.columns(3)
    m1.metric("Incidenata koje je detektor našao", len(E))
    m2.metric("Upozorenje pre prvog neplaniranog zastoja", f"{(pre > 0).sum()} od {len(E)}")
    m3.metric("Prosečna prednost upozorenja", f"{pre.mean():.1f} h")

    oznaka = {r.id: f"{r.id} · {r.stanica} · {r.pocetak[8:10]}.{r.pocetak[5:7]}. {r.pocetak[11:]} · "
                    f"prvi signal {r.prvi_signal}" + (" · još traje" if r.traje else "")
              for r in E.itertuples()}
    levo, desno = st.columns([1, 2.4], gap="large")
    with levo:
        filt = st.selectbox("Stanica", [""] + sorted(E.stanica.unique()),
                            format_func=lambda s: s or "Sve stanice", key="ist_st")
        lista = E[E.stanica == filt] if filt else E
        izabran = st.radio("Incident", list(lista.id), format_func=oznaka.get, key="ist_inc")
    ep = E[E.id == izabran].iloc[0].to_dict()
    tragovi = ist.lanac(ep)

    with desno:
        st.subheader(f"{ep['id']} · {ep['stanica']} – {STANICE[ep['stanica']]}")
        d1, d2, d3, d4 = st.columns(4)
        d1.metric("Početak", f"{ep['pocetak'][8:10]}.{ep['pocetak'][5:7]}. {ep['pocetak'][11:]}")
        d2.metric("Kraj", "još traje" if ep["traje"] else f"{ep['kraj'][8:10]}.{ep['kraj'][5:7]}. {ep['kraj'][11:]}")
        d3.metric("Trajanje", f"{ep['sati']:.0f} h")
        d4.metric("Upozorenje pre zastoja", "–" if pd.isna(ep["prednost"]) else f"{ep['prednost']:.1f} h")

        m = ist.merenja_stanice(ep).reset_index().melt("Timestamp", var_name="veličina", value_name="odstupanje")
        osnova = alt.Chart(m).mark_line(strokeWidth=1.3).encode(
            x=alt.X("Timestamp:T", title=None),
            y=alt.Y("odstupanje:Q", title="odstupanje od sredine (× A)"),
            color=alt.Color("veličina:N", legend=alt.Legend(orient="bottom", title=None)))
        granice = alt.Chart(pd.DataFrame({"y": [1.1, 1.3, -1.1, -1.3],
                                          "g": ["upozorenje", "alarm", "upozorenje", "alarm"]})).mark_rule(
            strokeDash=[4, 3], opacity=0.6).encode(y="y:Q", color=alt.value("#BA7517"))
        zona = alt.Chart(pd.DataFrame({"od": [pd.Timestamp(ep["pocetak"])], "do": [pd.Timestamp(ep["kraj"])]})
                         ).mark_rect(opacity=0.08, color="#E24B4A").encode(x="od:T", x2="do:T")
        st.altair_chart((zona + granice + osnova).properties(height=260), width="stretch")
        st.caption("Prosek 30 min, svaka veličina stanice. Isprekidane linije: upozorenje (1,1 A) i alarm (1,3 A). "
                   "Crvena zona: trajanje incidenta.")

        svi = ["Godišnja lista", "Dnevna lista", "Detektor", "Log zastoja", "PDCA (Stator)", "PDCA (Tehnicari)",
               "History of WI"]
        izvori = st.multiselect("Prikaži tragove iz", svi, default=svi, key="ist_izv")
        t = tragovi[tragovi.izvor.isin(izvori)]
        st.dataframe(
            t[["vreme", "izvor", "trag"]].rename(columns={"vreme": "Vreme", "izvor": "Izvor", "trag": "Trag"})
            .style.apply(lambda r: [f"background-color: {BOJE.get(t.loc[r.name, 'vrsta'], '')}"] * len(r), axis=1),
            hide_index=True, width="stretch", height=min(38 * (len(t) + 1), 600))
        st.caption("Boje: žuto = detektor · crveno = zastoj · sivo = propust (lista, plan) · "
                   "roze = NOK nalaz · plavo = PDCA · zeleno = izmena standarda")
AKCIJE = {
    "covek_smena": "Proveriti sa ekipom šta je urađeno pri predaji smene (isključena stanica/robot); dodati tačku u ček-listu predaje smene.",
    "los_parametar": "Uporediti parametre/program na HMI sa važećim; vratiti ispravan program; zaključati parametre lozinkom.",
    "zaprljanje": "Očistiti (sočivo, filter, opiljke); proveriti da li je zadatak iz plana preskočen; razmotriti češće čišćenje u AM listi.",
    "materijal_lot": "Izdvojiti sumnjivi lot, proveriti ulaznu kontrolu, reklamacija dobavljaču.",
    "habanje_lezaja": "Izmeriti vibracije, zameniti ležaj/remenicu u planiranom zastoju, proveriti podmazivanje.",
    "hladjenje": "Proveriti ciler: hladnjak, filter, nivo i temperaturu rashladne tečnosti.",
    "curenje_vazduha": "Proveriti pritisak i creva/spojnice pneumatike, otkloniti curenje.",
    "napajanje": "Proveriti i pritegnuti kontakte napajanja u ormanu, termovizijska kontrola.",
    "kvar_senzora": "Proveriti senzor i kabl (uporedni merni instrument); mašinu ne zaustavljati dok se ne potvrdi.",
}
REZIM = {"senzori": "Samo senzori", "rano": "Rano: + log i liste (prva 24 h)", "naknadno": "Naknadno: + PDCA"}

with uzrok:
    E_uz = incidenti(izvor.BAZA.stat().st_mtime)
    oznaka_uz = {r.id: f"{r.id} · {r.stanica} · {r.pocetak[8:10]}.{r.pocetak[5:7]}. {r.pocetak[11:]}" for r in E_uz.itertuples()}
    c1, c2 = st.columns([1, 2])
    izbor = c1.selectbox("Incident", list(E_uz.id), format_func=oznaka_uz.get, key="uz_inc",
                         index=list(E_uz.id).index("I22"))
    rezim = c2.radio("Na osnovu čega", list(REZIM), format_func=REZIM.get, horizontal=True, key="uz_rez", index=1)
    ep = E_uz[E_uz.id == izbor].iloc[0].to_dict()
    R, p = uz.rangiraj(ep, rezim)

    if R.empty:
        st.warning("Nema dovoljno dokaza za procenu uzroka.")
    else:
        prvi = R.iloc[0]
        st.subheader(f"Najverovatniji uzrok: {prvi.naziv}")
        st.markdown(f"**4M:** {prvi.m4} · **sigurnost:** {prvi.udeo:.0%} ukupnih poena · stanica **{ep['stanica']}** – {STANICE[ep['stanica']]}")
        st.info(f"**Predlog akcije:** {AKCIJE[prvi.uzrok]}")

        levo, desno = st.columns([1.6, 1], gap="large")
        with levo:
            st.markdown("**Rang mogućih uzroka i dokazi**")
            for i, r in enumerate(R.head(4).itertuples()):
                with st.expander(f"{i + 1}. {r.naziv} ({r.m4}) – {r.poeni:g} poena", expanded=i == 0):
                    st.progress(min(r.udeo, 1.0))
                    for d in r.dokazi:
                        st.markdown(f"- {d}")
                    if not r.dokazi:
                        st.caption("Bez pojedinačnih dokaza.")
        with desno:
            st.markdown("**Potpis na senzorima**")
            st.caption("Najveća promena proseka 30 min u odnosu na period pre incidenta (× A). ≥ 1,8 = pomereno.")
            st.dataframe(pd.DataFrame([dict(Veličina=k, Promena=v, Pomereno="da" if v >= uz.POMERENO else "")
                                       for k, v in p["d"].items()]), hide_index=True, width="stretch")
            st.caption(f"Početak u {p['sat']}h" + (" – vreme predaje smene" if p["sat"] in (6, 7, 18, 19) else ""))

    st.divider()
    st.markdown("**Tačnost na svih 25 incidenata**")
    rez_f = izvor.POD.parent / "ocena" / "rezultat.csv"
    if rez_f.exists():
        rez = pd.read_csv(rez_f)
        rez["rezim"] = rez.rezim.map(REZIM)
        st.dataframe(rez.rename(columns={"rezim": "Na osnovu čega", "polazni": "Polazni test",
                                         "aplikacija": "Naša aplikacija", "u_prva_tri": "Pravi uzrok u prva tri",
                                         "ukupno": "Ukupno"}), hide_index=True, width="stretch")
        st.caption("Ocenu računa posebna skripta ocena/oceni.py iz fajla sa odgovorima; aplikacija odgovore ne čita. "
                   "Pravila su podešena na ovih 25 slučajeva – pravi test je na novom skupu podataka.")
    else:
        st.caption("Pokrenite  py ocena/oceni.py  da biste videli tačnost.")


def preuzmi(df, ime):
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    st.download_button("Preuzmi Excel", buf.getvalue(), f"{ime}.xlsx", key=ime)


def oboji(v):
    return {"NOK": "background-color: #F7C1C1", "OK": "background-color: #EAF3DE",
            "X": "background-color: #EAF3DE", "V": "background-color: #FAC775"}.get(v, "")


# ---------- kartica Dokumenti ----------
with dokumenti:
    vrsta = st.radio("Dokument", ["Log zastoja", "Dnevne liste", "Godišnje liste", "PDCA", "History of WI"],
                     horizontal=True, key="dok_vrsta")
    imena = {s: f"{s} – {opis}" for s, opis in STANICE.items()}

    if vrsta == "Log zastoja":
        c1, c2 = st.columns([1, 2])
        stanica = c1.selectbox("Stanica", [""] + list(STANICE), format_func=lambda s: imena.get(s, "Sve stanice"))
        opseg = c2.date_input("Period", (date.fromisoformat(od[:10]), date.fromisoformat(do[:10])))
        if len(opseg) == 2:
            df = izvor.log_zastoja(str(opseg[0]), str(opseg[1]), stanica or None)
            df = df[df["Line Stops"].notna()]
            prikaz = df[["vreme", "Shift", "Line Stops", "Time Stop (min)", "T3", "OK", "OEE_Data"]].rename(columns={
                "vreme": "Vreme", "Shift": "Ekipa", "Line Stops": "Vrsta zastoja", "Time Stop (min)": "Minuta",
                "T3": "Opis", "OEE_Data": "OEE %"})
            st.caption(f"{len(prikaz)} zapisa · {prikaz['Minuta'].sum():.0f} minuta zastoja")
            st.dataframe(tekst(prikaz, osim=("Minuta",)), hide_index=True, width="stretch", height=520)
            preuzmi(prikaz, "log_zastoja")

    elif vrsta == "Dnevne liste":
        c1, c2 = st.columns([2, 1])
        stanica = c1.selectbox("Stanica", list(STANICE), format_func=imena.get)
        mesec = c2.selectbox("Mesec", [(2026, 9), (2026, 10), (2026, 11)], format_func=lambda m: f"{m[1]:02d}.{m[0]}")
        tabela, dani = izvor.dnevna_lista(stanica, *mesec)
        if tabela.empty:
            st.warning("Nema dnevne liste za ovu stanicu.")
        else:
            st.dataframe(tabela.style.map(oboji), hide_index=True, width="stretch")
            st.caption("Komentari i potpis smene po danima")
            st.dataframe(dani, width="stretch")
            preuzmi(tabela, f"dnevna_lista_{stanica}_{mesec[1]:02d}")

    elif vrsta == "Godišnje liste":
        stanica = st.selectbox("Stanica", [s for s in STANICE if s != "S00"], format_func=imena.get)
        tabela = izvor.godisnja_lista(stanica)
        nedelje = [c for c in tabela.columns if c.isdigit() and 36 <= int(c) <= 47]
        tabela = tabela[["br", "stavka", "ucestalost"] + nedelje]
        st.caption("Nedelje 36–47 (period podataka). X = urađeno, V = vanredno, "
                   "prazno = nije urađeno ili nije planirano te nedelje.")
        st.dataframe(tabela.style.map(oboji), hide_index=True, width="stretch")
        preuzmi(tabela, f"godisnja_lista_{stanica}")

    elif vrsta == "PDCA":
        c1, c2 = st.columns(2)
        lista = c1.selectbox("List", ["Stator", "Tehnicari"])
        stanica = c2.selectbox("Stanica ", [""] + list(STANICE), format_func=lambda s: imena.get(s, "Sve stanice"))
        df = izvor.pdca(lista, stanica or None)
        prikaz = df[["datum", "br", "opis", "uzrok", "akcija", "ko", "planirano", "status"]].rename(columns={
            "datum": "Datum", "br": "Br.", "opis": "Devijacija", "uzrok": "Uzrok", "akcija": "Akcija",
            "ko": "Odgovoran", "planirano": "Planirano", "status": "Status"})
        st.dataframe(tekst(prikaz, osim=("Status",)), hide_index=True,
                     width="stretch", height=520, column_config={"Status": st.column_config.ProgressColumn(min_value=0, max_value=1, format="percent")})
        preuzmi(prikaz, f"pdca_{lista}")

    else:
        st.dataframe(tekst(izvor.history_wi()), hide_index=True, width="stretch")