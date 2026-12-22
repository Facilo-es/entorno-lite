# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Catastro: reference to point, buildings, plot and parcels."""
import xml.etree.ElementTree as ET

from .. import gml

SERVICE = "Catastro"
CPMRC = ("https://ovc.catastro.meh.es/ovcservweb/OVCSWLocalizacionRC/OVCCoordenadas.asmx/"
         "Consulta_CPMRC?Provincia=&Municipio=&SRS=EPSG:4326&RC={ref}")
BU = ("https://ovc.catastro.meh.es/INSPIRE/wfsBU.aspx?service=wfs&version=2.0.0&request=GetFeature"
      "&typeNames=BU:BuildingPart&srsName=EPSG::4258&bbox={:.7f},{:.7f},{:.7f},{:.7f}")
PLOT = ("https://ovc.catastro.meh.es/INSPIRE/wfsCP.aspx?service=wfs&version=2.0.0&request=GetFeature"
        "&STOREDQUERIE_ID=GetParcel&refcat={ref}&srsname=EPSG::4258")


class NotFound(Exception):
    pass


def parse_cpmrc(data):
    """(lat, lon, address) or NotFound."""
    root = ET.fromstring(data)
    vals = {}
    for el in root.iter():
        name = el.tag.rsplit("}", 1)[-1]
        if name in ("cuerr", "xcen", "ycen", "ldt") and el.text:
            vals[name] = el.text.strip()
    if vals.get("cuerr", "0") != "0" or "xcen" not in vals:
        raise NotFound()
    return float(vals["ycen"]), float(vals["xcen"]), vals.get("ldt", "")


def ref_point(net, ref):
    return parse_cpmrc(net.get(SERVICE, CPMRC.format(ref=ref)))


def buildings(net, box):
    return gml.building_parts(net.get(SERVICE, BU.format(*box), timeout=120))


def plot(net, ref):
    found = gml.parcels(net.get(SERVICE, PLOT.format(ref=ref)))
    for p in found:
        if p["ref"][:14] == ref:
            return p
    return found[0] if found else None


