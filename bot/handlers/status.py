import datetime

from aiogram import Router
from aiogram.types import Message

from bot.config import FUEL_TYPES, STATUSES, STATUS_NO_DATA
from bot.database import Station, get_all_stations
from bot.keyboards import main_menu

router = Router()


def _age_text(station: Station) -> str:
    if not station.status_updated_at:
        return ""
    updated = datetime.datetime.fromisoformat(station.status_updated_at)
    minutes = int((datetime.datetime.utcnow() - updated).total_seconds() // 60)
    if minutes < 1:
        return "обновлено только что"
    if minutes < 60:
        return f"обновлено {minutes} мин назад"
    hours = minutes // 60
    return f"обновлено {hours} ч назад"


def format_station_line(station: Station) -> str:
    if station.is_stale() or station.status == "unknown":
        status_label = STATUS_NO_DATA
    else:
        status_label = STATUSES.get(station.status, STATUS_NO_DATA)

    line = f"• {station.name}"
    if station.address:
        line += f" ({station.address})"
    line += f" — {status_label}"

    age = _age_text(station)
    if age and not station.is_stale():
        line += f" ({age})"
    return line


async def build_status_text() -> str:
    stations = await get_all_stations()
    if not stations:
        return "Список заправок пуст. Добавь первую через «➕ Добавить заправку»."

    blocks = []
    for fuel_key, fuel_label in FUEL_TYPES.items():
        group = [s for s in stations if s.fuel_type == fuel_key]
        if not group:
            continue
        lines = [fuel_label] + [format_station_line(s) for s in group]
        blocks.append("\n".join(lines))

    return "\n\n".join(blocks)


@router.message(lambda m: m.text == "📍 Статус заправок")
async def show_status(message: Message) -> None:
    text = await build_status_text()
    await message.answer(text, reply_markup=main_menu())
