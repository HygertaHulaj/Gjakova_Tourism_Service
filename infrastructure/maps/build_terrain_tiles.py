"""Builds local terrain tiles (Terrarium-encoded PNG, 256 px) for the 3D map from a Copernicus DEM GLO-30 tile.

    python -I infrastructure/maps/build_terrain_tiles.py tmp/dem-download/N42_E020.tif frontend/public/maps/terrain

Needs numpy, tifffile, imagecodecs and Pillow (a separate tool environment; not a dependency of the app).

Source: Copernicus DEM GLO-30, a 1 arc-second (about 30 m) surface model. It is a digital SURFACE model: forests and
large buildings are part of the height, smoothed at 30 m. Required attribution (also in SOURCE.txt and on the map):
"Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under
COPERNICUS by the European Union and ESA; all rights reserved".

Tiles cover BBOX only; the map is told these bounds, so it never requests tiles outside them. Elevations are
bilinearly interpolated at each tile pixel (Web Mercator) and encoded as Terrarium:
height = (R * 256 + G + B / 256) - 32768.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

BBOX = (20.35, 42.28, 20.61, 42.43)  # min lon, min lat, max lon, max lat: Gjakova, Shkugza, Kusar, Fshaj, margin
ZOOMS = range(8, 14)
SIZE = 256


def read_dem(path: Path) -> tuple[np.ndarray, float, float, float, float]:
    with tifffile.TiffFile(path) as tif:
        data = tif.pages[0].asarray().astype(np.float64)
        geo = tif.geotiff_metadata
        _, _, _, lon0, lat0, _ = geo["ModelTiepoint"]
        sx, sy, _ = geo["ModelPixelScale"]
    return data, lon0, lat0, sx, sy


def tile_bounds(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    n = 2**z

    def lat(yy: float) -> float:
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * yy / n))))

    return x / n * 360 - 180, lat(y + 1), (x + 1) / n * 360 - 180, lat(y)


def tile_range(z: int) -> tuple[range, range]:
    n = 2**z

    def tx(lon: float) -> int:
        return int((lon + 180) / 360 * n)

    def ty(lat: float) -> int:
        r = math.radians(lat)
        return int((1 - math.asinh(math.tan(r)) / math.pi) / 2 * n)

    return range(tx(BBOX[0]), tx(BBOX[2]) + 1), range(ty(BBOX[3]), ty(BBOX[1]) + 1)


def sample(dem: np.ndarray, lon0: float, lat0: float, sx: float, sy: float, lons: np.ndarray, lats: np.ndarray):
    """Bilinear interpolation; pixel-is-point grid starting at (lon0, lat0) top-left."""
    col = (lons - lon0) / sx
    row = (lat0 - lats) / sy
    c0 = np.clip(np.floor(col).astype(int), 0, dem.shape[1] - 2)
    r0 = np.clip(np.floor(row).astype(int), 0, dem.shape[0] - 2)
    fc = np.clip(col - c0, 0, 1)
    fr = np.clip(row - r0, 0, 1)
    top = dem[r0, c0] * (1 - fc) + dem[r0, c0 + 1] * fc
    bottom = dem[r0 + 1, c0] * (1 - fc) + dem[r0 + 1, c0 + 1] * fc
    return top * (1 - fr) + bottom * fr


def terrarium(height: np.ndarray) -> np.ndarray:
    value = height + 32768.0
    r = np.floor(value / 256)
    g = np.floor(value - r * 256)
    b = np.floor((value - np.floor(value)) * 256)
    return np.stack([r, g, b], axis=-1).clip(0, 255).astype(np.uint8)


def main() -> None:
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    dem, lon0, lat0, sx, sy = read_dem(source)
    count = 0
    low, high = math.inf, -math.inf
    for z in ZOOMS:
        xs, ys = tile_range(z)
        for x in xs:
            for y in ys:
                west, south, east, north = tile_bounds(z, x, y)
                # Pixel centres in Web Mercator, converted to lon/lat.
                px = (np.arange(SIZE) + 0.5) / SIZE
                lons = west + (east - west) * px
                n = 2**z
                yy = y + px
                lats = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * yy / n))))
                grid_lon, grid_lat = np.meshgrid(lons, lats)
                heights = sample(dem, lon0, lat0, sx, sy, grid_lon, grid_lat)
                inside = (grid_lon >= BBOX[0]) & (grid_lon <= BBOX[2]) & (grid_lat >= BBOX[1]) & (grid_lat <= BBOX[3])
                if inside.any():
                    low, high = min(low, heights[inside].min()), max(high, heights[inside].max())
                out = target / str(z) / str(x)
                out.mkdir(parents=True, exist_ok=True)
                Image.fromarray(terrarium(heights), "RGB").save(out / f"{y}.png", optimize=True)
                count += 1
    (target / "tiles.json").write_text(
        json.dumps(
            {
                "bounds": list(BBOX),
                "minzoom": min(ZOOMS),
                "maxzoom": max(ZOOMS),
                "encoding": "terrarium",
                "elevation_range_m": [round(low, 1), round(high, 1)],
                "attribution": "Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH "
                "2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"{count} tiles z{min(ZOOMS)}-{max(ZOOMS)} -> {target}; elevation {low:.0f}-{high:.0f} m")


if __name__ == "__main__":
    main()
