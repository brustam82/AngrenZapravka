from aiogram import Router
from aiogram.types import CallbackQuery, Message

from bot.config import STATUSES
from bot.database import get_all_stations, get_station, update_station_status
from bot.keyboards import main_menu, stations_list_keyboard, status_choice_keyboard

router = Router()


@router.message(lambda m: m.text == "✅ Обновить статус")
async def choose_station(message: Message) -> None:
    stations = await get_all_stations()
    if not stations:
        await message.answer(
            "Список заправок пуст. Добавь первую через «➕ Добавить заправку».",
            reply_markup=main_menu(),
        )
        return
    await message.answer(
        "Выбери заправку, на которой ты сейчас находишься:",
        reply_markup=stations_list_keyboard(stations),
    )


@router.callback_query(lambda c: c.data == "noop")
async def noop(callback: CallbackQuery) -> None:
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("select_station:"))
async def choose_status(callback: CallbackQuery) -> None:
    station_id = int(callback.data.split(":")[1])
    station = await get_station(station_id)
    if not station:
        await callback.answer("Заправка не найдена, возможно её удалили.", show_alert=True)
        return

    await callback.message.edit_text(
        f"Заправка: {station.name}\nВыбери текущий статус:",
        reply_markup=status_choice_keyboard(station_id),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("set_status:"))
async def set_status(callback: CallbackQuery) -> None:
    _, station_id_str, status_key = callback.data.split(":")
    station_id = int(station_id_str)
    station = await get_station(station_id)
    if not station:
        await callback.answer("Заправка не найдена, возможно её удалили.", show_alert=True)
        return

    await update_station_status(station_id, status_key, callback.from_user.id)

    status_label = STATUSES.get(status_key, status_key)
    await callback.message.edit_text(
        f"Спасибо, статус обновлён! ✅\n\n{station.name} — {status_label}"
    )
    await callback.answer()
