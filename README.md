# Keramik

- [Meine Werke](https://francocav.github.io/keramik/werke/): gedrehte Schalen und Gefässe mit Fotos, Querschnitt und Ton, laufend ergänzt. Aufbau und Ergänzen: [werke/README.md](werke/README.md)
- [Experiment 1: Ton und Glasur bei 1250 °C](https://francocav.github.io/keramik/): 43 Proben, beschrieben auf dieser Seite

## Ton und Glasur bei 1250 °C

**Seite ansehen: https://francocav.github.io/keramik/**

43 Proben aus wildem Ton, Holzasche und Rheinschlamm vom 22.11.2026, gebrannt im Elektroofen bei 1250 °C. Jede Probe mit Bild, Zusammensetzung und Resultat.

[![Alle Proben auf dem Tisch](bilder/uebersicht.jpg)](https://francocav.github.io/keramik/)

### Was die Seite zeigt

- Übersichtsfoto zum Anklicken und jede Probe mit Bild, Zusammensetzung und Resultat
- Grossansicht mit Zoom und bis zu vier Ansichten: entzerrt, schräg, von oben und bei gebogenen Plättchen von der Seite
- Verbogene Plättchen mit gemessener Wölbung und massstäblichem Profil
- Vergleich mit den Aussagen von Lo Senhao, nächste Tests, offene Punkte und Quellen

Ein Link auf eine Probe geht mit ihrem Kürzel, zum Beispiel [`#A10`](https://francocav.github.io/keramik/#A10) oder [`#Pa60-Ro40`](https://francocav.github.io/keramik/#Pa60-Ro40).

### Ohne Internet

`offline/Experiment_1_Ton_und_Glasur_1250C.html` ist dieselbe Seite als eine einzige Datei. Herunterladen (Knopf «Download raw file») und im Browser öffnen, mehr ist nicht nötig.

### Aufbau

| Pfad | Inhalt |
| --- | --- |
| `index.html` | die Seite, lädt die Bilder aus `bilder/` |
| `offline/` | dieselbe Seite als eine Datei, mit allen Bildern |
| `werke/` | eigene Seite für die gedrehten Werke, siehe oben |
| `bilder/` | Probenbilder und Übersichtsfoto |
| `quelle/inhalt.json` | alle Texte: Proben, Resultate, Wölbung, Vergleich, nächste Tests, Quellen |
| `quelle/stil.css`, `quelle/oberflaeche.js` | Darstellung, Seiten und Grossansicht |
| `quelle/bauen.py` | setzt `index.html` und die Offline-Datei zusammen |
| `quelle/ausschnitte.json`, `quelle/bilder_schneiden.py` | schneidet die Bilder aus den Originalfotos |
| `quelle/bilder.json` | Masse der Bilder, entsteht beim Schneiden |

### Ändern

`index.html` und die Offline-Datei nie von Hand ändern, sondern die Teile in `quelle/` bearbeiten und dann im Projektordner bauen:

```
python quelle/bauen.py
```

In den Texten werden Kürzel wie `A10` von selbst zu Verweisen auf die Probe.

Die Bilder sind direkt aus den Originalfotos vom 08.12.2026 geschnitten, mit dem Farbprofil des Fotos. Standort und Kameradaten sind nicht enthalten. Für bessere Fotos die Koordinaten in `ausschnitte.json` anpassen und zuerst neu schneiden:

```
pip install pillow pillow-heif numpy opencv-python-headless
python quelle/bilder_schneiden.py "<Ordner mit den Fotos>"
python quelle/bauen.py
```
