"""
Zweiter Schritt: der genaue Querschnitt eines Werks, geschrieben nach ../daten/modelle.json.
Aufruf aus dem Projektordner, einige Sekunden je Werk:

    python werke/quelle/modell/modell.py "<Ordner Keramik>" 19 20

Aussen gilt der Umriss des Fotos «seite» in voller Auflösung. Rand, Fuss und Unterseite sind in formen.json von Hand
nachgezogen, die Innenwand folgt aus den Drehrillen (rillen.py), zuletzt wird das Gewicht verglichen. Zur Kontrolle
entstehen Tafeln mit dem Modell neben den Fotos. Alles ist in README.md erklärt.

Braucht: pip install numpy scipy numba opencv-python-headless onnxruntime pillow pillow-heif
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

import zeichnen
from kamera import Kamera, aussenprofil
from rillen import Rillen, tangenten

HIER = Path(__file__).resolve().parent
DATEN = HIER.parent / "daten"
TROCKEN = .97                 # trocken zu lederhart, an Werken gemessen, die auf Platte und Waage standen
DICHTE, DICHTE_U = 2.0, .08   # trockener Ton in g/cm³
lies = lambda pfad: json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else {}
zeilenweise = lambda d: "{\n" + ",\n".join(f' "{n}": {json.dumps(d[n], ensure_ascii=False).replace("], [", "],[")}' for n in sorted(d, key=int)) + "\n}\n"


# ------------------------------------------------ Linien ------------------------------------------------
def kurve(P, ds=.15):
    """Glatte Linie durch die Punkte (zentripetale Catmull-Rom-Kurve), alle ds mm ein Punkt"""
    P = np.asarray(P, float)
    if len(P) < 3:
        return np.linspace(P[0], P[-1], max(2, int(np.hypot(*(P[-1] - P[0])) / ds) + 1))
    Q, aus = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]), []
    for i in range(1, len(Q) - 2):
        p = Q[i - 1:i + 3]
        t = np.r_[0, np.cumsum(np.sqrt(np.hypot(*np.diff(p, axis=0).T)))]
        u = np.linspace(t[1], t[2], max(2, int(np.hypot(*(p[2] - p[1])) / ds) + 1), endpoint=i == len(Q) - 3)[:, None]
        misch = lambda a, b, ta, tb: (tb - u) / (tb - ta) * a + (u - ta) / (tb - ta) * b
        a, b, c = (misch(p[j], p[j + 1], t[j], t[j + 1]) for j in range(3))
        aus.append(misch(misch(a, b, t[0], t[2]), misch(b, c, t[1], t[3]), t[1], t[2]))
    return np.vstack(aus)


def linie(punkte):
    """Wie kurve, aber Punkte mit dem Zusatz "ecke" bleiben scharf."""
    teile = [[]]
    for p in punkte:
        teile[-1].append(p[:2])
        if len(p) > 2:
            teile.append([p[:2]])
    return np.vstack([kurve(t) for t in teile if len(t) > 1])


def ringvolumen(P):
    """ml eines Drehkörpers mit dem geschlossenen Halbschnitt P (Regel von Guldin)"""
    a, b = P, np.roll(P, -1, 0)
    k = a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]
    return abs(2 * np.pi * ((a[:, 0] + b[:, 0]) * k).sum() / 6) / 1000


def inhalt(L):
    """ml unter der Innenlinie bis zum Rand"""
    r, z = L[np.argsort(L[:, 1], kind="stable")].T
    return np.trapezoid(np.pi * r * r, z) / 1000


# ------------------------------------------------ Aussen und innen ------------------------------------------------
def vorgabe(z, r):
    """Form für ein Werk, das noch nicht in formen.json steht: 3 mm dicker runder Rand, flacher Fussring. Zum Nachziehen."""
    H, rf = z[-1], round(float(np.interp(.8, z, r)), 1)
    aussen = lambda h: float(np.interp(H - h, z, r))
    steil = np.gradient(gaussian_filter1d(r, 20), z)
    innen = lambda h, t: [aussen(h) - t * np.hypot(1, np.interp(H - h, z, steil)), H - h]
    a = aussen(.6)
    punkte = lambda P: [[*(round(float(v), 1) for v in p[:2]), *p[2:]] for p in P]
    return {"huelle": [.8, round(float(H - .6), 1)], "unten": punkte([[0, 4], [rf - 10, 4], [rf - 7, 3.2], [rf - 5.5, 1], [rf - 5, 0, "ecke"]]), "fuss": punkte([[rf - .6, 0], [rf, .3]]),
            "rand": punkte([[a - .2, H - .2], [a - .8, H], [a - 1.6, H], [a - 2.4, H - .5], innen(2, 3.1), innen(4, 3.4), innen(7, 4), innen(10, 4.5)])}


def startlinie(ra, z, H, boden, t_rand, t_boden):
    """Erste Innenlinie: Aussenwand um die Wandstärke nach innen versetzt, Boden flach"""
    t = np.interp(z, [0, .3 * H, H], [t_boden, t_boden, t_rand])
    g = np.clip(np.convolve(np.pad(np.gradient(ra, z), 12, mode="edge"), np.ones(25) / 25, "valid"), -2, 2)
    l = np.sqrt(1 + g * g)
    ri, zi = ra - t / l, z + t * g / l
    q = (zi > boden + .12 * H) & (z > .1 * H)
    P = np.c_[ri[q], zi[q]][::-1]
    P = np.vstack([P, [[P[-1, 0] * .85, boden + .05 * H], [P[-1, 0] * .55, boden + .8], [0, boden]]])
    return P[np.r_[True, np.hypot(*np.diff(P, axis=0).T) > 1e-6]]


def schliesse(rand, L, schub, q, uebergang=16.):
    """Innenlinie um schub mm nach aussen rücken (dünnere Wand, Boden bleibt), an den gemessenen Rand anschliessen, glätten."""
    r, z = L.T
    tr, tz = tangenten(r, z, 8)
    w = np.clip(np.abs(tz) * 1.6, 0, 1) * schub
    r, z = r - w * tz, z + w * tr
    i0 = np.argmax(rand[:, 1])
    innen = rand[i0:]                                           # vom höchsten Punkt des Randes nach innen
    zl = innen[-1, 1]
    i = np.where(z <= zl + 1e-6)[0]
    i = i[i >= np.argmin(np.abs(z - zl) + (r < 8) * 99)]
    r, z = r[i], z[i]
    w = np.clip((z - (zl - uebergang)) / uebergang, 0, 1)
    r = r + (innen[-1, 0] - r[0]) * w * w * (3 - 2 * w)
    r[-1] = 0
    P = np.c_[r, z]
    if "knauf" in q:                                            # eigene Form in der Mitte
        m = r > q["knauf"][0][0]
        P = P[m & (np.cumsum(~m) == 0)]
        P = np.vstack([P[:-9], kurve(np.vstack([P[-1:-9:-4][::-1], q["knauf"]]))])
        P[-1, 0] = 0
    P = np.vstack([innen[:-1], P])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    u = np.arange(0, s[-1], .15)
    P = np.c_[np.interp(u, s, P[:, 0]), np.interp(u, s, P[:, 1])]
    m = np.r_[2 * P[:1] - P[1:81][::-1], P, (P[-81:-1] * [-1, 1])[::-1]]
    weich = gaussian_filter1d(m, 3 if "knauf" in q else q.get("glatt", 8), axis=0)[80:80 + len(P)]
    w = np.clip((u - (s[len(innen) - 1] - 6)) / 4, 0, 1)[:, None]
    P = P * (1 - w) + weich * w
    P[-1, 0] = 0
    return P


def gleich_viele(P, n=1200):
    """Linie mit n Punkten in gleichen Abständen"""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    return np.stack([np.interp(np.linspace(0, s[-1], n), s, P[:, i]) for i in (0, 1)], 1)


def wandstaerke(P, L, hoehen):
    """Kürzester Abstand der Innenlinie zur Aussenseite auf den Höhen"""
    aussen = cKDTree(P[:np.argmin(np.hypot(*(P - L[0]).T)) + 1])
    return [float(aussen.query(L[np.argmin(np.abs(L[:, 1] - h) + (L[:, 0] < L[:, 0].max() * .35) * 99)])[0]) for h in hoehen]


# ------------------------------------------------ Ein Werk ------------------------------------------------
def rechne(nr, lage, q, gewicht, ordner):
    """Gibt den Halbschnitt (lederhart), den Faktor zum trockenen Zustand, die Kameras und den Eintrag für modelle.json zurück."""
    kameras = {f["art"]: Kamera(ordner, f, lage["hoehe"]) for f in lage["fotos"]}
    z, r = aussenprofil(kameras["seite"], lage["hoehe"], lage["radien"])
    if not q:
        q = vorgabe(z, r)
        print("  noch keine Einzelheiten in formen.json, Vorschlag zum Nachziehen:\n  " + json.dumps({nr: q}, ensure_ascii=False))
    m = (z >= q["huelle"][0] - 1e-6) & (z <= q["huelle"][1] + 1e-6)
    huelle = np.c_[r[m], z[m]]
    aussen = np.vstack([linie([*q["unten"], *q["fuss"], [*huelle[0]]]), huelle[1:]])
    rand = linie([[*huelle[-1]], *q["rand"]])
    H = rand[:, 1].max()

    waage = kameras["waage"].massstab if "waage" in kameras else 1 / TROCKEN
    f = 1 / waage if lage["platte"] is None else (1 / waage + TROCKEN) / 2 if "waage" in kameras else TROCKEN

    # Innenwand aus den Rillen, von mehreren Startlinien aus
    profil = np.vstack([huelle, rand[1:np.argmax(rand[:, 1]) + 1]])
    profil = profil[np.r_[True, np.diff(np.maximum.accumulate(profil[:, 1])) > 1e-4]]
    ra, za = np.r_[profil[0, 0], profil[:, 0]], np.r_[0, profil[:, 1]]
    von_oben = [kameras[a] for a in ("schraeg", "waage") if a in kameras]
    rillen, hoehen, versuche = Rillen(von_oben, (ra, za), H, q.get("boden")), np.arange(0, H, .2), []
    for t in q.get("wand", [6, 8, 10]):
        L, _, rest = rillen.loese(startlinie(np.interp(hoehen, za, ra), hoehen, H, q["boden"][0][1] if "boden" in q else 12., 2.8, t))
        versuche.append((rillen.guete(L), L))
    guete = max(g for g, _ in versuche)

    # Gewicht vergleichen: Wand gleichmässig verschieben, bis Rillen und Gewicht gemeinsam am besten passen
    bis_achse = lambda innen: np.vstack([aussen, rand[1:np.argmax(rand[:, 1]) + 1], innen[1:]])
    dichte = lambda innen: (gewicht or 0) / (ringvolumen(bis_achse(innen)) * f ** 3)
    loesungen = []
    for g, L in versuche:
        if g < guete - .05:
            continue
        beste = None
        for schub in np.arange(-2.5, 2.51, .05) if gewicht else [0.]:
            innen = schliesse(rand, L, schub, q)
            kosten = (schub / q.get("spiel", .5)) ** 2 + ((dichte(innen) - q.get("dichte", DICHTE)) / DICHTE_U) ** 2
            if beste is None or kosten < beste[0]:
                beste = kosten, schub, innen
        loesungen.append(beste[1:])
    innen = loesungen[0][1] if len(loesungen) == 1 else np.mean([gleich_viele(i) for _, i in loesungen], 0)      # etwa gleich gute: Mittel
    return bis_achse(innen), innen, f, kameras, {"schub": np.mean([s for s, _ in loesungen]), "dichte": dichte(innen), "guete": guete, "rest": rest,
                                                "streuung": max(np.hypot(*(gleich_viele(i) - gleich_viele(innen)).T).max() for _, i in loesungen)}


def eintrag(P, L, f, q, kameras):
    """Masse trocken und der Halbschnitt als Linienzug, von der Achse unten aussen herum bis zur Achse oben."""
    P, L = P * f, L * f
    halb, H = lambda v: round(v * 2) / 2, P[:, 1].max()
    wand_u = .5 if q.get("spiel", .5) <= .5 else 1.
    oben, dick, fuss = P[P[:, 1] > H - 2, 0].max(), P[:, 0].max(), P[(P[:, 1] < 1.05) & (P[:, 1] >= 0) & (P[:, 0] > 0), 0].max()
    ml, s = inhalt(L), np.hypot(*np.diff(L, axis=0).T)
    flaeche = (np.pi * (L[:-1, 0] + L[1:, 0]) * s).sum() / 1000
    zug = cv2.approxPolyDP((P * 1000).round().astype(np.int32).reshape(-1, 1, 2), 20, False)[:, 0] / 1000.
    zug[[0, -1], 0] = 0
    return {"hoehe": round(H), "rand": round(2 * oben), **({"bauch": round(2 * dick)} if dick > oben + 1.2 else {}), "fuss": round(2 * fuss),
            "ml": int(round(ml / 5) * 5), "ml_u": int(max(10, round(np.hypot(flaeche * wand_u, .025 * ml) / 5) * 5)),
            "wand": [halb(v) for v in wandstaerke(P, L, (H - 10, H * .5, H * .22))], "wand_u": wand_u,
            "aus": "foto" if "fuss" in kameras else "angenommen", "innen": q.get("innen", "rillen"), "schnitt": [[round(float(a), 2), round(float(b), 2)] for a, b in zug]}


def main(ordner, nummern):
    lagen, formen = lies(HIER / "lagen.json"), lies(HIER / "formen.json")
    gewichte = {str(w["nr"]): w["gewicht"] for w in lies(DATEN / "werke.json")}
    for nr in nummern:
        if nr not in lagen:
            raise SystemExit(f"Werk {nr} fehlt in lagen.json, zuerst einpassen.py aufrufen")
        print(f"Werk {nr}")
        q = formen.get(nr, {})
        P, L, f, kameras, m = rechne(nr, lagen[nr], q, gewichte.get(nr), ordner)
        e = eintrag(P, L, f, q, kameras)
        print(f"  Dichte {m['dichte']:.2f} g/cm³, Wand dafür um {-m['schub']:+.2f} mm verschoben, Rillen stimmen zu {100 * m['guete']:.0f} % überein" if gewichte.get(nr) else "  nicht gewogen, Wand nur aus den Rillen")
        print("  " + ", ".join(f"{k} {v}" for k, v in e.items() if k != "schnitt"))
        for k in kameras.values():
            a = zeichnen.umrissfehler(k, P) * f
            print(f"    {k.art:8} Umriss im Mittel {np.median(a):.2f} mm daneben, 90 % unter {np.percentile(a, 90):.2f}")
        print("  Tafeln:", *zeichnen.tafeln(nr, P, kameras, q.get("fussmitte", (0, 0))), sep="\n    ", flush=True)
        ziel = DATEN / "modelle.json"
        ziel.write_text(zeilenweise({**lies(ziel), nr: e}), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2:])
