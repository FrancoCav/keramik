"""
Schneidet alle Bilder der Werke-Seite aus den Originalfotos und legt sie in werke/bilder/ ab.
Aufruf aus dem Projektordner:

    python werke/quelle/bilder_schneiden.py "<Ordner Keramik>"

Der Ordner enthält Meine_Werke/ mit den Fotos und die PDFs mit den Referenzen. Was geschnitten wird, steht in
ausschnitte.json: Foto und Feld [links, oben, rechts, unten] in Bildpunkten des Originals, dazu «dreh» in Vierteldrehungen.

Bereits vorhandene Bilder bleiben stehen, wenn das Original fehlt. So genügt für einen neuen Monat ein Ordner mit
den neuen Fotos. Das Farbprofil bleibt erhalten, Standort und Kameradaten werden nicht übernommen.

Braucht: pip install pillow pillow-heif pymupdf
"""
import io
import json
import sys
from pathlib import Path

import pillow_heif
from PIL import Image, ImageOps

HIER = Path(__file__).resolve().parent
BILDER = HIER.parent / "bilder"
GROSS, KLEIN = 1900, 640          # längste Seite der Grossbilder, Seite der quadratischen Vorschaubilder
pillow_heif.register_heif_opener()
_fotos, _pdf = {}, {}


def foto(ordner, name):
    """Foto oder Bild aus einem PDF («Datei.pdf#Nummer»), richtig gedreht, mit Farbprofil. None, wenn es fehlt."""
    if name in _fotos:
        return _fotos[name]
    datei, _, nummer = name.partition("#")
    pfad = Path(ordner) / datei if nummer else Path(ordner) / "Meine_Werke" / datei
    if not pfad.exists():
        return None
    if nummer:
        import pymupdf
        dok = _pdf.setdefault(datei, pymupdf.open(pfad))
        bild = Image.open(io.BytesIO(dok.extract_image(int(nummer))["image"]))
    else:
        bild = Image.open(pfad)
    profil = bild.info.get("icc_profile")
    if len(_fotos) > 3:           # die Originale sind gross
        _fotos.pop(next(iter(_fotos)))
    _fotos[name] = ImageOps.exif_transpose(bild).convert("RGB"), profil
    return _fotos[name]


def schneide(ordner, q, pfad, laenge, qualitaet):
    """Ein Ausschnitt nach werke/bilder/<pfad>. Gibt Pfad und Masse zurück."""
    ziel = BILDER / pfad
    f = foto(ordner, q["foto"])
    if f is None:
        if not ziel.exists():
            raise FileNotFoundError(f"{q['foto']} fehlt in {ordner}, und {pfad} gibt es noch nicht")
        with Image.open(ziel) as alt:
            return {"pfad": pfad, "b": alt.width, "h": alt.height}
    bild, profil = f
    teil = bild.crop(q["feld"]) if "feld" in q else bild
    if q.get("dreh"):
        teil = teil.rotate(90 * q["dreh"], expand=True)
    if max(teil.size) > laenge:
        teil.thumbnail((laenge, laenge), Image.LANCZOS)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    teil.save(ziel, "JPEG", quality=qualitaet, optimize=True, progressive=True, **({"icc_profile": profil} if profil else {}))
    return {"pfad": pfad, "b": teil.width, "h": teil.height}


def alles(ordner):
    aus = json.loads((HIER / "ausschnitte.json").read_text(encoding="utf-8"))
    masse = {"uebersicht": {}, "werke": {}, "tone": {}, "referenzen": {}, "glasuren": {}}
    for monat, u in aus["uebersicht"].items():
        x0, y0, x1, y1 = u["feld"]
        felder = {nr: [round(100 * w, 2) for w in ((l - x0) / (x1 - x0), (o - y0) / (y1 - y0), (r - l) / (x1 - x0), (n - o) / (y1 - y0))] for nr, (l, o, r, n) in u["werke"].items()}
        masse["uebersicht"][monat] = {**schneide(ordner, u, f"uebersicht/{monat}.jpg", u.get("breite", 2200), 88), "felder": felder}
    for nr, w in aus["werke"].items():
        zaehler, bilder = {}, []
        for q in w["bilder"]:
            a = q["ansicht"]
            zaehler[a] = zaehler.get(a, 0) + 1
            name = f"{int(nr):03d}/{a}{zaehler[a] if zaehler[a] > 1 else ''}.jpg"
            bilder.append({"ansicht": a, **schneide(ordner, q, name, GROSS, 86)})
        start = next((i for i, q in enumerate(w["bilder"]) if q["foto"] == w["haupt"]["foto"]), 0)
        masse["werke"][nr] = {"start": start, "klein": schneide(ordner, w["haupt"], f"{int(nr):03d}/klein.jpg", KLEIN, 84), "bilder": bilder}
    for name, q in aus["tone"].items():
        masse["tone"][name] = schneide(ordner, q, f"tone/{name}.jpg", 420, 86)
    for name, q in aus["referenzen"].items():
        masse["referenzen"][name] = schneide(ordner, q, f"referenzen/{name}.jpg", GROSS, 92)
    for name, q in aus.get("glasuren", {}).items():
        masse["glasuren"][name] = schneide(ordner, q, f"glasuren/{name}.jpg", GROSS, 86)
    text = json.dumps(masse, ensure_ascii=False, indent=1)
    (HIER / "bilder.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    return masse


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    m = alles(sys.argv[1])
    dateien = [d for d in BILDER.rglob("*") if d.is_file()]
    print(f"{len(m['werke'])} Werke, {len(dateien)} Bilder, {sum(d.stat().st_size for d in dateien) / 1e6:.1f} MB")
