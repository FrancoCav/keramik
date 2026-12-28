# Meine Werke

**Seite ansehen: https://francocav.github.io/keramik/werke/**

Gedrehte Schalen, Becher und Gefässe seit November 2026, in der Reihenfolge der Entstehung.

- **Übersicht:** Foto nach dem Rohbrand zum Anklicken, darunter alle Querschnitte im gleichen Massstab
- **Rohwerke:** nach Monat, jedes Werk mit Fotos, Gewicht, Volumen, Querschnitt, Ton und einem Feld für Bemerkungen
- **Referenzen:** Gefässe aus dem Landesmuseum und Formen von Lo Senhao
- **Glasuren** und **Glasierte Werke** erscheinen von selbst, sobald es Daten dazu gibt

Links gehen direkt auf ein Werk (`#werk-7`), einen Monat (`#2026-11`) oder die Tone (`#ton`).

## Ergänzen

`index.html` nie von Hand ändern. Alles steht in `quelle/`:

| Datei | Inhalt |
| --- | --- |
| `daten/monate.json` | Monate mit Datum des Fotos nach dem Rohbrand |
| `daten/werke.json` | Werke: Nummer, Monat, Datum, Name, Ton, Gewicht, ein Satz dazu |
| `daten/modelle.json` | Querschnitte: Halbschnitt als Linienzug in mm, dazu Masse, Volumen und Wandstärke |
| `daten/tone.json` | Tone mit Namen auf dem Zettel, Packung, Brennbereich und Schwindung |
| `daten/glasuren.json` | Glasuren, noch leer |
| `daten/referenzen.json` | Referenzen |
| `daten/texte.json` | Titel, Stand und die Angaben zur Messung |
| `ausschnitte.json` | welches Foto wo geschnitten wird |
| `modell/` | berechnet die Querschnitte aus Fotos und Gewicht, siehe [modell/README.md](quelle/modell/README.md) |

Danach im Projektordner:

```
pip install pillow pillow-heif pymupdf
python werke/quelle/bilder_schneiden.py "<Ordner Keramik>"
python werke/quelle/bauen.py
```

Der Ordner enthält die Fotos unter `Meine_Werke/`. Es genügen die neuen Fotos, bereits geschnittene Bilder bleiben stehen. `bauen.py` meldet, wenn etwas fehlt oder nicht zusammenpasst.

### Neuer Monat

1. `monate.json`: `{ "id": "2027-01", "name": "Januar", "jahr": 2027, "rohbrand": null }`
2. `werke.json`: ein Eintrag je Werk, Nummern fortlaufend. Fehlt ein Gewicht oder Datum: `null`. Ist der Ton nicht sicher: `"ton_vermutet": true`
3. `ausschnitte.json`, unter `werke`: `haupt` ist das quadratische Vorschaubild, `bilder` sind die Ansichten `schraeg`, `seite`, `fuss`, `waage`, `gedreht`, `rohbrand`
4. Querschnitt berechnen: [modell/README.md](quelle/modell/README.md). Ohne Querschnitt erscheint das Werk mit Bildern und Gewicht

### Foto nach dem Rohbrand

1. `monate.json`: bei `rohbrand` das Datum eintragen
2. `ausschnitte.json`, unter `uebersicht`: Foto, sichtbares Feld und die Lage jedes Werks, alles in Bildpunkten des Originals

### Glasur und glasiertes Werk

1. `glasuren.json`: `{ "id": "tenmoku-1", "name": "…", "aus": ["80 % …", "20 % …"], "brand": "1250 °C", "text": "…", "werke": [4] }`, das Bild in `ausschnitte.json` unter `"glasuren": { "tenmoku-1": { "foto": "…", "feld": […] } }`
2. `werke.json`, beim Werk: `"glasiert": { "datum": "2027-01-20", "glasur": "tenmoku-1", "text": "…" }`, das Bild in `ausschnitte.json` mit der Ansicht `glasiert`

### Weitere Seite

Ein Eintrag in `SEITEN` in `oberflaeche.js`. Der Grundstil kommt aus `../quelle/stil.css`, `stil.css` hier ergänzt ihn.

## Bemerkungen

Die Texte aus dem Feld «Bemerkung» stehen in `bemerkungen.json` neben `index.html`. Die Seite schreibt diese Datei selbst, ein Commit je Änderung. Darum im Projektordner vor eigenen Änderungen immer zuerst `git pull --rebase`, und die Datei nicht zurücksetzen.

Einmal je Browser einrichten: ein Werk öffnen, «Bemerkung schreiben», «Dauerhaft speichern», dann der Anleitung folgen. Der Schlüssel ist ein «fine-grained token» nur für dieses Repository mit dem Recht «Contents: Read and write». Er bleibt im Browser und geht nur an api.github.com. Unten auf der Seite lässt sich die Verbindung wieder trennen, den Schlüssel selbst löscht man bei GitHub unter Settings, Developer settings, Personal access tokens.

Ohne Schlüssel bleiben die Texte nur im Browser, in dem sie geschrieben wurden.

## Bilder

Direkt aus den Originalfotos geschnitten, mit deren Farbprofil. Standort und Kameradaten sind nicht enthalten. Vier Gefässe der Referenzen sind eigene Umrisszeichnungen (`bilder/referenzen/*.svg`).
