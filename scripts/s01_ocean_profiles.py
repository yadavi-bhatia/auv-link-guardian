"""Stage 1: extract real temperature/salinity profiles from NOAA World Ocean Atlas 2023."""
from auvcomms import config
from auvcomms.ocean import build_profiles

if __name__ == "__main__":
    cfg = config.load()
    p = build_profiles(cfg["data"]["max_profile_depth_m"])
    print(f"{len(p['bottom']):,} ocean columns with >=300 m depth; levels: {len(p['depth'])}; "
          f"temp range {p['temp'].min():.1f}..{p['temp'].max():.1f} C")
