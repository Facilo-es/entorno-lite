# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Local metric plane, area boxes, terrain grid and ETRS89 / UTM.

Everything is requested in geographic coordinates (EPSG:4258) and placed on
a plane centred on the site point, so no GIS library is needed. Over 1 km the
error is millimetres.
"""
import math

A = 6378137.0
E2 = 0.00669438

# Spain's box (spec F1): lat 27.5-44.0, lon -18.5-4.5
SPAIN = (27.5, -18.5, 44.0, 4.5)


def in_spain(lat, lon):
    return SPAIN[0] <= lat <= SPAIN[2] and SPAIN[1] <= lon <= SPAIN[3]


class Plane:
    """Site point at 0,0; +x east, +y north; metres."""

    def __init__(self, lat0, lon0):
        self.lat0 = lat0
        self.lon0 = lon0
        s = math.sin(math.radians(lat0))
        n = A / math.sqrt(1 - E2 * s * s)
        m = A * (1 - E2) / (1 - E2 * s * s) ** 1.5
        self.kx = math.radians(1) * n * math.cos(math.radians(lat0))
        self.ky = math.radians(1) * m

    def xy(self, lat, lon):
        return ((lon - self.lon0) * self.kx, (lat - self.lat0) * self.ky)

    def latlon(self, x, y):
        return (self.lat0 + y / self.ky, self.lon0 + x / self.kx)

    def box(self, half, margin=0.0):
        """(lat1, lon1, lat2, lon2) of a square of side 2*half (+margin a side)."""
        h = half + margin
        return (self.lat0 - h / self.ky, self.lon0 - h / self.kx,
                self.lat0 + h / self.ky, self.lon0 + h / self.kx)


class Grid:
    """ArcGrid ASCII elevation in lat/lon cells, rows north to south."""

    def __init__(self, ncols, nrows, xll, yll, dx, dy, values, nodata=None):
        self.ncols, self.nrows = ncols, nrows
        self.xll, self.yll, self.dx, self.dy = xll, yll, dx, dy
        self.nodata = nodata
        self.v = values  # flat list, row 0 = north
        if nodata is not None:
            self._fill_nodata()

    def values(self):
        """Arguments that rebuild this grid; empty cells are already filled."""
        return (self.ncols, self.nrows, self.xll, self.yll, self.dx, self.dy, self.v)

    def valid(self):
        return any(z is not None for z in self.v)

    def _fill_nodata(self):
        nd = self.nodata
        v = [None if abs(z - nd) < 1e-6 else z for z in self.v]
        if all(z is None for z in v):
            self.v = v
            return
        nc, nr = self.ncols, self.nrows
        out = list(v)
        for _ in range(64):
            missing = [i for i, z in enumerate(out) if z is None]
            if not missing:
                break
            new = list(out)
            for i in missing:
                r, c = divmod(i, nc)
                nb = [out[rr * nc + cc] for rr, cc in
                      ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                      if 0 <= rr < nr and 0 <= cc < nc and out[rr * nc + cc] is not None]
                if nb:
                    new[i] = sum(nb) / len(nb)
            out = new
        mean = sum(z for z in out if z is not None) / max(1, sum(z is not None for z in out))
        self.v = [mean if z is None else z for z in out]

    def at(self, lat, lon):
        """Bilinear height at a point; cell values sit at cell centres."""
        fc = (lon - self.xll) / self.dx - 0.5
        fr = (lat - self.yll) / self.dy - 0.5  # from the bottom
        fc = min(max(fc, 0.0), self.ncols - 1.0)
        fr = min(max(fr, 0.0), self.nrows - 1.0)
        c0, r0 = int(fc), int(fr)
        c1, r1 = min(c0 + 1, self.ncols - 1), min(r0 + 1, self.nrows - 1)
        tc, tr = fc - c0, fr - r0

        def z(r, c):
            return self.v[(self.nrows - 1 - r) * self.ncols + c]
        a = z(r0, c0) * (1 - tc) + z(r0, c1) * tc
        b = z(r1, c0) * (1 - tc) + z(r1, c1) * tc
        return a * (1 - tr) + b * tr




def polygon_area(ring):
    s = 0.0
    for i in range(len(ring)):
        x1, y1 = ring[i - 1]
        x2, y2 = ring[i]
        s += x1 * y2 - x2 * y1
    return s / 2
