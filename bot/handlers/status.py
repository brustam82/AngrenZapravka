import datetime

from html import escape as esc

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.database import (
    Station,
    get_all_stations,
    get_station,
    get_user_favorite_ids,
    record_views,
)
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
from bot.keyboards import (
    benzin_grade_keyboard,
    fuel_group_keyboard,
    main_menu,
    station_actions_keyboard,
    stations_by_fuel_keyboard,
)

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


@router.message(F.text.func(lambda text: is_button("status", text)))
async def show_status(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    stations = await get_all_stations()
    if not stations:
        await message.answer(t("status_empty", lang), reply_markup=main_menu(lang))
        return
    await message.answer(
        t("status_choose_fuel", lang),
        reply_markup=fuel_group_keyboard("status_group", lang),
    )


@router.callback_query(F.data.startswith("status_group:"))
async def status_pick_group(callback: CallbackQuery, lang: str) -> None:
    group = callback.data.split(":")[1]
    if group == "benzin":
        await callback.message.edit_text(
            t("choose_benzin_grade", lang),
            reply_markup=benzin_grade_keyboard("status_fuel", lang),
        )
        await callback.answer()
        return
    await _show_station_list(callback, lang, fuel_type=group)


@router.callback_query(F.data.startswith("status_fuel:"))
async def status_pick_grade(callback: CallbackQuery, lang: str) -> None:
    fuel_type = callback.data.split(":")[1]
    await _show_station_list(callback, lang, fuel_type=fuel_type)


async def _show_station_list(callback: CallbackQuery, lang: str, fuel_type: str) -> None:
    stations = [s for s in await get_all_stations() if s.fuel_type == fuel_type]
    if not stations:
        await callback.message.edit_text(
            t("status_empty_fuel", lang, fuel=FUEL_LABELS[fuel_type][lang])
        )
        await callback.answer()
        return
    await callback.message.edit_text(
        t("status_choose_station", lang, fuel=FUEL_LABELS[fuel_type][lang]),
        reply_markup=stations_by_fuel_keyboard(stations, fuel_type, lang, "status_pick"),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("status_pick:"))
async def status_open_card(callback: CallbackQuery, lang: str) -> None:
    station_id = int(callback.data.split(":")[1])
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    await record_views([station_id])
    fav_ids = await get_user_favorite_ids(callback.from_user.id)
    await callback.message.edit_text(
        format_station_line(station, lang),
        reply_markup=station_actions_keyboard(station, lang, station.id in fav_ids),
    )
    await callback.answer()
