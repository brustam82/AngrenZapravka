from html import escape as esc

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.database import add_station
from bot.geo import is_short_map_link, parse_location_input
from bot.i18n import FUEL_LABELS, is_button, step, t
from bot.keyboards import (
    fuel_group_keyboard,
    location_request_keyboard,
    main_menu,
    yes_no_keyboard,
)

router = Router()


class AddStationForm(StatesGroup):
    waiting_name = State()
    waiting_fuel_group = State()
    waiting_benzin_grades = State()
    waiting_location = State()


@router.message(F.text.func(lambda text: is_button("add", text)))
async def start_add_station(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await state.set_state(AddStationForm.waiting_name)
    await message.answer(t("add_ask_name", lang, step=step(1, 3, lang)), reply_markup=main_menu(lang))


@router.message(AddStationForm.waiting_name)
async def got_name(message: Message, state: FSMContext, lang: str) -> None:
    name = (message.text or "").strip()
    if not name:
        await message.answer(t("add_name_empty", lang))
        return
    await state.update_data(name=name)
    await state.set_state(AddStationForm.waiting_fuel_group)
    await message.answer(
        t("add_ask_fuel", lang, step=step(2, 3, lang)),
        reply_markup=fuel_group_keyboard("new_group", lang),
    )


@router.callback_query(AddStationForm.waiting_fuel_group, F.data.startswith("new_group:"))
async def got_fuel_group(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    group = callback.data.split(":")[1]
    if group != "benzin":
        await state.update_data(fuel_types=[group])
        await _ask_location(callback, state, lang, fuel_label=FUEL_LABELS[group][lang])
        return

    # Бензин — отдельная заправка может продавать АИ-92, АИ-95 или оба сразу,
    # поэтому вместо одного выбора спрашиваем про каждую марку отдельно и
    # потом создаём по одной строке в stations на каждый "да" (см.
    # _save_new_station) — без новой таблицы/миграции данных.
    await state.update_data(fuel_types=[])
    await state.set_state(AddStationForm.waiting_benzin_grades)
    await callback.message.edit_text(
        t("add_ask_ai92", lang), reply_markup=yes_no_keyboard("new_ai92", lang)
    )
    await callback.answer()


@router.callback_query(AddStationForm.waiting_benzin_grades, F.data.startswith("new_ai92:"))
async def got_ai92(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    value = callback.data.split(":")[1]
    fuel_types = []
    if value == "yes":
        fuel_types.append("ai92")
    await state.update_data(fuel_types=fuel_types)
    await callback.message.edit_text(
        t("add_ask_ai95", lang), reply_markup=yes_no_keyboard("new_ai95", lang)
    )
    await callback.answer()


@router.callback_query(AddStationForm.waiting_benzin_grades, F.data.startswith("new_ai95:"))
async def got_ai95(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    value = callback.data.split(":")[1]
    data = await state.get_data()
    fuel_types = list(data.get("fuel_types", []))
    if value == "yes":
        fuel_types.append("ai95")

    if not fuel_types:
        # На оба вопроса ответили "нет" — без хотя бы одной марки бензина
        # станцию создавать нечего, переспрашиваем с начала пары.
        await state.update_data(fuel_types=[])
        await callback.message.edit_text(
            t("add_benzin_need_one", lang) + "\n\n" + t("add_ask_ai92", lang),
            reply_markup=yes_no_keyboard("new_ai92", lang),
        )
        await callback.answer()
        return

    await state.update_data(fuel_types=fuel_types)
    fuel_label = " / ".join(FUEL_LABELS[f][lang] for f in fuel_types)
    await _ask_location(callback, state, lang, fuel_label=fuel_label)


async def _ask_location(
    callback: CallbackQuery, state: FSMContext, lang: str, fuel_label: str
) -> None:
    await state.set_state(AddStationForm.waiting_location)
    await callback.message.edit_text(
        t("add_ask_location", lang, step=step(3, 3, lang), fuel=fuel_label)
    )
    await callback.message.answer(
        t("send_location_prompt", lang), reply_markup=location_request_keyboard(lang)
    )
    await callback.answer()


@router.message(AddStationForm.waiting_location, F.text.func(lambda text: is_button("cancel", text)))
async def cancel_add(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang))


async def _save_new_station(message: Message, state: FSMContext, lang: str, lat: float, lng: float) -> None:
    data = await state.get_data()
    name = data["name"]
    fuel_types = data["fuel_types"]
    # Один и тот же адрес/координаты — по строке в stations на каждую марку
    # (так уже устроена вся остальная модель: одна строка = одно топливо на
    # одном месте, см. bot/config.py). Каждая новая заявка уходит на
    # модерацию (is_approved=0 внутри add_station) — на карту попадает
    # только после одобрения админом через /pending, защита от мусорных/
    # вредных точек без проверки (см. аудит).
    for fuel_type in fuel_types:
        await add_station(name, fuel_type, None, lat, lng, submitted_by=message.from_user.id)
    await state.clear()
    fuel_label = " / ".join(FUEL_LABELS[f][lang] for f in fuel_types)
    await message.answer(
        t("add_pending", lang, name=esc(name), fuel=fuel_label),
        reply_markup=main_menu(lang),
    )


@router.message(AddStationForm.waiting_location, F.location)
async def got_location(message: Message, state: FSMContext, lang: str) -> None:
    await _save_new_station(
        message, state, lang, message.location.latitude, message.location.longitude
    )


@router.message(AddStationForm.waiting_location, F.text)
async def got_location_text(message: Message, state: FSMContext, lang: str) -> None:
    text = message.text or ""
    coords = parse_location_input(text)
    if not coords:
        if is_short_map_link(text):
            await message.answer(t("location_short_link", lang))
        else:
            await message.answer(t("add_location_parse_failed", lang))
        return
    lat, lng = coords
    await _save_new_station(message, state, lang, lat, lng)


@router.message(AddStationForm.waiting_location)
async def need_location(message: Message, lang: str) -> None:
    await message.answer(t("add_need_location", lang))
