"""
Schneidet alle Probenbilder direkt aus den Originalfotos und legt sie in bilder/ ab.
Aufruf aus dem Projektordner: python quelle/bilder_schneiden.py "<Ordner mit den Fotos>"
Braucht: pip install pillow pillow-heif numpy opencv-python-headless

gross    Hauptansicht: Plättchen entzerrt, Tonproben als enger Ausschnitt
schraeg  Ausschnitt in den Bildpunkten des Fotos, nicht umgerechnet
oben     Ausschnitt aus dem Foto von oben, nur um 90 Grad gedreht
seite    Seitenansicht aus dem Übersichtsfoto, nur für gebogene Plättchen

Das Farbprofil der Fotos bleibt erhalten. Standort und Kameradaten werden nicht übernommen.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pillow_heif
from PIL import Image

HIER = Path(__file__).resolve().parent
BILDER = HIER.parent / "bilder"
ANSICHTEN = ("gross", "schraeg", "oben", "seite")
LAENGE = 1400  # entzerrtes Plättchen, Länge in Bildpunkten
SEITE, OBEN, UNTEN = 70, 96, 62  # Rand darum herum; oben breiter, damit das Schild das Plättchen nicht verdeckt
pillow_heif.register_heif_opener()
_fotos = {}


def foto(ordner, name):
    """Bildpunkte und Farbprofil eines Fotos."""
    if name not in _fotos:
        pfad = Path(ordner) / f"{name}_iOS.heic"
        if not pfad.exists():
            raise FileNotFoundError(f"{pfad.name} fehlt in {ordner}")
        bild = Image.open(pfad)
        _fotos[name] = np.asarray(bild.convert("RGB")), bild.info["icc_profile"]
    return _fotos[name]


def ausschnitt(a, x0, y0, x1, y1, dreh=0):
    h, b = a.shape[:2]
    return np.ascontiguousarray(np.rot90(a[max(0, y0):min(h, y1), max(0, x0):min(b, x1)], dreh))


def entzerrt(a, ecken, verhaeltnis):
    hoehe = int(LAENGE * verhaeltnis)
    ziel = np.array([[SEITE, OBEN], [SEITE + LAENGE, OBEN], [SEITE + LAENGE, OBEN + hoehe], [SEITE, OBEN + hoehe]], np.float32)
    m = cv2.getPerspectiveTransform(np.array(ecken, np.float32), ziel)
    return cv2.warpPerspective(a, m, (LAENGE + 2 * SEITE, hoehe + OBEN + UNTEN), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)


def speichere(a, profil, pfad, qualitaet=96):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(a).save(pfad, "JPEG", quality=qualitaet, subsampling=0, optimize=True, progressive=True, icc_profile=profil)
    return {"b": a.shape[1], "h": a.shape[0]}


def uebersicht(ordner, u):
    """Übersichtsbild und Lage der Proben darin, in Prozent."""
    a, profil = foto(ordner, u["foto"])
    x0, y0, x1, y1 = u["feld"]
    teil = cv2.resize(ausschnitt(a, x0, y0, x1, y1), (u["breite"], round((y1 - y0) * u["breite"] / (x1 - x0))), interpolation=cv2.INTER_AREA)
    felder = {k: [round(100 * w, 2) for w in ((l - x0) / (x1 - x0), (o - y0) / (y1 - y0), (r - l) / (x1 - x0), (n - o) / (y1 - y0))] for k, (l, o, r, n) in u["proben"].items()}
    return {"pfad": "uebersicht.jpg", "foto": u["foto"], **speichere(teil, profil, BILDER / "uebersicht.jpg", 90), "felder": felder}


def schneide(ordner):
    aus = json.loads((HIER / "ausschnitte.json").read_text(encoding="utf-8"))
    masse = {}
    for code, p in aus["proben"].items():
        masse[code] = {}
        for ansicht in ANSICHTEN:
            if ansicht not in p:
                continue
            q = p[ansicht]
            a, profil = foto(ordner, q["foto"])
            teil = entzerrt(a, q["ecken"], q["verhaeltnis"]) if "ecken" in q else ausschnitt(a, *q["feld"], q.get("dreh", 0))
            pfad = f"{ansicht}/{p['datei']}.jpg"
            masse[code][ansicht] = {"pfad": pfad, "foto": q["foto"], **speichere(teil, profil, BILDER / pfad)}
    masse = {"uebersicht": uebersicht(ordner, aus["uebersicht"]), "proben": masse}
    text = json.dumps(masse, ensure_ascii=False, indent=1)
    (HIER / "bilder.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    return masse


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    m = schneide(sys.argv[1])
    dateien = list(BILDER.rglob("*.jpg"))
    print(f"{len(m['proben'])} Proben, {len(dateien)} Bilder, {sum(d.stat().st_size for d in dateien) / 1e6:.1f} MB")
