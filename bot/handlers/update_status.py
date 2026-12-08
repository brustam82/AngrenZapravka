from html import escape as esc

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.database import (
    get_all_stations,
    get_station,
    get_user_marks_count,
    update_station_status,
)
from bot.geo import haversine_km
from bot.i18n import STATUS_LABELS, get_title, is_button, step, t
from bot.keyboards import location_request_keyboard, main_menu, stations_list_keyboard, status_choice_keyboard

router = Router()


class UpdateStatusForm(StatesGroup):
    choosing = State()


@router.message(F.text.func(lambda text: is_button("update", text)))
async def choose_station(message: Message, state: FSMContext, lang: str) -> None:
    stations = await get_all_stations()
    if not stations:
        await message.answer(t("status_empty", lang), reply_markup=main_menu(lang))
        return

    await state.clear()
    await state.set_state(UpdateStatusForm.choosing)
    await message.answer(
        t("choose_station_for_update", lang, step=step(1, 2, lang)),
        reply_markup=stations_list_keyboard(stations, lang),
    )
    await message.answer(
        t("send_location_prompt", lang), reply_markup=location_request_keyboard(lang)
    )


@router.message(UpdateStatusForm.choosing, F.text.func(lambda text: is_button("cancel", text)))
async def cancel_update(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang))


@router.message(UpdateStatusForm.choosing, F.location)
async def nearest_for_update(message: Message, state: FSMContext, lang: str) -> None:
    stations = await get_all_stations()
    if not stations:
        await state.clear()
        await message.answer(t("status_empty", lang), reply_markup=main_menu(lang))
        return

    user_lat, user_lon = message.location.latitude, message.location.longitude
    nearest = min(
        stations, key=lambda s: haversine_km(user_lat, user_lon, s.latitude, s.longitude)
    )

    await state.clear()
    await message.answer(
        t("nearest_station_found", lang, name=esc(nearest.name)), reply_markup=main_menu(lang)
    )
    await message.answer(
        t("choose_status_for_station", lang, step=step(2, 2, lang), name=esc(nearest.name)),
        reply_markup=status_choice_keyboard(nearest.id, lang),
    )


@router.callback_query(F.data == "noop")
async def noop(callback: CallbackQuery) -> None:
    await callback.answer()


@router.callback_query(F.data.startswith("select_station:"))
async def choose_status(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    station_id = int(callback.data.split(":")[1])
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    await state.clear()
    await callback.message.edit_text(
        t("choose_status_for_station", lang, step=step(2, 2, lang), name=esc(station.name)),
        reply_markup=status_choice_keyboard(station_id, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("set_status:"))
async def set_status(callback: CallbackQuery, lang: str) -> None:
    _, station_id_str, status_key = callback.data.split(":")
    station_id = int(station_id_str)
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    user_id = callback.from_user.id
    previous_views = await update_station_status(station_id, status_key, user_id)
    marks_count = await get_user_marks_count(user_id)

    status_label = STATUS_LABELS[status_key][lang]
    text = t("status_updated", lang, name=esc(station.name), status=status_label)

    if previous_views > 0:
        text += t("feedback_views", lang, n=previous_views)

    title = get_title(marks_count, lang)
    if title:
        text += t("title_line", lang, title=title, count=marks_count)

    await callback.message.edit_text(text)
    await callback.answer()
