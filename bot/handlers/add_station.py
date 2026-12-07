from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.config import FUEL_TYPES
from bot.database import add_station
from bot.keyboards import fuel_type_keyboard, main_menu, skip_address_keyboard

router = Router()


class AddStationForm(StatesGroup):
    waiting_name = State()
    waiting_fuel_type = State()
    waiting_address = State()


@router.message(lambda m: m.text == "➕ Добавить заправку")
async def start_add_station(message: Message, state: FSMContext) -> None:
    await state.set_state(AddStationForm.waiting_name)
    await message.answer(
        "Как называется заправка? Напиши название (например: АГЗС «Нурафшон»).",
        reply_markup=main_menu(),
    )


@router.message(AddStationForm.waiting_name)
async def got_name(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if not name:
        await message.answer("Пришли, пожалуйста, название текстом.")
        return
    await state.update_data(name=name)
    await state.set_state(AddStationForm.waiting_fuel_type)
    await message.answer(
        "Какое топливо на этой заправке?",
        reply_markup=fuel_type_keyboard(prefix="new_fuel"),
    )


@router.callback_query(AddStationForm.waiting_fuel_type, F.data.startswith("new_fuel:"))
async def got_fuel_type(callback: CallbackQuery, state: FSMContext) -> None:
    fuel_key = callback.data.split(":")[1]
    await state.update_data(fuel_type=fuel_key)
    await state.set_state(AddStationForm.waiting_address)
    await callback.message.edit_text(
        f"Топливо: {FUEL_TYPES[fuel_key]}\n\n"
        "Пришли геолокацию заправки (скрепка → Локация) или напиши адрес текстом.",
        reply_markup=skip_address_keyboard(),
    )
    await callback.answer()


async def _finish(
    state: FSMContext,
    address: str | None,
    latitude: float | None,
    longitude: float | None,
) -> str:
    data = await state.get_data()
    name = data["name"]
    fuel_type = data["fuel_type"]
    await add_station(name, fuel_type, address, latitude, longitude)
    await state.clear()
    return f"Спасибо! Заправка «{name}» ({FUEL_TYPES[fuel_type]}) добавлена в список. ✅"


@router.message(AddStationForm.waiting_address, F.location)
async def got_location(message: Message, state: FSMContext) -> None:
    text = await _finish(
        state,
        address=None,
        latitude=message.location.latitude,
        longitude=message.location.longitude,
    )
    await message.answer(text, reply_markup=main_menu())


@router.message(AddStationForm.waiting_address, F.text)
async def got_address_text(message: Message, state: FSMContext) -> None:
    text = await _finish(state, address=message.text.strip(), latitude=None, longitude=None)
    await message.answer(text, reply_markup=main_menu())


@router.callback_query(AddStationForm.waiting_address, F.data == "skip_address")
async def skip_address(callback: CallbackQuery, state: FSMContext) -> None:
    text = await _finish(state, address=None, latitude=None, longitude=None)
    await callback.message.edit_text(text)
    await callback.answer()
