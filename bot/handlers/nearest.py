from html import escape as esc

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.config import NEAREST_RESULTS_LIMIT
from bot.database import Station, get_all_stations, get_user_favorite_ids, record_views
from bot.geo import haversine_km, maps_route_link
from bot.i18n import FUEL_LABELS, STATUS_LABELS, STATUS_NO_DATA, is_button, rank_emoji, step, t
from bot.keyboards import (
    benzin_grade_keyboard,
    fuel_group_keyboard,
    location_request_keyboard,
    main_menu,
    station_actions_keyboard,
    status_choice_keyboard,
)

router = Router()

# "Вы рядом с избранной, а данные устарели — обновите?" — краудсорсинг-
# вовлечение (см. аудит/бриф): раз пользователь всё равно уже прислал
# геолокацию для поиска заправки, бесплатно проверяем заодно, нет ли
# рядом его избранной со старыми данными, и предлагаем обновить её прямо
# тут же (переиспользуем status_choice_keyboard — ведёт в тот же глобальный
# flow, что и обычное "Обновить статус").
FAVORITE_REMINDER_RADIUS_KM = 1.0


async def _maybe_remind_stale_favorite(message: Message, lang: str, user_lat: float, user_lon: float) -> None:
    fav_ids = await get_user_favorite_ids(message.from_user.id)
    if not fav_ids:
        return
    for station in await get_all_stations():
        if (
            station.id in fav_ids
            and station.is_stale()
            and haversine_km(user_lat, user_lon, station.latitude, station.longitude) <= FAVORITE_REMINDER_RADIUS_KM
        ):
            await message.answer(
                t("favorite_nearby_stale", lang, name=esc(station.name)),
                reply_markup=status_choice_keyboard(station.id, lang),
            )
            return


def _address_link(station: Station) -> str:
    link = maps_route_link(station.latitude, station.longitude)
    return f'<a href="{link}">{esc(station.address)}</a>'


class NearestForm(StatesGroup):
    waiting_group = State()
    waiting_location = State()


@router.message(F.text.func(lambda text: is_button("nearest", text)))
async def choose_fuel(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await state.set_state(NearestForm.waiting_group)
    await message.answer(
        t("nearest_choose_fuel", lang, step=step(1, 2, lang)),
        reply_markup=fuel_group_keyboard("nearest_group", lang),
    )


@router.callback_query(NearestForm.waiting_group, F.data.startswith("nearest_group:"))
async def pick_group(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    group = callback.data.split(":")[1]
    if group == "benzin":
        await callback.message.edit_text(
            t("choose_benzin_grade", lang),
            reply_markup=benzin_grade_keyboard("nearest_fuel", lang),
        )
        await callback.answer()
        return
    await _ask_location(callback, state, lang, group)


@router.callback_query(NearestForm.waiting_group, F.data.startswith("nearest_fuel:"))
async def pick_grade(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    fuel_type = callback.data.split(":")[1]
    await _ask_location(callback, state, lang, fuel_type)


async def _ask_location(callback: CallbackQuery, state: FSMContext, lang: str, fuel_type: str) -> None:
    await state.update_data(fuel_type=fuel_type)
    await state.set_state(NearestForm.waiting_location)
    await callback.message.edit_text(
        f"{FUEL_LABELS[fuel_type][lang]}\n\n" + t("nearest_send_location", lang, step=step(2, 2, lang))
    )
    await callback.message.answer(
        t("send_location_prompt", lang), reply_markup=location_request_keyboard(lang)
    )
    await callback.answer()


@router.message(NearestForm.waiting_location, F.text.func(lambda text: is_button("cancel", text)))
async def cancel_nearest(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang))


@router.message(NearestForm.waiting_location, F.location)
async def show_nearest(message: Message, state: FSMContext, lang: str) -> None:
    data = await state.get_data()
    fuel_type = data["fuel_type"]
    await state.clear()

    stations = [s for s in await get_all_stations() if s.fuel_type == fuel_type]
    fav_ids = await get_user_favorite_ids(message.from_user.id)
    user_lat, user_lon = message.location.latitude, message.location.longitude
    await _maybe_remind_stale_favorite(message, lang, user_lat, user_lon)

    def distance(s: Station) -> float:
        return haversine_km(user_lat, user_lon, s.latitude, s.longitude)

    working = sorted(
        (s for s in stations if s.status == "working" and not s.is_stale()), key=distance
    )

    if working:
        top = working[:NEAREST_RESULTS_LIMIT]
        await record_views([s.id for s in top])
        await message.answer(t("nearest_results_header", lang), reply_markup=main_menu(lang))
        for i, station in enumerate(top, start=1):
            address = t("nearest_item_address", lang, address=_address_link(station)) if station.address else ""
            text = t(
                "nearest_item",
                lang,
                medal=rank_emoji(i),
                name=esc(station.name),
                dist=round(distance(station), 1),
                address=address,
            )
            await message.answer(
                text, reply_markup=station_actions_keyboard(station, lang, station.id in fav_ids)
            )
        return

    if not stations:
        await message.answer(t("status_empty", lang), reply_markup=main_menu(lang))
        return

    nearest = min(stations, key=distance)
    await record_views([nearest.id])
    status_label = (
        STATUS_NO_DATA[lang]
        if nearest.is_stale() or nearest.status == "unknown"
        else STATUS_LABELS[nearest.status][lang]
    )
    await message.answer(t("nearest_none_found", lang), reply_markup=main_menu(lang))
    address = t("nearest_item_address", lang, address=_address_link(nearest)) if nearest.address else ""
    text = t(
        "nearest_item",
        lang,
        medal="📍",
        name=f"{esc(nearest.name)} — {status_label}",
        dist=round(distance(nearest), 1),
        address=address,
    )
    await message.answer(
        text, reply_markup=station_actions_keyboard(nearest, lang, nearest.id in fav_ids)
    )
