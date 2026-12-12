"""
Веб-слой: HTTP API + статическая страница с картой заправок.

Работает в том же aiohttp-приложении, что и health-check для Render (один
открытый порт, см. main.py) — путь "/" остаётся простым "ok" для пингера
(UptimeRobot и т.п.), карта и API висят на отдельных путях.

Страница "/map" — одна и та же что для Telegram Mini App (кнопка с
web_app в боте), что и для обычного браузера: Telegram WebApp SDK
подключается безусловно и просто ничего не делает вне Telegram.
"""

from __future__ import annotations

import datetime
import pathlib

from aiohttp import web

from bot.config import FESTIVE_MODE, MAPTILER_KEY, STATUS_STALE_MINUTES
from bot.database import get_all_news, get_all_stations, get_all_tips, get_announcement
from bot.i18n import (
    CONFIRMED_BADGE,
    FUEL_LABELS,
    LANG_NAMES,
    QUEUE_LABELS,
    STATUS_LABELS,
    STATUS_NO_DATA,
    TEXTS,
)

STATIC_DIR = pathlib.Path(__file__).parent / "webapp_static"


def _station_to_json(station) -> dict:
    minutes_ago = None
    if station.status_updated_at:
        updated = datetime.datetime.fromisoformat(station.status_updated_at)
        minutes_ago = int((datetime.datetime.utcnow() - updated).total_seconds() // 60)

    return {
        "id": station.id,
        "name": station.name,
        "fuel_type": station.fuel_type,
        "address": station.address,
        "lat": station.latitude,
        "lng": station.longitude,
        "status": station.status,
        "is_stale": station.is_stale(),
        "is_confirmed": station.is_confirmed(),
        "queue_size": station.queue_size,
        "price": station.price,
        "minutes_ago": minutes_ago,
    }


async def api_stations(request: web.Request) -> web.Response:
    stations = await get_all_stations()
    return web.json_response([_station_to_json(s) for s in stations])


# Тексты, которые нужны странице с картой и не являются отдельным ключом
# в TEXTS (легенда, заголовки) — специально сведены сюда, а не продублированы
# в JS, чтобы оставался один источник правды для переводов (см. докстринг
# i18n.py про "тот же словарь можно будет отдавать напрямую в веб-интерфейс").
MAP_UI_TEXTS = {
    "map_title": {"uz": "Angren zapravkalari — xarita", "ru": "Заправки Ангрена — карта"},
    "map_loading": {"uz": "Yuklanmoqda...", "ru": "Загрузка..."},
    "map_empty": {"uz": "Zapravkalar topilmadi.", "ru": "Заправки не найдены."},
    "map_updated_label": {"uz": "Yangilangan:", "ru": "Обновлено:"},
    "map_queue_label": {"uz": "Navbat:", "ru": "Очередь:"},
    "map_price_label": {"uz": "Narxi:", "ru": "Цена:"},
    "map_price_unit": {"uz": "so'm/litr", "ru": "сум/л"},
    "map_address_link": {"uz": "Yo'nalish", "ru": "Маршрут"},
    "map_legend_title": {"uz": "Holat:", "ru": "Статус:"},
    "map_filter_all": {"uz": "Barchasi", "ru": "Все"},
    "map_confirmed_label": {"uz": "Tasdiqlangan", "ru": "Подтверждено"},
    "map_brand_slogan": {
        "uz": "Yoqilg'i doim qo'l ostida",
        "ru": "Топливо — всегда под рукой",
    },
    "map_locate_me": {"uz": "Mening joylashuvim", "ru": "Моё местоположение"},
    "map_locate_denied": {
        "uz": "Joylashuvga ruxsat berilmadi",
        "ru": "Нет доступа к геолокации",
    },
    "map_retry": {"uz": "Qayta urinish", "ru": "Повторить"},
}

# Mini App — единственное место, где эмодзи из bot/i18n.py (обязательные для
# Telegram-карточек, см. ограничения Bot API) заменены на SVG-иконки Lucide
# (map.js). Поэтому здесь продублированы "чистые" версии тех же подписей без
# эмодзи-префикса — сам bot/i18n.py и тексты в боте не трогаются.
STATUS_PLAIN_LABELS = {
    "working": {"uz": "Ishlayapti", "ru": "Работает"},
    "closed": {"uz": "Yopiq", "ru": "Закрыта"},
    "queue": {"uz": "Navbat bor", "ru": "Очередь"},
    "low_fuel": {"uz": "Yoqilg'i kam", "ru": "Мало топлива"},
}

STATUS_PLAIN_NO_DATA = {"uz": "Ma'lumot yo'q", "ru": "Нет данных"}

QUEUE_PLAIN_LABELS = {
    "no": {"uz": "Navbat yo'q", "ru": "Очереди нет"},
    "small": {"uz": "Navbat kichik", "ru": "Очередь маленькая"},
    "big": {"uz": "Navbat katta", "ru": "Очередь большая"},
}

FUEL_PLAIN_LABELS = {
    "metan": {"uz": "Metan", "ru": "Метан"},
    "propan": {"uz": "Propan", "ru": "Пропан"},
    "ai92": {"uz": "AI-92", "ru": "АИ-92"},
    "ai95": {"uz": "AI-95", "ru": "АИ-95"},
    # Общая категория фильтра на карте — ai92/ai95 в неё группируются на
    # фронтенде (см. map.js groupStations()), сама метка не завязана на
    # структуру данных и поэтому не относится к "backend для марок бензина".
    "benzin": {"uz": "Benzin", "ru": "Бензин"},
}

LANG_PLAIN_NAMES = {"uz": "O'zbekcha", "ru": "Русский"}


async def api_i18n(request: web.Request) -> web.Response:
    announce = await get_announcement()
    tips = await get_all_tips()
    news = await get_all_news()
    return web.json_response(
        {
            "announce": announce,
            "tips": tips,
            "news": news,
            "fuel_labels": FUEL_LABELS,
            "status_labels": STATUS_LABELS,
            "status_no_data": STATUS_NO_DATA,
            "queue_labels": QUEUE_LABELS,
            "confirmed_badge": CONFIRMED_BADGE,
            "lang_names": LANG_NAMES,
            "updated_just_now": TEXTS["updated_just_now"],
            "updated_minutes_ago": TEXTS["updated_minutes_ago"],
            "updated_hours_ago": TEXTS["updated_hours_ago"],
            "map_ui": MAP_UI_TEXTS,
            "status_plain": STATUS_PLAIN_LABELS,
            "status_plain_no_data": STATUS_PLAIN_NO_DATA,
            "queue_plain": QUEUE_PLAIN_LABELS,
            "fuel_plain": FUEL_PLAIN_LABELS,
            "lang_plain_names": LANG_PLAIN_NAMES,
            "stale_minutes": STATUS_STALE_MINUTES,
            "festive": FESTIVE_MODE,
            "maptiler_key": MAPTILER_KEY,
        }
    )


def _asset_version() -> str:
    # Telegram WebView кэширует /static/* агрессивно (сильнее обычного
    # браузера) и без явного "?v=" не подхватывает новый map.js/style.css
    # после деплоя, пока юзер не почистит кэш руками — версия на mtime
    # этих двух файлов меняет query-строку автоматически при любом деплое,
    # где они изменились, без ручного бампа номера версии.
    mtimes = (
        (STATIC_DIR / "map.js").stat().st_mtime,
        (STATIC_DIR / "style.css").stat().st_mtime,
    )
    return str(int(max(mtimes)))


async def map_page(request: web.Request) -> web.Response:
    html_path = STATIC_DIR / "index.html"
    html = html_path.read_text(encoding="utf-8")
    version = _asset_version()
    html = html.replace("/static/style.css\"", f"/static/style.css?v={version}\"")
    html = html.replace("/static/map.js\"", f"/static/map.js?v={version}\"")
    return web.Response(text=html, content_type="text/html")


def build_web_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/", lambda request: web.Response(text="ok"))
    app.router.add_get("/map", map_page)
    app.router.add_get("/api/stations", api_stations)
    app.router.add_get("/api/i18n", api_i18n)
    app.router.add_static("/static/", path=STATIC_DIR, name="static")
    return app
