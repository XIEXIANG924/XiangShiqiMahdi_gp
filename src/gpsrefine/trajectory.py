"""Distance calculations for normalized WGS84 trajectory observations."""

from pyproj import Geod

_WGS84 = Geod(ellps="WGS84")


def geodesic_distance_m(
    longitude1: float,
    latitude1: float,
    longitude2: float,
    latitude2: float,
) -> float:
    """Return shortest ellipsoidal distance in metres, with longitude first."""
    return float(_WGS84.inv(longitude1, latitude1, longitude2, latitude2)[2])
