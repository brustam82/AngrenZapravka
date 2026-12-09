import datetime

from html import escape as esc

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.config import FUEL_TYPES
from bot.database import Station, get_all_stations, record_views
from bot.geo import maps_route_link
from bot.i18n import (
    BOT_USERNAME,
    CONFIRMED_BADGE,
    FUEL_LABELS,
    QUEUE_LABELS,
    STATUS_LABELS,
    STATUS_NO_DATA,
    is_button,
    t,
)
from bot.keyboards import main_menu

router = Router()

# Тонкий разделитель между заправками внутри одной группы топлива — визуально
# отделяет карточки друг от друга, не выглядя как отдельный блок (в отличие
# от двойного пустого отступа между группами топлива).
STATION_DIVIDER = "┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈"


def _age_text(station: Station, lang: str) -> str:
    if not station.status_updated_at:
        return ""
    updated = datetime.datetime.fromisoformat(station.status_updated_at)
    minutes = int((datetime.datetime.utcnow() - updated).total_seconds() // 60)
    if minutes < 1:
        return t("updated_just_now", lang)
    if minutes < 60:
        return t("updated_minutes_ago", lang, n=minutes)
    hours = minutes // 60
    return t("updated_hours_ago", lang, n=hours)


def _format_price(price: float) -> str:
    # Minglik ajratuvchisi — nuqta ("10.700"), probel emas: mahalliy
    # foydalanuvchilar uchun odatiy va tanish ko'rinish.
    return f"{price:,.0f}".replace(",", ".")


def _status_label(station: Station, lang: str) -> str:
    if station.is_stale() or station.status == "unknown":
        return STATUS_NO_DATA[lang]
    return STATUS_LABELS.get(station.status, {}).get(lang, STATUS_NO_DATA[lang])


def format_station_line(station: Station, lang: str) -> str:
    status_label = _status_label(station, lang)

    line = f"⛽ <b>{esc(station.name)}</b>"
    if station.address:
        link = maps_route_link(station.latitude, station.longitude)
        line += f'\n   <a href="{link}">📍 {esc(station.address)}</a>'

    status_line = f"   <b>{status_label}</b>"
    if station.is_confirmed():
        status_line += f" {CONFIRMED_BADGE[lang]}"
    age = _age_text(station, lang)
    if age and not station.is_stale():
        status_line += f" · 🕒 {age}"
    line += f"\n{status_line}"

    if station.queue_size and not station.is_stale():
        line += t("queue_line", lang, queue=QUEUE_LABELS[station.queue_size][lang])
    if station.price and not station.is_stale():
        line += t("price_line", lang, price=_format_price(station.price))

    return line


def build_share_text(station: Station, lang: str) -> str:
    status_label = _status_label(station, lang)
    queue = (
        t("queue_line", lang, queue=QUEUE_LABELS[station.queue_size][lang])
        if station.queue_size and not station.is_stale()
        else ""
    )
    price = (
        t("price_line", lang, price=_format_price(station.price))
        if station.price and not station.is_stale()
        else ""
    )
    age = _age_text(station, lang)
    age_text = f" · 🕒 {age}" if age and not station.is_stale() else ""
    return t(
        "share_text",
        lang,
        fuel=FUEL_LABELS[station.fuel_type][lang],
        name=esc(station.name),
        status=status_label,
        queue=queue,
        price=price,
        age=age_text,
        cta=t("share_cta", lang),
        bot_username=BOT_USERNAME,
    )


async def build_status_text(lang: str) -> tuple[str, list[int]]:
    stations = await get_all_stations()
    if not stations:
        return t("status_empty", lang), []

    blocks = []
    shown_ids = []
    for fuel_key in FUEL_TYPES:
        group = [s for s in stations if s.fuel_type == fuel_key]
        if not group:
            continue
        shown_ids.extend(s.id for s in group)
        header = f"▎<b>{FUEL_LABELS[fuel_key][lang]}</b>"
        station_block = f"\n{STATION_DIVIDER}\n".join(
            format_station_line(s, lang) for s in group
        )
        blocks.append(f"{header}\n\n{station_block}")

    return "\n\n\n".join(blocks), shown_ids


@router.message(F.text.func(lambda text: is_button("status", text)))
async def show_status(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    text, shown_ids = await build_status_text(lang)
    await record_views(shown_ids)
    await message.answer(text, reply_markup=main_menu(lang))
