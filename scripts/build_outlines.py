"""Regenerate the bundled continent-outline data (developer-only).

    python scripts/build_outlines.py

Fetches Natural Earth coastlines and land borders between countries through
cartopy's downloader (or its local cache), merges them per detail level with
GeoPandas, and writes geometry-only GeoParquet files to
src/uxview/resources/outlines/. The viewer itself never downloads anything: it
only reads these files (spec FR-009).

Levels (specs/004-continent-outlines/research.md sections 1-2):
- coarse:   Natural Earth 1:110M, as published.
- detailed: Natural Earth 1:10M, simplified to 0.005 degrees (about 550 m).
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd
import shapely
from cartopy.io import shapereader

OUT_DIR = Path(__file__).resolve().parents[1] / "src" / "uxview" / "resources" / "outlines"
LAYERS = (("physical", "coastline"), ("cultural", "admin_0_boundary_lines_land"))
LEVELS = {"coarse": ("110m", None), "detailed": ("10m", 0.005)}


def build_level(resolution: str, tolerance: float | None) -> gpd.GeoDataFrame:
    parts = []
    for category, name in LAYERS:
        path = shapereader.natural_earth(resolution=resolution, category=category, name=name)
        parts.append(gpd.read_file(path).geometry.set_crs("EPSG:4326", allow_override=True))
    lines = gpd.GeoDataFrame(geometry=pd.concat(parts, ignore_index=True), crs="EPSG:4326")
    lines = lines.explode(index_parts=False, ignore_index=True)
    if tolerance is not None:
        lines = lines.set_geometry(lines.simplify(tolerance, preserve_topology=True))
    keep = ~lines.geometry.is_empty & (shapely.get_num_coordinates(lines.geometry.values) >= 2)
    return lines[keep].reset_index(drop=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for level, (resolution, tolerance) in LEVELS.items():
        lines = build_level(resolution, tolerance)
        path = OUT_DIR / f"{level}.parquet"
        lines.to_parquet(path, compression="zstd")
        points = int(shapely.get_num_coordinates(lines.geometry.values).sum())
        size_kb = path.stat().st_size / 1024
        print(f"{level}: {len(lines)} lines, {points} points, {size_kb:.0f} KB -> {path}")


if __name__ == "__main__":
    main()
