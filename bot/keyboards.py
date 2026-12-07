from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from bot.config import FUEL_TYPES, STATUSES
from bot.database import Station


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📍 Статус заправок")],
            [KeyboardButton(text="✅ Обновить статус")],
            [KeyboardButton(text="➕ Добавить заправку")],
            [KeyboardButton(text="ℹ️ Как это работает")],
        ],
        resize_keyboard=True,
    )


def stations_list_keyboard(stations: list[Station]) -> InlineKeyboardMarkup:
    rows = []
    for fuel_key, fuel_label in FUEL_TYPES.items():
        group = [s for s in stations if s.fuel_type == fuel_key]
        if not group:
            continue
        rows.append([InlineKeyboardButton(text=f"— {fuel_label} —", callback_data="noop")])
        for station in group:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=station.name,
                        callback_data=f"select_station:{station.id}",
                    )
                ]
            )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def status_choice_keyboard(station_id: int) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=label, callback_data=f"set_status:{station_id}:{key}")]
        for key, label in STATUSES.items()
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def fuel_type_keyboard(prefix: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=label, callback_data=f"{prefix}:{key}")]
        for key, label in FUEL_TYPES.items()
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def skip_address_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Пропустить", callback_data="skip_address")]]
    )
