"""Kameras und Aussenprofil. Alles im System des Werks: Achse bei x = y = 0, Standfläche bei z = 0, mm in lederhartem Zustand."""
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

from lage import lade, maske_von


class Kamera:
    """Ein Foto aus lagen.json. Beim Foto des Fusses (kopf) steht das Werk umgedreht auf dem Rand."""

    def __init__(self, ordner, f, hoehe):
        self.art, self.name, self.kopf, self.H, self.massstab = f["art"], f["foto"], f["art"] == "fuss", hoehe, f["massstab"]
        self.bild, _ = lade(ordner, f)
        h, b = self.bild.shape[:2]
        self.K = np.array([[f["brennweite"], 0, b / 2], [0, f["brennweite"], h / 2], [0, 0, 1.0]])
        self.R, self.C = np.reshape(f["R"], (3, 3)), np.array(f["C"], float)
        a, c, tx, ty = f["form"]                                # leichtes Oval und Neigung
        self.M = np.array([[1 + a, c, -ty], [c, 1 - a, tx], [ty, -tx, 1]])
        self._f, self._umriss = f, None
        self.ort = self.M @ self._wende(self.C)
        self.azimut, self.weg = np.arctan2(self.ort[1], self.ort[0]), np.linalg.norm(self.ort)
        self.px = self.K[0, 0] / self.weg                       # Bildpunkte je mm auf der Achse

    def _wende(self, P, richtung=False):
        return P if not self.kopf else P * [1, 1, -1] + (0 if richtung else np.array([0, 0, self.H]))

    def bildpunkte(self, P):
        """Raumpunkte (n, 3) -> Bildpunkte und Tiefe"""
        q = (self._wende(np.asarray(P, float) @ np.linalg.inv(self.M).T) - self.C) @ self.R.T @ self.K.T
        return q[:, :2] / q[:, 2:], q[:, 2]

    def strahlen(self, p):
        """Bildpunkte -> Ort der Kamera und Richtungen der Sehstrahlen"""
        d = self._wende(np.c_[p, np.ones(len(p))] @ np.linalg.inv(self.K).T @ self.R, True) @ self.M.T
        return self.ort, d / np.linalg.norm(d, axis=1)[:, None]

    def raum(self, r, z, winkel):
        """Punkte auf Kreisen. winkel: 0 vorne (bei der Kamera), 90 Grad rechts im Bild, 180 hinten"""
        a = self.azimut + (-1 if self.kopf else 1) * winkel
        return np.stack(np.broadcast_arrays(r * np.cos(a), r * np.sin(a), z), -1).astype(float)

    def kreis(self, r, z, winkel):
        return self.bildpunkte(self.raum(r, z, winkel))[0]

    @property
    def umriss(self):
        """Umriss des Werks auf Bruchteile eines Bildpunkts, ohne Stücke am Bildrand"""
        if self._umriss is None:
            c, (h, b) = konturlinie(maske_von(self.bild, self._f)), self.bild.shape[:2]
            self._umriss = c[(c[:, 0] > 12) & (c[:, 0] < b - 12) & (c[:, 1] > 12) & (c[:, 1] < h - 12)]
        return self._umriss


def konturlinie(maske, sigma=1.6):
    """Linie, auf der die weiche Maske 50 % erreicht, entlang der Kontur mit sigma Bildpunkten geglättet."""
    a = cv2.GaussianBlur((maske / 255.).astype(np.float32), (0, 0), 1.2)
    _, teile, werte, _ = cv2.connectedComponentsWithStats((a > .5).astype(np.uint8))
    m = (teile == 1 + np.argmax(werte[1:, 4])).astype(np.uint8)
    c = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)[:, 0].astype(float)
    t = np.roll(c, -3, 0) - np.roll(c, 3, 0)
    quer = np.c_[-t[:, 1], t[:, 0]] / np.maximum(np.hypot(*t.T), 1e-9)[:, None]
    o = np.linspace(-2.5, 2.5, 21)
    P = c[:, None] + quer[:, None] * o[None, :, None]
    v = cv2.remap(a, P[..., 0].astype(np.float32), P[..., 1].astype(np.float32), cv2.INTER_LINEAR) - .5
    wechsel = (v[:, :-1] * v[:, 1:] <= 0) & (np.sign(v[:, :-1] - v[:, 1:]) == np.sign(v[:, :1] - v[:, -1:]))
    fern = np.where(wechsel, np.abs(o[:-1]), 9)
    i, zeile = fern.argmin(1), np.arange(len(c))
    weit = o[i] + v[zeile, i] / (v[zeile, i] - v[zeile, i + 1] + 1e-12) * (o[1] - o[0])
    c += quer * np.where(fern.min(1) < 9, weit, 0)[:, None]
    n = int(4 * sigma) + 1
    k = np.exp(-.5 * (np.arange(-n, n + 1) / sigma) ** 2)
    return np.stack([np.convolve(np.r_[c[-n:, j], c[:, j], c[:n, j]], k / k.sum(), "valid") for j in (0, 1)], 1)


def huelle(k, hoehen, seite, spiel=.07):
    """Radius je Höhe: So nahe kommen die Sehstrahlen des Umrisses der Achse. seite: 1 rechts im Bild, -1 links.
    Es gilt der zweitkleinste Wert, damit ein einzelner Punkt nicht entscheidet."""
    C, d = k.strahlen(k.umriss)
    a = (d[:, :2] ** 2).sum(1)
    P = C - ((C[:2] * d[:, :2]).sum(1) / a)[:, None] * d        # nächste Stelle zur Achse
    lage = lambda d: np.sign(C[0] * d[:, 1] - C[1] * d[:, 0])
    rechts = lage(k.strahlen(k.kreis(30., 20., np.array([np.pi / 2])))[1])[0]
    q = lage(d) == seite * rechts
    dz = np.maximum(np.abs(hoehen[:, None] - P[q, 2]) - spiel, 0)
    R2 = (P[q, :2] ** 2).sum(1) + a[q] / np.maximum(d[q, 2] ** 2, 1e-12) * dz ** 2
    return np.sqrt(np.partition(R2, 1, axis=1)[:, 1])


def aussenprofil(k, hoehe, radien, dz=.1):
    """Mittel der linken und rechten Hülle bis zum höchsten Punkt des Randes. radien: grobe Form als Anhalt."""
    z = np.arange(0, hoehe + 3, dz)
    grob, seiten = np.interp(z, np.linspace(0, hoehe, len(radien)), radien), []
    for seite in (-1, 1):
        r = huelle(k, z, seite)
        # Auf Höhe der Kamera berühren die Strahlen das Werk kaum: Lücke überbrücken
        schlecht = (r > grob + 3) | ((np.abs(z - k.ort[2]) < 2.5) & (r > grob + 1.5))
        weg = schlecht & (z < hoehe - 1)
        r[weg] = np.interp(z[weg], z[~schlecht], r[~schlecht])
        i = len(z) - 1
        while i > 0 and not grob[-1] - 2.5 <= r[i] <= grob[-1] + 3:
            i -= 1
        seiten.append(cv2.medianBlur(r[:i + 1].astype(np.float32).reshape(-1, 1), 5)[:, 0].astype(float))
    n = min(map(len, seiten))
    return z[:n], gaussian_filter1d((seiten[0][:n] + seiten[1][:n]) / 2, .35 / dz, mode="nearest")
