# Querschnitte berechnen

Zwei Schritte je Werk. `einpassen.py` findet die Lage der Kamera jedes Fotos, `modell.py` rechnet daraus den Querschnitt und trägt ihn in `../daten/modelle.json` ein.

| Teil | woher |
| --- | --- |
| Aussenwand | Umriss im Foto `seite` in voller Auflösung. Jeder Sehstrahl am Umriss berührt das Werk, der kleinste Abstand zur Achse ist der Radius auf dieser Höhe |
| Rand, Fuss, Unterseite | von Hand nachgezogen in `formen.json`, geprüft an den Tafeln |
| Innenwand | Drehrillen in den Fotos von oben. Sie laufen waagrecht um das Gefäss. Nur mit der richtigen Innenlinie liegt jede Rille in allen Blickrichtungen auf gleicher Höhe |
| Gewicht | Kontrolle: Die Wand wird gleichmässig verschoben, bis Rillen und Gewicht zusammen am besten passen |
| Massstab | Platte unter dem Werk oder Silberfeld der Waage |

## Fotos

| Art | Aufnahme | Wofür |
| --- | --- | --- |
| `seite` | flach von der Seite, auf der Platte, alle Plattenkanten sichtbar | Aussenwand, Fuss, Rand, **nötig** |
| `waage` | trocken auf der Waage, linker, rechter und vorderer Rand der Waage sichtbar | Trockenmasse und Innenwand, **nötig ohne Platte** |
| `schraeg` | von schräg oben, Innenboden sichtbar, Licht von der Seite | Innenwand, Rand |
| `fuss` | umgedreht, von schräg oben auf den Fuss | Unterseite |

## Ablauf

```
pip install numpy scipy numba opencv-python-headless onnxruntime pillow pillow-heif
python werke/quelle/modell/einpassen.py "<Ordner Keramik>" 19 20
python werke/quelle/modell/modell.py "<Ordner Keramik>" 19 20
python werke/quelle/bauen.py
```

1. Gewicht in `../daten/werke.json`, Fotos in `eingaben.json` eintragen.
2. `einpassen.py`: 1 bis 2 Minuten je Werk, schreibt `lagen.json`. Die Abweichung soll im Mittel unter 0,2 mm liegen. Beim ersten Mal wird das Netz zum Freistellen geladen (224 MB).
3. `modell.py`: einige Sekunden je Werk. Fehlt das Werk in `formen.json`, rechnet es mit einer einfachen Form von Rand und Fuss und gibt sie aus. Diese Zeile in `formen.json` übernehmen.
4. Rand, Fuss und Unterseite an den Tafeln nachziehen und Schritt 3 wiederholen, bis sie zu den Fotos passen. Die Tafeln liegen in `~/.cache/keramik-modell/tafeln/`:

| Tafel | zeigt |
| --- | --- |
| `19_ganz.jpg` | jedes Foto mit den Kanten des Modells in Rot, darunter das Modell aus der gleichen Richtung |
| `19_rand.jpg` | Rand stark vergrössert, 10 × 10 mm, Striche alle mm |
| `19_unten.jpg` | Fussfoto abgerollt, darunter das Modell. Senkrecht der Radius in mm, waagrecht einmal rundum. Kanten auf der Standfläche sind gerade, tiefere wandern vorne nach aussen und hinten nach innen |
| `19_schnitt.png` | Halbschnitt auf Millimeterraster, mit den Zahlen wie in `formen.json` |

## eingaben.json

```json
"19": {
  "platte": 200,
  "fotos": [
    {"art": "seite", "foto": "Jan27/….heic", "rahmen": [1070, 1011, 2994, 2038], "platte": {"l": [[1070, 1860, 659, 2183]], "r": [[3051, 1874, 3408, 2172]], "v": [[645, 2226, 3414, 2210]]}},
    {"art": "waage", "foto": "Jan27/….heic", "rahmen": [91, 0, 3024, 1989], "waage": {"l": [435, 1473, 266, 3309], "r": [2976, 2352, 3016, 3349], "v": [401, 3443, 2976, 3441]}},
    {"art": "fuss", "foto": "Jan27/….heic", "rahmen": [225, 1064, 2800, 3472], "neigung": 45}
  ],
  "kanten": [0.1]
}
```

Alle Lagen in Bildpunkten des aufrechten Originals.

| Feld | Bedeutung |
| --- | --- |
| `platte` | Seitenlänge der quadratischen Platte in mm, ohne Plattenfoto weglassen |
| `rahmen` | Feld um das Werk: links, oben, rechts, unten |
| `platte`, `waage` am Foto | ungefähre Strecken auf der Oberkante: `l` links, `r` rechts, `v` vorne, `h` hinten. Bei der Platte mehrere je Seite, bei der Waage eine auf der äusseren Glaskante. Die genaue Kante sucht das Programm |
| `neigung` | nur ohne Platte und Waage: Blick von oben in Grad, ungefähr |
| `dreh` | nur wenn das Foto auf der Seite liegt: Vierteldrehungen |
| `kanten` | wo das Profil knicken darf, als Anteil der Höhe, zum Beispiel am Übergang zum Fuss |
| `fussradius` | nur wenn der Fuss auf den Fotos verdeckt ist: Aussenradius, mm |
| `start` | nur wenn die Einpassung nicht gelingt: ungefähre Höhe und Radien |

## formen.json

Punkte `[Radius, Höhe]` in mm, lederhart, Höhe ab der Standfläche. Der Zusatz `"ecke"` lässt eine Kante scharf.

| Feld | Bedeutung |
| --- | --- |
| `huelle` | von welcher bis zu welcher Höhe der Umriss aus dem Foto gilt |
| `unten` | Unterseite von der Achse nach aussen |
| `fuss` | Fuss aussen, bis zum Anfang von `huelle` |
| `rand` | vom Ende von `huelle` über den Rand nach innen, etwa 8 mm hinunter |
| `boden` | Höhe des Innenbodens an einigen Radien, in den Fotos von oben abgelesen |
| `wand` | Wandstärken in mm, mit denen die Suche nach der Innenwand beginnt, sonst 6, 8 und 10. Etwa gleich gute Ergebnisse werden gemittelt |
| `spiel` | wie weit die Wand für das Gewicht verschoben werden darf, in mm, sonst 0,5. Grösser, wenn kaum Rillen sichtbar sind |
| `dichte` | trockener Ton in g/cm³, sonst 2,0 |
| `innen` | `"gewicht"`, wenn die Wand vor allem aus dem Gewicht folgt. Steht so auf der Seite |
| `glatt` | stärker geglättete Innenlinie, sonst 8 |
| `knauf` | eigene Form in der Mitte, zum Beispiel der Knopf von Werk 4 |
| `fussmitte` | Versatz des Fusses zur Achse in mm, nach vorne und nach rechts. Nur für die Tafel `unten` |

## Genauigkeit

- Umriss des Modells neben dem Umriss im Foto: im Mittel 0,15 mm, 90 % unter 0,31 mm (47 Fotos von 14 Werken)
- Höhe und Durchmesser rund ± 1,5 %, vor allem wegen des Massstabs. Trocknen von lederhart: 3 % kleiner, gemessen an Werken mit Platten- und Waagenfoto
- Innenwand ± 0,5 mm mit deutlichen Rillen, sonst ± 1 mm
- Ohne Foto des Fusses ist die Unterseite angenommen: Mulde rund 4 mm tief, Ring 4 bis 5 mm breit

## Grenzen

Nur runde Gefässe. Deckel und Ausguss kennt das Programm nicht: Die Werke 9 und 10 sind nach dem gleichen Verfahren mit zusätzlichen Schritten von Hand gerechnet. Von 2 und 11 gibt es nur das Foto auf der Waage und das Übersichtsfoto, ihr Querschnitt ist grob. Diese vier stehen nur in `modelle.json`.

Ohne Platte ist die Lage des Seitenfotos weniger sicher. Bei 14 und 15 ist sie in `lagen.json` von Hand verbessert, dort `einpassen.py` nicht erneut aufrufen. Die übrigen zwölf Werke geben neu eingepasst fast den gleichen Schnitt: im Mittel höchstens 0,15 mm anders, an der Innenwand stellenweise bis 0,9 mm.
