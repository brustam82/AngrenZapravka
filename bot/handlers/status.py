import datetime

from html import escape as esc

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.config import FUEL_TYPES
from bot.database import Station, get_all_stations, record_views
from bot.geo import maps_route_link
from bot.i18n import FUEL_LABELS, STATUS_LABELS, STATUS_NO_DATA, is_button, t
from bot.keyboards import main_menu

router = Router()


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


def format_station_line(station: Station, lang: str) -> str:
    if station.is_stale() or station.status == "unknown":
        status_label = STATUS_NO_DATA[lang]
    else:
        status_label = STATUS_LABELS.get(station.status, {}).get(lang, STATUS_NO_DATA[lang])

    line = f"⛽ <b>{esc(station.name)}</b>"
    if station.address:
        link = maps_route_link(station.latitude, station.longitude)
        line += f'\n   <a href="{link}">📍 {esc(station.address)}</a>'
    line += f"\n   {status_label}"

    age = _age_text(station, lang)
    if age and not station.is_stale():
        line += f" · 🕒 {age}"
    return line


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
        lines = [f"<b>{FUEL_LABELS[fuel_key][lang]}</b>"] + [
            format_station_line(s, lang) for s in group
        ]
        blocks.append("\n\n".join(lines))

    return "\n\n".join(blocks), shown_ids


@router.message(F.text.func(lambda text: is_button("status", text)))
async def show_status(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    text, shown_ids = await build_status_text(lang)
    await record_views(shown_ids)
    await message.answer(text, reply_markup=main_menu(lang))
