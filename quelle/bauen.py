"""
Setzt die Seite aus den Teilen in diesem Ordner zusammen.
Aufruf aus dem Projektordner: python quelle/bauen.py

index.html    Webseite, lädt die Bilder einzeln aus bilder/
offline/      dieselbe Seite als eine einzige Datei, mit allen Bildern darin
"""
import base64
import json
from pathlib import Path

HIER = Path(__file__).resolve().parent
PROJEKT = HIER.parent
ADRESSE = "https://francocav.github.io/keramik/"
OFFLINE = "offline/Experiment_1_Ton_und_Glasur_1250C.html"

SEITE = """<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ton und Glasur bei 1250 °C</title>
<meta name="description" content="Experiment 1 Schaffhausen: 43 Proben aus wildem Ton, Holzasche und Rheinschlamm, gebrannt bei 1250 °C im Elektroofen">
{kopf}<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%2333221a'/%3E%3Cpath d='M9 7h14v18H9z' fill='%23e9dfd0'/%3E%3Cpath d='M9 7h14v7c-3 3-5-1-8 2-2 2-4 1-6 0z' fill='%23b9812f'/%3E%3C/svg%3E">
<style>
{stil}
</style>
</head>
<body>
<header><div class="innen">
  <div class="kopfzeile"><div><h1>{titel}</h1><p>{untertitel}</p></div><div id="schalter"></div></div>
  <nav id="nav" aria-label="Seiten"></nav>
</div></header>
<main class="innen" id="inhalt"></main>
<footer><div class="innen"><p id="stand"></p></div></footer>
<dialog id="gross" class="gross" aria-labelledby="g-code">
  <div class="g-kopf"><h2 id="g-code"></h2><p id="g-aus"></p><button type="button" class="g-knopf" id="g-zu" aria-label="Schliessen">×</button></div>
  <div class="g-buehne" id="g-buehne" tabindex="-1"><img id="g-bild" alt="" draggable="false">
    <button type="button" class="g-knopf g-pfeil links" id="g-vor" aria-label="Vorherige Probe">‹</button><button type="button" class="g-knopf g-pfeil rechts" id="g-nach" aria-label="Nächste Probe">›</button>
    <div class="g-lupe"><button type="button" class="g-knopf" id="g-minus" aria-label="Verkleinern">−</button><button type="button" class="g-knopf" id="g-plus" aria-label="Vergrössern">+</button></div></div>
  <div class="g-fuss"><div class="g-ansichten" id="g-ansichten" role="tablist" aria-label="Ansichten"></div><div class="g-text" id="g-text"></div></div>
</dialog>
<noscript><p style="padding:20px">Diese Seite braucht JavaScript.</p></noscript>
{bilder}
<script>
{oberflaeche}
starte();
</script>
</body>
</html>
"""


# Vorschau, wenn der Link verschickt wird
VORSCHAU = f"""<meta property="og:type" content="website">
<meta property="og:title" content="Ton und Glasur bei 1250 °C">
<meta property="og:description" content="43 Proben aus wildem Ton, Holzasche und Rheinschlamm, mit Bildern und Resultaten">
<meta property="og:url" content="{ADRESSE}">
<meta property="og:image" content="{ADRESSE}bilder/uebersicht.jpg">
"""


def lies(name):
    return (HIER / name).read_text(encoding="utf-8")


def bilddateien(bilder):
    yield bilder["uebersicht"]["pfad"]
    for ansichten in bilder["proben"].values():
        for a in ansichten.values():
            yield a["pfad"]


def daten():
    inhalt, bilder = json.loads(lies("inhalt.json")), json.loads(lies("bilder.json"))
    codes = {p["code"] for p in inhalt["proben"]}
    if codes != set(bilder["proben"]):
        raise ValueError(f"Text und Bilder passen nicht zusammen: {sorted(codes ^ set(bilder['proben']))}")
    return inhalt, bilder


def seite(inhalt, bilder, ordner="", eingebettet="", offline="", kopf=""):
    """Fertige Seite. ordner: Bilderordner, eingebettet: Bilder in der Datei selbst, offline: Link auf die Offline-Fassung."""
    als_js = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    skript = "\n".join([f"const INHALT={als_js(inhalt)};", f"const BILDER={als_js(bilder)};", f"const BILDORDNER={als_js(ordner)}, OFFLINE={als_js(offline)};", lies("oberflaeche.js")])
    text = SEITE
    for name, wert in (("kopf", kopf), ("stil", lies("stil.css")), ("titel", inhalt["titel"]), ("untertitel", inhalt["untertitel"]), ("oberflaeche", skript.replace("</script", "<\\/script")), ("bilder", eingebettet)):
        text = text.replace("{" + name + "}", wert)
    return text


def schreibe(pfad, text):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(text, encoding="utf-8", newline="\n")
    print(f"{pfad.relative_to(PROJEKT)} ({pfad.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    inhalt, bilder = daten()
    schreibe(PROJEKT / "index.html", seite(inhalt, bilder, ordner="bilder/", offline=OFFLINE, kopf=VORSCHAU))
    einbetten = lambda p: f'<script type="text/plain" id="bild-{p}">{base64.b64encode((PROJEKT / "bilder" / p).read_bytes()).decode("ascii")}</script>'
    schreibe(PROJEKT / OFFLINE, seite(inhalt, bilder, eingebettet="\n".join(map(einbetten, bilddateien(bilder)))))
