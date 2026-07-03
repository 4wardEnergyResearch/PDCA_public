"""Backend (Admin) - Pflege von Szenarien, Handlungsfeldern, Fragen, Gewichtungen.

Enthält außerdem die vollständige Auswertung MIT Score-Zahlenwerten. Diese sind
ausschließlich hier (passwortgeschützt) einsehbar – die öffentliche
Ergebnisseite zeigt nur visuelle Vergleiche ohne Zahlen.
"""
from __future__ import annotations

import math

import pandas as pd
import plotly.express as px
import streamlit as st

from app import auth, db, scoring, ui

st.set_page_config(page_title="Backend - PDCA4Future", layout="wide")
ui.show_logo()
st.title("Backend (Admin)")

# ---------- Login ----------------------------------------------------------

if not st.session_state.get("is_admin", False):
    st.info("Diese Seite ist passwortgeschützt. Default beim ersten Start: **admin**")
    pw = st.text_input("Admin-Passwort", type="password")
    if st.button("Anmelden", type="primary"):
        hashed = db.get_setting("admin_password_hash", "")
        if auth.verify_password(pw, hashed or ""):
            st.session_state.is_admin = True
            st.rerun()
        else:
            st.error("Falsches Passwort.")
    st.stop()

with st.sidebar:
    if st.button("Abmelden"):
        st.session_state.is_admin = False
        st.rerun()

# ---------- Tabs -----------------------------------------------------------

(
    tab_eval, tab_scen, tab_hf, tab_q, tab_ug, tab_ratio, tab_brand, tab_data
) = st.tabs(
    [
        "Auswertung (Scores)",
        "Szenarien",
        "Handlungsfelder",
        "Fragen",
        "Nutzer:innengruppen",
        "Score-Verhältnis",
        "Logos & Bilder",
        "Daten",
    ]
)

# ---------- Auswertung (Scores) --------------------------------------------

with tab_eval:
    st.subheader("Auswertung mit Score-Zahlenwerten")
    st.caption(
        "Diese Scores sind nur im Backend sichtbar. Die öffentliche "
        "Ergebnisseite zeigt ausschließlich visuelle Vergleiche ohne Zahlen."
    )

    if not db.list_scenarios():
        st.info("Keine Szenarien hinterlegt.")
    else:
        eval_groups = [dict(r) for r in db.list_user_groups()]
        eval_options: dict[str, int | None] = {"Alle Gruppen": None}
        for g in eval_groups:
            eval_options[g["name"]] = int(g["id"])

        col_f, col_m = st.columns([2, 3])
        with col_f:
            eval_label = st.selectbox(
                "Filter Nutzer:innengruppe", list(eval_options.keys()), key="eval_filter"
            )
        with col_m:
            st.metric("Bewertungen gesamt", db.count_responses())
        eval_ug_id = eval_options[eval_label]

        eval_scores = scoring.compute_scenario_scores(user_group_id=eval_ug_id)
        if not eval_scores:
            st.info("Keine Daten.")
        else:
            handlungsfelder = [dict(r) for r in db.list_handlungsfelder()]
            hf_lookup = {int(h["id"]): h["name"] for h in handlungsfelder}

            # Gesamtscore-Tabelle (mit Zahlen)
            st.markdown(f"**Gesamtscore je Szenario – {eval_label}**")
            main_df = pd.DataFrame(
                [
                    {
                        "Szenario": s.name,
                        "Quantitativ": round(s.quant_score, 2),
                        "Qualitativ": "-" if math.isnan(s.qual_score) else round(s.qual_score, 2),
                        "Final": round(
                            s.final_score if not math.isnan(s.final_score) else s.quant_score, 2
                        ),
                    }
                    for s in eval_scores
                ]
            )
            fig = px.bar(
                main_df,
                x="Final",
                y="Szenario",
                orientation="h",
                range_x=[0, 10],
                text=main_df["Final"].astype(str),
                color="Szenario",
                color_discrete_sequence=ui.CHART_COLORS,
                height=80 + 60 * len(eval_scores),
            )
            fig.update_traces(textposition="outside")
            fig.update_layout(showlegend=False, xaxis_title="Score (1-10)", yaxis_title="",
                              margin=dict(l=20, r=40, t=10, b=20))
            st.plotly_chart(ui.style_chart(fig), width="stretch")
            st.dataframe(main_df, width="stretch", hide_index=True)

            # Aufschlüsselung nach Handlungsfeld
            if hf_lookup:
                st.markdown("**Aufschlüsselung nach Handlungsfeld**")
                hf_rows = []
                for s in eval_scores:
                    row = {"Szenario": s.name}
                    for hf_id, hf_name in hf_lookup.items():
                        v = s.hf_scores.get(hf_id, float("nan"))
                        row[hf_name] = "-" if math.isnan(v) else round(v, 2)
                    hf_rows.append(row)
                st.dataframe(pd.DataFrame(hf_rows), width="stretch", hide_index=True)

            # Aufschlüsselung nach Nutzer:innengruppe
            breakdown = scoring.compute_group_breakdown()
            if breakdown:
                st.markdown("**Aufschlüsselung nach Nutzer:innengruppe**")
                ug_lookup = {int(g["id"]): g["name"] for g in eval_groups}
                grp_rows = []
                for ug_id, group_scores in breakdown.items():
                    by_name = {gs.name: gs for gs in group_scores}
                    row = {"Nutzer:innengruppe": ug_lookup.get(ug_id, f"#{ug_id}")}
                    for s in eval_scores:
                        gs = by_name.get(s.name)
                        if gs is None:
                            row[s.name] = "-"
                        else:
                            fin = gs.final_score if not math.isnan(gs.final_score) else gs.quant_score
                            row[s.name] = round(fin, 2)
                    grp_rows.append(row)
                st.dataframe(pd.DataFrame(grp_rows), width="stretch", hide_index=True)

# ---------- Szenarien ------------------------------------------------------

with tab_scen:
    st.subheader("Szenarien & Kosten")
    st.caption(
        "CAPEX = Investitionskosten, OPEX = jährliche Betriebskosten. "
        "THG-Faktor: 1.0 = Neubau-Referenz, z.B. 0.56 für Minimalsanierung "
        "(Anteil der THG-Emissionen gegenüber Neubau)."
    )

    scen_rows = [dict(r) for r in db.list_scenarios()]
    df = pd.DataFrame(scen_rows)
    if not df.empty:
        df = df[["id", "name", "capex", "opex_betrieb", "ghg_factor", "sort_order"]]

    edited = st.data_editor(
        df,
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        key="scen_editor",
        column_config={
            "id": st.column_config.NumberColumn("ID", disabled=True),
            "name": st.column_config.TextColumn("Name", required=True),
            "capex": st.column_config.NumberColumn("CAPEX (EUR)", min_value=0.0, format="%.0f"),
            "opex_betrieb": st.column_config.NumberColumn("OPEX Betriebskosten (EUR/a)", min_value=0.0, format="%.0f"),
            "ghg_factor": st.column_config.NumberColumn(
                "THG-Faktor (rel. zu Neubau=1)", min_value=0.0, max_value=1.5, step=0.01, format="%.2f"
            ),
            "sort_order": st.column_config.NumberColumn("Reihenfolge", min_value=0, step=1),
        },
    )

    if st.button("Szenarien speichern", type="primary", key="save_scen"):
        existing_ids = {r["id"] for r in scen_rows}
        edited_ids = set()
        for _, row in edited.iterrows():
            try:
                name = (row.get("name") or "").strip()
                if not name:
                    continue
                capex = float(row.get("capex") or 0)
                ob = float(row.get("opex_betrieb") or 0)
                ghg = float(row.get("ghg_factor") or 1.0)
                so = int(row.get("sort_order") or 0)
                sid = row.get("id")
                sid_int = int(sid) if pd.notna(sid) else None
                if sid_int and sid_int in existing_ids:
                    db.upsert_scenario(sid_int, name, capex, ob, ghg, so)
                    edited_ids.add(sid_int)
                else:
                    new_id = db.upsert_scenario(None, name, capex, ob, ghg, so)
                    edited_ids.add(new_id)
            except Exception as e:
                st.error(f"Zeile übersprungen: {e}")
        for removed in existing_ids - edited_ids:
            db.delete_scenario(removed)
        st.success("Gespeichert.")
        st.rerun()

# ---------- Handlungsfelder ------------------------------------------------

with tab_hf:
    st.subheader("Handlungsfelder & Gewichtung")
    st.caption(
        "Die Gewichte werden bei der Berechnung automatisch normalisiert (Summe = 1). "
        "Du kannst sie auch direkt als Anteile (z.B. 0.2 = 20 %) eingeben."
    )

    hf_rows = [dict(r) for r in db.list_handlungsfelder()]
    df_hf = pd.DataFrame(hf_rows)
    if not df_hf.empty:
        df_hf = df_hf[["id", "name", "weight", "sort_order"]]

    edited_hf = st.data_editor(
        df_hf,
        num_rows="fixed",
        hide_index=True,
        width="stretch",
        key="hf_editor",
        column_config={
            "id": st.column_config.NumberColumn("ID", disabled=True),
            "name": st.column_config.TextColumn("Name", required=True),
            "weight": st.column_config.NumberColumn("Gewicht", min_value=0.0, max_value=1.0, step=0.05, format="%.2f"),
            "sort_order": st.column_config.NumberColumn("Reihenfolge", min_value=0, step=1),
        },
    )

    total = float(edited_hf["weight"].fillna(0).sum()) if not edited_hf.empty else 0
    st.write(f"**Summe der Gewichte:** {total:.2f}")
    if abs(total - 1.0) > 0.01 and total > 0:
        st.warning("Die Summe ist nicht 1.0 - wird bei der Berechnung automatisch normalisiert.")

    if st.button("Handlungsfelder speichern", type="primary", key="save_hf"):
        for _, row in edited_hf.iterrows():
            hf_id = int(row["id"])
            db.update_handlungsfeld(
                hf_id,
                (row["name"] or "").strip(),
                float(row["weight"] or 0),
                int(row["sort_order"] or 0),
            )
        st.success("Gespeichert.")
        st.rerun()

# ---------- Fragen ---------------------------------------------------------

with tab_q:
    st.subheader("Fragen pro Handlungsfeld")
    st.caption(
        "Drei Fragen je Handlungsfeld. Sie werden im Frontend mit der Antwortskala "
        "1 = trifft nicht zu bis 5 = trifft voll zu angezeigt."
    )

    for hf in db.list_handlungsfelder():
        with st.expander(f"**{hf['name']}**", expanded=False):
            qs = db.list_questions_for_hf(int(hf["id"]))
            with st.form(key=f"q_form_{hf['id']}"):
                new_texts: dict[int, str] = {}
                for q in qs:
                    new_texts[int(q["id"])] = st.text_area(
                        f"Frage {int(q['sort_order']) + 1}",
                        value=q["text"],
                        key=f"q_{q['id']}",
                        height=60,
                    )
                if st.form_submit_button("Fragen speichern", type="primary"):
                    for q_id, text in new_texts.items():
                        db.update_question(q_id, text.strip())
                    st.success("Gespeichert.")

# ---------- Nutzergruppen --------------------------------------------------

with tab_ug:
    st.subheader("Nutzer:innengruppen")
    groups = db.list_user_groups()
    for g in groups:
        col1, col2 = st.columns([4, 1])
        col1.write(f"- {g['name']}")
        if col2.button("Löschen", key=f"del_ug_{g['id']}"):
            db.delete_user_group(int(g["id"]))
            st.rerun()

    st.divider()
    new_name = st.text_input("Neue Gruppe hinzufügen", key="new_ug_name")
    if st.button("Hinzufügen", key="add_ug"):
        name = (new_name or "").strip()
        if name:
            try:
                db.add_user_group(name)
                st.rerun()
            except Exception as e:
                st.error(str(e))

# ---------- Score-Verhältnis -----------------------------------------------

with tab_ratio:
    st.subheader("Score-Verhältnis quantitativ / qualitativ")
    current = float(db.get_setting("quant_qual_ratio") or "0.4")
    new_ratio = st.slider(
        "Gewicht quantitativ (CAPEX, OPEX, THG)",
        min_value=0.0,
        max_value=1.0,
        value=current,
        step=0.05,
        help="Restanteil entfällt auf den qualitativen Score aus der Umfrage.",
    )
    st.caption(f"Anteil qualitativ: {1 - new_ratio:.2f}")

    if st.button("Verhältnis speichern", type="primary", key="save_ratio"):
        db.set_setting("quant_qual_ratio", f"{new_ratio:.4f}")
        st.success("Gespeichert.")

    st.divider()
    st.subheader("Projektname")
    pname = st.text_input("Projektname", value=db.get_setting("project_name", "PDCA4Future Bewertung"))
    if st.button("Projektname speichern", key="save_pname"):
        db.set_setting("project_name", pname)
        st.success("Gespeichert.")

# ---------- Logos & Bilder -------------------------------------------------

with tab_brand:
    st.subheader("Logos & Szenario-Bild")
    st.caption(
        "Hochgeladene Dateien ersetzen die mitgelieferten Standard-Bilder – "
        "in der App und im PDF. Empfohlen: PNG oder JPG mit transparentem bzw. "
        "weißem Hintergrund."
    )
    _img_types = ["png", "jpg", "jpeg", "webp"]

    # --- Szenario-Überblicksbild ---
    st.markdown("#### Szenario-Überblicksbild")
    st.caption(
        "Wird vor der Bewertung gezeigt, ist während der Fragen per Info-Button "
        "aufrufbar und erscheint am Anfang des Ergebnis-PDFs."
    )
    cur_viz = ui.visualisierung_path()
    if cur_viz is not None and cur_viz.exists():
        st.image(str(cur_viz), width=420, caption="Aktuell hinterlegt")
    else:
        st.info("Derzeit kein Szenario-Bild hinterlegt.")
    viz_file = st.file_uploader(
        "Neues Szenario-Bild hochladen", type=_img_types, key="up_viz"
    )
    cviz1, cviz2, _ = st.columns([1, 1, 2])
    if cviz1.button("Szenario-Bild speichern", type="primary",
                    key="save_viz", disabled=viz_file is None):
        ui.save_visualisierung(viz_file)
        st.success("Szenario-Bild aktualisiert.")
        st.rerun()
    if cviz2.button("Auf Standard zurücksetzen", key="reset_viz"):
        ui.reset_branding("visualisierung")
        st.success("Auf Standard zurückgesetzt.")
        st.rerun()

    st.divider()

    # --- Fördergeber-Logos ---
    st.markdown("#### Fördergeber-Logos")
    st.caption("Im PDF bewusst klein dargestellt. Mehrere Logos möglich.")
    cur_funders = ui.funder_logos()
    if cur_funders:
        st.image([str(p) for p in cur_funders], width=140)
    else:
        st.info("Derzeit keine Fördergeber-Logos hinterlegt.")
    funder_files = st.file_uploader(
        "Neue Fördergeber-Logos hochladen (ersetzt alle bisherigen)",
        type=_img_types, accept_multiple_files=True, key="up_funder",
    )
    cf1, cf2, _ = st.columns([1, 1, 2])
    if cf1.button("Fördergeber-Logos speichern", type="primary",
                  key="save_funder", disabled=not funder_files):
        ui.save_funder_logos(funder_files)
        st.success("Fördergeber-Logos aktualisiert.")
        st.rerun()
    if cf2.button("Auf Standard zurücksetzen", key="reset_funder"):
        ui.reset_branding("funder")
        st.success("Auf Standard zurückgesetzt.")
        st.rerun()

    st.divider()

    # --- Projektpartner-Logos ---
    st.markdown("#### Projektpartner-Logos")
    st.caption(
        "Das **erste** Logo erscheint im PDF unten links und wird am größten "
        "dargestellt. Reihenfolge = Upload-Reihenfolge. Mehrere Logos möglich."
    )
    cur_partners = ui.partner_logos()
    if cur_partners:
        st.image([str(p) for p in cur_partners], width=140)
    else:
        st.info("Derzeit keine Projektpartner-Logos hinterlegt.")
    partner_files = st.file_uploader(
        "Neue Projektpartner-Logos hochladen (ersetzt alle bisherigen)",
        type=_img_types, accept_multiple_files=True, key="up_partner",
    )
    cp1, cp2, _ = st.columns([1, 1, 2])
    if cp1.button("Projektpartner-Logos speichern", type="primary",
                  key="save_partner", disabled=not partner_files):
        ui.save_partner_logos(partner_files)
        st.success("Projektpartner-Logos aktualisiert.")
        st.rerun()
    if cp2.button("Auf Standard zurücksetzen", key="reset_partner"):
        ui.reset_branding("partner")
        st.success("Auf Standard zurückgesetzt.")
        st.rerun()

# ---------- Daten ----------------------------------------------------------

with tab_data:
    st.subheader("Bewertungs-Daten")
    n = db.count_responses()
    by_group = db.count_responses_by_group()
    st.metric("Anzahl Bewertungen gesamt", n)

    if by_group:
        st.write("**Pro Nutzergruppe:**")
        ug_lookup = {int(g["id"]): g["name"] for g in db.list_user_groups()}
        for gid, count in by_group.items():
            st.write(f"- {ug_lookup.get(gid, f'#{gid}')}: {count}")

    csv_data = db.export_responses_csv()
    st.download_button(
        "Antworten als CSV exportieren",
        data=csv_data.encode("utf-8-sig"),
        file_name="pdca_responses.csv",
        mime="text/csv",
        disabled=(n == 0),
    )

    st.divider()
    st.subheader("Antworten löschen")
    confirm = st.text_input("Zum Löschen 'LOESCHEN' eingeben", key="confirm_del")
    if st.button("Alle Antworten endgültig löschen", type="secondary"):
        if confirm == "LOESCHEN":
            db.delete_all_responses()
            st.success("Alle Antworten gelöscht.")
            st.rerun()
        else:
            st.error("Bestätigung fehlt.")

    st.divider()
    st.subheader("Admin-Passwort ändern")
    with st.form("change_pw"):
        old = st.text_input("Aktuelles Passwort", type="password")
        new = st.text_input("Neues Passwort", type="password")
        new2 = st.text_input("Neues Passwort wiederholen", type="password")
        if st.form_submit_button("Passwort ändern", type="primary"):
            current_hash = db.get_setting("admin_password_hash", "")
            if not auth.verify_password(old, current_hash or ""):
                st.error("Aktuelles Passwort falsch.")
            elif not new or new != new2:
                st.error("Neue Passwörter stimmen nicht überein oder sind leer.")
            else:
                db.set_setting("admin_password_hash", auth.hash_password(new))
                st.success("Passwort geändert.")
