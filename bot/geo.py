import math
import re
from urllib.parse import parse_qs, unquote, urlparse


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def maps_route_link(lat: float, lng: float) -> str:
    # Универсальная ссылка Яндекс.Карт: открывает Яндекс Навигатор (если установлен)
    # и строит маршрут от текущего местоположения водителя до точки lat,lng.
    return f"https://yandex.ru/maps/?rtext=~{lat},{lng}&rtt=auto"


def _safe_pair(lat_str: str, lng_str: str) -> tuple[float, float] | None:
    try:
        lat, lng = float(lat_str), float(lng_str)
    except ValueError:
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return lat, lng


def _parse_map_link(url: str) -> tuple[float, float] | None:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    query = parse_qs(parsed.query)
    is_yandex = "yandex." in host
    is_google = "google." in host or "goo.gl" in host

    if is_yandex:
        # У Яндекс.Карт координаты в ll/pt идут как "долгота,широта".
        if "ll" in query:
            parts = query["ll"][0].split(",")
            if len(parts) >= 2:
                lng, lat = parts[0], parts[1]
                coords = _safe_pair(lat, lng)
                if coords:
                    return coords
        if "pt" in query:
            parts = query["pt"][0].split("~")[0].split(",")
            if len(parts) >= 2:
                coords = _safe_pair(parts[1], parts[0])
                if coords:
                    return coords
        if "rtext" in query:
            # Формат "~lat,lng" (см. maps_route_link) или "lat,lng~lat,lng" —
            # берём последнюю точку маршрута.
            segments = [s for s in query["rtext"][0].split("~") if s]
            if segments:
                parts = segments[-1].split(",")
                if len(parts) >= 2:
                    coords = _safe_pair(parts[0], parts[1])
                    if coords:
                        return coords

    if is_google:
        # В адресе вида .../@lat,lng,17z/... координаты уже в привычном порядке.
        match = re.search(r"@(-?\d+\.\d+),(-?\d+\.\d+)", url)
        if match:
            coords = _safe_pair(match.group(1), match.group(2))
            if coords:
                return coords
        for key in ("q", "ll"):
            if key in query:
                parts = query[key][0].split(",")
                if len(parts) >= 2:
                    coords = _safe_pair(parts[0], parts[1])
                    if coords:
                        return coords

    # Запасной вариант для неизвестного формата ссылки — ищем в ней любую
    # пару "широта,долгота".
    match = re.search(r"(-?\d{1,3}\.\d+)[,\s]+(-?\d{1,3}\.\d+)", unquote(url))
    if match:
        return _safe_pair(match.group(1), match.group(2))
    return None


SHORT_LINK_MARKERS = (
    "yandex.ru/maps/-/",
    "yandex.uz/maps/-/",
    "yandex.com/maps/-/",
    "maps.app.goo.gl",
    "goo.gl/maps",
)


def is_short_map_link(text: str) -> bool:
    """Короткие ссылки вида yandex.ru/maps/-/XXXXXXXX или maps.app.goo.gl/...
    не содержат координат в самой ссылке — сервис подставляет их только после
    перехода по ссылке на своей стороне. Разворачивать их с бэкенда ненадёжно
    (у Яндекса агрессивный анти-бот фильтр на такие запросы), поэтому вместо
    попытки распарсить такую ссылку пользователю показывают отдельную
    подсказку (см. is_short_map_link в handlers)."""
    lowered = text.lower()
    return any(marker in lowered for marker in SHORT_LINK_MARKERS)


def parse_location_input(text: str) -> tuple[float, float] | None:
    """Пытается достать координаты из произвольного текста: ссылки на
    Яндекс.Карты/Google Maps или просто "широта, долгота". Используется там,
    где раньше принимался только Telegram Location (📎), чтобы администратор
    или пользователь мог прислать то, что ему удобнее скопировать.
    """
    text = text.strip()
    if not text:
        return None

    if text.startswith("http://") or text.startswith("https://"):
        return _parse_map_link(text)

    parts = re.split(r"[,\s]+", text)
    if len(parts) != 2:
        return None
    return _safe_pair(parts[0], parts[1])
