"""Streamlit-Einstiegspunkt für das PDCA4Future-Tool."""
from __future__ import annotations

import streamlit as st

from app import db, seed, ui


def _bootstrap() -> None:
    db.init_schema()
    seed.seed_if_empty()


def main() -> None:
    st.set_page_config(
        page_title="PDCA4Future - Bewertungstool",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    ui.show_logo()

    _bootstrap()

    project_name = db.get_setting("project_name", "PDCA4Future Bewertung")

    ui.hero(
        project_name,
        "Das Planungs- und Bewertungstool für Sanierungs- und Bau-Szenarien: "
        "quantitative Kennzahlen (CAPEX, OPEX, THG-Reduktion) und qualitative "
        "Bewertungen aus Nutzer:innenbefragungen ergeben einen "
        "Umweltrentabilitätsscore je Szenario.",
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        with st.container(border=True):
            st.subheader("📝 Bewertung abgeben")
            st.write("Nutzer:innen beantworten 15 Fragen zu drei Szenarien.")
            st.page_link("pages/1_Bewertung.py", label="Zur Bewertung", icon="📝")
    with col2:
        with st.container(border=True):
            st.subheader("📊 Ergebnisse ansehen")
            st.write("Score 1-10 pro Szenario inkl. Drill-Down und PDF-Export.")
            st.page_link("pages/2_Ergebnisse.py", label="Zu den Ergebnissen", icon="📊")
    with col3:
        with st.container(border=True):
            st.subheader("⚙️ Backend (Admin)")
            st.write("Szenarien, Gewichtungen, Fragen und Einstellungen pflegen.")
            st.page_link("pages/9_Backend.py", label="Zum Backend", icon="⚙️")

    with st.sidebar:
        st.markdown("### Anzahl Bewertungen")
        st.metric("Eingegangen", db.count_responses())


if __name__ == "__main__":
    main()
