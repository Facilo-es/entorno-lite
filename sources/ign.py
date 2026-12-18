# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""IGN: MDT terrain (WCS, ArcGrid ASCII) and PNOA aerial photo (WMS)."""
from .. import geo

SERVICE_DEM = "IGN (terreno)"


WCS = ("https://servicios.idee.es/wcs-inspire/mdt?SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCoverage"
       "&COVERAGEID={cov}&FORMAT=application/asc"
       "&SUBSET=Lat({:.7f},{:.7f})&SUBSET=Long({:.7f},{:.7f})")


COVERAGES = ("Elevacion4258_5", "Elevacion4258_25")


def parse_asc(data):
    """Grid from a multipart WCS answer (or a bare ArcGrid file)."""
    i = data.find(b"ncols")
    if i < 0:
        return None
    body = data[i:]
    j = body.find(b"\n--")
    if j >= 0:
        body = body[:j]
    lines = body.decode("ascii", "replace").splitlines()
    head, k = {}, 0
    for k, line in enumerate(lines):
        parts = line.split()
        if len(parts) == 2 and parts[0][0].isalpha():
            head[parts[0].lower()] = parts[1]
        else:
            break
    nc, nr = int(head["ncols"]), int(head["nrows"])
    if "cellsize" in head:
        dx = dy = float(head["cellsize"])
    else:
        dx, dy = float(head["dx"]), float(head["dy"])
    xll = float(head.get("xllcorner", head.get("xllcenter", 0)))
    yll = float(head.get("yllcorner", head.get("yllcenter", 0)))
    if "xllcenter" in head:
        xll -= dx / 2
        yll -= dy / 2
    nd = float(head["nodata_value"]) if "nodata_value" in head else None
    vals = [float(v) for line in lines[k:] for v in line.split()]
    vals = vals[:nc * nr]
    if len(vals) < nc * nr:
        return None
    return geo.Grid(nc, nr, xll, yll, dx, dy, vals, nd)


def terrain(net, box):
    """(grid, coverage) with the 25 m fallback; grid None if neither has data."""
    lat1, lon1, lat2, lon2 = box
    for cov in COVERAGES:
        data = net.get(SERVICE_DEM, WCS.format(lat1, lat2, lon1, lon2, cov=cov))
        g = parse_asc(data)
        if g is not None and g.valid():
            return g, cov
    return None, None


