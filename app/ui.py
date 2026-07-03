"""Gemeinsame UI-Bausteine: Branding, Hero-Banner und Diagramm-Styling."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
LOGO_PATH = ROOT_DIR / "assets" / "logo.png"

# Im Backend hochgeladene Branding-Dateien (Szenario-Bild, Fördergeber- und
# Partnerlogos) liegen hier und haben Vorrang vor den mitgelieferten Defaults.
# Der Ordner liegt unter data/, bleibt also pro Installation erhalten.
BRANDING_DIR = ROOT_DIR / "data" / "branding"

# Default-Szenarien-Visualisierung (Überblicksgrafik) – Intro vor der Bewertung
# und per Info-Button während der Fragen aufrufbar; per Upload überschreibbar.
DEFAULT_VISUALISIERUNG = ROOT_DIR / "Visualisierungen.png"

# Default-Fördergeber- und Partnerlogos im Projekt-Root (Fallback, wenn keine
# eigenen hochgeladen wurden). Reihenfolge = Anzeigereihenfolge.
DEFAULT_FUNDER_LOGOS = [
    ROOT_DIR / "Logo_Foerdergeber.jpg",
    ROOT_DIR / "Logo_Foerdergeber2.jpg",
]
DEFAULT_PARTNER_LOGOS = [
    ROOT_DIR / "Logo_Partner.png",
    ROOT_DIR / "Logo_Partner2.png",
    ROOT_DIR / "Logo_Partner3.png",
]

_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")


def _uploaded_set(prefix: str) -> list[Path]:
    """Hochgeladene Logo-Dateien eines Typs (``funder``/``partner``), sortiert."""
    if not BRANDING_DIR.exists():
        return []
    files = [p for p in BRANDING_DIR.glob(f"{prefix}_*")
             if p.suffix.lower() in _IMAGE_EXTS]
    return sorted(files)


def funder_logos() -> list[Path]:
    """Aktuelle Fördergeber-Logos (Upload bevorzugt, sonst Defaults)."""
    up = _uploaded_set("funder")
    return up if up else [p for p in DEFAULT_FUNDER_LOGOS if p.exists()]


def partner_logos() -> list[Path]:
    """Aktuelle Projektpartner-Logos (Upload bevorzugt, sonst Defaults)."""
    up = _uploaded_set("partner")
    return up if up else [p for p in DEFAULT_PARTNER_LOGOS if p.exists()]


def visualisierung_path() -> Path | None:
    """Aktuelles Szenario-Überblicksbild (Upload bevorzugt, sonst Default)."""
    if BRANDING_DIR.exists():
        ups = sorted(p for p in BRANDING_DIR.glob("visualisierung.*")
                     if p.suffix.lower() in _IMAGE_EXTS)
        if ups:
            return ups[0]
    return DEFAULT_VISUALISIERUNG if DEFAULT_VISUALISIERUNG.exists() else None


def all_logo_paths() -> list[Path]:
    """Alle vorhandenen Logos (Haupt-, Fördergeber- und Partnerlogos)."""
    candidates = [LOGO_PATH, *funder_logos(), *partner_logos()]
    return [p for p in candidates if p.exists()]


# ---- Branding-Uploads speichern / zurücksetzen ----------------------------

def _save_uploads(prefix: str, files) -> None:
    BRANDING_DIR.mkdir(parents=True, exist_ok=True)
    for old in _uploaded_set(prefix):
        old.unlink()
    for i, uf in enumerate(files, start=1):
        ext = Path(uf.name).suffix.lower()
        if ext not in _IMAGE_EXTS:
            ext = ".png"
        (BRANDING_DIR / f"{prefix}_{i:02d}{ext}").write_bytes(uf.getbuffer())


def save_funder_logos(files) -> None:
    """Ersetzt alle Fördergeber-Logos durch die hochgeladenen Dateien."""
    _save_uploads("funder", files)


def save_partner_logos(files) -> None:
    """Ersetzt alle Projektpartner-Logos durch die hochgeladenen Dateien."""
    _save_uploads("partner", files)


def save_visualisierung(file) -> None:
    """Ersetzt das Szenario-Überblicksbild durch die hochgeladene Datei."""
    BRANDING_DIR.mkdir(parents=True, exist_ok=True)
    for old in BRANDING_DIR.glob("visualisierung.*"):
        old.unlink()
    ext = Path(file.name).suffix.lower()
    if ext not in _IMAGE_EXTS:
        ext = ".png"
    (BRANDING_DIR / f"visualisierung{ext}").write_bytes(file.getbuffer())


def reset_branding(kind: str) -> None:
    """Löscht Uploads eines Typs, sodass wieder die Default-Datei greift.

    ``kind``: ``"funder"`` | ``"partner"`` | ``"visualisierung"``.
    """
    if not BRANDING_DIR.exists():
        return
    if kind == "visualisierung":
        for old in BRANDING_DIR.glob("visualisierung.*"):
            old.unlink()
    else:
        for old in _uploaded_set(kind):
            old.unlink()

# --- Markenfarben (aus dem PDCA4Future-Logo abgeleitet) --------------------
BRAND_GREEN = "#2E9E7A"
BRAND_GREEN_DARK = "#1F7A5E"
BRAND_GREEN_LIGHT = "#EAF6F0"
TEXT_DARK = "#1C2B27"
GRID_COLOR = "#E3ECE8"

# Diagramm-Palette: Markengrün plus gut unterscheidbare Akzentfarben.
CHART_COLORS = ["#2E9E7A", "#F2A541", "#3D6CB9", "#E06C75", "#7D5BA6", "#4FB0AE"]


def show_logo() -> None:
    """Blendet das PDCA4Future-Logo auf jeder Seite (Header + Sidebar) ein."""
    if LOGO_PATH.exists():
        st.logo(str(LOGO_PATH), size="large")


def hero(title: str, subtitle: str) -> None:
    """Farbiger Begrüßungs-Banner für die Startseite."""
    st.markdown(
        f"""
        <div style="
            background: linear-gradient(120deg, {BRAND_GREEN} 0%, {BRAND_GREEN_DARK} 100%);
            padding: 2.2rem 2.4rem;
            border-radius: 16px;
            margin-bottom: 1.6rem;
        ">
            <h1 style="color:#FFFFFF; margin:0 0 .4rem 0; font-size:2.1rem;">{title}</h1>
            <p style="color:{BRAND_GREEN_LIGHT}; margin:0; font-size:1.05rem; max-width:780px;">
                {subtitle}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def style_chart(fig):
    """Vereinheitlicht Schrift, Hintergrund und Gitter aller Plotly-Diagramme.

    Per ``update_*`` werden die Einstellungen mit dem bestehenden Layout
    zusammengeführt, kann also nach den seitenspezifischen Anpassungen
    aufgerufen werden, ohne diese zu überschreiben.
    """
    fig.update_layout(
        font=dict(family="sans-serif", color=TEXT_DARK),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR)
    fig.update_yaxes(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR)
    return fig
