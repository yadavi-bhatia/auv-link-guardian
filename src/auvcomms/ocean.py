"""Real ocean temperature/salinity profiles from NOAA World Ocean Atlas 2023 (1 degree, annual)."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .config import DATA

PROFILES = DATA / "ocean" / "profiles.npz"


def build_profiles(max_depth_m: float = 2000.0, min_bottom_m: float = 300.0) -> dict:
    import netCDF4 as nc

    folder = DATA / "ocean"
    t_ds = nc.Dataset(folder / "woa23_decav_t00_01.nc")
    s_ds = nc.Dataset(folder / "woa23_decav_s00_01.nc")
    depth = t_ds["depth"][:].data.astype(np.float32)
    lat = t_ds["lat"][:].data
    lon = t_ds["lon"][:].data
    t = t_ds["t_an"][0]  # (depth, lat, lon), masked over land / below seafloor
    s = s_ds["s_an"][0]

    valid = ~np.ma.getmaskarray(t) & ~np.ma.getmaskarray(s)
    n_valid = valid.sum(axis=0)                      # levels present in each column
    bottom = np.where(n_valid > 0, depth[np.maximum(n_valid - 1, 0)], 0.0)
    keep = (n_valid > 0) & valid[0] & (bottom >= min_bottom_m)
    iy, ix = np.nonzero(keep)

    levels = depth <= max_depth_m
    tv = t.filled(np.nan)[levels][:, iy, ix].T     # (n_profiles, n_levels)
    sv = s.filled(np.nan)[levels][:, iy, ix].T
    # below the seafloor: carry the deepest observed value down (vehicle never goes there anyway)
    for arr in (tv, sv):
        for j in range(1, arr.shape[1]):
            nanj = np.isnan(arr[:, j])
            arr[nanj, j] = arr[nanj, j - 1]

    out = dict(
        depth=depth[levels],
        temp=tv.astype(np.float32),
        salt=sv.astype(np.float32),
        lat=lat[iy].astype(np.float32),
        lon=lon[ix].astype(np.float32),
        bottom=bottom[iy, ix].astype(np.float32),
    )
    np.savez_compressed(PROFILES, **out)
    return out


def load_profiles(path: Path = PROFILES) -> dict:
    with np.load(path) as z:
        return {k: z[k] for k in z.files}
