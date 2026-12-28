"""Kontrolle: das Modell durch die Kamera jedes Fotos zeichnen und neben das Foto legen."""
import cv2
import numpy as np
from numba import njit
from scipy.spatial import cKDTree

from lage import CACHE

ROT, GELB = (0, 0, 255), (0, 255, 255)


@njit(cache=True)
def _raster(px, py, pw, T, Z, I, B):
    """Dreiecke mit Tiefenspeicher. Z: Kehrwert der Tiefe, I: Dreieck, B: Lage darin."""
    h, w = Z.shape
    for t in range(T.shape[0]):
        a, b, c = T[t]
        x0, y0, x1, y1, x2, y2 = px[a], py[a], px[b], py[b], px[c], py[c]
        A = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(A) < 1e-9:
            continue
        for v in range(max(0, int(np.floor(min(y0, y1, y2)))), min(h - 1, int(np.ceil(max(y0, y1, y2)))) + 1):
            for u in range(max(0, int(np.floor(min(x0, x1, x2)))), min(w - 1, int(np.ceil(max(x0, x1, x2)))) + 1):
                l1 = ((u - x0) * (y2 - y0) - (x2 - x0) * (v - y0)) / A
                l2 = ((x1 - x0) * (v - y0) - (u - x0) * (y1 - y0)) / A
                l0 = 1 - l1 - l2
                if l0 < -1e-6 or l1 < -1e-6 or l2 < -1e-6:
                    continue
                q = l0 * pw[a] + l1 * pw[b] + l2 * pw[c]
                if q > Z[v, u]:
                    Z[v, u], I[v, u] = q, t
                    B[v, u, 0], B[v, u, 1], B[v, u, 2] = l0, l1, l2


def koerper(k, P, feld, zoom, m=360):
    """Drehkörper mit dem Halbschnitt P im Bildfeld (x0, y0, x1, y1): Abschnitt von P (-1: nichts), Raumpunkt und Tiefe je Bildpunkt."""
    x0, y0, x1, y1 = feld
    w, h, n = int((x1 - x0) * zoom), int((y1 - y0) * zoom), len(P)
    ph = np.linspace(0, 2 * np.pi, m, endpoint=False)
    X = np.stack([P[:, :1] * np.cos(ph), P[:, :1] * np.sin(ph), np.repeat(P[:, 1:], m, 1)], -1).reshape(-1, 3)
    i, j = np.arange(n - 1)[:, None] * m, np.arange(m)[None]
    a, b, c, d = i + j, i + m + j, i + m + (j + 1) % m, i + (j + 1) % m
    T = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
    abschnitt = np.tile(np.repeat(np.arange(n - 1), m), 2)
    p, tiefe = k.bildpunkte(X)
    Z, I, B = np.zeros((h, w)), np.full((h, w), -1, np.int64), np.zeros((h, w, 3))
    _raster((p[:, 0] - x0) * zoom, (p[:, 1] - y0) * zoom, 1 / tiefe, T, Z, I, B)
    da = I >= 0
    s, Q = np.full((h, w), -1), np.zeros((h, w, 3))
    s[da] = abschnitt[I[da]]
    Q[da] = np.einsum("ij,ijk->ik", B[da], X[T[I[da]]])
    return s, Q, np.where(da, 1 / np.maximum(Z, 1e-12), 1e4)


def bildfeld(k, P, rand=6):
    """Rechteck um das ganze Werk im Foto, dazu rand mm"""
    ph = np.radians(np.arange(0, 360, 4.))
    p = np.vstack([k.kreis(*P[i], ph) for i in np.linspace(0, len(P) - 1, 40).astype(int)])
    return (*(p.min(0) - rand * k.px), *(p.max(0) + rand * k.px))


def umrissfehler(k, P, zoom=.6):
    """Abstand vom Umriss im Foto zum Umriss des gezeichneten Modells, mm je Punkt"""
    feld = bildfeld(k, P)
    s, _, _ = koerper(k, P, feld, zoom)
    c = max(cv2.findContours((s >= 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)[:, 0] / zoom + feld[:2]
    return cKDTree(c).query(k.umriss[::5])[0] / k.px


def ausschnitt(k, feld, zoom):
    x0, y0, x1, y1 = feld
    M = np.float32([[1 / zoom, 0, x0], [0, 1 / zoom, y0]])
    return cv2.warpAffine(k.bild, M, (int((x1 - x0) * zoom), int((y1 - y0) * zoom)), flags=(cv2.INTER_CUBIC if zoom >= 1 else cv2.INTER_AREA) | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


def vergleich(k, P, feld, zoom, m=720, sprung=1.5):
    """Foto, Foto mit den Kanten des Modells, Modell mit ähnlichem Licht"""
    foto, (s, Q, tiefe) = ausschnitt(k, feld, zoom), koerper(k, P, feld, zoom, m)
    da, linien = s >= 0, np.zeros(s.shape, bool)
    linien[:, 1:] |= np.abs(np.diff(tiefe, axis=1)) > sprung
    linien[1:] |= np.abs(np.diff(tiefe, axis=0)) > sprung
    mit = foto.copy()
    mit[linien] = ROT
    # Helligkeit aus der Richtung der Oberfläche, das Licht ist an das Foto angepasst
    d = np.diff(P, axis=0)
    l = np.maximum(np.hypot(*d.T), 1e-9) * np.sign((P[:-1, 0] * P[1:, 1] - P[1:, 0] * P[:-1, 1]).sum())
    w, i, grau = np.arctan2(Q[da][:, 1], Q[da][:, 0]), s[da], cv2.cvtColor(foto, cv2.COLOR_BGR2GRAY)[da].astype(float)
    nr, nz = (d[:, 1] / l)[i], (-d[:, 0] / l)[i]
    nx, ny = nr * np.cos(w), nr * np.sin(w)
    F, g = np.c_[np.ones(len(i)), nx, ny, nz, nz ** 2, nx ** 2, nx * nz, ny * nz], np.ones(len(i))
    for _ in range(4):
        c = np.linalg.lstsq(F * g[:, None], grau * g, rcond=None)[0]
        e = grau - F @ c
        g = 1 / np.sqrt(1 + (e / (1.5 * np.median(np.abs(e)) + 1e-6)) ** 2)
    modell = np.full(foto.shape, 235, np.uint8)
    modell[da] = np.clip((F @ c)[:, None] * np.median(foto[da], 0) / max(np.median(grau), 1), 0, 255)
    return foto, mit, modell


# ------------------------------------------------ Tafeln ------------------------------------------------
schreib = lambda b, t, x, y, f=ROT, g=.6: cv2.putText(b, t, (int(x), int(y)), cv2.FONT_HERSHEY_SIMPLEX, g, f, 2 if g > .5 else 1, cv2.LINE_AA)


def neben(teile, pfad):
    h = max(t.shape[0] for t in teile)
    cv2.imwrite(str(pfad), np.hstack([cv2.copyMakeBorder(t, 0, h - t.shape[0], 0, 6, cv2.BORDER_CONSTANT, value=(40, 40, 40)) for t in teile]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return pfad


def tafel_ganz(P, kameras, pfad, breite=620):
    """Je Foto: Foto mit den Kanten des Modells, darunter das Modell"""
    teile = []
    for k in kameras.values():
        feld = bildfeld(k, P, 4)
        _, mit, modell = vergleich(k, P, feld, breite / (feld[2] - feld[0]), sprung=5)
        schreib(mit, k.art, 10, 26)
        teile.append(np.vstack([mit, modell]))
    return neben(teile, pfad)


def tafel_rand(P, kameras, pfad, mm=10, z=34):
    """Der Rand stark vergrössert, 10 x 10 mm lederhart. Oben das Foto, unten mit dem Modell. Striche alle mm."""
    H, teile = P[:, 1].max(), []
    R = P[P[:, 1] > H - .5, 0].mean()
    for k in (k for k in kameras.values() if not k.kopf):
        for grad, wo in ((-90, "links"), (90, "rechts")) if k.art == "seite" else ((0, "vorne"), (180, "hinten")):
            p = k.raum(np.array([R]), np.array([H - 1.5]), np.radians([grad]))
            (x, y), s = k.bildpunkte(p)[0][0], k.K[0, 0] / np.linalg.norm(k.ort - p[0])
            foto, mit, _ = vergleich(k, P, (x - mm / 2 * s, y - mm / 2 * s, x + mm / 2 * s, y + mm / 2 * s), z / s)
            schreib(mit, f"{k.art} {wo}", 10, 24)
            for b in (foto, mit):
                for i in range(mm + 1):
                    cv2.line(b, (i * z, b.shape[0]), (i * z, b.shape[0] - (16 if i % 5 == 0 else 8)), GELB, 1)
                    cv2.line(b, (0, i * z), (16 if i % 5 == 0 else 8, i * z), GELB, 1)
            teile.append(np.vstack([foto, mit]))
    return neben(teile, pfad)


def tafel_unten(P, k, mitte, pfad, px=14, je=3):
    """Foto des Fusses abgerollt, darunter das Modell: senkrecht der Radius auf der Standfläche (mm lederhart), waagrecht einmal rundum.
    Was auf der Standfläche liegt, ist eine gerade Linie, was tiefer liegt, wandert vorne nach aussen und hinten nach innen."""
    R = np.interp(6, P[:np.argmax(P[:, 0]), 1], P[:np.argmax(P[:, 0]), 0]) + 4
    ph, rr = np.radians(np.arange(-180, 180, 1 / je)), np.arange(0, R, 1 / px)
    vorne, rechts = (k.raum(1., 0., np.array(w)) for w in (0., np.pi / 2))
    feld = bildfeld(k, P)
    foto, _, modell = vergleich(k, P, feld, 1.)
    teile = []
    for b, versatz in ((foto, mitte[0] * vorne + mitte[1] * rechts), (modell, 0)):       # der Fuss sitzt oft nicht genau in der Achse
        p = np.stack([k.bildpunkte(k.raum(r, 0., ph) + versatz)[0] for r in rr]) - feld[:2]
        q = cv2.remap(b, *p.astype(np.float32).transpose(2, 0, 1), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)[::-1].copy()
        for v in range(int(R) + 1):
            y = int(len(rr) - 1 - v * px)
            cv2.line(q, (0, y), (18 if v % 5 == 0 else 8, y), GELB, 1)
            if v % 5 == 0:
                schreib(q, str(v), 22, y + 5, GELB, .5)
        for grad, wo in ((-90, "links"), (0, "vorne"), (90, "rechts")):
            schreib(q, wo, (grad + 180) * je, 16, GELB, .5)
        teile.append(q)
    cv2.imwrite(str(pfad), np.vstack(teile), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return pfad


def tafel_schnitt(P, pfad, z=12):
    """Der Halbschnitt mit Raster in mm lederhart, wie die Zahlen in formen.json"""
    H, R = P[:, 1].max(), P[:, 0].max()
    b = np.full((int((H + 10) * z), int((R + 14) * z), 3), 255, np.uint8)
    ort = lambda r, h: (int((r + 8) * z), int((H + 4 - h) * z))
    cv2.fillPoly(b, [np.round((np.c_[P[:, 0] + 8, H + 4 - P[:, 1]]) * z * 8).astype(np.int32)], (170, 200, 225), cv2.LINE_AA, 3)
    for v in range(0, int(R) + 5):
        cv2.line(b, ort(v, 0), ort(v, H + 3), (205, 205, 205) if v % 5 else (150, 150, 150), 1)
        if v % 5 == 0:
            schreib(b, str(v), ort(v, -2)[0] - 8, ort(v, -2.4)[1], (60, 60, 60), .5)
    for v in range(0, int(H) + 4):
        cv2.line(b, ort(0, v), ort(R + 4, v), (205, 205, 205) if v % 5 else (150, 150, 150), 1)
        if v % 5 == 0:
            schreib(b, str(v), 8, ort(0, v)[1] + 5, (60, 60, 60), .5)
    cv2.polylines(b, [np.round((np.c_[P[:, 0] + 8, H + 4 - P[:, 1]]) * z * 8).astype(np.int32)], False, (30, 30, 160), 1, cv2.LINE_AA, 3)
    cv2.imwrite(str(pfad), b)
    return pfad


def tafeln(nr, P, kameras, fussmitte=(0, 0)):
    ordner = CACHE / "tafeln"
    ordner.mkdir(parents=True, exist_ok=True)
    aus = [tafel_ganz(P, kameras, ordner / f"{nr}_ganz.jpg"), tafel_rand(P, kameras, ordner / f"{nr}_rand.jpg"), tafel_schnitt(P, ordner / f"{nr}_schnitt.png")]
    if "fuss" in kameras:
        aus.append(tafel_unten(P, kameras["fuss"], fussmitte, ordner / f"{nr}_unten.jpg"))
    return aus
