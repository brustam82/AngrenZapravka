"""⭐ Sevimlilar (в меню «Ещё»)."""

from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot.cards import station_title, status_block
from bot.database import get_all_stations, get_user_favorite_ids, toggle_favorite
from bot.handlers.status import parse_int
from bot.i18n import FUEL_LABELS, btn, t
from bot.keyboards import favorites_menu_keyboard, favorites_toggle_keyboard, ib, kb

router = Router()


@router.callback_query(F.data == "more:favorites")
async def show_favorites(callback: CallbackQuery, lang: str) -> None:
    stations = await get_all_stations()
    fav_ids = await get_user_favorite_ids(callback.from_user.id)
    favorites = [s for s in stations if s.id in fav_ids]
    if not favorites:
        await callback.message.edit_text(t("favorites_empty", lang), reply_markup=favorites_menu_keyboard(lang))
        await callback.answer()
        return
    blocks = [station_title(s, lang) + "\n" + status_block(s, lang) for s in favorites]
    text = t("favorites_list_header", lang) + "\n\n" + "\n\n".join(blocks)
    rows = [[ib(f"⛽ {s.name} · {FUEL_LABELS[s.fuel_type][lang]}", f"card:{s.id}")] for s in favorites[:20]]
    rows.append([ib(btn("fav_edit", lang), "favedit")])
    rows.append([ib(btn("back", lang), "more:back")])
    await callback.message.edit_text(text[:4000], reply_markup=kb(rows), disable_web_page_preview=True)
    await callback.answer()


@router.callback_query(F.data == "favedit")
async def edit_favorites(callback: CallbackQuery, lang: str) -> None:
    stations = await get_all_stations()
    fav_ids = await get_user_favorite_ids(callback.from_user.id)
    await callback.message.edit_text(
        t("favorites_toggle_title", lang), reply_markup=favorites_toggle_keyboard(stations, fav_ids, lang)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("favl:"))
async def toggle_from_list(callback: CallbackQuery, lang: str) -> None:
    station_id = parse_int(callback.data.split(":")[1])
    if not station_id:
        await callback.answer()
        return
    now_fav = await toggle_favorite(callback.from_user.id, station_id)
    stations = await get_all_stations()
    fav_ids = await get_user_favorite_ids(callback.from_user.id)
    await callback.message.edit_reply_markup(reply_markup=favorites_toggle_keyboard(stations, fav_ids, lang))
    await callback.answer(t("favorite_added" if now_fav else "favorite_removed", lang))
