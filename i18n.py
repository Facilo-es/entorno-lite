# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Facilo <info@facilo.es>
"""English msgids in the code, Spanish here (spec section 5).

Blender picks the language itself through bpy.app.translations.
"""
import bpy

MSG = {
    "offline": "Blender is set to work offline. Allow online access in Preferences > System to download the surroundings.",
    "ref_not_found": "No plot found with that cadastral reference. Check the 14 characters.",
    "address_not_found": "Address not found. Try the street, number and town, or paste coordinates.",
    "outside": "That point is outside Spain. Entorno works only for Spanish sites.",
    "no_buildings": "Catastro has no buildings here. In the Basque Country and Navarra the land registry is regional and isn't included yet. Terrain and photo were built.",
    "busy": "{service} didn't answer. This can happen at busy times or from outside Spain. Wait a few minutes and try again; what was already downloaded is kept.",
    "cancelled": "Cancelled. Nothing was changed.",
}

PROGRESS = {
    "find": "Finding the site…",
    "buildings": "Downloading buildings…",
    "terrain": "Downloading terrain…",
    "plot": "Downloading the plot…",
    "photo": "Downloading aerial photo…",
    "parcels": "Downloading parcel lines…",
    "scene": "Building the scene…",
}

ES = {
    "Address, cadastral reference or coordinates": "Dirección, referencia catastral o coordenadas",
    "Example: Calle Mayor 10, Madrid · 5626707YJ2752F · 40.4168, -3.7038":
        "Ejemplo: Calle Mayor 10, Madrid · 5626707YJ2752F · 40.4168, -3.7038",
    "Find": "Buscar",
    "Found: {address} · Ref. {ref}": "Encontrado: {address} · Ref. {ref}",
    "Found: {address}": "Encontrado: {address}",
    "Plot {area} m²": "Parcela {area} m²",
    "Area": "Área",
    "Height per floor": "Altura por planta",
    "Layers": "Capas",
    "Buildings": "Edificios",
    "Terrain": "Terreno",
    "My plot outline": "Contorno de mi parcela",
    "Pack images into the .blend": "Empaquetar imágenes en el .blend",
    "Build surroundings": "Crear entorno",
    "(Esc to cancel)": "(Esc para cancelar)",
    "{n} buildings and terrain {size}. Ready.": "{n} edificios y terreno de {size}. Listo.",
    "Copy credits": "Copiar créditos",
    "Clear cache": "Vaciar caché",
    "Approximate heights from Catastro floor counts.": "Alturas aproximadas a partir de las plantas del Catastro.",
    "Data: Catastro, IGN.": "Datos: Catastro, IGN.",
    "Replace the existing surroundings for this place?": "¿Sustituir el entorno que ya existe para este lugar?",
    "Open Preferences": "Abrir Preferencias",
    "Cache cleared": "Caché vaciada",
    "Credits copied": "Créditos copiados",
    "Terrain at 25 m": "Terreno a 25 m",
    MSG["offline"]: "Blender está en modo sin conexión. Activa el acceso a internet en Preferencias > Sistema para descargar el entorno.",
    MSG["ref_not_found"]: "No hay ninguna parcela con esa referencia catastral. Revisa los 14 caracteres.",
    MSG["address_not_found"]: "No encontramos la dirección. Prueba con calle, número y municipio, o pega coordenadas.",
    MSG["outside"]: "Ese punto está fuera de España. Entorno solo funciona con lugares de España.",
    MSG["no_buildings"]: "El Catastro no tiene edificios aquí. En Euskadi y Navarra el catastro es foral y aún no está incluido. Se han creado el terreno y la foto.",
    MSG["busy"]: "{service} no ha respondido. Puede pasar en horas punta o desde fuera de España. Espera unos minutos y vuelve a probar; lo ya descargado se conserva.",
    MSG["cancelled"]: "Cancelado. No se ha cambiado nada.",
    PROGRESS["find"]: "Buscando el lugar…",
    PROGRESS["buildings"]: "Descargando edificios…",
    PROGRESS["terrain"]: "Descargando terreno…",
    PROGRESS["plot"]: "Descargando la parcela…",
    PROGRESS["photo"]: "Descargando foto aérea…",
    PROGRESS["parcels"]: "Descargando lindes de parcela…",
    PROGRESS["scene"]: "Montando la escena…",
    # Property and operator descriptions
    "Find the site and show what was found": "Busca el lugar y muestra lo encontrado",
    "Download the chosen layers and build them around the site": "Descarga las capas elegidas y las monta alrededor del lugar",
    "Copy the attribution text for the data used": "Copia el texto de atribución de los datos usados",
    "Delete all downloaded data": "Borra todos los datos descargados",
    "Size of the square around the site": "Tamaño del cuadrado alrededor del lugar",
    "Mean floor height used for building heights": "Altura media por planta para calcular los edificios",
}

LANGS = ("es", "es_ES", "es_419")


def tr(msgid):
    return bpy.app.translations.pgettext_iface(msgid)


def message(key, **kw):
    return tr(MSG[key]).format(**kw)


def progress(key):
    return tr(PROGRESS.get(key, PROGRESS["scene"]))


def _table():
    rows = {}
    for en, es in ES.items():
        rows[("*", en)] = es
        rows[("Operator", en)] = es
    return {lang: rows for lang in LANGS}


def register():
    bpy.app.translations.register(__package__, _table())


def unregister():
    bpy.app.translations.unregister(__package__)
