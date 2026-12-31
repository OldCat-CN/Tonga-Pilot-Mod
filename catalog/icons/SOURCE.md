# Catalog thumbnail sources

The PNG files in this directory are small square thumbnails used by the
launcher catalog. They are generated from the first embedded icon resource
(the 256×256 PNG MOD icon) of the matching `.fbmod` release:

| Thumbnail | Source package |
| --- | --- |
| `uv-vehicles.png` | `01_UV_Vehicles_V3.fbmod` for `uv-vehicles` 3.0.0 |
| `uv-appearance-hud.png` | `02_UV_Appearance_HUD_V3.fbmod` for `uv-appearance-hud` 3.0.0 |
| `uv-support.png` | `03_UV_Support_V3.fbmod` for `uv-support` 3.0.0 |

Each original 256×256 icon was resized to 96×96 with high-quality resampling
and saved as an optimized 8-bit RGBA PNG. The full-size originals remain only
inside the `.fbmod` packages and are not served by the catalog. These
thumbnails are display metadata for the corresponding mods and remain subject
to their authors' license; the repository's GPLv3 does not relicense them.
If an author asks for a thumbnail to be replaced or removed, update the file
and the matching `icon` digest/size in the mod manifest.
