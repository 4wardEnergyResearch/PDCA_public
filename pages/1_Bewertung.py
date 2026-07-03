"""Frontend - Multi-Step Bewertung durch Nutzer:innen."""
from __future__ import annotations

import random

import streamlit as st

from app import db, ui

st.set_page_config(page_title="Bewertung - PDCA4Future", layout="wide")
ui.show_logo()
st.title("Szenario-Bewertung")

# ---------- Daten laden ----------------------------------------------------
scenarios = [dict(r) for r in db.list_scenarios()]
all_questions = [dict(r) for r in db.list_questions()]
user_groups = [dict(r) for r in db.list_user_groups()]

if not scenarios:
    st.error("Es sind keine Szenarien hinterlegt. Bitte im Backend anlegen.")
    st.stop()
if not all_questions:
    st.error("Es sind keine Fragen hinterlegt. Bitte im Backend anlegen.")
    st.stop()
if not user_groups:
    st.error("Es sind keine Nutzer:innengruppen hinterlegt. Bitte im Backend anlegen.")
    st.stop()

# ---------- Session-State Defaults -----------------------------------------
if "bw_step" not in st.session_state:
    st.session_state.bw_step = 0
if "bw_group_id" not in st.session_state:
    st.session_state.bw_group_id = None
if "bw_ratings" not in st.session_state:
    st.session_state.bw_ratings = {}   # (q_id, s_id) -> 1..5

# Pro Bewertung wird je Handlungsfeld nur EINE zufällige Frage gestellt.
# Über viele Teilnehmer:innen mittelt sich das aus. Die Auswahl bleibt für
# die Dauer einer Bewertung stabil (in der Session gespeichert) und wird beim
# Absenden neu gewürfelt.
if "bw_questions" not in st.session_state:
    by_hf: dict[int, list[dict]] = {}
    for q in all_questions:
        by_hf.setdefault(int(q["handlungsfeld_id"]), []).append(q)
    st.session_state.bw_questions = [random.choice(qs) for qs in by_hf.values()]

questions = st.session_state.bw_questions

step = st.session_state.bw_step
last_step = len(questions)            # 0 = Gruppenwahl, 1..N = Fragen, N+1 = Abschluss

# ---------- Fortschrittsanzeige -------------------------------------------
progress = step / (last_step + 1)
if step == 0:
    progress_text = "Start – Nutzer:innengruppe wählen"
elif step <= last_step:
    progress_text = f"Frage {step} von {last_step}"
else:
    progress_text = "Bewertung abschließen"
st.progress(min(progress, 1.0), text=progress_text)

# ---------- Schritt 0: Szenarien-Vorstellung + Nutzergruppe ----------------
if step == 0:
    st.subheader("Die Szenarien im Überblick")
    st.caption(
        "Bitte verschaffen Sie sich zuerst einen Überblick über die Szenarien. "
        "Sie können diese Darstellung später jederzeit über den Info-Button öffnen."
    )
    viz_path = ui.visualisierung_path()
    if viz_path is not None:
        st.image(str(viz_path), width="stretch")
    else:
        st.info("Die Szenarien-Visualisierung ist derzeit nicht hinterlegt.")
    st.divider()

    st.subheader("Bevor es losgeht: Zu welcher Nutzer:innengruppe gehören Sie?")
    options = {f"{g['name']}": int(g["id"]) for g in user_groups}
    initial = list(options.keys())[0]
    chosen = st.radio("Nutzer:innengruppe", list(options.keys()), index=0, key="bw_group_radio")
    st.session_state.bw_group_id = options[chosen]
    st.write("")
    if st.button("Bewertung starten ->", type="primary"):
        st.session_state.bw_step = 1
        st.rerun()

# ---------- Schritt 1..N: Fragen ------------------------------------------
elif 1 <= step <= last_step:
    q = questions[step - 1]
    hf_name = q["handlungsfeld_name"]

    # Info-Button: Szenarien-Visualisierung jederzeit aufrufbar.
    viz_path = ui.visualisierung_path()
    if viz_path is not None:
        with st.popover("ℹ️ Szenarien ansehen"):
            st.image(str(viz_path), width="stretch")

    st.caption(f"Handlungsfeld: **{hf_name}**")
    st.markdown(f"### {q['text']}")
    st.caption("Skala: 1 = trifft gar nicht zu, 5 = trifft voll zu")

    cols = st.columns(len(scenarios))
    for col, s in zip(cols, scenarios):
        with col:
            st.markdown(f"**{s['name']}**")
            key = (int(q["id"]), int(s["id"]))
            current = st.session_state.bw_ratings.get(key)
            options = [1, 2, 3, 4, 5]
            idx = options.index(current) if current in options else None
            chosen = st.radio(
                "Bewertung",
                options=options,
                index=idx,
                horizontal=True,
                label_visibility="collapsed",
                key=f"rating_{q['id']}_{s['id']}",
            )
            if chosen is not None:
                st.session_state.bw_ratings[key] = int(chosen)

    st.write("")
    nav1, nav2, _ = st.columns([1, 1, 4])
    with nav1:
        if st.button("<- Zurück", disabled=(step == 1)):
            st.session_state.bw_step = step - 1
            st.rerun()
    with nav2:
        # Nur weiterklicken, wenn alle 3 Szenarien beantwortet sind
        all_answered = all(
            (int(q["id"]), int(s["id"])) in st.session_state.bw_ratings for s in scenarios
        )
        if st.button("Weiter ->", type="primary", disabled=not all_answered):
            st.session_state.bw_step = step + 1
            st.rerun()
        if not all_answered:
            st.caption("Bitte für alle Szenarien bewerten, um fortzufahren.")

# ---------- Schritt N+1: Abschluss ----------------------------------------
else:
    st.subheader("Bewertung abschließen")
    n_q = len(questions)
    n_s = len(scenarios)
    n_total = n_q * n_s
    answered = len(st.session_state.bw_ratings)
    st.write(f"Sie haben **{answered} von {n_total}** Einzelbewertungen abgegeben.")
    if answered < n_total:
        st.warning("Es fehlen noch Bewertungen. Bitte zurückgehen und ergänzen.")
    else:
        st.success("Alle Bewertungen liegen vor.")

    col_back, col_submit, _ = st.columns([1, 1, 4])
    with col_back:
        if st.button("<- Zurück"):
            st.session_state.bw_step = step - 1
            st.rerun()
    with col_submit:
        if st.button("Bewertung absenden", type="primary", disabled=(answered < n_total)):
            db.save_response(int(st.session_state.bw_group_id), dict(st.session_state.bw_ratings))
            # Eigene Bewertung für den persönlichen Vergleich auf der
            # Ergebnisseite behalten (Kopie vor dem Reset).
            st.session_state.my_group_id = int(st.session_state.bw_group_id)
            st.session_state.my_ratings = dict(st.session_state.bw_ratings)
            # Reset des Eingabe-Workflows (Fragen werden neu gewürfelt)
            st.session_state.bw_step = 0
            st.session_state.bw_group_id = None
            st.session_state.bw_ratings = {}
            del st.session_state["bw_questions"]
            st.balloons()
            st.success("Vielen Dank! Ihre Bewertung wurde gespeichert.")
            st.page_link("pages/2_Ergebnisse.py", label="Ergebnisse ansehen ->")
