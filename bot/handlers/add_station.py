from html import escape as esc

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.database import add_station
from bot.geo import is_short_map_link, parse_location_input
from bot.i18n import FUEL_LABELS, is_button, step, t
from bot.keyboards import fuel_type_keyboard, location_request_keyboard, main_menu

router = Router()


class AddStationForm(StatesGroup):
    waiting_name = State()
    waiting_fuel_type = State()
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
    await state.set_state(AddStationForm.waiting_fuel_type)
    await message.answer(
        t("add_ask_fuel", lang, step=step(2, 3, lang)),
        reply_markup=fuel_type_keyboard("new_fuel", lang),
    )


@router.callback_query(AddStationForm.waiting_fuel_type, F.data.startswith("new_fuel:"))
async def got_fuel_type(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    fuel_key = callback.data.split(":")[1]
    await state.update_data(fuel_type=fuel_key)
    await state.set_state(AddStationForm.waiting_location)
    await callback.message.edit_text(
        t("add_ask_location", lang, step=step(3, 3, lang), fuel=FUEL_LABELS[fuel_key][lang])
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
    fuel_type = data["fuel_type"]
    await add_station(name, fuel_type, None, lat, lng)
    await state.clear()
    await message.answer(
        t("add_done", lang, name=esc(name), fuel=FUEL_LABELS[fuel_type][lang]),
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
