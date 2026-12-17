"""⛽ Zapravkalar: топливо → заправка → карточка. «Назад» на каждом шаге."""

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from bot.cards import share_text, station_card
from bot.config import FUEL_GROUPS, FUEL_TYPES
from bot.database import get_all_stations, get_station, get_user_favorite_ids, record_views, toggle_favorite
from bot.i18n import FUEL_LABELS, btn, is_button, t
from bot.keyboards import (
    benzin_grade_keyboard,
    fuel_group_keyboard,
    main_menu,
    station_card_keyboard,
    stations_list_keyboard,
)

router = Router()


def parse_int(value: str) -> int | None:
    return int(value) if value.isdigit() else None


@router.message(F.text.func(lambda text: is_button("status", text)))
async def show_status(message: Message, lang: str) -> None:
    if not await get_all_stations():
        await message.answer(t("status_empty", lang), reply_markup=main_menu(lang))
        return
    await message.answer(t("status_choose_fuel", lang), reply_markup=fuel_group_keyboard("st", lang))


@router.callback_query(F.data == "grpback:st")
async def back_to_groups(callback: CallbackQuery, lang: str) -> None:
    await callback.message.edit_text(t("status_choose_fuel", lang), reply_markup=fuel_group_keyboard("st", lang))
    await callback.answer()


@router.callback_query(F.data.startswith("grp:st:"))
async def pick_group(callback: CallbackQuery, lang: str) -> None:
    group = callback.data.split(":")[2]
    if group not in FUEL_GROUPS:
        await callback.answer()
        return
    if group == "benzin":
        await callback.message.edit_text(t("choose_benzin_grade", lang), reply_markup=benzin_grade_keyboard("st", lang))
        await callback.answer()
        return
    await show_list(callback, lang, group)


@router.callback_query(F.data.startswith("fuel:st:"))
async def pick_grade(callback: CallbackQuery, lang: str) -> None:
    await show_list(callback, lang, callback.data.split(":")[2])


@router.callback_query(F.data.startswith("stl:"))
async def back_to_list(callback: CallbackQuery, lang: str) -> None:
    await show_list(callback, lang, callback.data.split(":")[1])


async def show_list(callback: CallbackQuery, lang: str, fuel_type: str) -> None:
    if fuel_type not in FUEL_TYPES:
        await callback.answer()
        return
    stations = [s for s in await get_all_stations() if s.fuel_type == fuel_type]
    back = "grp:st:benzin" if fuel_type in ("ai92", "ai95") else "grpback:st"
    fuel = FUEL_LABELS[fuel_type][lang]
    if not stations:
        await callback.message.edit_text(
            t("status_empty_fuel", lang, fuel=fuel),
            reply_markup=stations_list_keyboard([], "card", back, lang),
        )
    else:
        await callback.message.edit_text(
            t("status_choose_station", lang, fuel=fuel),
            reply_markup=stations_list_keyboard(stations, "card", back, lang),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("card:"))
async def open_card(callback: CallbackQuery, lang: str) -> None:
    station_id = parse_int(callback.data.split(":")[1])
    station = await get_station(station_id) if station_id else None
    if not station or not station.is_approved:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return
    await record_views([station.id])
    fav_ids = await get_user_favorite_ids(callback.from_user.id)
    await callback.message.edit_text(
        station_card(station, lang),
        reply_markup=station_card_keyboard(station, lang, station.id in fav_ids, back=f"stl:{station.fuel_type}"),
        disable_web_page_preview=True,
    )
    await callback.answer()


def _swap_fav_button(markup: InlineKeyboardMarkup | None, station_id: int, now_fav: bool, lang: str):
    if not markup:
        return None
    rows = []
    for row in markup.inline_keyboard:
        new_row = []
        for b in row:
            if b.callback_data == f"fav:{station_id}":
                b = b.model_copy(update={"text": btn("fav_remove" if now_fav else "fav_add", lang)})
            new_row.append(b)
        rows.append(new_row)
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(F.data.startswith("fav:"))
async def toggle_fav(callback: CallbackQuery, lang: str) -> None:
    station_id = parse_int(callback.data.split(":")[1])
    station = await get_station(station_id) if station_id else None
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return
    now_fav = await toggle_favorite(callback.from_user.id, station.id)
    markup = _swap_fav_button(callback.message.reply_markup, station.id, now_fav, lang)
    if markup:
        await callback.message.edit_reply_markup(reply_markup=markup)
    await callback.answer(t("favorite_added" if now_fav else "favorite_removed", lang))


@router.callback_query(F.data.startswith("share:"))
async def share_station(callback: CallbackQuery, lang: str) -> None:
    station_id = parse_int(callback.data.split(":")[1])
    station = await get_station(station_id) if station_id else None
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return
    await callback.message.answer(t("share_ready", lang))
    await callback.message.answer(share_text(station, lang), disable_web_page_preview=True)
    await callback.answer()
