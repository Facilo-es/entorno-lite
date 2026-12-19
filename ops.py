# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Find and Build: a child process downloads, a modal timer builds in Blender."""
import os
import pickle
import shutil
import subprocess
import sys
import tempfile

import bpy

from . import child, i18n, scene, worker
from .edition import PREFIX
from .net import clear_cache

OP = "entornolite"

# What the panel shows. One import at a time per Blender session.
STATE = {"site": None, "query": "", "busy": False, "step": "", "message": "", "error": False,
         "summary": None, "task": None}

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


def make_job(query, site, opts):
    return worker.Job(query, site, opts, cache_dir())


class _Unpickler(pickle.Unpickler):
    """The child names this package child.PACKAGE; map it back."""

    def find_class(self, module, name):
        if module == child.PACKAGE or module.startswith(child.PACKAGE + "."):
            module = __package__ + module[len(child.PACKAGE):]
        return super().find_class(module, name)


class Task:
    """A Job running in a child Python process, polled from the modal timer."""

    def __init__(self, job):
        self.job = job
        self.folder = tempfile.mkdtemp(prefix="entorno-")
        with open(os.path.join(self.folder, worker.JOB), "wb") as f:
            pickle.dump({"query": job.query, "site": job.site, "opts": job.opts, "cache": job.cache}, f)
        self.proc = subprocess.Popen(
            [sys.executable, "-I", child.__file__, self.folder],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def poll(self):
        """Update job.step; when the child has ended, load its result. Returns job.done."""
        job = self.job
        try:
            with open(os.path.join(self.folder, worker.STEP)) as f:
                job.step = f.read().strip() or job.step
        except OSError:
            pass
        if self.proc.poll() is None:
            return False
        try:
            with open(os.path.join(self.folder, worker.RESULT), "rb") as f:
                job.load(_Unpickler(f).load())
        except (OSError, EOFError, pickle.UnpicklingError):
            job.error = ("cancelled", {}) if job.cancel.is_set() else ("busy", {"service": "Catastro / IGN"})
        shutil.rmtree(self.folder, ignore_errors=True)
        job.done = True
        return True

    def stop(self):
        self.job.cancel.set()
        if self.proc.poll() is None:
            self.proc.terminate()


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
        task = Task(make_job(query, site, opts))
        STATE.update(busy=True, task=task, query=query, step="find" if site is None else "buildings")
        _say("")
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.2, window=context.window)
        wm.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        task = STATE["task"]
        if event.type == "ESC":
            task.stop()
        if event.type != "TIMER":
            return {"PASS_THROUGH"}
        done = task.poll()
        STATE["step"] = task.job.step
        context.workspace.status_text_set(i18n.progress(task.job.step) + " " + i18n.tr("(Esc to cancel)"))
        _redraw()
        if not done:
            return {"PASS_THROUGH"}
        self._finish(context, task.job)
        return {"FINISHED"}

    def _finish(self, context, job):
        context.window_manager.event_timer_remove(self._timer)
        context.workspace.status_text_set(None)
        apply_result(job)
        _redraw()


def apply_result(job):
    """In Blender: build what arrived and set the panel message. Returns the summary or None."""
    STATE.update(busy=False, task=None, step="")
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
    task = STATE.get("task")
    if task is not None:
        task.stop()
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
