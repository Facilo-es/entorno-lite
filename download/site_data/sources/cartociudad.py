# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""CartoCiudad address search (JSON; JSONP wrapper stripped if it comes back)."""
import json
import urllib.parse

SERVICE = "CartoCiudad"
FIND = "https://www.cartociudad.es/geocoder/api/geocoder/find?q={q}"


def parse(data):
    """dict lat, lon, address, ref; or None for no result."""
    text = data.decode("utf-8", "replace").strip()
    if text.startswith("callback("):
        text = text[len("callback("):].rstrip(";").rstrip(")")
    if not text or text in ("null", "{}"):
        return None
    try:
        d = json.loads(text)
    except ValueError:
        return None
    if isinstance(d, list):
        d = d[0] if d else None
    if not d or d.get("lat") is None or d.get("lng") is None:
        return None
    addr = d.get("address") or ""
    if d.get("portalNumber"):
        addr = "{} {}".format(addr, d["portalNumber"])
    if d.get("muni"):
        addr = "{}, {}".format(addr, d["muni"]) if addr else d["muni"]
    ref = (d.get("refCatastral") or "").strip().upper()[:14]
    return {"lat": float(d["lat"]), "lon": float(d["lng"]), "address": addr.strip(), "ref": ref}


def find(net, query):
    return parse(net.get(SERVICE, FIND.format(q=urllib.parse.quote(query))))
