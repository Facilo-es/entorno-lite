# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""One-at-a-time downloads with a 30-day cache.

Catastro's terms forbid mass downloads, so requests are strictly sequential,
only started from the Build button, with at most one automatic retry after
10 s, an identifying User-Agent and no prefetching.
"""
import gzip
import hashlib
import os
import threading
import time
import urllib.error
import urllib.request

USER_AGENT = "Entorno/1.0 (+https://facilo.es)"
CACHE_DAYS = 30
ALLOWED_HOSTS = ("ovc.catastro.meh.es", "www.cartociudad.es", "servicios.idee.es", "www.ign.es")

_LOCK = threading.Lock()


class ServiceError(Exception):
    """A service didn't answer; `service` is its plain name."""

    def __init__(self, service, detail=""):
        super().__init__(detail or service)
        self.service = service


class Cancelled(Exception):
    pass


class Net:
    def __init__(self, cache_dir=None, cancel=None, opener=None, retry_wait=10.0):
        self.cache_dir = cache_dir
        self.cancel = cancel  # threading.Event or None
        self.opener = opener or urllib.request.urlopen
        self.retry_wait = retry_wait
        self.requests = 0
        self.active = 0
        self.max_active = 0

    def _path(self, url):
        if not self.cache_dir:
            return None
        return os.path.join(self.cache_dir, hashlib.sha1(url.encode()).hexdigest() + ".gz")

    def cached(self, url):
        p = self._path(url)
        if p and os.path.exists(p) and time.time() - os.path.getmtime(p) < CACHE_DAYS * 86400:
            with gzip.open(p, "rb") as f:
                return f.read()
        return None

    def get(self, service, url, timeout=60):
        host = url.split("/")[2]
        if host not in ALLOWED_HOSTS:
            raise ValueError("host not allowed: " + host)
        data = self.cached(url)
        if data is not None:
            return data
        last = None
        for attempt in range(2):
            self._check_cancel()
            try:
                data = self._fetch(url, timeout)
                break
            except (urllib.error.URLError, OSError, TimeoutError) as e:
                last = e
                if isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code != 429:
                    break
                if attempt == 0:
                    self._wait(self.retry_wait)
        else:
            data = None
        if data is None:
            raise ServiceError(service, str(last))
        p = self._path(url)
        if p:
            os.makedirs(self.cache_dir, exist_ok=True)
            tmp = p + ".part"
            with gzip.open(tmp, "wb", compresslevel=3) as f:
                f.write(data)
            os.replace(tmp, p)
        return data

    def _fetch(self, url, timeout):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with _LOCK:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            self.requests += 1
            try:
                with self.opener(req, timeout=timeout) as r:
                    chunks = []
                    while True:
                        self._check_cancel()
                        b = r.read(65536)
                        if not b:
                            break
                        chunks.append(b)
                    return b"".join(chunks)
            finally:
                self.active -= 1

    def _check_cancel(self):
        if self.cancel is not None and self.cancel.is_set():
            raise Cancelled()

    def _wait(self, s):
        end = time.time() + s
        while time.time() < end:
            self._check_cancel()
            time.sleep(0.1)


def clear_cache(cache_dir):
    n = 0
    if cache_dir and os.path.isdir(cache_dir):
        for name in os.listdir(cache_dir):
            if name.endswith(".gz") or name.endswith(".jpg"):
                os.remove(os.path.join(cache_dir, name))
                n += 1
    return n
