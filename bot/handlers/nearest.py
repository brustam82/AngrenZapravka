"""🧭 Eng yaqini и геолокация «просто так» (Ф3)."""

from html import escape as esc

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.config import FUEL_GROUPS, FUEL_TYPES, MARK_RADIUS_M, NEAREST_MAX_KM, NEAREST_RESULTS_LIMIT
from bot.database import get_all_stations, get_user_favorite_ids, record_views
from bot.geo import maps_route_link
from bot.i18n import FUEL_LABELS, age_text, format_distance, is_button, rank_emoji, status_label, t
from bot.keyboards import (
    benzin_grade_keyboard,
    fuel_group_keyboard,
    ib,
    kb,
    location_request_keyboard,
    main_menu,
    nearby_mark_keyboard,
)
from bot.marks import near_payload
from bot.places import Place, places_by_distance

router = Router()


class NearestForm(StatesGroup):
    waiting_location = State()


def _place_lines(place: Place, km: float, i: int, lang: str) -> str:
    lines = [f"{rank_emoji(i)} <b>{esc(place.name)}</b> — {format_distance(km, lang)}"]
    for s in place.stations:
        eff = s.effective_status()
        line = f"   {FUEL_LABELS[s.fuel_type][lang]}: {status_label(eff, lang)}"
        if eff != "no_data":
            line += f" · {age_text(s.status_age_minutes(), lang)}"
        lines.append(line)
    return "\n".join(lines)


def _route_keyboard(places: list[tuple[Place, float]], lang: str):
    return kb([[ib(f"🧭 {p.name}", url=maps_route_link(p.lat, p.lng))] for p, _ in places])


@router.message(F.text.func(lambda text: is_button("nearest", text)))
async def choose_fuel(message: Message, lang: str) -> None:
    await message.answer(t("nearest_choose_fuel", lang), reply_markup=fuel_group_keyboard("nr", lang))


@router.callback_query(F.data == "grpback:nr")
async def back_groups(callback: CallbackQuery, lang: str) -> None:
    await callback.message.edit_text(t("nearest_choose_fuel", lang), reply_markup=fuel_group_keyboard("nr", lang))
    await callback.answer()


@router.callback_query(F.data.startswith("grp:nr:"))
async def pick_group(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    group = callback.data.split(":")[2]
    if group not in FUEL_GROUPS:
        await callback.answer()
        return
    if group == "benzin":
        await callback.message.edit_text(t("choose_benzin_grade", lang), reply_markup=benzin_grade_keyboard("nr", lang))
        await callback.answer()
        return
    await _ask_location(callback, state, lang, group)


@router.callback_query(F.data.startswith("fuel:nr:"))
async def pick_grade(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    fuel = callback.data.split(":")[2]
    if fuel not in FUEL_TYPES:
        await callback.answer()
        return
    await _ask_location(callback, state, lang, fuel)


async def _ask_location(callback: CallbackQuery, state: FSMContext, lang: str, fuel_type: str) -> None:
    await state.set_state(NearestForm.waiting_location)
    await state.update_data(nearest_fuel=fuel_type)
    await callback.message.edit_text(f"🧭 <b>{FUEL_LABELS[fuel_type][lang]}</b>")
    await callback.message.answer(
        t("nearest_send_location", lang, fuel=FUEL_LABELS[fuel_type][lang]),
        reply_markup=location_request_keyboard(lang),
    )
    await callback.answer()


@router.message(NearestForm.waiting_location, F.text.func(lambda text: is_button("cancel", text)))
async def cancel_nearest(message: Message, state: FSMContext, lang: str) -> None:
    await state.set_state(None)
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang))


@router.message(NearestForm.waiting_location, F.location)
async def show_nearest(message: Message, state: FSMContext, lang: str) -> None:
    data = await state.get_data()
    fuel_type = data.get("nearest_fuel")
    await state.set_state(None)
    lat, lng = message.location.latitude, message.location.longitude
    all_stations = await get_all_stations()
    await _remember_near(state, all_stations, lat, lng)

    stations = [s for s in all_stations if s.fuel_type == fuel_type]
    places = places_by_distance(stations, lat, lng)
    if not places:
        await message.answer(t("status_empty_fuel", lang, fuel=FUEL_LABELS.get(fuel_type, {}).get(lang, "")),
                             reply_markup=main_menu(lang))
        return
    if places[0][1] > NEAREST_MAX_KM:
        await message.answer(t("nearest_far", lang, dist=format_distance(places[0][1], lang)), reply_markup=main_menu(lang))
        return

    working = [(p, km) for p, km in places if km <= NEAREST_MAX_KM and p.stations[0].effective_status() == "working"]
    if working:
        top = working[:NEAREST_RESULTS_LIMIT]
        header = t("nearest_results_header", lang)
    else:
        top = [(p, km) for p, km in places if km <= NEAREST_MAX_KM][:NEAREST_RESULTS_LIMIT]
        header = t("nearest_none_working", lang)
    await record_views([s.id for p, _ in top for s in p.stations])
    body = "\n\n".join(_place_lines(p, km, i, lang) for i, (p, km) in enumerate(top, start=1))
    await message.answer(t("menu_hint", lang), reply_markup=main_menu(lang))
    await message.answer(f"{header}\n\n{body}", reply_markup=_route_keyboard(top, lang), disable_web_page_preview=True)
    await _offer_nearby_mark(message, all_stations, lat, lng, lang)


async def _remember_near(state: FSMContext, stations, lat: float, lng: float) -> None:
    places = places_by_distance(stations, lat, lng)
    await state.update_data(near=near_payload([(s.id, km) for p, km in places[:15] for s in p.stations]))


async def _offer_nearby_mark(message: Message, stations, lat: float, lng: float, lang: str) -> None:
    places = places_by_distance(stations, lat, lng)
    if places and places[0][1] * 1000 <= MARK_RADIUS_M:
        place = places[0][0]
        fav_ids = await get_user_favorite_ids(message.from_user.id)
        is_fav_stale = any(s.id in fav_ids and s.is_stale() for s in place.stations)
        key = "favorite_nearby_stale" if is_fav_stale else "location_near_offer"
        await message.answer(t(key, lang, name=esc(place.name)), reply_markup=nearby_mark_keyboard(place.first_id, lang))


@router.message(NearestForm.waiting_location)
async def nearest_waiting_other(message: Message, lang: str) -> None:
    await message.answer(t("mark_waiting_location", lang), reply_markup=location_request_keyboard(lang))


# ---------------------------------------------- Ф3: геолокация вне сценария


@router.message(StateFilter(None), F.location)
async def location_anytime(message: Message, state: FSMContext, lang: str) -> None:
    lat, lng = message.location.latitude, message.location.longitude
    stations = await get_all_stations()
    places = places_by_distance(stations, lat, lng)
    if not places:
        await message.answer(t("status_empty", lang), reply_markup=main_menu(lang))
        return
    if places[0][1] > NEAREST_MAX_KM:
        await message.answer(t("nearest_far", lang, dist=format_distance(places[0][1], lang)), reply_markup=main_menu(lang))
        return
    await _remember_near(state, stations, lat, lng)
    working = [(p, km) for p, km in places if km <= NEAREST_MAX_KM
               and any(s.effective_status() == "working" for s in p.stations)]
    top = (working or places)[:NEAREST_RESULTS_LIMIT]
    header = t("location_any_header", lang) if working else t("nearest_none_working", lang)
    body = "\n\n".join(_place_lines(p, km, i, lang) for i, (p, km) in enumerate(top, start=1))
    await message.answer(f"{header}\n\n{body}", reply_markup=_route_keyboard(top, lang), disable_web_page_preview=True)
    await _offer_nearby_mark(message, stations, lat, lng, lang)
