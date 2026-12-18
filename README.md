# Entorno Lite: Spanish Site Context for Blender

Entorno Lite builds the surroundings of any site in Spain in one click: every neighbouring building at an approximate height from Catastro floor counts, the 5 m terrain, and your plot outlined at the origin. It's for archviz artists, architects and students with projects in Spain. It's free and works fully. Nothing is locked.

## Install
1. Get it from Blender Extensions (Edit > Preferences > Get Extensions, search "Entorno Lite"), or download the zip from the Releases page and choose Install from Disk.
2. Make sure Preferences > System > Online Access is on. Entorno Lite needs it to download the data.

The panel is in the 3D View sidebar (press N), tab Entorno. If Blender is set to Spanish, the panel is in Spanish too.

## Use it in 3 steps
1. Type an address, a cadastral reference or coordinates, for example `Calle Mayor 10, Madrid`, `5626707YJ2752F` or `40.4168, -3.7038`.
2. Pick the area (200 m, 400 m, 600 m or 1 × 1 km) and click Build surroundings.
3. About a minute later, the buildings, terrain and your plot are in a collection named after the place. Press Esc while it downloads to cancel. Nothing changes.

## Heights: where they come from
Catastro records how many floors each part of a building has above ground. Entorno Lite multiplies that count by the floor height you choose (3 m by default). The heights are approximate, so use them for context, sun and views, not for surveying. Roofs are flat and have no windows or other detail. Catastro data may be out of date.

## Limits
- Spain only. The Basque Country and Navarra keep their own land registries, so there you get the terrain but no buildings.
- Catastro sometimes limits access at busy times or from outside Spain. If that happens, wait a few minutes and try again.

## Privacy
What you type goes only to Spain's public CartoCiudad and Catastro services, straight from your computer. Facilo has no server and receives nothing.

## Data credits
Every scene gets a text block, "Entorno - creditos.txt", with the credit line:

- Edificios y parcelas: Dirección General del Catastro (sedecatastro.gob.es).
- Terreno: Obra derivada de MDT05 CC-BY 4.0 scne.es
- Búsqueda de direcciones: CartoCiudad CC-BY 4.0 scne.es

Built from Catastro data. Entorno Lite is not an official Catastro or IGN product. Catastro data is used under the Catastro INSPIRE licence, and IGN data under CC BY 4.0. The add-on doesn't ship or re-host any data: each copy downloads it for its own user.

## Paid edition
A paid edition with the aerial photo, parcel lines and real-world coordinates is on Superhive.

## Licence
GPL-3.0-or-later. You can use your renders commercially. Issues and questions: open an issue here, or write to info@facilo.es.

Made by Facilo, https://facilo.es
