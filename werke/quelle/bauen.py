"""
Setzt werke/index.html aus den Teilen in diesem Ordner zusammen und prüft, ob Daten und Bilder zusammenpassen.
Aufruf aus dem Projektordner: python werke/quelle/bauen.py

Der Grundstil kommt aus quelle/stil.css der Experiment-Seite, stil.css hier ergänzt ihn.
"""
import json
import re
from pathlib import Path

HIER = Path(__file__).resolve().parent
ZIEL = HIER.parent / "index.html"
BILDER = HIER.parent / "bilder"
ADRESSE = "https://francocav.github.io/keramik/werke/"
ZEICHEN = "M7 25c1 14 27 16 30 0M29 5c-8 2-9 7-4 10c6 4 5 13-3 14c-6 1-9-4-5-6"      # Werkzeichen: Schale mit Dampf

SEITE = """<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titel}, Keramik</title>
<meta name="description" content="{beschreibung}">
<meta property="og:type" content="website">
<meta property="og:title" content="{titel}, Keramik">
<meta property="og:description" content="{beschreibung}">
<meta property="og:url" content="{adresse}">
<meta property="og:image" content="{adresse}bilder/{vorschau}">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 44 44'%3E%3Crect width='44' height='44' rx='8' fill='%2333221a'/%3E%3Cpath d='{zeichen}' fill='none' stroke='%23f3e6d8' stroke-width='4.4' stroke-linecap='round'/%3E%3C/svg%3E">
<style>
{stil}
</style>
</head>
<body>
<header><div class="innen">
  <div class="kopfzeile"><div class="titel"><svg class="zeichen" viewBox="0 0 44 44" aria-hidden="true"><path d="{zeichen}"/></svg><div><h1>{titel}</h1><p>{untertitel}</p></div></div><div id="schalter"></div></div>
  <nav id="nav" aria-label="Seiten"></nav>
</div></header>
<main class="innen" id="inhalt"></main>
<footer><div class="innen"><p id="stand"></p></div></footer>
<dialog id="gross" class="gross" aria-labelledby="g-name">
  <div class="g-kopf"><span class="schild" id="g-nr"></span><h2 id="g-name"></h2><p id="g-aus"></p><button type="button" class="g-knopf" id="g-zu" aria-label="Schliessen">×</button></div>
  <div class="g-buehne" id="g-buehne" tabindex="-1"><img id="g-bild" alt="" draggable="false">
    <button type="button" class="g-knopf g-pfeil links" id="g-vor" aria-label="Zurück">‹</button><button type="button" class="g-knopf g-pfeil rechts" id="g-nach" aria-label="Weiter">›</button>
    <div class="g-lupe"><button type="button" class="g-knopf" id="g-minus" aria-label="Verkleinern">−</button><button type="button" class="g-knopf" id="g-plus" aria-label="Vergrössern">+</button></div></div>
  <div class="g-fuss"><div class="g-ansichten" id="g-ansichten" role="tablist" aria-label="Ansichten"></div><div class="g-text" id="g-text"></div></div>
  <div class="g-seite" id="g-seite" tabindex="0"></div>
</dialog>
<noscript><p style="padding:20px">Diese Seite braucht JavaScript.</p></noscript>
<script>
{skript}
starte();
</script>
</body>
</html>
"""


def lies(pfad):
    return Path(pfad).read_text(encoding="utf-8")


def pruefe(daten, bilder):
    """Findet die üblichen Lücken beim Ergänzen, bevor die Seite damit online geht."""
    fehler = []
    monate = {m["id"] for m in daten["monate"]}
    nummern = [w["nr"] for w in daten["werke"]]
    if nummern != sorted(set(nummern)):
        fehler.append("werke.json: Nummern doppelt oder nicht aufsteigend")
    for w in daten["werke"]:
        nr = str(w["nr"])
        if w["monat"] not in monate:
            fehler.append(f"Werk {nr}: Monat {w['monat']} fehlt in monate.json")
        if w["ton"] not in daten["tone"]:
            fehler.append(f"Werk {nr}: Ton {w['ton']} fehlt in tone.json")
        if nr not in bilder["werke"]:
            fehler.append(f"Werk {nr}: keine Bilder in ausschnitte.json")
        elif w.get("glasiert") and not any(b["ansicht"] == "glasiert" for b in bilder["werke"][nr]["bilder"]):
            fehler.append(f"Werk {nr}: glasiert, aber kein Bild mit der Ansicht «glasiert»")
        if nr not in daten["modelle"]:
            print(f"Hinweis: Werk {nr} hat noch keinen Querschnitt in modelle.json")
    for nr, m in daten["modelle"].items():
        if int(nr) not in nummern:
            fehler.append(f"modelle.json: Werk {nr} fehlt in werke.json")
        for teil in ("schnitt", "links", "deckel"):
            if teil in m and (m[teil][0][0] != 0 or m[teil][-1][0] != 0 or min(r for r, _ in m[teil]) < 0):
                fehler.append(f"modelle.json: Werk {nr}, «{teil}» muss auf der Achse (0 mm) beginnen und enden")
    for monat, u in bilder["uebersicht"].items():
        for nr in u["felder"]:
            if int(nr) not in nummern:
                fehler.append(f"Übersicht {monat}: Werk {nr} fehlt in werke.json")
    for art, liste in (("referenzen", [s for g in daten["referenzen"] for s in g["stuecke"]]), ("glasuren", daten["glasuren"])):
        fehler += [f"{art}.json: {s['id']} hat kein Bild" for s in liste if s["id"] not in bilder[art]]
    pfade = [u["pfad"] for u in bilder["uebersicht"].values()] + [b["pfad"] for art in ("tone", "referenzen", "glasuren") for b in bilder[art].values()]
    pfade += [b["pfad"] for w in bilder["werke"].values() for b in [w["klein"], *w["bilder"]]]
    fehler += [f"Bild fehlt: {p}" for p in pfade if not (BILDER / p).exists()]
    if fehler:
        raise SystemExit("Nicht gebaut:\n  " + "\n  ".join(fehler))


def daten_und_bilder():
    daten = {p.stem: json.loads(lies(p)) for p in sorted((HIER / "daten").glob("*.json"))}
    bilder = json.loads(lies(HIER / "bilder.json"))
    bilder.setdefault("glasuren", {})
    for gruppe in daten["referenzen"]:                       # Umrisszeichnungen liegen als SVG da, die Masse stehen darin
        for s in gruppe["stuecke"]:
            if s.get("zeichnung"):
                svg = BILDER / "referenzen" / f"{s['id']}.svg"
                b, h = re.search(r'width="(\d+)" height="(\d+)"', lies(svg)).groups()
                bilder["referenzen"][s["id"]] = {"pfad": f"referenzen/{svg.name}", "b": int(b), "h": int(h)}
    return daten, bilder


def baue():
    daten, bilder = daten_und_bilder()
    pruefe(daten, bilder)
    als_js = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    skript = f"const DATEN={als_js(daten)};\nconst BILDER={als_js(bilder)};\n{lies(HIER / 'oberflaeche.js')}"
    texte = daten["texte"]
    teile = {"titel": texte["titel"], "untertitel": texte["untertitel"], "beschreibung": texte["beschreibung"], "adresse": ADRESSE, "zeichen": ZEICHEN,
             "vorschau": list(bilder["uebersicht"].values())[-1]["pfad"], "stil": lies(HIER.parent.parent / "quelle" / "stil.css").rstrip() + "\n\n" + lies(HIER / "stil.css").rstrip(), "skript": skript}
    seite = re.sub(r"\{(\w+)\}", lambda t: teile.get(t[1], t[0]), SEITE)
    ZIEL.write_text(seite, encoding="utf-8", newline="\n")
    print(f"{ZIEL.relative_to(HIER.parent.parent)}: {len(daten['werke'])} Werke, {len(seite) / 1000:.0f} kB")


if __name__ == "__main__":
    baue()
