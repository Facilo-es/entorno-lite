# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Started by ops.py as `python -I child.py FOLDER`; never imported by Blender.

Loads this folder as a package without running __init__.py (which needs bpy),
then hands over to worker.main.
"""
import importlib
import os
import sys
import types

PACKAGE = "entorno_child"

if __name__ == "__main__":
    pkg = types.ModuleType(PACKAGE)
    pkg.__path__ = [os.path.dirname(os.path.abspath(__file__))]
    sys.modules[PACKAGE] = pkg
    importlib.import_module(PACKAGE + ".worker").main(sys.argv[1])
