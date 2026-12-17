"""
✅ Holat belgilash (Ф1, Ф2).

Путь водителя: «✅ Holat belgilash» → «📍 Joylashuvni yuborish» → статус.
Статус сохраняется СРАЗУ. Очередь и цена — по желанию, после.
Нет геолокации — выбор из списка (отметка помечается «не на месте»).
"""

import re
from html import escape as esc

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.cards import station_card, station_title, status_block
from bot.config import (
    FUEL_GROUPS,
    FUEL_TYPES,
    MARK_RADIUS_M,
    NEAREST_MAX_KM,
    PRICE_MAX,
    PRICE_MIN,
    STATUSES,
)
from bot.database import (
    get_all_stations,
    get_station,
    get_user_favorite_ids,
    set_station_price,
    set_station_queue,
)
from bot.handlers.status import parse_int
from bot.i18n import (
    FUEL_LABELS,
    QUEUE_LABELS,
    TITLE_THRESHOLDS,
    format_distance,
    format_price,
    get_title,
    is_button,
    price_unit,
    t,
)
from bot.keyboards import (
    benzin_grade_keyboard,
    fuel_group_keyboard,
    location_request_keyboard,
    main_menu,
    mark_result_keyboard,
    place_status_keyboard,
    places_pick_keyboard,
    price_back_keyboard,
    queue_keyboard,
    single_status_keyboard,
    stations_list_keyboard,
)
from bot.marks import after_price_change, after_queue_change, near_check, near_payload, run_background, submit_mark
from bot.places import place_of, places_by_distance

router = Router()

QUEUE_VALUES = ("no", "small", "big")
PRICE_EXAMPLE = "10 000"


class MarkForm(StatesGroup):
    waiting_location = State()
    waiting_price = State()


# ------------------------------------------------------------- шаг 1


@router.message(F.text.func(lambda text: is_button("update", text)))
async def start_mark(message: Message, state: FSMContext, lang: str) -> None:
    await state.set_state(MarkForm.waiting_location)
    await message.answer(t("mark_ask_location", lang), reply_markup=location_request_keyboard(lang, with_list=True))


@router.message(MarkForm.waiting_location, F.text.func(lambda text: is_button("cancel", text)))
async def cancel_mark(message: Message, state: FSMContext, lang: str) -> None:
    await state.set_state(None)
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang))


@router.message(MarkForm.waiting_location, F.text.func(lambda text: is_button("choose_from_list", text)))
async def list_mode(message: Message, state: FSMContext, lang: str) -> None:
    await state.set_state(None)
    await message.answer(t("mark_list_mode", lang), reply_markup=main_menu(lang))
    await message.answer(t("status_choose_fuel", lang), reply_markup=fuel_group_keyboard("mk", lang))


# ------------------------------------------------- шаг 2: геолокация


@router.message(MarkForm.waiting_location, F.location)
async def got_location(message: Message, state: FSMContext, lang: str) -> None:
    await state.set_state(None)
    lat, lng = message.location.latitude, message.location.longitude
    stations = await get_all_stations()
    places = places_by_distance(stations, lat, lng)
    if not places:
        await message.answer(t("status_empty", lang), reply_markup=main_menu(lang))
        return
    await state.update_data(near=near_payload([(s.id, km) for p, km in places[:15] for s in p.stations]))

    near = [(p, km) for p, km in places if km * 1000 <= MARK_RADIUS_M]
    if len(near) == 1:
        place, km = near[0]
        await message.answer(
            t("mark_found_one", lang, name=esc(place.name), dist=format_distance(km, lang)),
            reply_markup=main_menu(lang),
        )
        await message.answer(_status_prompt(place.stations, lang, near=True),
                             reply_markup=place_status_keyboard(place.stations, lang, back=None))
        return
    if len(near) > 1:
        await message.answer(t("mark_found_many", lang), reply_markup=main_menu(lang))
        items = [(p.first_id, f"⛽ {p.name} · {format_distance(km, lang)}") for p, km in near[:8]]
        await message.answer(t("mark_list_station", lang), reply_markup=places_pick_keyboard(items, lang, back=None))
        return

    place, km = places[0]
    if km > NEAREST_MAX_KM:
        await message.answer(t("nearest_far", lang, dist=format_distance(km, lang)), reply_markup=main_menu(lang))
        return
    await message.answer(
        t("mark_none_near", lang, radius=MARK_RADIUS_M, name=esc(place.name), dist=format_distance(km, lang)),
        reply_markup=main_menu(lang),
    )
    await message.answer(t("status_choose_fuel", lang), reply_markup=fuel_group_keyboard("mk", lang))


@router.message(MarkForm.waiting_location)
async def waiting_location_other(message: Message, lang: str) -> None:
    await message.answer(t("mark_waiting_location", lang), reply_markup=location_request_keyboard(lang, with_list=True))


def _status_prompt(stations, lang: str, near: bool) -> str:
    name = esc(stations[0].name)
    key = "mark_choose_status" if len(stations) == 1 else "mark_choose_status_multi"
    text = t(key, lang, name=name)
    if not near:
        text += t("mark_remote_note", lang)
    return text


@router.callback_query(F.data.startswith("mkpl:"))
async def pick_place(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    station_id = parse_int(callback.data.split(":")[1])
    place = place_of(await get_all_stations(), station_id) if station_id else None
    if not place:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return
    near, _ = near_check(await state.get_data(), place.first_id)
    await callback.message.edit_text(_status_prompt(place.stations, lang, near),
                                     reply_markup=place_status_keyboard(place.stations, lang, back=None))
    await callback.answer()


@router.callback_query(F.data.startswith("mkst:"))
async def pick_single(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    station_id = parse_int(callback.data.split(":")[1])
    station = await get_station(station_id) if station_id else None
    if not station or not station.is_approved:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return
    near, _ = near_check(await state.get_data(), station.id)
    text = station_title(station, lang) + "\n" + status_block(station, lang) + "\n\n" + _status_prompt([station], lang, near)
    await callback.message.edit_text(text, reply_markup=single_status_keyboard(station, lang, back=f"card:{station.id}"),
                                     disable_web_page_preview=True)
    await callback.answer()


# ---------------------------------------- выбор из списка (без геолокации)


@router.callback_query(F.data == "mklist")
@router.callback_query(F.data == "grpback:mk")
async def list_groups(callback: CallbackQuery, lang: str) -> None:
    await callback.message.edit_text(t("status_choose_fuel", lang), reply_markup=fuel_group_keyboard("mk", lang))
    await callback.answer()


@router.callback_query(F.data.startswith("grp:mk:"))
async def list_pick_group(callback: CallbackQuery, lang: str) -> None:
    group = callback.data.split(":")[2]
    if group not in FUEL_GROUPS:
        await callback.answer()
        return
    if group == "benzin":
        await callback.message.edit_text(t("choose_benzin_grade", lang), reply_markup=benzin_grade_keyboard("mk", lang))
        await callback.answer()
        return
    await _list_stations(callback, lang, group)


@router.callback_query(F.data.startswith("fuel:mk:"))
async def list_pick_grade(callback: CallbackQuery, lang: str) -> None:
    await _list_stations(callback, lang, callback.data.split(":")[2])


async def _list_stations(callback: CallbackQuery, lang: str, fuel_type: str) -> None:
    if fuel_type not in FUEL_TYPES:
        await callback.answer()
        return
    stations = [s for s in await get_all_stations() if s.fuel_type == fuel_type]
    back = "grp:mk:benzin" if fuel_type in ("ai92", "ai95") else "grpback:mk"
    await callback.message.edit_text(
        t("status_choose_station", lang, fuel=FUEL_LABELS[fuel_type][lang]),
        reply_markup=stations_list_keyboard(stations, "mkst", back, lang),
    )
    await callback.answer()


# ---------------------------------------------- шаг 3: сохранить статус


def _result_text(outcome: str, station, lang: str, marks_count: int) -> str:
    key = {"confirmed": "mark_confirmed", "corrected": "mark_corrected"}.get(outcome, "mark_saved")
    text = t(key, lang, name=esc(station.name), fuel=FUEL_LABELS[station.fuel_type][lang],
             status=status_block(station, lang))
    if outcome in ("saved", "confirmed") and marks_count in TITLE_THRESHOLDS:
        text += t("title_line", lang, title=get_title(marks_count, lang), count=marks_count)
    return text + t("mark_extra_hint", lang)


async def _result_markup(station, user_id: int, lang: str):
    fav_ids = await get_user_favorite_ids(user_id)
    place = place_of(await get_all_stations(), station.id)
    others = [s for s in place.stations if s.id != station.id] if place else []
    return mark_result_keyboard(station, lang, station.id in fav_ids, others)


@router.callback_query(F.data.startswith("mk:"))
async def set_status(callback: CallbackQuery, state: FSMContext, lang: str, bot: Bot) -> None:
    parts = callback.data.split(":")
    station_id = parse_int(parts[1]) if len(parts) == 3 else None
    status = parts[2] if len(parts) == 3 else ""
    if not station_id or status not in STATUSES:
        await callback.answer(t("old_button", lang), show_alert=True)
        return
    near, dist = near_check(await state.get_data(), station_id)
    result = await submit_mark(bot, callback.from_user.id, station_id, status, near=near, distance_m=dist, source="bot")

    if result.outcome == "not_found":
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return
    if result.outcome == "duplicate":
        await callback.answer(t("mark_duplicate", lang), show_alert=True)
        return
    if result.outcome in ("rate_limited", "banned"):
        await callback.answer(t("mark_" + result.outcome, lang), show_alert=True)
        return
    if result.outcome == "protected":
        await callback.message.edit_text(t("mark_protected", lang, n=result.protect_minutes))
        await callback.answer()
        return

    station = await get_station(station_id)
    await callback.message.edit_text(
        _result_text(result.outcome, station, lang, result.marks_count),
        reply_markup=await _result_markup(station, callback.from_user.id, lang),
        disable_web_page_preview=True,
    )
    await callback.answer("✅")


@router.callback_query(F.data.startswith("mkres:"))
async def show_result_again(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    if await state.get_state() == MarkForm.waiting_price.state:
        await state.set_state(None)
    station_id = parse_int(callback.data.split(":")[1])
    station = await get_station(station_id) if station_id else None
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return
    await callback.message.edit_text(
        station_card(station, lang),
        reply_markup=await _result_markup(station, callback.from_user.id, lang),
        disable_web_page_preview=True,
    )
    await callback.answer()


# ---------------------------------------------------- очередь (по желанию)


@router.callback_query(F.data.startswith("mkq:"))
async def ask_queue(callback: CallbackQuery, lang: str) -> None:
    station_id = parse_int(callback.data.split(":")[1])
    if not station_id:
        await callback.answer()
        return
    await callback.message.edit_text(t("ask_queue_size", lang), reply_markup=queue_keyboard(station_id, lang))
    await callback.answer()


@router.callback_query(F.data.startswith("q:"))
async def save_queue(callback: CallbackQuery, lang: str, bot: Bot) -> None:
    parts = callback.data.split(":")
    station_id = parse_int(parts[1]) if len(parts) == 3 else None
    value = parts[2] if len(parts) == 3 else ""
    if not station_id or value not in QUEUE_VALUES:
        await callback.answer(t("old_button", lang), show_alert=True)
        return
    ok, old = await set_station_queue(station_id, callback.from_user.id, value)
    if not ok:
        await callback.answer(t("extra_expired", lang), show_alert=True)
        return
    station = await get_station(station_id)
    run_background(after_queue_change(bot, station, old, value, callback.from_user.id))
    await callback.message.edit_text(
        station_card(station, lang),
        reply_markup=await _result_markup(station, callback.from_user.id, lang),
        disable_web_page_preview=True,
    )
    await callback.answer(t("queue_saved", lang, queue=QUEUE_LABELS[value][lang]).replace("<b>", "").replace("</b>", ""))


# ------------------------------------------------------- цена (по желанию)


def parse_price(text: str) -> float | None:
    """«10 700», «10.700», «10,700», «10700 soʻm» → 10700. Вне PRICE_MIN..MAX → None."""
    raw = re.sub(r"[^\d.,\s]", "", text or "").strip()
    raw = re.sub(r"\s+", "", raw)
    if not raw:
        return None
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", raw):
        value = float(re.sub(r"[.,]", "", raw))
    elif re.fullmatch(r"\d+([.,]\d{1,2})?", raw):
        value = float(raw.replace(",", "."))
    else:
        return None
    if not (PRICE_MIN <= value <= PRICE_MAX):
        return None
    return value


@router.callback_query(F.data.startswith("mkp:"))
async def ask_price(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    station_id = parse_int(callback.data.split(":")[1])
    station = await get_station(station_id) if station_id else None
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return
    await state.set_state(MarkForm.waiting_price)
    await state.update_data(price_station=station.id)
    await callback.message.edit_text(
        t("ask_price", lang, unit=price_unit(station.fuel_type, lang), example=PRICE_EXAMPLE),
        reply_markup=price_back_keyboard(station.id, lang),
    )
    await callback.answer()


@router.message(MarkForm.waiting_price, F.text)
async def got_price(message: Message, state: FSMContext, lang: str, bot: Bot) -> None:
    data = await state.get_data()
    station_id = data.get("price_station")
    price = parse_price(message.text)
    if price is None:
        await message.answer(
            t("price_invalid", lang, min=format_price(PRICE_MIN), max=format_price(PRICE_MAX), example=PRICE_EXAMPLE),
            reply_markup=price_back_keyboard(station_id, lang) if station_id else None,
        )
        return
    await state.set_state(None)
    ok, old = await set_station_price(station_id, message.from_user.id, price) if station_id else (False, None)
    if not ok:
        await message.answer(t("extra_expired", lang), reply_markup=main_menu(lang))
        return
    station = await get_station(station_id)
    run_background(after_price_change(bot, station, old, price, message.from_user.id))
    await message.answer(
        t("price_saved", lang, price=format_price(price), unit=price_unit(station.fuel_type, lang))
        + "\n\n" + station_card(station, lang),
        reply_markup=await _result_markup(station, message.from_user.id, lang),
        disable_web_page_preview=True,
    )


@router.message(MarkForm.waiting_price)
async def price_other(message: Message, lang: str) -> None:
    await message.answer(t("price_waiting_hint", lang))
