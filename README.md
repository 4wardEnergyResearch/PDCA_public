<p align="center">
  <img src="assets/logo.png" alt="PDCA4Future" width="360">
</p>

<h1 align="center">PDCA4Future – Planungs- und Bewertungstool</h1>

<p align="center">
  Ein webbasiertes Tool zur Bewertung von Sanierungs- und Bau-Szenarien –
  quantitative Kennzahlen und qualitative Nutzer:innenbefragung ergeben einen
  <b>Umweltrentabilitätsscore</b> (1–10) je Szenario.
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.13+-3776AB?logo=python&logoColor=white">
  <img alt="Streamlit" src="https://img.shields.io/badge/Streamlit-App-FF4B4B?logo=streamlit&logoColor=white">
  <img alt="uv" src="https://img.shields.io/badge/managed%20with-uv-261230">
</p>

---

## Was macht das Tool?

PDCA4Future kombiniert **harte Kennzahlen** eines Szenarios (Investitionskosten,
Betriebskosten, Treibhausgas-Reduktion) mit den **subjektiven Einschätzungen**
verschiedener Nutzer:innengruppen aus einer Likert-Befragung. Beide Teile werden
auf eine gemeinsame Skala von 1–10 gebracht und zu einem einzigen, gewichteten
Gesamtscore verrechnet. So lassen sich z. B. *Neubau*, *Minimalsanierung* und
*umfassende Sanierung* transparent und nachvollziehbar gegenüberstellen.

Die App besteht aus drei Bereichen:

| Bereich | Zweck |
|---------|-------|:---:|
| 📝 **Bewertung** | Multi-Step-Befragung für Nutzer:innen (1–5-Likert je Handlungsfeld × Szenario) | 
| 📊 **Ergebnisse** | Visueller Vergleich (eigenes Ergebnis vs. Gruppe vs. alle) + PDF-Export | 
| ⚙️ **Backend** | Passwortgeschützte Verwaltung + Auswertung mit konkreten Score-Zahlen |

> **Design-Prinzip:** Die konkreten Score-**Zahlen** erscheinen bewusst nur im
> geschützten Backend. Die öffentliche Ergebnis-Seite zeigt ausschließlich
> visuelle Balkenvergleiche ohne Achsenbeschriftung, damit einzelne Werte nicht
> überinterpretiert werden.

---

## Schnellstart

Das Projekt nutzt [**uv**](https://docs.astral.sh/uv/) für Python- und
Paketverwaltung. `uv` installiert die passende Python-Version und alle
Abhängigkeiten automatisch.

### Windows (PowerShell)

```powershell
uv sync
uv run streamlit run main.py
```

### macOS / Linux

```bash
uv sync
uv run streamlit run main.py
```

Unter macOS genügt alternativ ein Doppelklick auf **`start_mac.command`** – das
Skript installiert `uv` bei Bedarf selbst und startet die App.

Die App öffnet sich anschließend unter **http://localhost:8501**.

> `uv` noch nicht installiert? → [Installationsanleitung](https://docs.astral.sh/uv/getting-started/installation/)

---

## Erststart & Standarddaten

Beim ersten Start legt die App eine lokale SQLite-Datenbank unter
`data/pdca.db` an und befüllt sie mit **Beispiel-Daten**, damit sofort etwas zu
sehen ist:

- **3 Szenarien** mit Beispielwerten (CAPEX / OPEX / THG-Faktor):
  Neubau (2.500.000 / 35.000 / 1,00), Minimalsanierung (800.000 / 22.000 / 0,56),
  Umfassende Sanierung (1.600.000 / 18.000 / 0,58)
- **5 gleichgewichtete Handlungsfelder** (je 0,20) mit je 3 Beispiel-Fragen
- **5 Nutzer:innengruppen** (Schüler:innen, Pädagog:innen, Anrainer:innen, Vereine, Besucher:innen)
- Score-Verhältnis quantitativ : qualitativ = **0,4 : 0,6**

>  **Standard-Admin-Passwort: `admin`** – bitte nach dem ersten Login im
> Backend unter *„Daten"* ändern.

Alle Beispieldaten – Szenarien, Werte, Handlungsfelder, Fragen, Gruppen und
Gewichtungen – lassen sich im Backend frei anpassen. Die Datenbank ist bewusst
**nicht** Teil dieses Repositories (siehe `.gitignore`).

---

## Eigenes Branding hinterlegen

Dieses öffentliche Repository enthält **keine projekt­spezifischen Branding-Grafiken
für die App**. Die im Abschnitt *Förderung* gezeigten Fördergeber-Logos dienen
ausschließlich der Kennzeichnung im README. Die von der App verwendeten Grafiken –
Fördergeber- und Partnerlogos für den PDF-Export sowie die Szenarien-Überblicksgrafik –
sind **nicht** im Repository enthalten. Sie werden bequem **im Backend hochgeladen**
(Bereich *„Branding"*) und landen unter `data/branding/`, das von der
Versionskontrolle ausgeschlossen ist:

- **Szenarien-Visualisierung** – Überblicksgrafik, die zu Beginn der Befragung
  und über einen Info-Button gezeigt wird.
- **Fördergeber-Logos** – erscheinen im PDF-Export im Footer.
- **Partner-Logos** – erscheinen im PDF-Export im Footer.

Solange nichts hochgeladen ist, funktioniert die App vollständig; die
entsprechenden Bilder werden dann einfach ausgelassen (die Befragungsseite zeigt
z. B. einen dezenten Hinweis statt der Visualisierung).

---

## Projektstruktur

```
main.py                 # Streamlit-Entry (Startseite)
app/
  __init__.py
  db.py                 # SQLite-Persistenz
  auth.py               # bcrypt-Passwort-Hashing
  scoring.py            # Score-Berechnung (compute_scenario_scores)
  pdf_export.py         # PDF-Report (ReportLab + Matplotlib)
  ui.py                 # Branding, Hero-Banner, Logos, Diagramm-Styling
  seed.py               # Default-/Beispieldaten
pages/
  1_Bewertung.py        # Nutzer:innen-Befragung (Multi-Step)
  2_Ergebnisse.py       # Visueller Vergleich (ohne Zahlen) + PDF
  9_Backend.py          # Admin inkl. Auswertung mit Scores & Branding-Upload
.streamlit/
  config.toml           # Theme / Streamlit-Konfiguration
assets/
  logo.png              # PDCA4Future-Logo (Header, Sidebar, PDF)
data/                   # SQLite-DB & Branding-Uploads (nicht versioniert)
```

---

## Score-Logik im Detail

Alle Scores liegen am Ende auf einer Skala von **1 bis 10** (1 = schlechtester,
10 = bester Wert). Die gesamte Berechnung steckt in `app/scoring.py`
(`compute_scenario_scores`).

### Schritt 1 – Quantitativer Score

Drei Kennzahlen werden **immer relativ zu den anderen Szenarien** verglichen
(Min-Max-Normalisierung auf 0–1):

| Kennzahl | Quelle | Richtung |
|----------|--------|----------|
| CAPEX | Investitionskosten | niedriger = besser |
| OPEX | Betriebskosten | niedriger = besser |
| THG-Reduktion | `1 − THG-Faktor` | höher = besser |

**Normalisierung** (`lo` = kleinster, `hi` = größter Wert aller Szenarien):

- „niedriger = besser" (CAPEX, OPEX): `norm = 1 − (wert − lo) / (hi − lo)`
- „höher = besser" (THG-Reduktion): `norm = (wert − lo) / (hi − lo)`
- Sonderfall `hi == lo` (alle gleich): `norm = 0.5` für alle

Der quantitative Score ist der Mittelwert der drei normalisierten Werte,
skaliert auf 1–10:

```
quant_norm  = (capex_norm + opex_norm + thg_norm) / 3      # 0..1
quant_score = 1 + quant_norm * 9                            # 1..10
```

### Schritt 2 – Qualitativer Score

Aus der Nutzer:innenbefragung (Likert-Skala **1–5**):

1. Pro Kombination *(Handlungsfeld × Szenario)* wird der **Mittelwert aller
   Bewertungen** gebildet (1–5).
2. Diese Handlungsfeld-Mittelwerte werden pro Szenario mit den
   **Handlungsfeld-Gewichten** zu einem gewichteten Mittel zusammengefasst
   (die Gewichte werden dabei automatisch auf Summe 1 normiert):
   ```
   qual_1_5 = Σ(hf_mittel × gewicht) / Σ(gewicht)          # 1..5
   ```
3. Skalierung von 1–5 auf 1–10:
   ```
   qual_score = 1 + (qual_1_5 − 1) / 4 * 9                 # 1..10
   ```

Liegen für ein Szenario **keine Bewertungen** vor, ist `qual_score` undefiniert (NaN).

### Schritt 3 – Gesamtscore

`alpha` = „Gewicht quantitativ" aus dem Backend (Default **0.4**):

```
final_score = alpha * quant_score + (1 − alpha) * qual_score
```

Fehlt der qualitative Score (keine Antworten), gilt `final_score = quant_score`.

### Schritt 4 – THG-Reihung

Unabhängig vom Score: absteigende Reihung nach THG-Reduktion (Rang 1 = beste
Reduktion). Gleiche Werte erhalten denselben Rang.

### Rechenbeispiel

Drei Szenarien mit folgenden Eingaben:

| Szenario | CAPEX | OPEX | THG-Faktor |
|----------|-------|------|------------|
| Neubau | 2.000.000 | 25.000 | 1,00 |
| Minimalsanierung | 800.000 | 35.000 | 0,56 |
| Umfassende Sanierung | 1.400.000 | 18.000 | 0,35 |

**CAPEX** (lo = 800.000, hi = 2.000.000; niedriger = besser) → Neubau 0,00 /
Minimal 1,00 / Umfassend 0,50
**OPEX** (lo = 18.000, hi = 35.000; niedriger = besser) → Neubau 0,59 /
Minimal 0,00 / Umfassend 1,00
**THG-Reduktion** = `1 − THG-Faktor` → Neubau 0,00 / Minimal 0,44 / Umfassend 0,65,
normiert → 0,00 / 0,68 / 1,00

**Quantitativer Score** = Mittelwert → `1 + x · 9`:

| Szenario | Mittelwert (0–1) | quant_score |
|----------|:---:|:---:|
| Neubau | 0,20 | **2,8** |
| Minimalsanierung | 0,56 | **6,0** |
| Umfassende Sanierung | 0,83 | **8,5** |

**Qualitativer Score** (Beispiel „Umfassende Sanierung", 5 gleich gewichtete
Handlungsfelder): Mittelwerte 4,0 / 3,5 / 4,5 / 3,0 / 4,0 → gewichtetes Mittel
3,8 (1–5) → `qual_score = 1 + (3,8 − 1)/4 · 9 = 7,3`.

**Gesamtscore „Umfassende Sanierung"** mit `alpha = 0,4`:

```
final_score = 0,4 · 8,5 + 0,6 · 7,3 = 7,8
```

**THG-Reihung:** Umfassende Sanierung (0,65) = Rang 1, Minimalsanierung (0,44) =
Rang 2, Neubau (0,00) = Rang 3.

---

## Technik-Stack

- **[Streamlit](https://streamlit.io/)** – Web-UI (Multipage-App)
- **SQLite** – lokale, dateibasierte Persistenz (kein Server nötig)
- **[Plotly](https://plotly.com/python/)** – interaktive Diagramme in der App
- **[ReportLab](https://www.reportlab.com/) + [Matplotlib](https://matplotlib.org/)** – PDF-Report
- **[passlib](https://passlib.readthedocs.io/) / bcrypt** – Passwort-Hashing
- **[uv](https://docs.astral.sh/uv/)** – Python-/Dependency-Management

---

## Lizenz
Copyright (C) 2026 4wardEnergy Research GmbH

Dieses Programm ist freie Software: Sie können es unter den Bedingungen der GNU General Public License, wie von der Free Software Foundation veröffentlicht, weitergeben und/oder modifizieren – entweder gemäß Version 3 der Lizenz oder (nach Ihrer Wahl) jeder späteren Version.

Dieses Programm wird in der Hoffnung verbreitet, dass es nützlich ist, jedoch OHNE JEGLICHE GEWÄHRLEISTUNG; sogar ohne die implizite Gewährleistung der MARKTFÄHIGKEIT oder EIGNUNG FÜR EINEN BESTIMMTEN ZWECK. Details finden Sie in der GNU General Public License.


---

## Förderung

Förderprogramm: **Technologien und Innovationen für die klimaneutrale Stadt (TIKS) – Ausschreibung 2024**

Die Ausschreibung „Technologien und Innovationen für die klimaneutrale Stadt" ist Teil des FTI-Schwerpunkts „Klimaneutrale Stadt" des Bundesministeriums für Klimaschutz, Umwelt, Energie, Mobilität, Innovation und Technologie (BMK) und des Klima- und Energiefonds (KLIEN). Die Abwicklung erfolgt im Auftrag des BMK und KLIEN durch die Österreichische Forschungsförderungsgesellschaft (FFG) gemeinsam mit der Austria Wirtschaftsservice Gesellschaft mbH (AWS).

<p align="center">
  <img src="assets/Logo_Foerdergeber.jpg" alt="Technologien und Innovationen für die klimaneutrale Stadt" height="70">
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="assets/Logo_Foerdergeber2.jpg" alt="powered by Klima- und Energiefonds" height="70">
</p>

---

## Kontakt
4wardEnergy Research GmbH nina.bisko@4wardenergy.at

---

<p align="center"><sub>PDCA4Future · Planungs- und Bewertungstool für Sanierungs- und Bau-Szenarien</sub></p>
