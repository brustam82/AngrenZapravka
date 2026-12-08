from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot.database import get_all_stations, get_station, get_user_favorite_ids, toggle_favorite
from bot.handlers.status import build_share_text, format_station_line
from bot.i18n import t
from bot.keyboards import favorites_toggle_keyboard, station_actions_keyboard

router = Router()


@router.callback_query(F.data == "more:favorites")
async def show_favorites_menu(callback: CallbackQuery, lang: str) -> None:
    user_id = callback.from_user.id
    stations = await get_all_stations()
    fav_ids = await get_user_favorite_ids(user_id)

    await callback.message.edit_text(
        t("favorites_toggle_title", lang),
        reply_markup=favorites_toggle_keyboard(stations, fav_ids, lang),
    )
    await callback.answer()

    favorites = [s for s in stations if s.id in fav_ids]
    if not favorites:
        await callback.message.answer(t("favorites_empty", lang))
        return

    await callback.message.answer(t("favorites_list_header", lang))
    for station in favorites:
        text = format_station_line(station, lang)
        await callback.message.answer(
            text, reply_markup=station_actions_keyboard(station, lang, is_fav=True)
        )


@router.callback_query(F.data.startswith("fav_toggle_list:"))
async def toggle_from_list(callback: CallbackQuery, lang: str) -> None:
    station_id = int(callback.data.split(":")[1])
    user_id = callback.from_user.id
    now_fav = await toggle_favorite(user_id, station_id)

    stations = await get_all_stations()
    fav_ids = await get_user_favorite_ids(user_id)
    await callback.message.edit_reply_markup(
        reply_markup=favorites_toggle_keyboard(stations, fav_ids, lang)
    )
    await callback.answer(t("favorite_added", lang) if now_fav else t("favorite_removed", lang))


@router.callback_query(F.data.startswith("fav_toggle:"))
async def toggle_from_card(callback: CallbackQuery, lang: str) -> None:
    station_id = int(callback.data.split(":")[1])
    user_id = callback.from_user.id
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    now_fav = await toggle_favorite(user_id, station_id)
    await callback.message.edit_reply_markup(
        reply_markup=station_actions_keyboard(station, lang, is_fav=now_fav)
    )
    await callback.answer(t("favorite_added", lang) if now_fav else t("favorite_removed", lang))


@router.callback_query(F.data.startswith("share:"))
async def share_station(callback: CallbackQuery, lang: str) -> None:
    station_id = int(callback.data.split(":")[1])
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    await callback.message.answer(build_share_text(station, lang))
    await callback.answer(t("share_ready", lang))
