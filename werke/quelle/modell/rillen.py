"""
Innenwand aus den Drehrillen. Jede Rille läuft auf gleicher Höhe rund um das Gefäss. Wickelt man die Fotos von oben mit
der richtigen Innenlinie ab, liegen alle Rillen waagrecht. Stimmt die Linie nicht, sind sie je nach Blickwinkel in der
Höhe verschoben. Aus diesen Verschiebungen zwischen Streifen verschiedener Richtung folgt die Korrektur der Linie.
"""
import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

DS, BLOCK = .2, 6                     # Schritt entlang der Linie in mm, Breite eines Streifens in Grad
# je Durchgang: Rillen von s1 bis s2 mm Breite, grösste gesuchte Verschiebung in mm, Abstände der Streifen
STUFEN = [(.6, 2.5, 2., (1, 2, 3))] * 4 + [(.5, 2., 1.6, (1, 2, 3, 5))] * 4 + [(.4, 1.6, 1.2, (2, 3, 5, 8))] * 4 + [(.3, 1.3, 1., (3, 5, 8, 12))] * 4


def glaette_linie(P, s=1.):
    """Linie vom Rand zur Achse in gleichen Schritten, mit s mm geglättet und an der Achse gespiegelt weitergeführt."""
    t = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    u = np.arange(0, t[-1], DS)
    r, z = np.interp(u, t, P[:, 0]), np.interp(u, t, P[:, 1])
    n = int(4 * s / DS)
    k = np.exp(-.5 * (np.arange(-n, n + 1) * DS / s) ** 2)
    a = np.r_[2 * r[0] - r[1:n + 1][::-1], r, -r[-n - 1:-1][::-1]]
    b = np.r_[2 * z[0] - z[1:n + 1][::-1], z, z[-n - 1:-1][::-1]]
    return np.convolve(a, k / k.sum(), "valid"), np.convolve(b, k / k.sum(), "valid")


def tangenten(r, z, g):
    k = np.ones(2 * g + 1) / (2 * g + 1)
    tr, tz = (np.convolve(np.pad(np.gradient(v), g, mode="edge"), k, "valid") for v in (r, z))
    l = np.hypot(tr, tz)
    return tr / l, tz / l


class Rillen:
    def __init__(self, kameras, aussen, H, boden=None, rand=4., randdicke=2.8):
        """aussen: Radien und Höhen der Aussenwand. boden: bekannte Höhen des Innenbodens als [[r, z], …].
        rand: so breit verdeckt der Rand den Blick nach innen."""
        self.kameras, self.aussen, self.H, self.randdicke = kameras, aussen, H, randdicke
        self.boden, self.mund = boden, aussen[0][-1] - rand
        self.phi = np.radians(np.arange(0, 360, 1.))
        self.grau = [cv2.GaussianBlur(cv2.cvtColor(k.bild, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.2) for k in kameras]

    def streifen(self, i, r, z, s1, s2, block=BLOCK):
        """Abwicklung eines Fotos: Zeilen entlang der Linie, Spalten je Winkelstreifen, nur Muster zwischen s1 und s2 mm."""
        k, n, m = self.kameras[i], len(r), len(self.phi)
        X = k.raum(r[:, None], z[:, None], self.phi[None]).reshape(-1, 3)
        p = k.bildpunkte(X)[0].astype(np.float32)
        x, y = p[:, 0].reshape(n, m), p[:, 1].reshape(n, m)
        U, (h, b) = cv2.remap(self.grau[i], x, y, cv2.INTER_LINEAR), k.bild.shape[:2]
        d = k.ort - X                                           # sichtbar, was durch die Öffnung zu sehen ist
        q = X + ((self.H - X[:, 2]) / d[:, 2])[:, None] * d
        S = (np.hypot(q[:, 0], q[:, 1]) < self.mund) & (p[:, 0] > 4) & (p[:, 0] < b - 5) & (p[:, 1] > 4) & (p[:, 1] < h - 5) & (X[:, 2] < self.H - 1)
        S = S.reshape(n, m) & (np.hypot(np.gradient(x, axis=0), np.gradient(y, axis=0)) / DS > 2.2)      # zu flach gesehene Stellen weglassen
        W = S.astype(np.float32)
        weich = lambda A, s: cv2.GaussianBlur(A, (0, 0), sigmaX=1e-6, sigmaY=s / DS)
        D = np.where(S, weich(U * W, s1) / np.maximum(weich(W, s1), 1e-3) - weich(U * W, s2) / np.maximum(weich(W, s2), 1e-3), 0)
        E = cv2.erode(np.hstack([S, S, S]).astype(np.uint8), np.ones((int(2 * s1 / DS) | 1, 11), np.uint8))[:, m:2 * m]
        nb = m // block
        V = E[:, :nb * block].reshape(n, nb, block).sum(2)
        B = (D * E)[:, :nb * block].reshape(n, nb, block).sum(2)
        gut = V >= block * .6
        return np.where(gut, B / np.maximum(V, 1), 0), gut, X

    def geometrie(self, i, r, z, tr, tz, X):
        """Wie stark eine Rille scheinbar wandert, wenn die Linie um 1 mm senkrecht zur Wand oder das Werk zur Seite rückt."""
        k, n, m = self.kameras[i], len(r), len(self.phi)
        d = X - k.ort
        d /= np.linalg.norm(d, axis=1)[:, None]
        TR, TZ, w = np.repeat(tr, m), np.repeat(tz, m), k.azimut + np.tile(self.phi, n)
        dr = d[:, 0] * np.cos(w) + d[:, 1] * np.sin(w)
        dn = dr * TZ - d[:, 2] * TR
        q = ((dr * TR + d[:, 2] * TZ) / np.where(np.abs(dn) < .05, .05 * np.sign(dn + 1e-12), dn)).reshape(n, m)
        mittel = lambda A: A[:, :m // BLOCK * BLOCK].reshape(n, m // BLOCK, BLOCK).mean(2)
        hh = tr[:, None] - tz[:, None] * q
        return mittel(np.clip(q, -12, 12)), mittel(np.cos(self.phi) * hh), mittel(np.sin(self.phi) * hh), mittel(np.abs(dn).reshape(n, m))

    def verschiebungen(self, B, V, L, abstaende):
        """Höhenversatz zwischen Streifen, aus der Kreuzkorrelation der Muster in Fenstern von ± 2.5 mm."""
        fenster, lag = 2.5 / DS, np.arange(-int(L / DS), int(L / DS) + 1)
        E = gaussian_filter1d(B ** 2, fenster, axis=0)
        voll = gaussian_filter1d(V.astype(float), fenster, axis=0)
        leise, nb = .1 * np.median(E[V]) if V.any() else 1., B.shape[1]
        for t in abstaende:
            j, C = (np.arange(nb) + t) % nb, []
            for lg in lag:
                S, E2 = np.roll(B[:, j], -lg, axis=0), np.roll(E[:, j], -lg, axis=0)
                if lg > 0:
                    S[-lg:] = 0
                if lg < 0:
                    S[:-lg] = 0
                C.append(gaussian_filter1d(B * S, fenster, axis=0) / np.sqrt(np.maximum(E, leise) * np.maximum(E2, leise)))
            C = np.stack(C)
            im = C[1:-1].argmax(0) + 1
            c0, c, c1 = (np.take_along_axis(C, im[None] + v, 0)[0] for v in (-1, 0, 1))
            nn = c0 - 2 * c + c1
            fein = np.where(np.abs(nn) > 1e-9, .5 * (c0 - c1) / np.where(np.abs(nn) > 1e-9, nn, 1), 0)
            ok = (c > .45) & (voll > .7) & (voll[:, j] > .7) & (im > 1) & (im < len(lag) - 2) & (np.arange(len(B)) % 3 == 0)[:, None]
            yield t, j, (lag[im] + np.clip(fein, -1, 1)) * DS, c, ok

    def loese(self, P, knoten=18):
        """P: Startlinie vom Rand zur Achse. Gibt die Innenlinie, die Steigung der Rillen (mm je Umdrehung) und den Rest je Foto."""
        r, z = glaette_linie(P)
        nk = len(self.kameras)
        for s1, s2, L, abstaende in STUFEN:
            n = len(r)
            tr, tz = tangenten(r, z, max(1, int(1 / DS)))
            kn = np.linspace(0, n - 1, knoten)
            basis = np.stack([np.interp(np.arange(n), kn, e) for e in np.eye(knoten)], 1)
            q = knoten + 1 + 2 * nk                             # Verschiebung an den Knoten, Steigung, Versatz je Foto
            A, b, rest = np.zeros((q, q)), np.zeros(q), []
            krumm = np.vstack([np.diff(np.eye(knoten), 2, axis=0), np.eye(knoten)[-1] * 2 - np.eye(knoten)[-2] * 2])
            Pr = np.zeros((q, q))
            Pr[:knoten, :knoten] = krumm.T @ krumm / .25 ** 2 + 1e-2 * np.eye(knoten)
            Pr[knoten, knoten] = 1 / 1.5 ** 2
            Pr[np.arange(knoten + 1, q), np.arange(knoten + 1, q)] = 1 / .5 ** 2
            for i in range(nk):
                B, V, X = self.streifen(i, r, z, s1, s2)
                qb, ox, oy, dn = self.geometrie(i, r, z, tr, tz, X)
                Y, J, G = [], [], []
                for t, j, versatz, c, ok in self.verschiebungen(B, V, L, abstaende):
                    ok &= (dn > .22) & (dn[:, j] > .22) & (np.abs(qb) < 4) & (np.abs(qb[:, j]) < 4)
                    si, bi = np.where(ok)
                    if len(si) < 5:
                        continue
                    bj, JJ = j[bi], np.zeros((len(si), q))
                    JJ[:, :knoten] = -basis[si] * (qb[si, bj] - qb[si, bi])[:, None]
                    JJ[:, knoten] = t * np.radians(BLOCK) / (2 * np.pi)
                    JJ[:, knoten + 1 + 2 * i] = ox[si, bj] - ox[si, bi]
                    JJ[:, knoten + 2 + 2 * i] = oy[si, bj] - oy[si, bi]
                    Y.append(versatz[si, bi])
                    J.append(JJ)
                    G.append((c[si, bi] - .4) ** 2 / t ** .5 / (1 + (qb[si, bi] ** 2 + qb[si, bj] ** 2) / 4))
                if not Y:
                    rest.append(np.nan)
                    continue
                Y, J, G, x = np.concatenate(Y), np.vstack(J), np.concatenate(G), np.zeros(q)
                unabhaengig = len(Y) / (2 * 2.5 * 2.5 / DS / 3) / 1.5
                for _ in range(6):                              # robust: Ausreisser zählen weniger
                    e = Y - J @ x
                    sk = max(1.4826 * np.median(np.abs(e)), .05)
                    H = G / (1 + (e / (1.5 * sk)) ** 2)
                    H = H / G.sum() * unabhaengig / sk ** 2
                    JJ = J.T @ (J * H[:, None])
                    x = np.linalg.solve(JJ + Pr, J.T @ (H * Y))
                A += JJ
                b += J.T @ (H * Y)
                rest.append(sk)
            ra, za = self.aussen
            dicke = (np.interp(z, za, ra) - r) * np.abs(tz)
            for j, v in enumerate(kn):                          # Rand so dick wie gemessen, Wand nie unter 2 mm, Boden wie abgelesen
                rv, zv, dv, tv = (np.interp(v, np.arange(n), a) for a in (r, z, dicke, tz))
                if zv > self.H - 2:
                    Pr[j, j] += 1
                    b[j] += self.randdicke - dv
                elif zv > za[0] + 8 and abs(tv) > .4 and dv < 2:
                    Pr[j, j] += 1 / .3 ** 2
                    b[j] += (2 - dv) / .3 ** 2
                if self.boden is not None and rv <= self.boden[-1][0] and zv < self.H * .4:
                    Pr[j, j] += 1 / .6 ** 2
                    b[j] += (np.interp(rv, *np.transpose(self.boden)) - zv) / .6 ** 2
            x = np.linalg.solve(A + Pr, b)
            de = np.clip(basis @ x[:knoten], -1.5, 1.5)
            r2 = np.maximum(r + de * tz, 0)
            r2[-1] = 0
            r, z = glaette_linie(np.c_[r2, z - de * tr])
        return np.c_[r, z], x[knoten], rest

    def guete(self, P):
        """Mittlere Übereinstimmung der Streifen, 1 wäre vollkommen. Zum Vergleich verschiedener Startlinien."""
        e, w = 0., 0.
        for i in range(len(self.kameras)):
            B, V, _ = self.streifen(i, P[:, 0], P[:, 1], .35, 1.5)
            for t in (3, 6, 10):
                j = (np.arange(B.shape[1]) + t) % B.shape[1]
                v = V & V[:, j]
                e += (B * B[:, j] * v).sum() / max(np.sqrt((B ** 2 * v).sum() * (B[:, j] ** 2 * v).sum()), 1e-9) * v.sum()
                w += v.sum()
        return e / max(w, 1)
