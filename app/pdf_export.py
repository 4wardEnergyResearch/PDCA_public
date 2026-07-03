"""PDF-Export der Ergebnisse mit ReportLab + Matplotlib.

Bewusst OHNE Score-Zahlenwerte: gezeigt werden ausschließlich visuelle
Vergleiche (mein Ergebnis vs. meine Gruppe sowie Auswertung über alle
Nutzer:innengruppen). Zusätzlich werden alle Projekt-Logos eingebunden.
"""
from __future__ import annotations

import io
import math
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from app import ui

CONTENT_WIDTH = 16 * cm  # nutzbare Breite bei 1.8 cm Rändern auf A4


def _clean(v: float | None) -> float:
    """nan/None -> 0 für die Balkenlänge."""
    if v is None:
        return 0.0
    try:
        if isinstance(v, float) and math.isnan(v):
            return 0.0
    except Exception:
        return 0.0
    return float(v)


def _grouped_barh_png(categories: list[str], series: dict[str, list[float | None]],
                      title: str) -> bytes:
    """Gruppiertes horizontales Balkendiagramm OHNE sichtbare Zahlenwerte."""
    n_series = max(len(series), 1)
    fig, ax = plt.subplots(
        figsize=(8, 0.5 * max(len(categories), 1) * n_series + 1.4)
    )
    y = list(range(len(categories)))
    bar_h = 0.8 / n_series
    for k, (label, vals) in enumerate(series.items()):
        offsets = [yy - 0.4 + bar_h * (k + 0.5) for yy in y]
        ax.barh(offsets, [_clean(v) for v in vals], height=bar_h, label=label)
    ax.set_yticks(y)
    ax.set_yticklabels(categories)
    ax.set_xlim(0, 10)
    ax.invert_yaxis()
    # Keine Zahlenwerte: x-Achsenbeschriftung ausblenden.
    ax.tick_params(labelbottom=False, bottom=False)
    ax.set_title(title)
    if len(series) > 1:
        ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130)
    plt.close(fig)
    return buf.getvalue()


def _fit_image(path: Path, max_w: float, max_h: float) -> Image | None:
    """Ein einzelnes Bild, seitenverhältnistreu in max_w x max_h eingepasst."""
    if not path.exists():
        return None
    try:
        with PILImage.open(path) as im:
            w, h = im.size
        ratio = (w / h) if h else 1.0
    except Exception:
        return None
    width = max_w
    height = width / ratio if ratio else max_h
    if height > max_h:
        height = max_h
        width = height * ratio
    img = Image(str(path), width=width, height=height)
    img.hAlign = "CENTER"
    return img


def _logo_row(paths: list[Path], height: float = 1.5 * cm,
              avail_w: float = CONTENT_WIDTH,
              lead_factor: float = 1.0) -> Table | None:
    """Eine zentrierte Zeile mit Logos, auf die verfügbare Breite skaliert.

    ``lead_factor`` > 1 vergrößert das erste (linke) Logo gegenüber den
    übrigen – genutzt, um das Hauptpartner-Logo hervorzuheben.
    """
    paths = [p for p in paths if p.exists()]
    if not paths:
        return None

    heights = [height * (lead_factor if i == 0 else 1.0)
               for i in range(len(paths))]

    ratios: list[float] = []
    for p in paths:
        try:
            with PILImage.open(p) as im:
                w, h = im.size
            ratios.append(w / h if h else 1.0)
        except Exception:
            ratios.append(1.0)

    pad = 0.3 * cm
    widths = [heights[i] * ratios[i] for i in range(len(paths))]
    total = sum(widths) + pad * len(paths)
    if total > avail_w:
        scale = avail_w / total
        heights = [hh * scale for hh in heights]
        widths = [w * scale for w in widths]

    images = [Image(str(p), width=widths[i], height=heights[i])
              for i, p in enumerate(paths)]
    t = Table([images], colWidths=[w + pad for w in widths])
    t.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    t.hAlign = "CENTER"
    return t


def _scores_table(rows: list[dict]) -> Table:
    """Tabelle der eigenen Ergebnis-Scores (Szenario, Quant., Qual., Final)."""
    header = ["Szenario", "Quantitativ", "Qualitativ", "Final"]
    data = [header]
    for r in rows:
        data.append([
            str(r.get("Szenario", "")),
            str(r.get("Quantitativ", "-")),
            str(r.get("Qualitativ", "-")),
            str(r.get("Final", "-")),
        ])
    t = Table(data, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2E9E7A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    return t


def build_pdf(
    *,
    project_name: str,
    scenario_names: list[str],
    my_group_label: str | None = None,
    my_final: dict[str, float] | None = None,
    my_personal: list[dict] | None = None,
    group_final: dict[str, dict[str, float]] | None = None,
) -> bytes:
    """Erzeuge das Ergebnis-PDF.

    Enthält die Vergleichsgrafiken (Final-Score, ohne Zahlen), die eigenen
    Ergebnis-Scores (qualitativ & quantitativ, MIT Zahlen) sowie alle Logos.

    ``my_final``: ``{szenario_name: final_score}`` der eigenen Bewertung.
    ``my_personal``: Zeilen ``{Szenario, Quantitativ, Qualitativ, Final}``.
    ``group_final``: ``{gruppen_name: {szenario_name: final_score}}``.
    """
    group_final = group_final or {}
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm,
        topMargin=1.8 * cm, bottomMargin=1.8 * cm,
    )
    styles = getSampleStyleSheet()
    story: list = []

    # ---- Titelseite -------------------------------------------------------
    main_logo = ui.LOGO_PATH
    if main_logo.exists():
        logo_top = _logo_row([main_logo], height=1.6 * cm)
        if logo_top is not None:
            story.append(logo_top)
            story.append(Spacer(1, 0.4 * cm))

    story.append(Paragraph(f"<b>{project_name}</b>", styles["Title"]))
    story.append(Spacer(1, 0.2 * cm))
    story.append(Paragraph("Bewertungsergebnis", styles["Heading3"]))
    story.append(Paragraph(
        f"Erstellt am {datetime.now().strftime('%d.%m.%Y %H:%M')}", styles["Italic"]
    ))
    story.append(Spacer(1, 0.6 * cm))

    # ---- Szenario-Überblick (Bild) ----------------------------------------
    viz = ui.visualisierung_path()
    if viz is not None:
        viz_img = _fit_image(viz, CONTENT_WIDTH, 11 * cm)
        if viz_img is not None:
            story.append(Paragraph("Die Szenarien im Überblick", styles["Heading2"]))
            story.append(Spacer(1, 0.15 * cm))
            story.append(viz_img)
            story.append(Spacer(1, 0.6 * cm))

    # ---- Meine Ergebnisse (mit Zahlen) ------------------------------------
    if my_personal:
        label = my_group_label or "-"
        story.append(Paragraph(
            f"Meine Ergebnisse (Nutzer:innengruppe: {label})", styles["Heading2"]
        ))
        story.append(Paragraph(
            "Eigene Ergebnis-Scores je Szenario (Skala 1-10): quantitativ "
            "(CAPEX/OPEX/THG) und qualitativ (eigene Bewertung) sowie der "
            "kombinierte Final-Score.",
            styles["BodyText"],
        ))
        story.append(Spacer(1, 0.2 * cm))
        story.append(_scores_table(my_personal))
        story.append(Spacer(1, 0.5 * cm))

    # ---- Mein Ergebnis vs. meine Gruppe -----------------------------------
    if my_final:
        label = my_group_label or "meine Nutzer:innengruppe"
        story.append(Paragraph(
            f"Mein Ergebnis im Vergleich zu meiner Nutzer:innengruppe "
            f"({label})", styles["Heading2"]
        ))
        group_vals = group_final.get(my_group_label or "", {})
        series = {
            "Mein Ergebnis": [my_final.get(n) for n in scenario_names],
            "Meine Gruppe": [group_vals.get(n) for n in scenario_names],
        }
        png = _grouped_barh_png(
            scenario_names, series,
            "Final-Score je Szenario – relativer Vergleich (ohne Zahlenwerte)",
        )
        story.append(Image(
            io.BytesIO(png), width=CONTENT_WIDTH,
            height=0.5 * cm * max(len(scenario_names), 1) * 2 + 2.2 * cm,
        ))
        story.append(Spacer(1, 0.5 * cm))

    # ---- Auswertung über alle Nutzer:innengruppen -------------------------
    story.append(Paragraph(
        "Auswertung über alle Nutzer:innengruppen", styles["Heading2"]
    ))
    if group_final:
        series = {
            gname: [vals.get(n) for n in scenario_names]
            for gname, vals in group_final.items()
        }
        png = _grouped_barh_png(
            scenario_names, series,
            "Final-Score je Szenario – relativer Vergleich (ohne Zahlenwerte)",
        )
        story.append(Image(
            io.BytesIO(png), width=CONTENT_WIDTH,
            height=0.5 * cm * max(len(scenario_names), 1) * max(len(group_final), 1)
            + 2.2 * cm,
        ))
    else:
        story.append(Paragraph(
            "Es liegen noch keine Bewertungen vor.", styles["Italic"]
        ))

    # ---- Logos ------------------------------------------------------------
    story.append(Spacer(1, 0.8 * cm))

    # Fördergeber- und Partnerlogos bewusst klein. Bei den Partnern wird das
    # erste (linke) Logo über lead_factor relativ am größten dargestellt.
    funders = _logo_row(ui.funder_logos(), height=1.0 * cm)
    partners = _logo_row(ui.partner_logos(), height=0.7 * cm, lead_factor=1.7)
    if funders is not None or partners is not None:
        story.append(Table(
            [[""]], colWidths=[CONTENT_WIDTH],
            style=TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.5, colors.grey)]),
        ))
        story.append(Spacer(1, 0.3 * cm))
    if funders is not None:
        story.append(Paragraph("Gefördert durch", styles["Heading4"]))
        story.append(funders)
        story.append(Spacer(1, 0.4 * cm))
    if partners is not None:
        story.append(Paragraph("Projektpartner", styles["Heading4"]))
        story.append(partners)

    doc.build(story)
    return buf.getvalue()
