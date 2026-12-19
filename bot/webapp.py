"""
Веб-слой: "/" (ok для UptimeRobot), "/map" (Mini App), API для карты.

API:
  GET  /api/stations  — заправки (при сбое базы — последний удачный ответ)
  GET  /api/i18n      — тексты карты, объявление, советы
  GET  /api/weather   — погода Open-Meteo (кэш 30 мин на сервере)
  POST /api/me        — язык пользователя (по подписанным данным Telegram)
  POST /api/mark      — отметка статуса из карты (Ф6), те же правила, что в боте
  POST /api/report    — жалоба на данные станции из карты, уходит админу в Telegram
  POST /api/favorites — список id избранных станций пользователя
  POST /api/favorite_toggle — добавить/убрать станцию из избранного
"""

from __future__ import annotations

import asyncio
import datetime
import hashlib
import hmac
import json
import logging
import pathlib
import time
from urllib.parse import parse_qsl

import aiohttp
from aiohttp import web

from bot import alerts
from bot import database as db
from bot.config import (
    ADMIN_IDS,
    BOT_TOKEN,
    MAPTILER_KEY,
    MARK_RADIUS_M,
    STATUS_STALE_MINUTES,
    STATUSES,
    TASHKENT_TZ,
    WEATHER_CACHE_MINUTES,
    WEATHER_LAT,
    WEATHER_LON,
    is_festive,
)
from bot.geo import haversine_km
from bot.i18n import FUEL_LABELS, QUEUE_LABELS, TEXTS, price_unit
from bot.marks import submit_mark

logger = logging.getLogger(__name__)
STATIC_DIR = pathlib.Path(__file__).parent / "webapp_static"
INIT_DATA_MAX_AGE = 24 * 3600


# ------------------------------------------------------------ Telegram auth


def validate_init_data(init_data: str, bot_token: str = BOT_TOKEN) -> dict | None:
    """Проверка подписи Telegram.WebApp.initData (core.telegram.org/bots/webapps,
    «Validating data received via the Mini App»). Возвращает user или None."""
    if not init_data or not bot_token:
        return None
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=True))
    except ValueError:
        return None
    received_hash = pairs.pop("hash", "")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    calc = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc, received_hash):
        return None
    try:
        if time.time() - int(pairs.get("auth_date", "0")) > INIT_DATA_MAX_AGE:
            return None
        user = json.loads(pairs.get("user", "{}"))
    except (ValueError, TypeError):
        return None
    return user if isinstance(user, dict) and isinstance(user.get("id"), int) else None


# ---------------------------------------------------------------- stations

_stations_cache: dict = {"payload": None}


def _station_to_json(station) -> dict:
    eff = station.effective_status()
    age = station.status_age_minutes()
    return {
        "id": station.id,
        "name": station.name,
        "fuel_type": station.fuel_type,
        "address": station.address,
        "lat": station.latitude,
        "lng": station.longitude,
        "status": eff,
        "last_status": station.status,
        "is_stale": station.is_stale(),
        "is_confirmed": station.is_confirmed(),
        "is_near": bool(station.status_near) and eff != "no_data",
        "queue_size": station.queue_fresh(),
        "price": station.price_fresh(),
        "price_unit": {"uz": price_unit(station.fuel_type, "uz"), "ru": price_unit(station.fuel_type, "ru")},
        "minutes_ago": None if age is None else int(age),
    }


async def api_stations(request: web.Request) -> web.Response:
    try:
        # Не держим водителя дольше 8 с: при сбое базы отдаём последние данные.
        payload = [_station_to_json(s) for s in await asyncio.wait_for(db.get_all_stations(), 8)]
        _stations_cache["payload"] = payload
        return web.json_response(payload, headers={"Cache-Control": "no-store"})
    except Exception:
        logger.exception("api_stations failed")
        if _stations_cache["payload"] is not None:
            return web.json_response(_stations_cache["payload"], headers={"X-Data-Stale": "1"})
        # Нет вообще никакого кэша — значит это не первый запрос после
        # рестарта, а реальный сбой: водители видят пустую карту. Сообщаем.
        await alerts.notify_admins(request.app.get("bot"), "alert_webapp_down",
                                   key="webapp_stations", endpoint="/api/stations")
        return web.json_response({"error": "unavailable"}, status=503)


# -------------------------------------------------------------------- i18n

MAP_UI_TEXTS = {
    "title": {"uz": "Angren zapravkalari", "ru": "Заправки Ангрена"},
    "count": {"uz": "{n} ta zapravka", "ru": "Заправок: {n}"},
    "loading": {"uz": "Yuklanmoqda…", "ru": "Загрузка…"},
    "load_error": {"uz": 'Maʼlumotlarni yuklab boʻlmadi.', "ru": "Не удалось загрузить данные."},
    "stale_data": {"uz": 'Server bilan aloqa yoʻq — oxirgi saqlangan maʼlumotlar koʻrsatilmoqda.', "ru": "Нет связи с сервером — показаны последние данные."},
    "retry": {"uz": "Qayta urinish", "ru": "Повторить"},
    "filter_all": {"uz": "Barchasi", "ru": "Все"},
    "mixed_pin_hint": {"uz": "Rang-barang belgi — turli yoqilgʻi turlari holati har xil, oʻzingizga keragini tanlang", "ru": "Разноцветная метка — у видов топлива разный статус, выберите нужный фильтром"},
    "benzin": {"uz": "Benzin", "ru": "Бензин"},
    "near_title": {"uz": "Yaqin atrofda", "ru": "Рядом с Вами"},
    "list_title": {"uz": "Zapravkalar", "ru": "Заправки"},
    "list_hint_geo": {"uz": 'Masofani koʻrish uchun geolokatsiyani yoqing', "ru": "Включите геолокацию, чтобы видеть расстояние"},
    "locate_me": {"uz": "Mening joylashuvim", "ru": "Моё местоположение"},
    "locate_denied": {"uz": 'Geolokatsiyadan foydalanishga ruxsat berilmagan. Telefon sozlamalarida ruxsat bering.', "ru": "Нет доступа к геолокации. Включите её в настройках телефона."},
    "near_many": {"uz": 'Yaqin atrofda {n} ta zapravka bor — roʻyxatdan birini tanlang.', "ru": "Рядом заправок: {n} — выберите в списке."},
    "mark_btn": {"uz": "Statusni belgilash", "ru": "Отметить статус"},
    "mark_title": {"uz": 'Hozirgi holat qanday?', "ru": "Какой сейчас статус?"},
    "mark_need_tg": {"uz": 'Statusni belgilash uchun xaritani Telegram ilovasi ichida oching.', "ru": "Чтобы отметить, откройте карту в Telegram."},
    "mark_remote": {"uz": "Siz zapravkadan uzoqdasiz — belgi «joyida emas» deb koʻrsatiladi.", "ru": "Вы не рядом с заправкой — отметка будет «не на месте»."},
    "mark_near": {"uz": "Siz zapravka yonidasiz ✓", "ru": "Вы рядом с заправкой ✓"},
    "mark_error": {"uz": "Saqlab boʻlmadi. Qayta urinib koʻring.", "ru": "Не удалось сохранить. Попробуйте ещё раз."},
    "cancel": {"uz": "Bekor qilish", "ru": "Отмена"},
    "route": {"uz": 'Yoʻnalish', "ru": "Маршрут"},
    "confirmed": {"uz": "Tasdiqlangan", "ru": "Подтверждено"},
    "near_badge": {"uz": 'Joyida turib belgilangan', "ru": "Отмечено на месте"},
    "no_data": {"uz": "Maʼlumot yoʻq", "ru": "Нет данных"},
    "just_now": {"uz": "hozirgina", "ru": "только что"},
    "min_ago": {"uz": "{n} daqiqa oldin", "ru": "{n} мин назад"},
    "hours_ago": {"uz": "{n} soat oldin", "ru": "{n} ч назад"},
    "days_ago": {"uz": "{n} kun oldin", "ru": "{n} дн. назад"},
    "price_unit_sum": {"uz": "soʻm", "ru": "сум"},
    "km": {"uz": "km", "ru": "км"},
    "m": {"uz": "m", "ru": "м"},
    "weather_title": {"uz": "Angrenda ob-havo", "ru": "Погода в Ангрене"},
    "weather_ice": {"uz": 'Yoʻlda yaxmalak boʻlishi mumkin — ehtiyot boʻling', "ru": "Возможна гололедица — будьте осторожны"},
    "weather_source": {"uz": 'Ob-havo maʼlumoti: Open-Meteo.com', "ru": "Погода: Open-Meteo.com"},
    "weather_na": {"uz": 'Ob-havo maʼlumoti hozir mavjud emas', "ru": "Погода сейчас недоступна"},
    "weekdays": {"uz": ["Yak", "Dush", "Sesh", "Chor", "Pay", "Jum", "Shan"], "ru": ["Вс", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб"]},
    "today": {"uz": "Bugun", "ru": "Сегодня"},
    "legend": {"uz": 'Holat belgilari', "ru": "Статусы"},
    "back": {"uz": "Orqaga", "ru": "Назад"},
    "close": {"uz": "Yopish", "ru": "Закрыть"},
    "search_placeholder": {"uz": "Qidirish…", "ru": "Поиск…"},
    "search_clear": {"uz": "Tozalash", "ru": "Очистить"},
    "no_results": {"uz": 'Hech narsa topilmadi', "ru": "Ничего не найдено"},
    "no_results_hint": {"uz": "Boshqa nom bilan qidirib koʻring yoki filtrni oʻzgartiring.", "ru": "Попробуйте другое название или смените фильтр."},
    "working_summary": {"uz": "{n}/{total} ishlamoqda", "ru": "Работает: {n} из {total}"},
    "onboard_1_title": {"uz": 'Holatni belgilang', "ru": "Отмечайте статус"},
    "onboard_1_body": {"uz": "Zapravkada boʻlsangiz, bosib holatni koʻrsating — boshqalarga yordam bering.", "ru": "Если вы на заправке, отметьте статус — это поможет другим водителям."},
    "onboard_2_title": {"uz": 'Sevimlilarga qoʻshing', "ru": "Добавляйте в избранное"},
    "onboard_2_body": {"uz": 'Tez-tez boradigan zapravkangizni ☆ belgisi bilan saqlang.', "ru": "Сохраните свою заправку значком ☆, чтобы быстро её находить."},
    "onboard_3_title": {"uz": "Yoqilgʻi boʻyicha filtrlang", "ru": "Фильтруйте по топливу"},
    "onboard_3_body": {"uz": "Yuqoridagi tugmalar orqali faqat kerakli yoqilgʻi turini koʻring.", "ru": "Кнопками сверху можно показать только нужный вид топлива."},
    "onboard_next": {"uz": "Keyingisi", "ru": "Далее"},
    "onboard_done": {"uz": "Tushunarli", "ru": "Понятно"},
    "onboard_skip": {"uz": "Oʻtkazib yuborish", "ru": "Пропустить"},
    "report_issue": {"uz": 'Xatolik haqida xabar berish', "ru": "Сообщить об ошибке"},
    "report_title": {"uz": "Nima notoʻgʻri?", "ru": "Что не так?"},
    "report_placeholder": {"uz": 'Masalan: manzil notoʻgʻri, narx eskirgan...', "ru": "Например: неверный адрес, устаревшая цена…"},
    "report_send": {"uz": "Yuborish", "ru": "Отправить"},
    "report_sent": {"uz": "Rahmat! Admin xabaringizni oldi.", "ru": "Спасибо! Админ получил сообщение."},
    "report_error": {"uz": "Yuborib boʻlmadi. Keyinroq qayta urining.", "ru": "Не удалось отправить. Попробуйте позже."},
    "report_empty": {"uz": "Avval matn kiriting.", "ru": "Сначала введите текст."},
    "confirm_btn": {"uz": "Hali ham shundaymi?", "ru": "Актуально?"},
    "confirm_error": {"uz": "Saqlab boʻlmadi.", "ru": "Не удалось сохранить."},
    "favorite_add": {"uz": "Sevimlilarga qoʻshish", "ru": "Добавить в избранное"},
    "favorite_remove": {"uz": "Sevimlilardan olib tashlash", "ru": "Убрать из избранного"},
    "favorite_added_toast": {"uz": "⭐ Sevimlilarga qoʻshildi — yoqilgʻi paydo boʻlsa, xabar beramiz", "ru": "⭐ Добавлено в избранное — сообщим, когда появится топливо"},
    "favorite_removed_toast": {"uz": "☆ Sevimlilardan olib tashlandi", "ru": "☆ Убрано из избранного"},
}

STATUS_PLAIN = {
    "working": {"uz": "Ishlayapti", "ru": "Работает"},
    "closed": {"uz": "Yopiq", "ru": "Закрыта"},
    "queue": {"uz": "Navbat bor", "ru": "Очередь"},
    "low_fuel": {"uz": "Yoqilgʻi kam", "ru": "Мало топлива"},
    "no_data": {"uz": "Maʼlumot yoʻq", "ru": "Нет данных"},
}

WEATHER_CODES = {
    "clear": {"uz": "Ochiq", "ru": "Ясно"},
    "cloudy": {"uz": "Bulutli", "ru": "Облачно"},
    "fog": {"uz": "Tuman", "ru": "Туман"},
    "drizzle": {"uz": 'Mayda yomgʻir', "ru": "Морось"},
    "rain": {"uz": "Yomgʻir", "ru": "Дождь"},
    "snow": {"uz": "Qor", "ru": "Снег"},
    "storm": {"uz": "Momaqaldiroq", "ru": "Гроза"},
}


async def api_i18n(request: web.Request) -> web.Response:
    try:
        announce = await asyncio.wait_for(db.get_announcement(), 5)
        tips = await asyncio.wait_for(db.get_all_tips(), 5)
    except Exception:
        logger.warning("api_i18n: db unavailable", exc_info=True)
        announce, tips = {"uz": "", "ru": ""}, []
    return web.json_response(
        {
            "announce": announce,
            "tips": tips,
            "ui": MAP_UI_TEXTS,
            "status": STATUS_PLAIN,
            "fuel": FUEL_LABELS,
            "queue": QUEUE_LABELS,
            "weather_codes": WEATHER_CODES,
            "stale_minutes": STATUS_STALE_MINUTES,
            "mark_radius_m": MARK_RADIUS_M,
            "festive": is_festive(),
            "maptiler_key": MAPTILER_KEY,
        }
    )


# ----------------------------------------------------------------- weather

_weather_cache: dict = {"at": 0.0, "data": None}

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def weather_kind(code: int | None) -> str:
    """WMO weather code → наша группа (open-meteo.com/en/docs, «WMO Weather interpretation codes»)."""
    if code is None:
        return "cloudy"
    if code == 0 or code == 1:
        return "clear"
    if code in (2, 3):
        return "cloudy"
    if code in (45, 48):
        return "fog"
    if 51 <= code <= 57:
        return "drizzle"
    if 61 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow"
    if code >= 95:
        return "storm"
    return "cloudy"


FREEZING_CODES = {56, 57, 66, 67}


def ice_risk(days: list[dict]) -> bool:
    """Риск гололёда сегодня/завтра: морось/дождь с минусом, ледяной дождь,
    или осадки при температуре около нуля."""
    for d in days[:2]:
        tmin, code, prob = d.get("tmin"), d.get("code"), d.get("precip_prob") or 0
        if code in FREEZING_CODES:
            return True
        if tmin is not None and tmin <= 0 and (weather_kind(code) in ("rain", "drizzle", "snow") or prob >= 50):
            return True
    return False


async def fetch_weather() -> dict | None:
    params = {
        "latitude": WEATHER_LAT,
        "longitude": WEATHER_LON,
        "current": "temperature_2m,weather_code",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "Asia/Tashkent",
        "forecast_days": 5,
    }
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as session:
        async with session.get(OPEN_METEO_URL, params=params) as resp:
            resp.raise_for_status()
            raw = await resp.json()
    daily = raw["daily"]
    days = [
        {
            "date": daily["time"][i],
            "code": daily["weather_code"][i],
            "kind": weather_kind(daily["weather_code"][i]),
            "tmax": daily["temperature_2m_max"][i],
            "tmin": daily["temperature_2m_min"][i],
            "precip_prob": (daily.get("precipitation_probability_max") or [None] * 7)[i],
        }
        for i in range(len(daily["time"]))
    ]
    current = raw.get("current") or {}
    return {
        "current": {
            "temp": current.get("temperature_2m"),
            "code": current.get("weather_code"),
            "kind": weather_kind(current.get("weather_code")),
        },
        "days": days,
        "ice": ice_risk(days),
        "fetched_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


MET_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
# Условия MET Norway: User-Agent с названием приложения и контактом (сайт).
MET_USER_AGENT = "AngrenZapravka/1.0 https://angrenzapravka.onrender.com"
_KIND_RANK = ["clear", "cloudy", "fog", "drizzle", "rain", "snow", "storm"]


def met_symbol_code(symbol: str | None) -> int | None:
    """Символ MET Norway (clearsky_day, lightrainshowers_night…) → близкий WMO-код."""
    if not symbol:
        return None
    s = symbol.split("_")[0]
    if "thunder" in s:
        return 95
    if "snow" in s:
        return 85 if "showers" in s else (71 if s.startswith("light") else 75 if s.startswith("heavy") else 73)
    if "rain" in s or "sleet" in s:
        if "showers" in s:
            return 80 if s.startswith("light") else 82 if s.startswith("heavy") else 81
        return 61 if s.startswith("light") else 65 if s.startswith("heavy") else 63
    return {"clearsky": 0, "fair": 1, "partlycloudy": 2, "cloudy": 3, "fog": 45}.get(s, 3)


async def fetch_weather_met() -> dict:
    params = {"lat": f"{WEATHER_LAT:.4f}", "lon": f"{WEATHER_LON:.4f}"}
    headers = {"User-Agent": MET_USER_AGENT}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10), headers=headers) as session:
        async with session.get(MET_URL, params=params) as resp:
            resp.raise_for_status()
            raw = await resp.json(content_type=None)
    series = raw["properties"]["timeseries"]
    by_day: dict[str, dict] = {}
    for item in series:
        t = datetime.datetime.fromisoformat(item["time"].replace("Z", "+00:00")).astimezone(TASHKENT_TZ)
        data = item["data"]
        temp = data["instant"]["details"].get("air_temperature")
        nxt = data.get("next_1_hours") or data.get("next_6_hours") or {}
        code = met_symbol_code((nxt.get("summary") or {}).get("symbol_code"))
        d = by_day.setdefault(t.date().isoformat(), {"temps": [], "code": None})
        if temp is not None:
            d["temps"].append(temp)
        if code is not None and 6 <= t.hour <= 21:
            if d["code"] is None or _KIND_RANK.index(weather_kind(code)) > _KIND_RANK.index(weather_kind(d["code"])):
                d["code"] = code
    days = [
        {"date": k, "code": v["code"], "kind": weather_kind(v["code"]),
         "tmax": max(v["temps"]), "tmin": min(v["temps"]), "precip_prob": None}
        for k, v in sorted(by_day.items()) if v["temps"]
    ][:5]
    first = series[0]["data"]
    nxt = first.get("next_1_hours") or first.get("next_6_hours") or {}
    cur_code = met_symbol_code((nxt.get("summary") or {}).get("symbol_code"))
    return {
        "current": {"temp": first["instant"]["details"].get("air_temperature"), "code": cur_code,
                    "kind": weather_kind(cur_code)},
        "days": days,
        "ice": ice_risk(days),
        "fetched_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


WEATHER_SOURCES = (
    ("Open-Meteo.com", "https://open-meteo.com/", fetch_weather),
    ("MET Norway", "https://www.met.no/", fetch_weather_met),
)


async def api_weather(request: web.Request) -> web.Response:
    now = time.monotonic()
    fresh = _weather_cache["data"] is not None and now - _weather_cache["at"] <= WEATHER_CACHE_MINUTES * 60
    if not fresh and now >= _weather_cache.get("next_try", 0.0):
        for name, url, fetch in WEATHER_SOURCES:
            try:
                data = await fetch()
                _weather_cache.update(data={**data, "source": {"name": name, "url": url}}, at=now, next_try=0.0)
                break
            except Exception as e:  # noqa: BLE001
                logger.warning("weather fetch failed (%s): %s: %s", name, type(e).__name__, e)
        else:
            # Не долбим источники при сбое: следующая попытка через 5 минут.
            _weather_cache["next_try"] = now + 5 * 60
    if _weather_cache["data"] is None:
        return web.json_response({"ok": False}, status=503)
    return web.json_response({"ok": True, **_weather_cache["data"]})


# ------------------------------------------------------------ me / mark


async def _read_json(request: web.Request) -> dict:
    try:
        body = await request.json()
        return body if isinstance(body, dict) else {}
    except Exception:
        return {}


async def api_me(request: web.Request) -> web.Response:
    body = await _read_json(request)
    user = validate_init_data(str(body.get("initData", "")))
    if not user:
        return web.json_response({"ok": False}, status=401)
    try:
        lang = await db.get_or_create_user_language(user["id"])
    except Exception:
        lang = "ru" if str(user.get("language_code", "")).startswith("ru") else "uz"
    return web.json_response({"ok": True, "lang": lang})


def _plain(text: str) -> str:
    for tag in ("<b>", "</b>", "<i>", "</i>", "<code>", "</code>"):
        text = text.replace(tag, "")
    return text


async def api_mark(request: web.Request) -> web.Response:
    body = await _read_json(request)
    user = validate_init_data(str(body.get("initData", "")))
    if not user:
        return web.json_response({"ok": False, "error": "auth"}, status=401)
    try:
        station_id = int(body.get("station_id"))
    except (TypeError, ValueError):
        return web.json_response({"ok": False, "error": "bad_request"}, status=400)
    status = body.get("status")
    if status not in STATUSES:
        return web.json_response({"ok": False, "error": "bad_request"}, status=400)

    try:
        lang = await db.get_or_create_user_language(user["id"])
        station = await db.get_station(station_id)
        if not station or not station.is_approved:
            return web.json_response({"ok": False, "outcome": "not_found",
                                      "message": _plain(TEXTS["station_not_found"][lang])})
        near, dist_m = False, None
        try:
            lat, lng = float(body["lat"]), float(body["lng"])
            dist_m = int(haversine_km(lat, lng, station.latitude, station.longitude) * 1000)
            near = dist_m <= MARK_RADIUS_M
        except (KeyError, TypeError, ValueError):
            pass
        result = await submit_mark(request.app["bot"], user["id"], station_id, status,
                                   near=near, distance_m=dist_m, source="map")
    except Exception:
        logger.exception("api_mark failed")
        await alerts.notify_admins(request.app.get("bot"), "alert_webapp_down",
                                   key="webapp_mark", endpoint="/api/mark")
        return web.json_response({"ok": False, "error": "server"}, status=503)

    messages = {
        "saved": "mark_saved", "confirmed": "mark_confirmed", "corrected": "mark_corrected",
        "duplicate": "mark_duplicate", "rate_limited": "mark_rate_limited", "protected": "mark_protected",
        "not_found": "station_not_found", "banned": "mark_banned",
    }
    if result.accepted:
        text = {"uz": "✅ Saqlandi, rahmat!", "ru": "✅ Сохранено, спасибо!"}[lang]
        if result.outcome == "confirmed":
            text = {"uz": "✅ Rahmat, tasdiqladingiz!", "ru": "✅ Спасибо, Вы подтвердили статус!"}[lang]
    else:
        text = _plain(TEXTS[messages[result.outcome]][lang].format(n=result.protect_minutes))
    return web.json_response({"ok": result.accepted, "outcome": result.outcome, "near": near, "message": text})


# ------------------------------------------------------------------ report

_report_last: dict[int, float] = {}
REPORT_COOLDOWN_SEC = 60
REPORT_MAX_LEN = 500


async def api_report(request: web.Request) -> web.Response:
    body = await _read_json(request)
    user = validate_init_data(str(body.get("initData", "")))
    if not user:
        return web.json_response({"ok": False, "error": "auth"}, status=401)
    try:
        station_id = int(body.get("station_id"))
    except (TypeError, ValueError):
        return web.json_response({"ok": False, "error": "bad_request"}, status=400)
    text = str(body.get("text", "")).strip()[:REPORT_MAX_LEN]
    if not text:
        return web.json_response({"ok": False, "error": "empty"}, status=400)

    now = time.monotonic()
    if now - _report_last.get(user["id"], -REPORT_COOLDOWN_SEC) < REPORT_COOLDOWN_SEC:
        return web.json_response({"ok": False, "error": "rate_limited"}, status=429)

    try:
        station = await db.get_station(station_id)
    except Exception:
        logger.exception("api_report: db lookup failed")
        await alerts.notify_admins(request.app.get("bot"), "alert_webapp_down",
                                   key="webapp_report", endpoint="/api/report")
        return web.json_response({"ok": False, "error": "server"}, status=503)
    if not station:
        return web.json_response({"ok": False, "error": "not_found"}, status=404)

    _report_last[user["id"]] = now
    bot = request.app["bot"]
    if bot is not None and ADMIN_IDS:
        who = user.get("username") and f"@{user['username']}" or user.get("first_name", "")
        message = (
            f"🚩 Xabar / Жалоба — {station.name} (#{station.id})\n"
            f"{who} ({user['id']}):\n{text}"
        )
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_message(admin_id, message)
            except Exception:
                logger.warning("could not deliver report to admin %s", admin_id, exc_info=True)
    return web.json_response({"ok": True})


# ----------------------------------------------------------------- favorites


async def api_favorites(request: web.Request) -> web.Response:
    body = await _read_json(request)
    user = validate_init_data(str(body.get("initData", "")))
    if not user:
        return web.json_response({"ok": False}, status=401)
    try:
        ids = await db.get_user_favorite_ids(user["id"])
    except Exception:
        logger.exception("api_favorites failed")
        return web.json_response({"ok": False, "error": "server"}, status=503)
    return web.json_response({"ok": True, "ids": sorted(ids)})


async def api_favorite_toggle(request: web.Request) -> web.Response:
    body = await _read_json(request)
    user = validate_init_data(str(body.get("initData", "")))
    if not user:
        return web.json_response({"ok": False}, status=401)
    try:
        station_id = int(body.get("station_id"))
    except (TypeError, ValueError):
        return web.json_response({"ok": False, "error": "bad_request"}, status=400)
    try:
        favorite = await db.toggle_favorite(user["id"], station_id)
    except Exception:
        logger.exception("api_favorite_toggle failed")
        return web.json_response({"ok": False, "error": "server"}, status=503)
    return web.json_response({"ok": True, "station_id": station_id, "favorite": favorite})


# -------------------------------------------------------------------- page


def _asset_version() -> str:
    mtimes = [(STATIC_DIR / name).stat().st_mtime for name in ("map.js", "style.css")]
    return str(int(max(mtimes)))


async def map_page(request: web.Request) -> web.Response:
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    version = _asset_version()
    html = html.replace('/static/style.css"', f'/static/style.css?v={version}"')
    html = html.replace('/static/map.js"', f'/static/map.js?v={version}"')
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-cache"})


async def health(request: web.Request) -> web.Response:
    return web.Response(text="ok")


async def health_details(request: web.Request) -> web.Response:
    """/health: база отвечает? давно ли были сообщения от Telegram?
    503 — если база не отвечает (для внешнего мониторинга)."""
    try:
        db_ok = await asyncio.wait_for(db.ping(), 10)
    except asyncio.TimeoutError:
        db_ok = False
    now = time.time()
    last = alerts.health["last_update"]
    body = {
        "db": "ok" if db_ok else "down",
        "uptime_min": int((now - alerts.health["started"]) / 60),
        "last_update_min_ago": None if last is None else int((now - last) / 60),
        "stations_cache": _stations_cache["payload"] is not None,
    }
    return web.json_response(body, status=200 if db_ok else 503, headers={"Cache-Control": "no-store"})


def build_web_app(bot=None) -> web.Application:
    app = web.Application(client_max_size=64 * 1024)
    app["bot"] = bot
    app.router.add_get("/", health)
    app.router.add_get("/health", health_details)
    app.router.add_get("/map", map_page)
    app.router.add_get("/api/stations", api_stations)
    app.router.add_get("/api/i18n", api_i18n)
    app.router.add_get("/api/weather", api_weather)
    app.router.add_post("/api/me", api_me)
    app.router.add_post("/api/mark", api_mark)
    app.router.add_post("/api/report", api_report)
    app.router.add_post("/api/favorites", api_favorites)
    app.router.add_post("/api/favorite_toggle", api_favorite_toggle)
    app.router.add_static("/static/", path=STATIC_DIR, name="static")
    return app
