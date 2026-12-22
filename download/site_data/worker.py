# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Find and download in a child Python process; no bpy here.

Blender runs the download folder with its own Python, so the interface never waits.
The child reads job.pickle from a private temp folder, writes the current step to
`step` while it works, and the result to result.pickle. Esc ends the process.
"""
import os
import pickle
import traceback

from . import geo, pipeline
from .net import Cancelled, Net, ServiceError

JOB, STEP, RESULT = "job.pickle", "step", "result.pickle"


class Flag:
    """Set once to cancel; read by Net between chunks."""

    def __init__(self):
        self._set = False

    def set(self):
        self._set = True

    def is_set(self):
        return self._set


class Job:
    """One Find or Build. run() does the work in the calling process."""

    def __init__(self, query, site, opts, cache=None):
        self.query, self.site, self.opts, self.cache = query, site, opts, cache
        self.cancel = Flag()
        self.step = "find"
        self.data = self.partial_error = self.error = None
        self.done = False

    def _progress(self, key):
        self.step = key

    def run(self):
        net = Net(self.cache, self.cancel)
        try:
            if self.site is None:
                self.site = pipeline.find(net, self.query)
            if self.opts is not None:
                self.data, self.partial_error = pipeline.fetch(net, self.site, self.opts, self._progress)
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

    def result(self):
        failed = self.partial_error.service if self.partial_error is not None else None
        data = self.data
        if data and data.get("grid") is not None:  # plain values only in the result file
            data = dict(data, grid=data["grid"].values())
        return {"site": self.site, "data": data, "failed": failed, "error": self.error}

    def load(self, res):
        self.site, self.data, self.error = res["site"], res["data"], res["error"]
        if self.data and self.data.get("grid") is not None:
            self.data["grid"] = geo.Grid(*self.data["grid"])
        self.partial_error = ServiceError(res["failed"]) if res["failed"] else None


def _write(folder, name, payload, binary=True):
    tmp = os.path.join(folder, name + ".part")
    with open(tmp, "wb" if binary else "w") as f:
        if binary:
            pickle.dump(payload, f)
        else:
            f.write(payload)
    os.replace(tmp, os.path.join(folder, name))


def main(folder):
    """Child process entry: run the job described in folder/job.pickle."""
    with open(os.path.join(folder, JOB), "rb") as f:
        args = pickle.load(f)
    job = Job(args["query"], args["site"], args["opts"], args["cache"])
    job._progress = lambda key: _write(folder, STEP, key, binary=False)
    job.run()
    _write(folder, RESULT, job.result())
