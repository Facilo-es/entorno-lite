# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""Entry point of the download process: ops.py runs this folder with Blender's Python."""
import sys

from site_data import worker

if __name__ == "__main__":
    worker.main(sys.argv[1])
