# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Streaming parser for Catastro INSPIRE GML (ISO-8859-1).

Returns plain Python lists in lat/lon, so the worker thread can parse while
Blender stays responsive. Elements are cleared as they are read.
"""
import io
import xml.etree.ElementTree as ET

GML = "{http://www.opengis.net/gml/3.2}"
NO_RECORDS = "No records"


class CatastroError(Exception):
    """An Exception answer from Catastro (e.g. area out of limits)."""


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _ring(pos):
    v = pos.split()
    pts = [(float(v[i]), float(v[i + 1])) for i in range(0, len(v) - 1, 2)]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    return pts


def _polygons(el):
    """Every PolygonPatch / Polygon under el, as (exterior, [interiors])."""
    out = []
    for poly in el.iter():
        name = _local(poly.tag)
        if name not in ("PolygonPatch", "Polygon"):
            continue
        ext, ints = None, []
        for child in poly:
            kind = _local(child.tag)
            pl = child.find(".//" + GML + "posList")
            if pl is None or not pl.text:
                continue
            ring = _ring(pl.text)
            if len(ring) < 3:
                continue
            if kind == "exterior":
                ext = ring
            elif kind == "interior":
                ints.append(ring)
        if ext:
            out.append((ext, ints))
    return out


def check_exception(data):
    """Raise CatastroError for an exception answer; return True for 'No records'."""
    head = data[:4000].decode("iso-8859-1", "replace")
    if "Exception" in head:
        if NO_RECORDS in head:
            return True
        text = head
        try:
            root = ET.fromstring(data)
            text = " ".join(t.strip() for t in root.itertext() if t.strip())
        except ET.ParseError:
            pass
        raise CatastroError(text[:300])
    if not head.lstrip().startswith("<?xml") and "<html" in head.lower():
        # An HTML error page ("Runtime Error") instead of GML, seen for boxes over the limit.
        raise CatastroError("HTML error page")
    return False


def building_parts(data):
    """(parts, skipped): parts are dicts id, ref, floors, polys; skipped counts 0-floor parts."""
    if check_exception(data):
        return [], 0
    parts, skipped = [], 0
    for _, el in ET.iterparse(io.BytesIO(data), events=("end",)):
        if _local(el.tag) != "BuildingPart":
            continue
        gid = el.get(GML + "id", "")
        floors = 0
        for c in el.iter():
            if _local(c.tag) == "numberOfFloorsAboveGround":
                t = (c.text or "").strip()
                floors = int(t) if t.isdigit() else 0
                break
        if floors <= 0:
            skipped += 1
        else:
            polys = _polygons(el)
            if polys:
                ref = gid[len("ES.SDGC.BU."):len("ES.SDGC.BU.") + 14] if gid.startswith("ES.SDGC.BU.") else ""
                parts.append({"id": gid, "ref": ref, "floors": floors, "polys": polys})
        el.clear()
    return parts, skipped


def parcels(data):
    """List of dicts ref, area, polys."""
    if check_exception(data):
        return []
    out = []
    for _, el in ET.iterparse(io.BytesIO(data), events=("end",)):
        if _local(el.tag) != "CadastralParcel":
            continue
        ref, area = "", None
        for c in el.iter():
            n = _local(c.tag)
            if n == "nationalCadastralReference" and c.text:
                ref = c.text.strip()
            elif n == "areaValue" and c.text:
                try:
                    area = float(c.text)
                except ValueError:
                    pass
        polys = _polygons(el)
        if polys:
            out.append({"ref": ref, "area": area, "polys": polys})
        el.clear()
    return out
