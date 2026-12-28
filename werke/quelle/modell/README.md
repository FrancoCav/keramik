# Querschnitte berechnen

`modell.py` berechnet aus Fotos und Gewicht den Querschnitt eines Werks und trägt ihn in `../daten/modelle.json` ein. Aussen gilt der Umriss auf allen Fotos gemeinsam, den Massstab gibt die Platte oder die Waage. Innen ist die Wand so dick, dass das Gewicht stimmt.

## Fotos

| Art | Aufnahme | Wofür |
| --- | --- | --- |
| `seite` | flach von der Seite, auf der Platte, alle Plattenkanten sichtbar | Höhe und Profil, **nötig** |
| `waage` | trocken auf der Waage, linker, rechter und vorderer Rand der Waage sichtbar | Trockenmasse, **nötig ohne Platte** |
| `schraeg` | von schräg oben, Innenboden sichtbar | Rand, Innenboden |
| `fuss` | umgedreht auf der Platte | Fussring |

## Ablauf

1. Gewicht in `../daten/werke.json`, Fotos und Masse in `eingaben.json` (siehe unten)
2. Im Projektordner, 1 bis 2 Minuten je Werk:

   ```
   pip install numpy scipy numba opencv-python-headless onnxruntime pillow pillow-heif
   python werke/quelle/modell/modell.py "<Ordner Keramik>" 19 20
   ```

   Beim ersten Mal wird das Netz zum Freistellen geladen (224 MB).
3. Kontrollbild ansehen: Die rosa Kreise liegen auf Rand und Fuss, die Abweichung bleibt im Mittel unter 0,2 mm.
4. `rand`, `boden`, `fussring` und `mulde` eintragen und nochmals rechnen. Am trockenen Werk gemessen sind sie am genauesten. Sonst im Kontrollbild ablesen: `boden` auf der Skala in der Mitte (Striche alle 2 mm, rot alle 10 mm), dort wo die Mitte der Drehrillen liegt, `fussring` auf den Kreisen im Fuss (alle 2 mm, orange alle 10 mm)
5. `python werke/quelle/bauen.py`

## eingaben.json

```json
"19": {
  "platte": 200,
  "fotos": [
    {"art": "seite", "foto": "Jan27/….heic", "rahmen": [1070, 1011, 2994, 2038], "platte": {"l": [[1070, 1860, 659, 2183]], "r": [[3051, 1874, 3408, 2172]], "v": [[645, 2226, 3414, 2210]]}},
    {"art": "waage", "foto": "Jan27/….heic", "rahmen": [91, 0, 3024, 1989], "waage": {"l": [435, 1473, 266, 3309], "r": [2976, 2352, 3016, 3349], "v": [401, 3443, 2976, 3441]}}
  ],
  "kanten": [0.12],
  "rand": 2.9, "boden": 16.0, "fussring": 21.6, "mulde": 4.2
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
| `rand` | Wandstärke am Rand, mm |
| `boden` | Innenboden über der Standfläche, mm. `null`, wenn er nicht sichtbar ist: dann gilt 8,5 mm über der Mulde |
| `fussring`, `mulde` | Innenradius des Fussrings und Tiefe der Mulde, mm |
| `kehle` | Übergang vom Boden zur Wand als Anteil der Höhe, sonst 0,16 |
| `fussradius` | nur wenn der Fuss auf den Fotos verdeckt ist: Aussenradius, mm |
| `start` | nur wenn die Einpassung nicht gelingt: ungefähre Höhe und Radien |
| `mitte` | eigene Innenlinie in der Mitte, zum Beispiel der Knauf von Werk 4 |

## Annahmen

- Trockener Ton 1,90 ± 0,08 g/cm³, für alle Tone gleich
- Trocknen von lederhart: 3 % kleiner, gemessen an Werken mit Platten- und Waagenfoto
- Silberfeld der Waage (Soehnle Page Comfort 100) 153,8 mm breit
- Aussenmasse ± 2 %, daraus und aus den Innenmassen die Unsicherheit von Volumen und Wand

## Grenzen

Nur runde Gefässe. Deckel und Ausguss kennt das Programm nicht: Die Werke 9 und 10 sind mit zusätzlichen Schritten gerechnet, ebenso 2 und 11, von denen es nur die Waage und das Übersichtsfoto gibt. Sie fehlen deshalb in `eingaben.json`. Bei Werk 5 ist der Rand von Hand begradigt.

Die übrigen Werke ergeben mit diesem Programm auf 1 mm und 10 ml die gleichen Werte wie auf der Seite.
