# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Settings and the sidebar panel (3D View > N > Entorno)."""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty, StringProperty

from . import i18n
from .edition import PREFIX, PRODUCT
from .ops import OP, STATE, settings

SIZES = [("200", "200 × 200 m", ""), ("400", "400 × 400 m", ""),
         ("600", "600 × 600 m", ""), ("1000", "1 × 1 km", "")]


def _num(v, dec=1):
    """Spanish-style grouping, as the copy shows: 725 581,7."""
    s = "{:,.{}f}".format(v, dec).replace(",", " ")
    return s.replace(".", ",") if bpy.app.translations.locale.startswith("es") else s


class Settings(bpy.types.PropertyGroup):
    query: StringProperty(
        name="Address, cadastral reference or coordinates",
        description="Example: Calle Mayor 10, Madrid · 5626707YJ2752F · 40.4168, -3.7038",
        maxlen=200)
    size: EnumProperty(name="Area", items=SIZES, default="600",
                       description="Size of the square around the site")
    floor_height: FloatProperty(name="Height per floor", default=3.0, min=2.5, max=4.0, step=10,
                                precision=1, unit="LENGTH",
                                description="Mean floor height used for building heights")
    buildings: BoolProperty(name="Buildings", default=True)
    terrain: BoolProperty(name="Terrain", default=True)
    plot: BoolProperty(name="My plot outline", default=True)
    pack: BoolProperty(name="Pack images into the .blend", default=False)


class Panel(bpy.types.Panel):
    bl_label = PRODUCT
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Entorno"

    def draw(self, context):
        lay = self.layout
        p = settings(context.scene)
        busy = STATE["busy"]

        col = lay.column(align=True)
        col.label(text=i18n.tr("Address, cadastral reference or coordinates"))
        row = col.row(align=True)
        row.enabled = not busy
        row.prop(p, "query", text="")
        row.operator("entornolite.find", text="", icon="VIEWZOOM")

        site = STATE["site"]
        if site and STATE["query"] == p.query.strip():
            box = lay.box()
            if site.get("ref"):
                line = i18n.tr("Found: {address} · Ref. {ref}").format(address=site["address"], ref=site["ref"])
            else:
                line = i18n.tr("Found: {address}").format(address=site["address"])
            box.label(text=line, icon="CHECKMARK")
            area = (STATE["summary"] or {}).get("plot_area")
            if area:
                box.label(text=i18n.tr("Plot {area} m²").format(area=_num(area, 0)))

        col = lay.column()
        col.enabled = not busy
        col.prop(p, "size")
        col.prop(p, "floor_height")

        col = lay.column(heading=i18n.tr("Layers"), align=True)
        col.enabled = not busy
        col.prop(p, "buildings")
        col.prop(p, "terrain")
        col.prop(p, "plot")
        col.prop(p, "pack")

        if busy:
            row = lay.row()
            row.label(text=i18n.progress(STATE["step"]), icon="TIME")
            lay.label(text=i18n.tr("(Esc to cancel)"))
        else:
            row = lay.row()
            row.scale_y = 1.6
            row.operator("entornolite.build", text=i18n.tr("Build surroundings"), icon="WORLD")

        if STATE["message"]:
            box = lay.box()
            _wrap(box, STATE["message"], context, "ERROR" if STATE["error"] else "INFO")
            if not bpy.app.online_access:
                box.operator("entornolite.open_prefs", text=i18n.tr("Open Preferences"))


        row = lay.row(align=True)
        row.operator("entornolite.copy_credits", text=i18n.tr("Copy credits"), icon="COPYDOWN")
        row.operator("entornolite.clear_cache", text=i18n.tr("Clear cache"), icon="TRASH")
        foot = lay.column(align=True)
        foot.scale_y = 0.8
        foot.label(text=i18n.tr("Approximate heights from Catastro floor counts."))
        foot.label(text=i18n.tr("Data: Catastro, IGN."))


def _wrap(lay, text, context, icon="NONE"):
    """Split a long message into lines that fit the sidebar."""
    width = max(20, int(context.region.width / 7)) if context.region else 40
    words, line, first = text.split(), "", True
    col = lay.column(align=True)
    for w in words:
        if line and len(line) + len(w) + 1 > width:
            col.label(text=line, icon=icon if first else "BLANK1")
            line, first = w, False
        else:
            line = (line + " " + w).strip()
    if line:
        col.label(text=line, icon=icon if first else "BLANK1")


Settings.__name__ = "ENTORNOLITE_PG_settings"
Panel.__name__ = "ENTORNOLITE_PT_main"
Panel.bl_idname = "ENTORNOLITE_PT_main"
CLASSES = [Settings, Panel]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    setattr(bpy.types.Scene, OP, PointerProperty(type=Settings))


def unregister():
    delattr(bpy.types.Scene, OP)
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
