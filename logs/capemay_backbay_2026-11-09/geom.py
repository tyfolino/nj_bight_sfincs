"""Shared geometry: gauges, inlet throat lines (lon, lat), region boxes. Hand-picked on the 25 m bed."""
from pyproj import Transformer
_tr = Transformer.from_crs(4326, 32618, always_xy=True)
def to_utm(p): return _tr.transform(*p)
GAUGES = {  # name in sfincs.obs: (lon, lat)
    "noaa_atlantic_city": (-74.4181, 39.3550), "usgs_tidal_inside_thorofare": (-74.4569, 39.3536),
    "usgs_tidal_absecon_channel": (-74.4236, 39.3778),
    "usgs_tidal_ocean_city": (-74.5756, 39.2858), "sss_great_egg": (-74.6275, 39.2883),
    "usgs_tidal_sea_isle": (-74.6978, 39.1578), "usgs_tidal_avalon": (-74.7419, 39.1086),
    "usgs_tidal_stone_harbor": (-74.7650, 39.0569), "usgs_tidal_cape_may_harbor": (-74.8889, 38.9483),
    "sss_cape_may": (-74.8656, 38.9364), "noaa_cape_may": (-74.9600, 38.9683),
}
# inlet axes, ocean -> bay (UTM 18N m), read off fig/throat_maps.png; the throat is searched along these
AXES = {
    "great_egg": [(539600, 4348900), (538500, 4350300), (537300, 4350800)],
    "corson": [(531000, 4339300), (530200, 4339800), (529600, 4340100)],
    "townsends": [(525600, 4330000), (524700, 4330000), (523600, 4330100)],
    "hereford": [(519800, 4319600), (518700, 4319200), (518200, 4318000)],
    "cape_may_inlet": [(512100, 4309600), (511500, 4310600), (511000, 4311500)],
}
