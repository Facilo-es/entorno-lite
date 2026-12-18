# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Entorno: the surroundings of any Spanish site in Blender, from Catastro and IGN."""
from . import i18n, ops, ui

_MODULES = [i18n, ops, ui]


def register():
    for m in _MODULES:
        m.register()


def unregister():
    for m in reversed(_MODULES):
        m.unregister()
