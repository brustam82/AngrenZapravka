from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from bot.config import FUEL_TYPES, STATUSES
from bot.database import Station
from bot.i18n import FUEL_LABELS, STATUS_LABELS, btn


def main_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=btn("status", lang))],
            [KeyboardButton(text=btn("nearest", lang))],
            [KeyboardButton(text=btn("update", lang))],
            [KeyboardButton(text=btn("add", lang))],
            [KeyboardButton(text=btn("how", lang))],
            [KeyboardButton(text=btn("lang", lang))],
        ],
        resize_keyboard=True,
    )


def location_request_keyboard(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=btn("send_location", lang), request_location=True)],
            [KeyboardButton(text=btn("cancel", lang))],
        ],
        resize_keyboard=True,
    )


def stations_list_keyboard(stations: list[Station], lang: str) -> InlineKeyboardMarkup:
    rows = []
    for fuel_key in FUEL_TYPES:
        group = [s for s in stations if s.fuel_type == fuel_key]
        if not group:
            continue
        rows.append(
            [InlineKeyboardButton(text=f"— {FUEL_LABELS[fuel_key][lang]} —", callback_data="noop")]
        )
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


def status_choice_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=STATUS_LABELS[key][lang], callback_data=f"set_status:{station_id}:{key}"
            )
        ]
        for key in STATUSES
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def fuel_type_keyboard(prefix: str, lang: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=FUEL_LABELS[key][lang], callback_data=f"{prefix}:{key}")]
        for key in FUEL_TYPES
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def route_button(lat: float, lng: float, lang: str) -> InlineKeyboardMarkup:
    from bot.geo import maps_route_link

    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=btn("route", lang), url=maps_route_link(lat, lng))]]
    )
