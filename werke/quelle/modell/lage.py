"""Fotos lesen, Werke freistellen und die Lage der Kamera aus der Platte oder der Waage bestimmen."""
import urllib.request
from pathlib import Path

import cv2
import numpy as np
import pillow_heif
from PIL import ExifTags, Image, ImageOps
from scipy.optimize import least_squares

pillow_heif.register_heif_opener()
CACHE = Path.home() / ".cache" / "keramik-modell"
FREISTELLER = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-general-bb_swin_v1_tiny-epoch_232.onnx"
WAAGE = (153.8, 153.8 * 1.325)      # Silberfeld der Soehnle Page Comfort 100 (210 x 160 mm), Breite und Länge in mm
GLAS = 2.4                          # so viel liegt die Standfläche über dem Silberfeld
KANTEN = .09                        # Gewicht der Kanten (Bildpunkte) gegenüber dem Umriss des Werks (mm)
# Seiten eines Rechtecks, vorne ist beim Betrachter: links, rechts, vorne, hinten
SEITEN = {"l": ((0, 0), (0, 1)), "r": ((1, 0), (1, 1)), "v": ((0, 0), (1, 0)), "h": ((0, 1), (1, 1))}
_netz = None


class Foto:
    """Ein Foto mit Umriss des Werks. Mit Platte oder Waage ist die Lage der Kamera bekannt (fest)."""

    def __init__(self, ordner, q, platte):
        bild, f35 = lade(ordner, q)
        self.bild, self.name, self.art = bild, Path(q["foto"]).stem, q["art"]
        h, b = bild.shape[:2]
        f = f35 / 48 * 5600 * max(b, h) / 4032          # Brennweite in Bildpunkten, an den Plattenecken geprüft
        self.K = np.array([[f, 0, b / 2], [0, f, h / 2], [0, 0, 1.0]])
        self.maske = maske_von(bild, q)
        self.punkte = umriss(self.maske)
        self.fest, self.fehler = "platte" in q or "waage" in q, {}
        if self.fest:
            lab = cv2.cvtColor(bild, cv2.COLOR_BGR2LAB)
            self.p, self.S, self.fehler = lage_platte(lab, q["platte"], self.K, platte) if "platte" in q else lage_waage(lab, q["waage"], self.K, self.maske)
            self.R, self.C = self.kamera(np.zeros(6))

    def kamera(self, y):
        """Drehung und Ort über der Standfläche. y verschiebt die Lage im Rahmen dessen, was die Kanten zulassen."""
        p = self.p + self.S @ y
        R = cv2.Rodrigues(p[:3])[0]
        return R, -R.T @ p[3:6] - [0, 0, GLAS if self.art == "waage" else 0]


def lade(ordner, q):
    """Foto aufrecht als BGR, dazu die Brennweite (Kleinbild) aus den Kameradaten."""
    bild = Image.open(Path(ordner) / "Meine_Werke" / q["foto"])
    f35 = bild.getexif().get_ifd(ExifTags.IFD.Exif).get(41989) or 24
    bild = np.asarray(ImageOps.exif_transpose(bild).convert("RGB"))[:, :, ::-1]
    return np.ascontiguousarray(np.rot90(bild, q.get("dreh", 0))), f35


def maske_von(bild, q):
    return freistellen(bild, q["rahmen"], CACHE / f"{Path(q['foto']).stem}_{'_'.join(map(str, q['rahmen']))}.png")


# ------------------------------------------------ Freistellen ------------------------------------------------
def freistellen(bild, rahmen, ablage):
    """Maske des Werks im Rahmen [links, oben, rechts, unten]. Das Netz wird beim ersten Mal geladen (224 MB)."""
    global _netz
    if ablage.exists():
        return np.array(Image.open(ablage))
    if _netz is None:
        import onnxruntime
        CACHE.mkdir(parents=True, exist_ok=True)
        netz = CACHE / FREISTELLER.rsplit("/", 1)[1]
        if not netz.exists():
            urllib.request.urlretrieve(FREISTELLER, netz)
        _netz = onnxruntime.InferenceSession(str(netz), providers=["CPUExecutionProvider"])
    h, b = bild.shape[:2]
    x0, y0, x1, y1 = rahmen
    m = .07 * max(x1 - x0, y1 - y0)
    x0, y0, x1, y1 = int(max(0, x0 - m)), int(max(0, y0 - m)), int(min(b, x1 + m)), int(min(h, y1 + m))
    q = cv2.resize(cv2.cvtColor(bild[y0:y1, x0:x1], cv2.COLOR_BGR2RGB), (1024, 1024), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    q = ((q - [.485, .456, .406]) / [.229, .224, .225]).astype(np.float32).transpose(2, 0, 1)[None]
    o = _netz.run(None, {_netz.get_inputs()[0].name: q})[-1][0, 0]
    if o.min() < -.01 or o.max() > 1.01:
        o = 1 / (1 + np.exp(-o))
    maske = np.zeros((h, b), np.uint8)
    maske[y0:y1, x0:x1] = np.clip(cv2.resize(o, (x1 - x0, y1 - y0), interpolation=cv2.INTER_CUBIC) * 255, 0, 255).astype(np.uint8)
    Image.fromarray(maske).save(ablage)
    return maske


def umriss(maske, n=320):
    """n Punkte auf dem äusseren Umriss, ohne die Stücke am Bildrand."""
    h, b = maske.shape
    m = cv2.morphologyEx((maske > 127).astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    c = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)[:, 0].astype(float)
    kern = np.ones(9) / 9
    c = np.stack([np.convolve(np.r_[c[-4:, i], c[:, i], c[:4, i]], kern, "valid") for i in (0, 1)], 1)
    innen = (c[:, 0] > 14) & (c[:, 0] < b - 15) & (c[:, 1] > 14) & (c[:, 1] < h - 15)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
    i = np.clip(np.searchsorted(s, np.linspace(0, s[-1], n, endpoint=False)), 0, len(c) - 1)
    return c[i][innen[i]]


# ------------------------------------------------ Kanten und Kameralage ------------------------------------------------
def kante(lab, strecken, innen, b, vorzeichen=None):
    """Verfeinert ungefähr eingezeichnete Strecken am stärksten Helligkeitssprung. Gibt die Punkte auf der Kante zurück."""
    pts, g = [], []
    for x0, y0, x1, y1 in strecken:
        laenge = np.hypot(x1 - x0, y1 - y0)
        t = np.array([x1 - x0, y1 - y0]) / laenge
        n = np.array([-t[1], t[0]])
        if np.dot(np.array(innen) - [x0, y0], n) < 0:
            n = -n
        for s in np.arange(0, laenge, 5):
            p = np.array([x0, y0]) + t * s
            o = np.arange(-b - 6, b + 7)
            q = p[None] + n[None] * o[:, None]
            pr = cv2.remap(lab, q[:, 0].astype(np.float32).reshape(1, -1), q[:, 1].astype(np.float32).reshape(1, -1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[0].astype(float)
            k = np.exp(-.5 * (np.arange(-4, 5) / 1.6) ** 2)
            pr = np.stack([np.convolve(pr[:, c], k / k.sum(), "same") for c in range(3)], 1)
            d, o2 = pr[2:] - pr[:-2], o[1:-1]
            w = np.sqrt((d ** 2).sum(1)) if vorzeichen is None else np.maximum(0, vorzeichen * d[:, 0])
            w = np.where(np.abs(o2) <= b, w, 0)
            i = int(np.argmax(w))
            if w[i] <= 0 or i in (0, len(w) - 1):
                continue
            nenner = w[i - 1] - 2 * w[i] + w[i + 1]
            pts.append(p + n * (o2[i] + (0 if nenner == 0 else np.clip(.5 * (w[i - 1] - w[i + 1]) / nenner, -1, 1))))
            g.append(w[i])
    pts, g, rng, beste = np.array(pts), np.array(g), np.random.default_rng(1), None
    for _ in range(600):                                 # robuste Gerade, Ausreisser fallen weg
        i, j = rng.choice(len(pts), 2, replace=False)
        v = pts[j] - pts[i]
        if np.hypot(*v) < .25 * np.ptp(pts, 0).max():
            continue
        r = np.abs((pts - pts[i]) @ (np.array([-v[1], v[0]]) / np.hypot(*v)))
        wert = (r < 3).astype(float) @ np.minimum(g, np.percentile(g, 80))
        if beste is None or wert > beste[0]:
            beste = (wert, r < 3.2)
    q = pts[beste[1]]
    for _ in range(3):
        m = q.mean(0)
        r = (q - m) @ np.linalg.svd(q - m)[2][1]
        q = q[np.abs(r) < max(1.2, 2.5 * np.std(r))]
    return q


def projiziere(P, p, K):
    q = (P @ cv2.Rodrigues(p[:3])[0].T + p[3:6]) @ K.T
    return q[:, :2] / q[:, 2:3]


def lage_rechteck(punkte, K, b, l):
    """Lage eines Rechtecks b x l in der Ebene z = 0 aus Punkten auf seinen Seiten.
    Dazu ihr Spielraum (Spalten von S) und der Fehler je Seite in Bildpunkten."""
    if len(punkte) < 3:
        raise SystemExit(f"Platte oder Waage braucht mindestens drei sichtbare Seiten, gefunden: {', '.join(punkte) or 'keine'}")
    def seite(p, s):
        (u0, v0), (u1, v1) = SEITEN[s]
        return projiziere(np.array([[u0 * b, v0 * l, 0], [u1 * b, v1 * l, 0.0]]), p, K)

    def res(p):
        o = []
        for s, q in punkte.items():
            e0, e1 = seite(p, s)
            t = e1 - e0
            o.append((q - e0) @ (np.array([-t[1], t[0]]) / np.hypot(*t)) * np.sqrt(60 / len(q)))
        return np.concatenate(o)

    starts = []
    for hoch in np.radians((12, 25, 40, 52, 65)):
        for quer in np.radians((-25, 0, 25)):
            for dist in (330, 430, 560):
                zf = np.array([np.cos(hoch) * np.sin(quer), -np.cos(hoch) * np.cos(quer), np.sin(hoch)])
                C = np.array([b / 2, l / 2, 0]) + dist * zf
                rx = np.cross(-zf, [0, 0, 1])
                rx /= np.linalg.norm(rx)
                R = np.stack([rx, np.cross(-zf, rx), -zf])
                starts.append(np.r_[cv2.Rodrigues(R)[0].ravel(), -R @ C])
    starts.sort(key=lambda s: np.minimum(np.abs(res(s)), 400).sum())
    beste = None
    for s in starts[:6]:
        r = least_squares(res, s, loss="soft_l1", f_scale=20, x_scale=[.05] * 3 + [20] * 3, max_nfev=200)
        r = least_squares(res, r.x, loss="soft_l1", f_scale=2, x_scale=[.01] * 3 + [3] * 3, max_nfev=200)
        if (-cv2.Rodrigues(r.x[:3])[0].T @ r.x[3:6])[2] > 0 and (beste is None or r.cost < beste.cost):
            beste = r
    p, fehler = beste.x, {}
    S = np.linalg.inv(np.linalg.cholesky(KANTEN ** 2 * beste.jac.T @ beste.jac)).T
    for s, q in punkte.items():
        e0, e1 = seite(p, s)
        t = e1 - e0
        fehler[s] = round(float(np.sqrt(np.mean(((q - e0) @ (np.array([-t[1], t[0]]) / np.hypot(*t))) ** 2))), 1)
    return p, S, fehler


def lage_platte(lab, kanten, K, mm):
    """kanten: Seite -> Liste ungefährer Strecken [x0, y0, x1, y1] auf der Oberkante der quadratischen Platte."""
    mitte = np.mean([[(s[0] + s[2]) / 2, (s[1] + s[3]) / 2] for v in kanten.values() for s in v], 0)
    return lage_rechteck({k: kante(lab, v, mitte, 22 if k == "v" else 30, 1 if k == "v" else None) for k, v in kanten.items()}, K, mm, mm)


def lage_waage(lab, kanten, K, maske):
    """kanten: Seite -> eine ungefähre Strecke auf der äusseren Glaskante. Gemessen wird dann am schärferen Silberfeld."""
    b, l, ein = 190.0, 249.0, 3.7
    p = lage_rechteck({s: np.stack([np.linspace(v[0], v[2], 40), np.linspace(v[1], v[3], 40)], 1) for s, v in kanten.items()}, K, b, l)[0]
    zu = cv2.dilate((maske > 90).astype(np.uint8), np.ones((41, 41), np.uint8))
    H, B = maske.shape
    mitte, punkte = projiziere(np.array([[b / 2, l / 2, 0]]), p, K)[0], {}
    for s in kanten:
        (u0, v0), (u1, v1) = SEITEN[s]
        a, c = (np.array([ein + u * (b - 2 * ein), ein + v * (l - 2 * ein), 0]) for u, v in ((u0, v0), (u1, v1)))
        t = np.linspace(.09, .91, 200)[:, None]
        e = projiziere(a * (1 - t) + c * t, p, K)
        ok = [40 < x < B - 40 and 40 < y < H - 40 and not zu[int(y), int(x)] for x, y in e]
        strecken, i = [], 0
        while i < len(ok):
            j = i
            while ok[i] and j + 1 < len(ok) and ok[j + 1]:
                j += 1
            if j - i >= 12:
                strecken.append((*e[i], *e[j]))
            i = j + 1
        if strecken:
            punkte[s] = kante(lab, strecken, mitte, 24, 1)
    return lage_rechteck(punkte, K, *WAAGE)
