"""Frontend - Ergebnisanzeige für Teilnehmer:innen.

Bewusst OHNE Score-Zahlenwerte ("Hintergrund-Scores"): gezeigt wird nur ein
visueller Vergleich des eigenen Ergebnisses mit der eigenen Nutzer:innengruppe
sowie eine Auswertung über alle Nutzer:innengruppen hinweg (auf Basis des
Final-Scores). Die konkreten Score-Werte sind im Backend einsehbar; die eigenen
Ergebnis-Scores zusätzlich im PDF-Export.
"""
from __future__ import annotations

import math

import pandas as pd
import plotly.express as px
import streamlit as st

from app import db, scoring, ui
from app.pdf_export import build_pdf

st.set_page_config(page_title="Ergebnisse - PDCA4Future", layout="wide")
ui.show_logo()
st.title("Ergebnisse")

BOLD_COLORS = ui.CHART_COLORS


def _final_of(s) -> float:
    """Final-Score, fällt auf den quantitativen Score zurück, wenn qual nan."""
    return s.final_score if not math.isnan(s.final_score) else s.quant_score


# ---------- Datenstand prüfen ---------------------------------------------
if not db.list_scenarios():
    st.error("Keine Szenarien hinterlegt. Bitte im Backend anlegen.")
    st.stop()

scenarios = [dict(r) for r in db.list_scenarios()]
scenario_names = [s["name"] for s in scenarios]
id_to_name = {int(s["id"]): s["name"] for s in scenarios}

user_groups = [dict(r) for r in db.list_user_groups()]
ug_lookup = {int(g["id"]): g["name"] for g in user_groups}


# ---------- Hilfsfunktion: Diagramm ohne Zahlenwerte ----------------------
def _comparison_chart(df: pd.DataFrame):
    """Gruppiertes Balkendiagramm (Final-Score) ohne sichtbare Zahlen."""
    fig = px.bar(
        df.dropna(subset=["Wert"]),
        x="Wert",
        y="Szenario",
        color="Reihe",
        color_discrete_sequence=BOLD_COLORS,
        orientation="h",
        barmode="group",
        range_x=[0, 10],
        height=120 + 38 * df["Szenario"].nunique() * max(df["Reihe"].nunique(), 1),
    )
    # Keine Zahlenwerte: x-Achse und Hover-Werte ausblenden.
    fig.update_xaxes(showticklabels=False, title="", range=[0, 10])
    fig.update_yaxes(title="")
    fig.update_traces(hovertemplate="%{y} – %{fullData.name}<extra></extra>")
    fig.update_layout(legend_title_text="", margin=dict(l=20, r=20, t=10, b=10))
    return ui.style_chart(fig)


# ---------- Auswertung pro Gruppe (Final-Score, je Szenario) --------------
group_breakdown = scoring.compute_group_breakdown()
group_final_by_name: dict[str, dict[str, float]] = {}
for ug_id, scores in group_breakdown.items():
    name = ug_lookup.get(ug_id, f"#{ug_id}")
    group_final_by_name[name] = {s.name: _final_of(s) for s in scores}

# ==========================================================================
# 1) Mein Ergebnis im Vergleich zu meiner Nutzer:innengruppe
# ==========================================================================
st.subheader("Mein Ergebnis im Vergleich zu meiner Nutzer:innengruppe")

my_ratings = st.session_state.get("my_ratings")
my_group_id = st.session_state.get("my_group_id")
my_group_name = ug_lookup.get(my_group_id) if my_group_id is not None else None

my_final_by_name: dict[str, float] = {}
my_personal_rows: list[dict] = []

if my_ratings:
    personal = scoring.compute_personal_scores(my_ratings)
    for sid, vals in personal.items():
        if sid not in id_to_name:
            continue
        name = id_to_name[sid]
        my_final_by_name[name] = vals["final"]
        my_personal_rows.append({
            "Szenario": name,
            "Quantitativ": round(vals["quant"], 2),
            "Qualitativ": "-" if math.isnan(vals["qual"]) else round(vals["qual"], 2),
            "Final": round(vals["final"], 2),
        })
    # In Szenario-Reihenfolge bringen.
    my_personal_rows.sort(key=lambda r: scenario_names.index(r["Szenario"]))

    group_vals = group_final_by_name.get(my_group_name or "", {})
    st.caption(
        f"Ihr eigenes Ergebnis (Final-Score) im Vergleich zum Durchschnitt Ihrer "
        f"Nutzer:innengruppe **{my_group_name or '-'}** "
        f"(längere Balken = besser bewertetes Szenario)."
    )
    rows = []
    for name in scenario_names:
        rows.append({"Szenario": name, "Reihe": "Mein Ergebnis",
                     "Wert": my_final_by_name.get(name)})
        rows.append({"Szenario": name, "Reihe": "Meine Gruppe (Ø)",
                     "Wert": group_vals.get(name)})
    df_me = pd.DataFrame(rows)
    if df_me["Wert"].notna().any():
        st.plotly_chart(_comparison_chart(df_me), width="stretch")
    else:
        st.info("Für den Vergleich liegen noch keine auswertbaren Daten vor.")
else:
    st.info(
        "Es liegt noch keine eigene Bewertung aus dieser Sitzung vor. "
        "Bitte zuerst eine Bewertung abgeben, um den persönlichen Vergleich zu sehen."
    )
    st.page_link("pages/1_Bewertung.py", label="Zur Bewertung ->")

# ==========================================================================
# 2) Auswertung über alle Nutzer:innengruppen
# ==========================================================================
st.divider()
st.subheader("Auswertung über alle Nutzer:innengruppen")

if not group_final_by_name:
    st.info("Es liegen noch keine Bewertungen vor.")
else:
    st.caption(
        "Vergleich der Szenarien (Final-Score) je Nutzer:innengruppe "
        "(längere Balken = besser bewertetes Szenario)."
    )
    rows = []
    for gname, vals in group_final_by_name.items():
        for name in scenario_names:
            rows.append({"Szenario": name, "Reihe": gname, "Wert": vals.get(name)})
    df_all = pd.DataFrame(rows)
    if df_all["Wert"].notna().any():
        st.plotly_chart(_comparison_chart(df_all), width="stretch")
    else:
        st.info("Es liegen noch keine auswertbaren Bewertungen vor.")

# ==========================================================================
# PDF-Export (Vergleichsgrafiken ohne Zahlen + eigene Ergebnis-Scores + Logos)
# ==========================================================================
st.divider()
st.subheader("PDF-Export")
st.caption(
    "Das PDF enthält die Vergleichsgrafiken, Ihre eigenen Ergebnis-Scores "
    "(qualitativ & quantitativ) sowie alle Projekt-Logos."
)

pdf_bytes = build_pdf(
    project_name=db.get_setting("project_name", "PDCA4Future Bewertung"),
    scenario_names=scenario_names,
    my_group_label=my_group_name,
    my_final=my_final_by_name or None,
    my_personal=my_personal_rows or None,
    group_final=group_final_by_name,
)
st.download_button(
    "Ergebnis als PDF herunterladen",
    data=pdf_bytes,
    file_name="pdca_ergebnis.pdf",
    mime="application/pdf",
)
