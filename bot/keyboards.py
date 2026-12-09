from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from bot.config import FUEL_TYPES, STATUSES
from bot.database import Station
from bot.i18n import FUEL_LABELS, LANG_NAMES, QUEUE_LABELS, STATUS_LABELS, btn, other_lang


def main_menu(lang: str) -> ReplyKeyboardMarkup:
    # Карта — главный визуальный козырь (вид "как у Яндекс/Glovo"), поэтому
    # вынесена на верхний уровень, а не спрятана в "Ещё". Остальное
    # второстепенное (язык, помощь, профиль, избранное) — глубже, чтобы не
    # превращать меню в простыню кнопок.
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=btn("status", lang)), KeyboardButton(text=btn("nearest", lang))],
            [KeyboardButton(text=btn("update", lang)), KeyboardButton(text=btn("add", lang))],
            [KeyboardButton(text=btn("map", lang)), KeyboardButton(text=btn("more", lang))],
        ],
        resize_keyboard=True,
    )


def more_menu(lang: str) -> InlineKeyboardMarkup:
    dest_lang = other_lang(lang)
    # Два ряда по смыслу: "моё" (избранное, вклад) выше, "мета" (справка,
    # язык) ниже — не больше 2 кнопок в ряду.
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=btn("favorites", lang), callback_data="more:favorites"),
                InlineKeyboardButton(text=btn("profile", lang), callback_data="more:profile"),
            ],
            [
                InlineKeyboardButton(text=btn("how", lang), callback_data="more:how"),
                InlineKeyboardButton(text=LANG_NAMES[dest_lang], callback_data="more:lang"),
            ],
        ]
    )


def map_open_keyboard(lang: str) -> InlineKeyboardMarkup:
    from aiogram.types import WebAppInfo

    from bot.config import MAP_URL

    # Оба варианта открытия карты равнозначны — один ряд, primary (внутри
    # Telegram) слева.
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=btn("map_open_telegram", lang), web_app=WebAppInfo(url=MAP_URL)
                ),
                InlineKeyboardButton(text=btn("map_open_browser", lang), url=MAP_URL),
            ],
        ]
    )


def location_request_keyboard(lang: str) -> ReplyKeyboardMarkup:
    # Не объединяем в один ряд: основная reply-кнопка (геолокация) полноразмерная
    # и первая, отмена — отдельным, визуально менее важным рядом ниже.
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
    # STATUSES = (working, closed, queue, low_fuel) — пары по 2 в ряду:
    # "крайности" (работает/закрыта) сверху, "нюансы" (очередь/мало топлива)
    # снизу.
    def _button(key: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(
            text=STATUS_LABELS[key][lang], callback_data=f"set_status:{station_id}:{key}"
        )

    rows = [list(map(_button, STATUSES[i : i + 2])) for i in range(0, len(STATUSES), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def fuel_type_keyboard(prefix: str, lang: str) -> InlineKeyboardMarkup:
    def _button(key: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(text=FUEL_LABELS[key][lang], callback_data=f"{prefix}:{key}")

    rows = [list(map(_button, FUEL_TYPES[i : i + 2])) for i in range(0, len(FUEL_TYPES), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def station_actions_keyboard(station: Station, lang: str, is_fav: bool) -> InlineKeyboardMarkup:
    from bot.geo import maps_route_link

    fav_label = btn("fav_remove", lang) if is_fav else btn("fav_add", lang)
    # Ряд 1 — основные действия на карточке (избранное, маршрут). Ряд 2 —
    # второстепенные (поделиться, спор) — не больше 2 кнопок в ряду.
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=fav_label, callback_data=f"fav_toggle:{station.id}"),
                InlineKeyboardButton(
                    text=btn("route", lang),
                    url=maps_route_link(station.latitude, station.longitude),
                ),
            ],
            [
                InlineKeyboardButton(text=btn("share", lang), callback_data=f"share:{station.id}"),
                InlineKeyboardButton(
                    text=btn("dispute", lang), callback_data=f"dispute:{station.id}"
                ),
            ],
        ]
    )


def favorites_toggle_keyboard(
    stations: list[Station], fav_ids: set[int], lang: str
) -> InlineKeyboardMarkup:
    rows = []
    for fuel_key in FUEL_TYPES:
        group = [s for s in stations if s.fuel_type == fuel_key]
        if not group:
            continue
        rows.append(
            [InlineKeyboardButton(text=f"— {FUEL_LABELS[fuel_key][lang]} —", callback_data="noop")]
        )
        for station in group:
            prefix = "⭐" if station.id in fav_ids else "☆"
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"{prefix} {station.name}",
                        callback_data=f"fav_toggle_list:{station.id}",
                    )
                ]
            )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def queue_size_keyboard(station_id: int, status_key: str, lang: str) -> InlineKeyboardMarkup:
    # "Нет"/"маленькая" — обычные, равнозначные варианты, в одном ряду.
    # "Большая" (проблемный случай) и "пропустить" (отдельное по смыслу
    # действие) — каждая на своём ряду, чтобы не путать их с обычным выбором.
    def _button(key: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(
            text=QUEUE_LABELS[key][lang],
            callback_data=f"queue_pick:{station_id}:{status_key}:{key}",
        )

    rows = [
        [_button("no"), _button("small")],
        [_button("big")],
        [
            InlineKeyboardButton(
                text=btn("skip", lang), callback_data=f"queue_pick:{station_id}:{status_key}:skip"
            )
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def price_skip_keyboard(station_id: int, status_key: str, queue_size: str, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=btn("skip", lang),
                    callback_data=f"price_skip:{station_id}:{status_key}:{queue_size}",
                )
            ]
        ]
    )


def share_suggest_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=btn("share", lang), callback_data=f"share:{station_id}")]
        ]
    )


def admin_stations_keyboard(stations: list[Station], lang: str, prefix: str) -> InlineKeyboardMarkup:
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
                        callback_data=f"{prefix}:{station.id}",
                    )
                ]
            )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_field_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    # Обычные поля правки — парами по 2 в ряду. Удаление — разрушительное
    # действие, намеренно на отдельном ряду, не рядом с обычной правкой.
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=btn("edit_name", lang), callback_data=f"admin_field:name:{station_id}"),
                InlineKeyboardButton(text=btn("edit_address", lang), callback_data=f"admin_field:address:{station_id}"),
            ],
            [
                InlineKeyboardButton(text=btn("edit_fuel", lang), callback_data=f"admin_field:fuel:{station_id}"),
                InlineKeyboardButton(text=btn("edit_location", lang), callback_data=f"admin_field:location:{station_id}"),
            ],
            [InlineKeyboardButton(text=btn("edit_delete", lang), callback_data=f"admin_delete_pick:{station_id}")],
        ]
    )


def admin_fuel_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=FUEL_LABELS[key][lang], callback_data=f"admin_set_fuel:{station_id}:{key}"
            )
        ]
        for key in FUEL_TYPES
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_delete_confirm_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    # Намеренно не в один ряд: разрушительное подтверждение не должно стоять
    # рядом с отменой, чтобы случайный тап не попал не туда.
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=btn("confirm_delete", lang), callback_data=f"admin_delete_confirm:{station_id}")],
            [InlineKeyboardButton(text=btn("cancel", lang), callback_data="admin_delete_cancel")],
        ]
    )
