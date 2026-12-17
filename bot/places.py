"""
"Место" — одна физическая заправка. В базе бензиновая АЗС с АИ-92 и
АИ-95 — это две строки stations с одинаковыми координатами и названием;
для водителя это одна точка, поэтому группируем.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from bot.database import Station
from bot.geo import haversine_km


@dataclass
class Place:
    key: str
    name: str
    lat: float
    lng: float
    stations: list[Station] = field(default_factory=list)

    @property
    def first_id(self) -> int:
        return self.stations[0].id


def _place_key(s: Station) -> str:
    name = "".join(ch for ch in s.name.lower() if ch.isalnum())
    return f"{round(s.latitude, 4)}:{round(s.longitude, 4)}:{name}"


FUEL_ORDER = {"metan": 0, "propan": 1, "ai92": 2, "ai95": 3}


def group_places(stations: list[Station]) -> list[Place]:
    places: dict[str, Place] = {}
    for s in stations:
        key = _place_key(s)
        if key not in places:
            places[key] = Place(key, s.name, s.latitude, s.longitude)
        places[key].stations.append(s)
    for p in places.values():
        p.stations.sort(key=lambda s: FUEL_ORDER.get(s.fuel_type, 9))
    return list(places.values())


def place_of(stations: list[Station], station_id: int) -> Place | None:
    for p in group_places(stations):
        if any(s.id == station_id for s in p.stations):
            return p
    return None


def places_by_distance(stations: list[Station], lat: float, lng: float) -> list[tuple[Place, float]]:
    """[(место, км)] от ближайшего к дальнему."""
    result = [(p, haversine_km(lat, lng, p.lat, p.lng)) for p in group_places(stations)]
    result.sort(key=lambda item: item[1])
    return result
