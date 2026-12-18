# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Find and Build: a worker thread downloads, a modal timer builds on the main thread."""
import os
import tempfile
import threading
import traceback

import bpy

from . import i18n, pipeline, scene
from .edition import PREFIX
from .net import Cancelled, Net, ServiceError, clear_cache

OP = "entornolite"

# What the panel shows. One import at a time per Blender session.
STATE = {"site": None, "query": "", "busy": False, "step": "", "message": "", "error": False,
         "summary": None, "job": None}

SIZE_LABEL = {"200": "200 × 200 m", "400": "400 × 400 m", "600": "600 × 600 m", "1000": "1 × 1 km"}


def cache_dir():
    try:
        return bpy.utils.extension_path_user(__package__, path="cache", create=True)
    except (ValueError, AttributeError):
        # Running from source (tests): a private temp folder.
        path = os.path.join(tempfile.gettempdir(), "entorno-cache")
        os.makedirs(path, exist_ok=True)
        return path


def settings(sc):
    return getattr(sc, OP)


def options(sc):
    p = settings(sc)
    opts = {"size": p.size, "floor_height": p.floor_height, "buildings": p.buildings,
            "terrain": p.terrain, "plot": p.plot, "pack": p.pack, "photo": False, "parcels": False}
    return opts


def _say(text, error=False):
    STATE["message"], STATE["error"] = text, error


def _redraw():
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


class Job:
    """Runs in its own thread; touches no bpy data."""

    def __init__(self, query, site, opts):
        self.query, self.site, self.opts = query, site, opts
        self.cancel = threading.Event()
        self.step = "find"
        self.data = self.partial_error = self.error = None
        self.net = None
        self.done = False

    def _progress(self, key):
        self.step = key

    def run(self):
        self.net = Net(cache_dir(), self.cancel)
        try:
            if self.site is None:
                self.site = pipeline.find(self.net, self.query)
            if self.opts is not None:
                self.data, self.partial_error = pipeline.fetch(self.net, self.site, self.opts, self._progress)
        except pipeline.FindError as e:
            self.error = (e.kind, {})
        except ServiceError as e:
            self.error = ("busy", {"service": e.service})
        except Cancelled:
            self.error = ("cancelled", {})
        except Exception:
            traceback.print_exc()
            self.error = ("busy", {"service": "Catastro / IGN"})
        finally:
            self.done = True


def done_message(summary, opts):
    size = SIZE_LABEL[opts["size"]]
    n = summary.get("buildings", 0)
    return i18n.tr("{n} buildings and terrain {size}. Ready.").format(n=n, size=size)


class _Modal:
    """Shared modal loop for Find and Build."""
    _timer = None
    build = False

    def invoke(self, context, event):
        if STATE["busy"]:
            return {"CANCELLED"}
        if not bpy.app.online_access:
            _say(i18n.message("offline"), True)
            return {"CANCELLED"}
        query = settings(context.scene).query.strip()
        if not query:
            return {"CANCELLED"}
        site = STATE["site"] if STATE["site"] and STATE["query"] == query else None
        if self.build and site and bpy.data.collections.get(scene.collection_name(site)):
            return context.window_manager.invoke_confirm(self, event)
        return self.execute(context)

    def execute(self, context):
        query = settings(context.scene).query.strip()
        site = STATE["site"] if STATE["site"] and STATE["query"] == query else None
        if site is None:
            STATE["site"] = STATE["summary"] = None
        opts = options(context.scene) if self.build else None
        job = Job(query, site, opts)
        STATE.update(busy=True, job=job, query=query, step="find" if site is None else "buildings")
        _say("")
        threading.Thread(target=job.run, daemon=True).start()
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.2, window=context.window)
        wm.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        job = STATE["job"]
        if event.type == "ESC":
            job.cancel.set()
        if event.type != "TIMER":
            return {"PASS_THROUGH"}
        STATE["step"] = job.step
        context.workspace.status_text_set(i18n.progress(job.step) + " " + i18n.tr("(Esc to cancel)"))
        _redraw()
        if not job.done:
            return {"PASS_THROUGH"}
        self._finish(context, job)
        return {"FINISHED"}

    def _finish(self, context, job):
        context.window_manager.event_timer_remove(self._timer)
        context.workspace.status_text_set(None)
        apply_result(job)
        _redraw()


def apply_result(job):
    """Main thread: build what arrived and set the panel message. Returns the summary or None."""
    STATE.update(busy=False, job=None, step="")
    if job.error:
        kind, kw = job.error
        _say(i18n.message(kind, **kw), kind != "cancelled")
        return None
    STATE["site"] = job.site
    if job.data is None:
        return None
    if job.cancel.is_set():
        _say(i18n.message("cancelled"))
        return None
    data, opts = job.data, job.opts
    summary = None
    if data["done"]:
        summary = scene.build(data, opts, cache_dir())
        STATE["summary"] = summary
    if job.partial_error is not None:
        _say(i18n.message("busy", service=job.partial_error.service), True)
    elif opts["buildings"] and not data.get("parts"):
        _say(i18n.message("no_buildings"), True)
    elif summary:
        _say(done_message(summary, opts))
    return summary


class Find(_Modal, bpy.types.Operator):
    bl_idname = "entornolite.find"
    bl_label = "Find"
    bl_description = "Find the site and show what was found"
    build = False


class Build(_Modal, bpy.types.Operator):
    bl_idname = "entornolite.build"
    bl_label = "Build surroundings"
    bl_description = "Download the chosen layers and build them around the site"
    bl_options = {"REGISTER", "UNDO"}
    build = True


class CopyCredits(bpy.types.Operator):
    bl_idname = "entornolite.copy_credits"
    bl_label = "Copy credits"
    bl_description = "Copy the attribution text for the data used"

    def execute(self, context):
        text = context.scene.get("entorno_creditos", "")
        if not text and scene.CREDITS_NAME in bpy.data.texts:
            text = bpy.data.texts[scene.CREDITS_NAME].as_string()
        context.window_manager.clipboard = text
        self.report({"INFO"}, i18n.tr("Credits copied"))
        return {"FINISHED"}




class ClearCache(bpy.types.Operator):
    bl_idname = "entornolite.clear_cache"
    bl_label = "Clear cache"
    bl_description = "Delete all downloaded data"

    def execute(self, context):
        clear_cache(cache_dir())
        self.report({"INFO"}, i18n.tr("Cache cleared"))
        return {"FINISHED"}


class OpenPrefs(bpy.types.Operator):
    bl_idname = "entornolite.open_prefs"
    bl_label = "Open Preferences"

    def execute(self, context):
        bpy.ops.screen.userpref_show()
        context.preferences.active_section = "SYSTEM"
        return {"FINISHED"}


Find.__name__ = "ENTORNOLITE_OT_find"
Build.__name__ = "ENTORNOLITE_OT_build"
CopyCredits.__name__ = "ENTORNOLITE_OT_copy_credits"
ClearCache.__name__ = "ENTORNOLITE_OT_clear_cache"
OpenPrefs.__name__ = "ENTORNOLITE_OT_open_prefs"
CLASSES = [Find, Build, CopyCredits, ClearCache, OpenPrefs]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    job = STATE.get("job")
    if job is not None:
        job.cancel.set()
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
