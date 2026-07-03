"""Default-Daten für den ersten Start."""
from __future__ import annotations

from app import auth, db

DEFAULT_SCENARIOS = [
    # (name, capex, opex_betrieb, ghg_factor, sort_order)
    ("Neubau",                  2_500_000,  35_000, 1.00, 0),
    ("Minimalsanierung",          800_000,  22_000, 0.56, 1),
    ("Umfassende Sanierung",    1_600_000,  18_000, 0.58, 2),
]

DEFAULT_HANDLUNGSFELDER = [
    # (name, weight, sort_order)
    ("Innenstadt & Stadt der kurzen Wege",                       0.20, 0),
    ("Aktives Flächenmanagement und Bestand",                    0.20, 1),
    ("Multifunktionalität und Innenstadtökonomie",               0.20, 2),
    ("Öffentlicher Raum, Klima und Aufenthaltsqualität",         0.20, 3),
    ("Soziale Infrastruktur und Identität",                      0.20, 4),
]

# 3 Placeholder-Fragen je Handlungsfeld (Admin kann sie später im Backend anpassen).
DEFAULT_QUESTIONS = {
    "Innenstadt & Stadt der kurzen Wege": [
        "Wie gut trägt das Szenario zur Belebung der Innenstadt bei?",
        "Wie gut fördert das Szenario die fußgängerfreundliche Erreichbarkeit?",
        "Wie gut unterstützt das Szenario die Nahversorgung im Quartier?",
    ],
    "Aktives Flächenmanagement und Bestand": [
        "Wie gut nutzt das Szenario bestehende Flächen und Gebäude?",
        "Wie gut wird Leerstand reduziert oder vermieden?",
        "Wie gut trägt das Szenario zur Nachverdichtung im Bestand bei?",
    ],
    "Multifunktionalität und Innenstadtökonomie": [
        "Wie gut ermöglicht das Szenario gemischte Nutzungen?",
        "Wie gut stärkt das Szenario die lokale Wirtschaft?",
        "Wie gut fördert das Szenario flexible, zukunftsfähige Nutzungen?",
    ],
    "Öffentlicher Raum, Klima und Aufenthaltsqualität": [
        "Wie gut verbessert das Szenario die Aufenthaltsqualität im öffentlichen Raum?",
        "Wie gut trägt das Szenario zur Klimaanpassung bei (Beschattung, Begrünung)?",
        "Wie gut reduziert das Szenario Hitzeinseln und versiegelte Flächen?",
    ],
    "Soziale Infrastruktur und Identität": [
        "Wie gut stärkt das Szenario die soziale Durchmischung?",
        "Wie gut bewahrt oder schafft das Szenario lokale Identität?",
        "Wie gut fördert das Szenario soziale Infrastruktur (Treffpunkte, Bildung, Pflege)?",
    ],
}

DEFAULT_USER_GROUPS = [
    "Schüler:innen",
    "Pädagog:innen",
    "Anrainer:innen",
    "Vereine",
    "Besucher:innen",
]

DEFAULT_SETTINGS = {
    "quant_qual_ratio": "0.4",          # 40 % quantitativ, 60 % qualitativ
    "project_name": "PDCA4Future Bewertung",
}

DEFAULT_ADMIN_PASSWORD = "admin"


def seed_if_empty() -> None:
    """Fülle die DB beim ersten Start mit Default-Daten."""
    # Settings
    for key, value in DEFAULT_SETTINGS.items():
        if db.get_setting(key) is None:
            db.set_setting(key, value)

    if db.get_setting("admin_password_hash") is None:
        db.set_setting("admin_password_hash", auth.hash_password(DEFAULT_ADMIN_PASSWORD))

    # Szenarien
    if not db.list_scenarios():
        for name, capex, opex_b, ghg, order in DEFAULT_SCENARIOS:
            db.upsert_scenario(None, name, capex, opex_b, ghg, order)

    # Handlungsfelder + Fragen
    if not db.list_handlungsfelder():
        from app.db import get_conn
        with get_conn() as conn:
            for name, weight, order in DEFAULT_HANDLUNGSFELDER:
                cur = conn.execute(
                    "INSERT INTO handlungsfelder(name, weight, sort_order) VALUES(?, ?, ?)",
                    (name, weight, order),
                )
                hf_id = cur.lastrowid
                for q_order, q_text in enumerate(DEFAULT_QUESTIONS[name]):
                    conn.execute(
                        "INSERT INTO questions(handlungsfeld_id, text, sort_order)"
                        " VALUES(?, ?, ?)",
                        (hf_id, q_text, q_order),
                    )

    # Nutzergruppen
    if not db.list_user_groups():
        for name in DEFAULT_USER_GROUPS:
            db.add_user_group(name)
