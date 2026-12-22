# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Find the site and download every layer into plain Python data.

Runs in the child process (worker.py): no bpy here. Each finished layer is kept in the
result even if a later one fails, so the scene can be built from what arrived.
"""
import time

from . import geo, gml
from .net import ServiceError
from .sources import parse_query, catastro, cartociudad, ign

SIZES = {"200": 100.0, "400": 200.0, "600": 300.0, "1000": 500.0}
DEM_MARGIN = 10.0


class FindError(Exception):
    """kind: ref_not_found, address_not_found, outside."""

    def __init__(self, kind):
        super().__init__(kind)
        self.kind = kind


def find(net, text):
    """dict lat, lon, address, ref."""
    kind, val = parse_query(text)
    if kind == "outside":
        raise FindError("outside")
    if kind == "coords":
        return {"lat": val[0], "lon": val[1], "address": "{:.5f}, {:.5f}".format(*val), "ref": ""}
    if kind == "ref":
        try:
            lat, lon, addr = catastro.ref_point(net, val)
        except catastro.NotFound:
            raise FindError("ref_not_found")
        site = {"lat": lat, "lon": lon, "address": addr, "ref": val}
    else:
        site = cartociudad.find(net, val)
        if site is None:
            raise FindError("address_not_found")
        site["source"] = "address"
    if not geo.in_spain(site["lat"], site["lon"]):
        raise FindError("outside")
    return site


def fetch(net, site, opts, progress=lambda key: None):
    """Download the layers asked for in opts. Returns (data, error_or_None).

    opts: size ('600'), buildings, terrain, plot, photo, photo_res (0.25/0.5),
    parcels.
    """
    half = SIZES[opts.get("size", "600")]
    plane = geo.Plane(site["lat"], site["lon"])
    box = plane.box(half)
    data = {"site": site, "half": half, "box": box, "timings": {}, "done": []}
    steps = []
    if opts.get("buildings", True):
        steps.append(("buildings", lambda: catastro.buildings(net, box)))
    if opts.get("terrain", True):
        steps.append(("terrain", lambda: ign.terrain(net, plane.box(half, DEM_MARGIN))))
    if opts.get("plot", True) and site.get("ref"):
        steps.append(("plot", lambda: catastro.plot(net, site["ref"])))
    for key, call in steps:
        progress(key)
        t = time.time()
        try:
            value = call()
        except ServiceError as e:
            return data, e
        except gml.CatastroError as e:
            return data, ServiceError("Catastro", str(e))
        data["timings"][key] = time.time() - t
        if key == "buildings":
            data["parts"], data["skipped"] = value
        elif key == "terrain":
            data["grid"], data["coverage"] = value
        else:
            data[key] = value
        data["done"].append(key)
    return data, None
