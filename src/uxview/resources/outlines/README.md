# Continent outline data

Coastlines and land borders between countries, drawn by **Overlays → Continental Boundaries**.
The files ship with the viewer so outlines work without an internet connection.

| File | Source layers | Processing | Lines / points |
|---|---|---|---|
| `coarse.parquet` | Natural Earth 1:110M `physical/coastline` + `cultural/admin_0_boundary_lines_land` | merged, split into single LineStrings | 467 / 8,236 |
| `detailed.parquet` | Natural Earth 1:10M, same two layers | merged, split, `simplify(0.005°)` (about 550 m) | 12,113 / 261,202 |

Both files are GeoParquet (zstd-compressed) with only a geometry column. The CRS is EPSG:4326,
so x is longitude and y is latitude.

## Source and license

[Natural Earth](https://www.naturalearthdata.com/) data is in the **public domain**; no
permission or attribution is required.

The layers were downloaded by cartopy from
`https://naturalearth.s3.amazonaws.com/{resolution}_{category}/ne_{resolution}_{name}.zip`.
Those archives don't record a Natural Earth version number. The files used were downloaded
on these dates:
- 1:110M coastline: 2025-09-24;
- 1:110M borders: 2026-04-27;
- 1:10M layers: 2026-12-31.

## Regenerating

```bash
python scripts/build_outlines.py
```

The script uses cartopy's local Natural Earth cache, downloading any missing layer, and
rewrites both files. Only developers run it; the viewer never downloads map data.
