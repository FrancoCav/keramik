"""
Berechnet den Querschnitt eines Werks aus Fotos und Gewicht und schreibt ihn nach ../daten/modelle.json.
Aufruf aus dem Projektordner:

    python werke/quelle/modell/modell.py "<Ordner Keramik>" 19 20

Aussenform: ein Drehkörper wird so angepasst, dass sein Umriss auf allen Fotos stimmt. Den Massstab gibt die Platte
oder das Silberfeld der Waage. Innenform: Randstärke und Innenboden aus den Fotos, dazwischen so dick, dass das Gewicht
stimmt. Die Angaben je Werk stehen in eingaben.json, erklärt in README.md. Zur Kontrolle entsteht ein Bild mit den
Modellkreisen auf den Fotos.

Braucht: pip install numpy scipy numba opencv-python-headless onnxruntime pillow pillow-heif
"""
import json
import sys
from math import sqrt
from pathlib import Path

import cv2
import numpy as np
from numba import njit, prange
from PIL import Image
from scipy.interpolate import PchipInterpolator

from lage import CACHE, Foto, umriss

DATEN = Path(__file__).resolve().parent.parent / "daten"
TROCKEN = .97                 # trocken zu lederhart, an Werken gemessen, die auf Platte und Waage standen
DICHTE, DICHTE_U = 1.90, .08  # trockener Ton in g/cm³, angenommen
MASS_U = .017                 # Unsicherheit der Aussenmasse
N = 56                        # Anzahl Radien im Profil
ZK = np.linspace(0, 1, N)
ST = np.array([0, .05, .10, .18, .30, .45, .62, .80, .93, 1])      # Stützhöhen der groben Form
rund = lambda P: [[round(float(a), 1), round(float(b), 1)] for a, b in P]


# ------------------------------------------------ Abstand Sehstrahl zu Drehkörper ------------------------------------------------
@njit(fastmath=True, cache=True)
def _abstand(rho, z, r, er, il, h, H):
    """Abstand eines Punktes im Halbschnitt zur Oberfläche, negativ im Innern."""
    a, c = max(0., rho - r[0]), max(0., rho - r[-1])
    b = min(a * a + z * z, c * c + (z - H) * (z - H))
    for j in range(len(er)):
        pr, pz = rho - r[j], z - j * h
        u = min(1., max(0., (pr * er[j] + pz * h) * il[j]))
        a, c = pr - u * er[j], pz - u * h
        b = min(b, a * a + c * c)
    b = sqrt(b)
    if 0 < z < H:
        i = min(int(z / h), len(er) - 1)
        if rho < r[i] + er[i] * (z / h - i):
            return -b
    return b


@njit(fastmath=True, cache=True, parallel=True)
def abstand(C, d, H, r):
    """Je Sehstrahl der kleinste Abstand zum Drehkörper, negativ bei Schnitt, dazu die Ableitung nach jedem Radius."""
    n, h = len(r), H / (len(r) - 1)
    er = r[1:] - r[:-1]
    il, rmax = 1 / (er * er + h * h), max(20., r.max())
    s, J = np.empty(len(d)), np.zeros((len(d), n))
    for k in prange(len(d)):
        dx, dy, dz = d[k, 0], d[k, 1], d[k, 2]
        a = max(dx * dx + dy * dy, 1e-9)
        t0 = -(C[0] * dx + C[1] * dy) / a                       # Stelle nächst der Achse
        ax, ay, az = C[0] + t0 * dx, C[1] + t0 * dy, C[2] + t0 * dz
        weit = 1.3 * rmax / sqrt(max(a, 1e-3))
        b, bt = 1e30, 0.
        for i in range(81):
            t = weit * (i / 40 - 1)
            v = _abstand(sqrt((ax + t * dx) ** 2 + (ay + t * dy) ** 2), az + t * dz, r, er, il, h, H)
            if v < b:
                b, bt = v, t
        if abs(dz) > .15:                                       # steiler Blick: Fuss und Rand genau treffen
            for i in range(n):
                if n // 2 <= i < n - 5:
                    continue
                t = (i * h - az) / dz + (1e-4 / dz if i == 0 else -1e-4 / dz if i == n - 1 else 0.)
                if abs(t) < weit:
                    v = _abstand(sqrt((ax + t * dx) ** 2 + (ay + t * dy) ** 2), az + t * dz, r, er, il, h, H)
                    if v < b:
                        b, bt = v, t
        lo, hi, g = bt - weit / 40, bt + weit / 40, .6180339887
        t1, t2 = hi - g * (hi - lo), lo + g * (hi - lo)
        f1 = _abstand(sqrt((ax + t1 * dx) ** 2 + (ay + t1 * dy) ** 2), az + t1 * dz, r, er, il, h, H)
        f2 = _abstand(sqrt((ax + t2 * dx) ** 2 + (ay + t2 * dy) ** 2), az + t2 * dz, r, er, il, h, H)
        for i in range(16):
            if f1 < f2:
                hi, t2, f2 = t2, t1, f1
                t1 = hi - g * (hi - lo)
                f1 = _abstand(sqrt((ax + t1 * dx) ** 2 + (ay + t1 * dy) ** 2), az + t1 * dz, r, er, il, h, H)
            else:
                lo, t1, f1 = t1, t2, f2
                t2 = lo + g * (hi - lo)
                f2 = _abstand(sqrt((ax + t2 * dx) ** 2 + (ay + t2 * dy) ** 2), az + t2 * dz, r, er, il, h, H)
        if f1 < b:
            b, bt = f1, t1
        if f2 < b:
            b, bt = f2, t2
        s[k] = b
        rho, z = sqrt((ax + bt * dx) ** 2 + (ay + bt * dy) ** 2), az + bt * dz      # nächste Stelle auf dem Profil
        a, c = max(0., rho - r[0]), max(0., rho - r[-1])
        q, wo, uu, pr = a * a + z * z, 0, 0., a
        if c * c + (z - H) * (z - H) < q:
            q, wo, uu, pr = c * c + (z - H) * (z - H), n - 2, 1., c
        for j in range(n - 1):
            p1, p2 = rho - r[j], z - j * h
            u = min(1., max(0., (p1 * er[j] + p2 * h) * il[j]))
            a, c = p1 - u * er[j], p2 - u * h
            if a * a + c * c <= q:
                q, wo, uu, pr = a * a + c * c, j, u, a
        m = pr / b if abs(b) > 1e-6 else h * sqrt(il[wo])
        J[k, wo], J[k, wo + 1] = -m * (1 - uu), -m * uu
    return s, J


# ------------------------------------------------ Einpassung ------------------------------------------------
def lm(rest, p, n):
    """Levenberg-Marquardt. rest(p) gibt die Reste, rest(p, True) dazu die Ableitung."""
    lam = 1e-2
    r, J = rest(p, True)
    c = r @ r
    for _ in range(n):
        A, g = J.T @ J, J.T @ r
        D = np.diag(A).copy()
        D = np.maximum(D, 1e-8 * D.max())
        for _ in range(9):
            q = p - np.linalg.solve(A + lam * np.diag(D), g)
            neu = rest(q)
            if np.isfinite(neu).all() and neu @ neu < c:
                break
            lam *= 4
        else:
            break
        besser = 1 - neu @ neu / c
        p, lam = q, max(lam / 5, 1e-7)
        r, J = rest(p, True)
        c = r @ r
        if besser < 1e-5:
            break
    return p, c / 2


class Werk:
    """x enthält die Höhe, N Radien und je Foto: 4 Werte für ein leichtes Oval und eine Neigung, dann die Lage. Auf
    Platte und Waage sind das der Ort auf der Unterlage, 6 kleine Korrekturen der Kamera und allenfalls der Massstab,
    sonst Abstand, Höhe und 3 Winkel der Kamera. Alles in mm und Bogenmass."""

    def __init__(self, fotos, H, r, kanten=(), fuss=None):
        self.fotos, self.fuss, self.nahe, self.formgew = fotos, fuss, None, 1.2
        self.glatt = np.full(N - 2, .35)
        for z in kanten:                                       # um Kanten herum darf das Profil knicken
            self.glatt[np.abs(ZK[1:-1] - z) < .1] *= .12
        x = [H, *r]
        for f in fotos:
            f.i = len(x)
            x += [0] * 4 + [*self.startlage(f, H, np.max(r))] + ([0] * 6 if f.fest else []) + ([] if f.s else [f.s0])
            f.j = len(x)
        self.x = np.array(x, float)
        self.schritt = np.full(len(x), .1)                     # für die Ableitungen
        for f in fotos:
            self.schritt[f.i:f.j] = [2e-4] * 4 + [.1] * 2 + ([.02] * 6 if f.fest else [2e-4] * 3) + ([] if f.s else [2e-4])

    H = property(lambda self: self.x[0])
    r = property(lambda self: self.x[1:1 + N])

    @staticmethod
    def startlage(f, H, rmax):
        p, (h, b) = f.punkte, f.maske.shape
        mx, my = (p.min(0) + p.max(0)) / 2
        if f.fest:                                             # Mitte des Umrisses auf halber Höhe
            v = f.R.T @ np.linalg.inv(f.K) @ [mx, my, 1]
            C = f.C * (f.s or f.s0)
            t = (H / 2 - C[2]) / v[2] if abs(v[2]) > .25 * np.linalg.norm(v) else (100 - C[1]) / v[1]
            return (C + v * t)[:2]
        fpx, a = f.K[0, 0], np.radians(f.neigung)
        weg = fpx * 2 * rmax / np.ptp(p[:, 0])
        return weg * np.cos(a), H / 2 + weg * np.sin(a), a - np.arctan((my - h / 2) / fpx), 0, -np.arctan((mx - b / 2) / fpx)

    @staticmethod
    def kamera(f, q):
        """Drehung und Ort der Kamera, Achse des Werks bei x = y = 0. q: Parameter des Fotos."""
        if f.fest:
            R, C = f.kamera(q[6:12])
            return R, C * (f.s or q[12]) - [q[4], q[5], 0]
        (cn, cr, cg), (sn, sr, sg) = np.cos(q[6:9]), np.sin(q[6:9])
        blick = np.array([[1, 0, 0], [0, -sn, -cn], [0, cn, -sn]])
        return np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]]) @ blick @ np.array([[cg, sg, 0], [-sg, cg, 0], [0, 0, 1]]), np.array([0, -q[4], q[5]])

    @staticmethod
    def form(q):
        a, b, tx, ty = q[:4]
        return np.array([[1 + a, b, -ty], [b, 1 - a, tx], [ty, -tx, 1]])

    def strahlen(self, x, f):
        q = x[f.i:f.j]
        R, C = self.kamera(f, q)
        d = f.k @ R
        if f.kopf:                                             # umgedreht: das Werk steht auf dem Rand
            C, d = np.array([C[0], C[1], x[0] - C[2]]), d * [1, 1, -1]
        M = self.form(q)
        return M @ C, np.ascontiguousarray(d @ M.T)

    def foto(self, x, f, fs, ableitung=False):
        """Reste eines Fotos in mm, grosse Abweichungen zählen weniger (ab fs mm)."""
        r = np.ascontiguousarray(x[1:1 + N])
        s, Jr = abstand(*self.strahlen(x, f), x[0], r)
        v, g = np.sqrt(1 + (s / fs) ** 2), np.sqrt(200 / len(s))
        q = np.sign(s) * np.sqrt(2 * fs * fs * (v - 1))
        if not ableitung:
            return q * g
        J = np.zeros((len(s), len(x)))
        J[:, 1:1 + N] = Jr
        for j in (0, *range(f.i, f.j)):
            y = x.copy()
            y[j] += self.schritt[j]
            J[:, j] = (abstand(*self.strahlen(y, f), y[0], r)[0] - s) / self.schritt[j]
        ok = np.abs(q) > 1e-7
        return q * g, J * (np.where(ok, s / (v * np.where(ok, q, 1)), 1) * g)[:, None]

    def lagen(self, x, grob):
        """Vorwissen zu den Fotos: Kanten der Unterlage, Massstab, Kamera nicht verdreht, Werk fast rund und gerade."""
        o = []
        for f in self.fotos:
            q = x[f.i:f.j]
            o += [*q[6:12]] if f.fest else [q[7] / .02]
            if not f.s:
                o.append((q[-1] - f.s0) * f.sgew)
            if not grob:
                o += [*(q[:4] / [.012, .012, .011, .011] * self.formgew)]
        return o

    def vorwissen(self, x):
        H, r = x[0], x[1:1 + N]
        d1, dz = np.diff(r), H / (N - 1)
        nl = max(2, round(3 / dz))                             # die obersten 3 mm: Lippe, darf sich runden
        g = self.glatt.copy()
        g[-nl - 6:-nl] = np.maximum(g[-nl - 6:-nl], .525)
        oben, steil, zm = H - max(6, .07 * H), d1 / dz, (ZK[:-1] + ZK[1:]) / 2 * H
        o = [np.diff(r, 2) * g * 4, np.minimum(0, r - 8) * 5, d1[:2] * [2.2, 1.2]]
        o.append([max(0, -d1[-nl:].sum() - 2) * 4, max(0, d1[-nl:].sum() - nl * max(np.median(d1[-nl - 5:-nl]), 0) - .3) * 3])
        mitte = np.median(steil[(zm > .7 * H) & (zm <= oben)])  # keine dünnen Fahnen an Rand und Fuss
        o.append(np.where(zm > oben, np.maximum(0, np.abs(steil - mitte) - .7), 0) * 2)
        o.append(np.where(zm < 2, np.maximum(0, np.abs(steil) - .35), 0) * 2)
        if self.fuss:
            o.append((r[:2] - self.fuss) * 3)
        if self.nahe:                                          # nicht zu weit von der letzten Form
            H0, r0, u = self.nahe
            o += [(r - r0) / u / np.sqrt(N) * 4, [(H - H0) / u * 2]]
        return np.concatenate([*o, self.lagen(x, False)])

    def fein(self, fs, n=60):
        def rest(x, ableitung=False):
            v = self.vorwissen(x)
            if not ableitung:
                return np.concatenate([*(self.foto(x, f, fs) for f in self.fotos), v])
            teile = [self.foto(x, f, fs, True) for f in self.fotos]
            Jv = np.empty((len(v), len(x)))
            for j in range(len(x)):
                y = x.copy()
                y[j] += self.schritt[j]
                Jv[:, j] = (self.vorwissen(y) - v) / self.schritt[j]
            return np.concatenate([*(t[0] for t in teile), v]), np.vstack([*(t[1] for t in teile), Jv])
        self.x, self.kosten = lm(rest, self.x, n)
        return self

    def grob(self):
        """Zuerst nur Höhe, 10 Radien und die Lage der Fotos."""
        m = len(ST)
        lage = [j for f in self.fotos for j in range(f.i + 4, f.j)]
        profil = lambda a: PchipInterpolator(ST, a)(ZK)

        def voll(p):
            x = self.x.copy()
            x[0], x[1:1 + N], x[lage] = p[0], profil(p[1:1 + m]), p[1 + m:]
            return x

        def vorwissen(p):
            a = p[1:1 + m]
            o = [*(np.minimum(0, a - 8) * 5), *(np.diff(np.diff(a) / np.diff(ST) / max(5, p[0])) * .6), *self.lagen(voll(p), True)]
            return np.array(o + ([(a[0] - self.fuss) * 2, (a[1] - self.fuss) * .5] if self.fuss else []))

        def rest(p, fs, ableitung=False):
            x, v = voll(p), vorwissen(p)
            if not ableitung:
                return np.concatenate([*(self.foto(x, f, fs) for f in self.fotos), v])
            T = np.zeros((len(x), len(p)))
            T[0, 0] = 1
            T[lage, np.arange(1 + m, len(p))] = 1
            for j in range(m):
                T[1:1 + N, 1 + j] = (profil(p[1:1 + m] + .1 * np.eye(m)[j]) - x[1:1 + N]) / .1
            stufe = np.r_[np.full(1 + m, .1), self.schritt[lage]]
            Jv = np.stack([(vorwissen(p + e) - v) / s for e, s in zip(np.diag(stufe), stufe)], 1)
            teile = [self.foto(x, f, fs, True) for f in self.fotos]
            return np.concatenate([*(t[0] for t in teile), v]), np.vstack([*(t[1] @ T for t in teile), Jv])

        p = np.r_[self.H, np.interp(ST, ZK, self.r), self.x[lage]]
        for fs in (30, 8, 2):
            p, self.kosten = lm(lambda p, ableitung=False: rest(p, fs, ableitung), p, 40)
        self.x = voll(p)
        return self

    def bericht(self):
        print(f"  Höhe {self.H:.1f}, Rand {2 * self.r[-1]:.1f}, Fuss {2 * self.r[1]:.1f} mm, Kosten {self.kosten:.1f}")
        for f in self.fotos:
            s = np.abs(abstand(*self.strahlen(self.x, f), self.H, np.ascontiguousarray(self.r))[0])
            print(f"    {f.art:8}{f.name}  Abweichung {np.median(s):.2f} mm (90 % unter {np.percentile(s, 90):.2f})" + ("" if f.s or not f.fest else f", Massstab {self.x[f.j - 1]:.3f}"))


# ------------------------------------------------ Startform ------------------------------------------------
def start_auf_platte(f):
    """Höhe und Radien aus dem Seitenfoto, gemessen in der senkrechten Ebene durch die Achse."""
    p = umriss(f.maske, 700)
    d, C, rf = np.c_[p, np.ones(len(p))] @ np.linalg.inv(f.K).T @ f.R, f.C, 25.
    i = p[:, 1].argmax()                                       # tiefster Punkt: vorderster Punkt des Fusses
    vorn = C + d[i] * (-C[2] / d[i, 2])
    for _ in range(6):
        ax = vorn[:2] + d[i, :2] / np.hypot(*d[i, :2]) * rf
        for _ in range(3):
            fw = (ax - C[:2]) / np.hypot(*(ax - C[:2]))
            quer = np.array([-fw[1], fw[0]])
            P = C + (((ax - C[:2]) @ fw) / (d[:, :2] @ fw))[:, None] * d
            x, z = (P[:, :2] - ax) @ quer, P[:, 2]
            ax = ax + quer * (x.max() + x.min()) / 2
        x = x - (x.max() + x.min()) / 2
        rf = .5 * rf + .5 * np.percentile(np.abs(x[(z > 0) & (z < 4)]), 75)
    za = np.percentile(z, 99.5)
    H = za
    for _ in range(12):                                        # der oberste Punkt des Umrisses ist der hintere Rand
        nah = np.abs(x[np.abs(z - H) < 3])
        H = .5 * H + .5 * (za - (nah.max() if len(nah) else np.abs(x).max()) * max(0, C[2] - za) / np.hypot(*(ax - C[:2])))
    r = np.array([np.percentile(np.abs(x[m]), 70) if (m := np.abs(z - a) < H / N * 1.6).sum() > 1 else np.nan for a in ZK * H])
    r = np.interp(ZK, ZK[~np.isnan(r)], r[~np.isnan(r)])
    rand, oben = np.abs(x[(z > H - 6) & (z < H + 1)]).max(), ZK * H > H - 4
    k = np.argmax(oben)
    r[oben] = np.interp(ZK[oben] * H, [ZK[k - 1] * H, H - 1.5, H], [r[k - 1], rand, rand])
    r[:3] = np.minimum(r[:3], rf)
    return H, r


def start_frei(f):
    """Radien im Verhältnis zum grössten Radius aus einem flachen Seitenfoto ohne Unterlage, dazu Höhe zu Durchmesser."""
    m = f.maske > 127
    y = np.where(m.any(1))[0]
    b = cv2.GaussianBlur(m[y[0]:y[-1] + 1].sum(1).astype(np.float32).reshape(-1, 1), (1, 21), 0)[::-1, 0] / 2
    r = np.interp(ZK, np.linspace(0, 1, len(b)), b)
    r[-2:], r[:2] = np.maximum(r[-2:], r[-4]), np.maximum(r[:2], r[3] * .95)
    return r / b.max(), len(b) / (2 * b.max())


def passe_ein(fotos, q):
    """Mehrere Starts, die besten drei zu Ende gerechnet: so bleibt die Einpassung nicht in einer falschen Form hängen."""
    neu = lambda H, r: Werk(fotos, H, r, q.get("kanten", [.07]), q.get("fussradius"))
    seite = next(f for f in fotos if f.art == "seite")
    if seite.fest:
        if "start" in q:
            H, r = q["start"]["hoehe"], np.interp(ZK, *np.transpose(q["start"]["radien"]))
            starts = [(H * a, r * b) for a in (.9, 1, 1.12) for b in (.92, 1)]
        else:
            H, r = start_auf_platte(seite)
            starts = [(H * a, r) for a in (.93, 1, 1.07)]
        versuche = [neu(H, r).grob() for H, r in starts]
    else:                                                      # Massstab nur auf der Waage: Grösse abtasten, Form zuerst starr
        r, hoch = start_frei(seite)
        f, p = fotos[0], fotos[0].punkte
        links, rechts = (f.C + v * ((40 - f.C[2]) / v[2]) for v in (f.k @ f.R)[[p[:, 0].argmin(), p[:, 0].argmax()]])
        versuche = []
        for D in np.linspace(.7, 1.25, 12) * np.hypot(*(rechts - links)[:2]):
            w = neu(hoch * D, r * D / 2)
            w.formgew, w.nahe = 20, (w.H, w.r.copy(), .03)
            versuche.append(w.fein(20, 25).fein(4, 25))
            w.formgew = 1.2
    beste = []
    for w in sorted(versuche, key=lambda w: w.kosten):
        if len(beste) < 3 and all(np.abs(w.x[:1 + N] - v.x[:1 + N]).max() > 1 for v in beste):
            beste.append(w)
    for w in beste:
        for fs, u in ((3, 3), (1, 3), (.4, 2), (.4, 3)):
            w.nahe = (w.H, w.r.copy(), u)
            w.fein(fs)
    return min(beste, key=lambda w: w.kosten)


# ------------------------------------------------ Innenform aus dem Gewicht ------------------------------------------------
volumen = lambda z, r: np.trapezoid(np.pi * r * r, z) / 1000      # ml


def glaette(z, r, s=3.):
    """Kleine Wellen über dem Fuss und unter dem Rand entfernen."""
    k = np.exp(-.5 * (np.arange(-12, 13) * (z[1] - z[0]) / s) ** 2)
    a = np.convolve(np.pad(r, 12, mode="edge"), k / k.sum(), "valid")
    f = np.clip((z / z[-1] - .13) / .05, 0, 1) * np.clip((z[-1] - z) / 5, 0, 1)
    return r * (1 - f) + a * f


def innenradius(z, r, rand, boden, kehle, unten):
    """Wand am Rand `rand` mm dick, nach unten zunehmend bis `unten`, der Boden läuft mit einer Kehle aus."""
    g = np.convolve(np.pad(np.gradient(r, z), 8, mode="edge"), np.ones(17) / 17, "valid")
    t = rand + (unten - rand) * np.clip((1 - np.clip((z - boden) / (z[-1] - boden), 0, 1)) / .6, 0, 1) ** .8
    ri = np.maximum(r - t * np.sqrt(1 + np.clip(g, -1.1, 1.1) ** 2), 0)
    hoch = max(5., kehle * z[-1])
    u = np.clip((z - boden) / hoch, 0, 1)
    rk = max(3, ri[min(np.searchsorted(z, boden + hoch), len(z) - 1)])
    ri = np.where(u < 1, np.minimum(ri, rk * (1 - (1 - u) ** 2.4) ** (1 / 2.4)), ri)
    return np.where(z < boden, 0, ri)


def fuelle(z, r, q, ton):
    """Wandstärke unten so, dass das Tonvolumen stimmt. Gibt sie, das Fassungsvermögen und den Innenradius zurück."""
    ziel = volumen(z, r) - np.pi * q["fussring"] ** 2 * q["mulde"] * .85 / 1000 - ton
    lo, hi = .8, 22.
    for _ in range(40):
        t = (lo + hi) / 2
        ri = innenradius(z, r, q["rand"], q["boden"], q["kehle"], t)
        lo, hi = (t, hi) if volumen(z, ri) > ziel else (lo, t)
    return t, ziel, ri


def wandstaerke(z, r, ri):
    m = (z > .35 * z[-1]) & (z < .8 * z[-1])
    return float(((r - ri) / np.sqrt(1 + np.gradient(r, z) ** 2))[m].mean())


def linie(P, s=2.6, n=170):
    """Innenlinie von der Achse zum Rand leicht glätten."""
    a = np.array(P, float)
    a = np.r_[a[1:12][::-1] * [-1, 1], a]
    t = np.r_[0, np.cumsum(np.hypot(*np.diff(a, axis=0).T))]
    u = np.arange(0, t[-1], .5)
    k = np.exp(-.5 * (np.arange(-20, 21) * .5 / s) ** 2)
    X, Y = (np.convolve(np.pad(np.interp(u, t, a[:, i]), 20, mode="reflect", reflect_type="odd"), k / k.sum(), "valid") for i in (0, 1))
    P = np.c_[X, Y][X >= 0]
    P = P[np.unique(np.linspace(0, len(P) - 1, n).round().astype(int))]
    P[0, 0] = 0
    return P


def vereinfache(P, tol=.05):
    """Punkte weglassen, die weniger als tol neben der Linie liegen."""
    a, b = P[0], P[-1]
    d = b - a
    q = np.abs(d[0] * (P[:, 1] - a[1]) - d[1] * (P[:, 0] - a[0])) / max(np.hypot(*d), 1e-9)
    i = int(q.argmax())
    return np.vstack([vereinfache(P[:i + 1], tol)[:-1], vereinfache(P[i:], tol)]) if len(P) > 2 and q[i] > tol else np.array([a, b])


def ohne_kante(P, H):
    """Der oberste Millimeter fehlt, dort zeichnet die Seite die Rundung des Randes."""
    j = np.argmax(P[:, 1] >= H - 1)
    t = (H - 1 - P[j - 1, 1]) / (P[j, 1] - P[j - 1, 1] + 1e-9)
    return vereinfache(np.vstack([P[:j], P[j - 1] + t * (P[j] - P[j - 1])]))


def querschnitt(w, q, gewicht):
    """Trockenmasse, Innenform und Unsicherheit als Eintrag für modelle.json."""
    waage = next((w.x[f.j - 1] for f in w.fotos if f.art == "waage" and not f.s), None)
    f = 1 if w.fotos[0].art == "waage" else (1 / waage + TROCKEN) / 2 if waage else TROCKEN
    z = np.linspace(0, w.H * f, 240)
    r = glaette(z, np.interp(z, ZK * w.H * f, w.r * f))
    boden_da = q.get("boden") is not None
    q = {"kehle": .16, **q, "boden": q["boden"] if boden_da else q["mulde"] + 8.5}
    unten, ml, ri = fuelle(z, r, q, gewicht / DICHTE)
    zufall, proben = np.random.default_rng(7), []
    for _ in range(200):
        a, g = 1 + zufall.normal(0, MASS_U), zufall.normal(0, 1, 4)
        p = {**q, "rand": max(1.2, q["rand"] + .4 * g[0]), "boden": q["boden"] + (2 if boden_da else 3) * g[1], "mulde": max(.5, q["mulde"] + g[2])}
        _, v, x = fuelle(z * a, r * a, p, gewicht / (DICHTE + DICHTE_U * g[3]))
        proben.append((v, wandstaerke(z * a, r * a, x)))
    ml_u, wand_u = np.std(proben, 0)
    innen = np.c_[ri, z][::2]
    innen = linie(np.vstack([[0, q["boden"]], innen[innen[:, 0] > 0], [ri[-1], z[-1]]]))
    if "mitte" in q:                                           # von Hand gemessene Form in der Mitte, zum Beispiel ein Knauf
        innen = linie(np.vstack([q["mitte"], innen[innen[:, 0] > q["mitte"][-1][0] + 2]]), .9)
    ri_, m = q["fussring"], q["mulde"]
    e = {"hoehe": round(z[-1]), "rand": round(2 * r[-1]), "bauch": round(2 * r.max()), "fuss": round(2 * r[0]), "ml": int(round(ml, -1)), "ml_u": max(20, int(round(ml_u, -1))),
         "wand": round(2 * wandstaerke(z, r, ri)) / 2, "wand_u": 1 if wand_u < 1.25 else 1.5,
         "unten": rund([[0, m], [ri_ * .55, m], [ri_ - 1.2, m * .93], [ri_, 0], [r[0], 0]]), "aussen": rund(ohne_kante(np.c_[r, z], z[-1])), "innen": rund(ohne_kante(innen, z[-1]))}
    if e["bauch"] - e["rand"] < 4:
        del e["bauch"]
    print(f"  trocken: Höhe {z[-1]:.1f}, Rand {2 * r[-1]:.1f}, Fuss {2 * r[0]:.1f} mm, {ml:.0f} ± {ml_u:.0f} ml, Wand {wandstaerke(z, r, ri):.1f} ± {wand_u:.1f} mm, unten {unten:.1f} mm" + ("" if boden_da else ", Boden angenommen"))
    return e, f


# ------------------------------------------------ Kontrollbild ------------------------------------------------
def kontrollbild(w, f_trocken, pfad, breite=1000):
    """Modell auf den Fotos. Rosa: Rand und Fuss. Skala in mm trocken: Höhe auf der Achse, Radius auf der Standfläche."""
    teile = []
    for f in w.fotos:
        q, H = w.x[f.i:f.j], w.H
        R, C = w.kamera(f, q)
        zurueck = np.linalg.inv(w.form(q))

        def zeige(P):
            P = P @ zurueck.T
            if f.kopf:
                P = P * [1, 1, -1] + [0, 0, H]
            p = (P - C) @ R.T @ f.K.T
            return p[:, :2] / p[:, 2:]

        x0, y0 = np.maximum(0, f.punkte.min(0) - .06 * np.ptp(f.punkte)).astype(int)
        x1, y1 = (f.punkte.max(0) + .06 * np.ptp(f.punkte)).astype(int)
        teil = f.bild[y0:y1, x0:x1]
        g = breite / teil.shape[1]
        teil = cv2.resize(teil, None, fx=g, fy=g, interpolation=cv2.INTER_AREA)
        ph = np.linspace(0, 2 * np.pi, 121)
        kreis = lambda rad, z: np.c_[rad * np.cos(ph), rad * np.sin(ph), np.full(121, z)]

        def male(P, farbe, dick=1):
            cv2.polylines(teil, [np.round((zeige(P) - [x0, y0]) * g * 8).astype(np.int32)], False, farbe, dick, cv2.LINE_AA, 3)

        for k in (*range(5, N - 1, 7), 0, N - 1):
            male(kreis(w.r[k], ZK[k] * H), (255, 0, 255) if k in (0, N - 1) else (255, 200, 0), 2 if k in (0, N - 1) else 1)
        if f.kopf:
            for rad in range(10, int(w.r[0] * f_trocken) + 4, 2):
                male(kreis(rad / f_trocken, 0), (0, 220, 255) if rad % 10 else (0, 120, 255))
        else:
            for z in range(0, 25, 2):
                male(np.array([[-2.5, 0, z], [2.5, 0, z]]) / f_trocken, (0, 220, 255) if z % 10 else (0, 0, 255), 2)
        cv2.putText(teil, f"{f.art} {f.name}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, .8, (0, 0, 255), 2)
        teile.append(teil)
    hoch = max(t.shape[0] for t in teile)
    bild = np.hstack([cv2.copyMakeBorder(t, 0, hoch - t.shape[0], 0, 8, cv2.BORDER_CONSTANT) for t in teile])
    Image.fromarray(bild[:, :, ::-1]).save(pfad, quality=88)


# ------------------------------------------------ Ablauf ------------------------------------------------
def fotos_von(ordner, q):
    """Reihenfolge: zuerst die Fotos auf der Platte, ohne Platte zuerst die Waage. Das erste gibt den Massstab."""
    fotos = []
    for e in q["fotos"]:
        f = Foto(ordner, e, q.get("platte"))
        f.kopf, f.neigung = f.art == "fuss", e.get("neigung", 5 if f.art == "seite" else 30)
        f.k = np.c_[f.punkte, np.ones(len(f.punkte))] @ np.linalg.inv(f.K).T
        f.k /= np.linalg.norm(f.k, axis=1)[:, None]
        f.s = 1                                                # Massstab: 1 ist fest, None wird mitbestimmt
        if "platte" in q and ("waage" in e or f.kopf):
            f.s, f.s0, f.sgew = None, 1 / TROCKEN if "waage" in e else 1, 40 if "waage" in e else 100
        fotos.append(f)
    return sorted(fotos, key=lambda f: (f.kopf, not f.fest, ("platte" in q) == (f.art == "waage")))


def schreibe(modelle):
    zeilen = [f'"{nr}":{json.dumps(modelle[nr], ensure_ascii=False, separators=(",", ":"))}' for nr in sorted(modelle, key=int)]
    (DATEN / "modelle.json").write_text("{\n" + ",\n".join(zeilen) + "}\n", encoding="utf-8", newline="\n")


def main(ordner, nummern):
    eingaben = json.loads((Path(__file__).parent / "eingaben.json").read_text(encoding="utf-8"))
    gewichte = {str(w["nr"]): w["gewicht"] for w in json.loads((DATEN / "werke.json").read_text(encoding="utf-8"))}
    for nr in nummern:
        if nr not in eingaben:
            raise SystemExit(f"Werk {nr} fehlt in eingaben.json")
        if not gewichte.get(nr):
            raise SystemExit(f"Werk {nr} hat kein Gewicht in werke.json, ohne Gewicht gibt es keine Innenform")
        q = eingaben[nr]
        if not any(f["art"] == "seite" for f in q["fotos"]) or not any("platte" in f or "waage" in f for f in q["fotos"]):
            raise SystemExit(f"Werk {nr} braucht ein Foto «seite» und eines mit Platte oder Waage")
        print(f"Werk {nr}")
        fotos = fotos_von(ordner, q)
        for f in fotos:
            if max(f.fehler.values(), default=0) > 5:
                print(f"    Achtung: {f.name}, Kanten passen schlecht, Fehler in Bildpunkten {f.fehler}")
        w = passe_ein(fotos, q)
        w.bericht()
        eintrag, f = querschnitt(w, q, gewichte[nr])
        bild = CACHE / f"kontrolle_{nr}.jpg"
        kontrollbild(w, f, bild)
        print(f"  Kontrollbild: {bild}", flush=True)
        modelle = json.loads((DATEN / "modelle.json").read_text(encoding="utf-8"))
        schreibe({**modelle, nr: eintrag})


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2:])
