# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""What the user typed: a cadastral reference, coordinates or an address."""
import re

from .. import geo

REF_RE = re.compile(r"^[0-9A-Z]{14}([0-9A-Z]{6})?$")
COORD_RE = re.compile(r"^\s*([-+]?\d{1,3}(?:\.\d+)?)\s*[,; ]\s*([-+]?\d{1,3}(?:\.\d+)?)\s*$")
# Decimal commas only when a space separates the two numbers: "39,4717 -0,3776".
COMMA_RE = re.compile(r"^\s*([-+]?\d{1,3},\d+)\s+([-+]?\d{1,3},\d+)\s*$")


def parse_query(text):
    """('ref', ref14) · ('coords', (lat, lon)) · ('outside', (lat, lon)) · ('address', text)."""
    t = (text or "").strip()
    compact = re.sub(r"\s+", "", t).upper()
    if REF_RE.match(compact) and re.search(r"[A-Z]", compact) and re.search(r"\d", compact):
        return "ref", compact[:14]
    m = COMMA_RE.match(t)
    if m:
        t = "{} {}".format(m.group(1).replace(",", "."), m.group(2).replace(",", "."))
    m = COORD_RE.match(t)
    if m and ("." in m.group(1) or "." in m.group(2)):
        lat, lon = float(m.group(1)), float(m.group(2))
        if geo.in_spain(lat, lon):
            return "coords", (lat, lon)
        return "outside", (lat, lon)
    return "address", t
