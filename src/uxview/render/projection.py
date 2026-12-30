from __future__ import annotations

import cartopy.crs as ccrs

# A curated set of common cartopy map projections for global unstructured-grid
# display. Every entry here reprojects a whole-globe dataset cleanly via
# UXarray's `to_geodataframe(projection=...)` without needing extent-clipping
# logic this feature doesn't yet provide -- polar stereographic projections,
# for example, are excluded because points near the antipodal pole map toward
# infinity, which would need special-cased extent handling.
_PROJECTION_FACTORIES: dict[str, type[ccrs.Projection]] = {
    "PlateCarree": ccrs.PlateCarree,
    "Robinson": ccrs.Robinson,
    "Mollweide": ccrs.Mollweide,
    "Miller": ccrs.Miller,
    "Mercator": ccrs.Mercator,
    "Orthographic": ccrs.Orthographic,
    "EqualEarth": ccrs.EqualEarth,
}

COMMON_PROJECTIONS = list(_PROJECTION_FACTORIES)
DEFAULT_PROJECTION = "PlateCarree"


def get_projection(name: str) -> ccrs.Projection:
    """A fresh cartopy `Projection` instance for the given registered name.

    A fresh instance is returned each call rather than a shared singleton,
    since `Projection` objects are cheap to construct and this avoids any
    question of shared mutable state across the background rasterize thread.
    """
    return _PROJECTION_FACTORIES[name]()
