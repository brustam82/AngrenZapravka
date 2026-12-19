from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from bot.config import FUEL_GROUP_MEMBERS, FUEL_GROUPS, FUEL_TYPES, MAP_URL, STATUSES
from bot.database import Station
from bot.geo import maps_route_link
from bot.i18n import (
    FUEL_GROUP_LABELS,
    FUEL_LABELS,
    LANG_NAMES,
    QUEUE_LABELS,
    STATUS_BUTTON_STYLE,
    STATUS_LABELS,
    btn,
    other_lang,
    status_dot,
)

# Включается в main.py, если у бота включён inline-режим (BotFather
# /setinline) — тогда «Поделиться» открывает выбор чата сразу с карточкой.
INLINE_SHARE = {"enabled": False}


def ib(text: str, data: str | None = None, *, url: str | None = None, style: str | None = None,
       web_app: str | None = None, switch: str | None = None) -> InlineKeyboardButton:
    kwargs = {"text": text}
    if url:
        kwargs["url"] = url
    elif web_app:
        kwargs["web_app"] = WebAppInfo(url=web_app)
    elif switch is not None:
        kwargs["switch_inline_query"] = switch
    else:
        kwargs["callback_data"] = data or "noop"
    if style:
        kwargs["style"] = style
    return InlineKeyboardButton(**kwargs)


def kb(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[r for r in rows if r])


def back_row(data: str, lang: str) -> list[InlineKeyboardButton]:
    return [ib(btn("back", lang), data)]


# ------------------------------------------------------------ reply меню


def main_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=btn("status", lang)), KeyboardButton(text=btn("nearest", lang))],
            [KeyboardButton(text=btn("update", lang), style="success"), KeyboardButton(text=btn("map", lang))],
            [KeyboardButton(text=btn("add", lang)), KeyboardButton(text=btn("more", lang))],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def location_request_keyboard(lang: str, with_list: bool = False) -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text=btn("send_location", lang), request_location=True, style="primary")]]
    if with_list:
        rows.append([KeyboardButton(text=btn("choose_from_list", lang))])
    rows.append([KeyboardButton(text=btn("cancel", lang))])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True, one_time_keyboard=False)


# ------------------------------------------------------------------ общее


def language_keyboard() -> InlineKeyboardMarkup:
    return kb([[ib(LANG_NAMES["uz"], "lang:uz"), ib(LANG_NAMES["ru"], "lang:ru")]])


def more_menu(lang: str) -> InlineKeyboardMarkup:
    dest = other_lang(lang)
    return kb(
        [
            [ib(btn("favorites", lang), "more:favorites"), ib(btn("profile", lang), "more:profile")],
            [ib(btn("notifications", lang), "more:notifications")],
            [ib(btn("how", lang), "more:how"), ib(LANG_NAMES[dest], f"lang:{dest}")],
        ]
    )


def map_open_keyboard(lang: str) -> InlineKeyboardMarkup:
    return kb(
        [
            [ib(btn("open_map", lang), web_app=f"{MAP_URL}?lang={lang}", style="primary")],
            [ib(btn("open_map_browser", lang), url=f"{MAP_URL}?lang={lang}")],
        ]
    )


def fuel_group_keyboard(ctx: str, lang: str, back: str | None = None) -> InlineKeyboardMarkup:
    rows = [[ib(FUEL_GROUP_LABELS[g][lang], f"grp:{ctx}:{g}") for g in FUEL_GROUPS]]
    if back:
        rows.append(back_row(back, lang))
    return kb(rows)


def benzin_grade_keyboard(ctx: str, lang: str) -> InlineKeyboardMarkup:
    return kb(
        [
            [ib(f"⛽ {FUEL_LABELS[f][lang]}", f"fuel:{ctx}:{f}") for f in FUEL_GROUP_MEMBERS["benzin"]],
            back_row(f"grpback:{ctx}", lang),
        ]
    )


def stations_list_keyboard(stations: list[Station], prefix: str, back: str, lang: str) -> InlineKeyboardMarkup:
    rows = [[ib(f"{status_dot(s.status, s.is_stale())} {s.name}", f"{prefix}:{s.id}")] for s in stations]
    rows.append(back_row(back, lang))
    return kb(rows)


def station_card_keyboard(station: Station, lang: str, is_fav: bool, back: str | None) -> InlineKeyboardMarkup:
    share = (
        ib(btn("share", lang), switch=f"#{station.id}")
        if INLINE_SHARE["enabled"]
        else ib(btn("share", lang), f"share:{station.id}")
    )
    rows = [
        [ib(btn("mark_here", lang), f"mkst:{station.id}", style="success")],
        [ib(btn("route", lang), url=maps_route_link(station.latitude, station.longitude)), share],
        # «☆ Sevimlilarga qoʻshish» длинная — отдельный ряд, чтобы не обрезалась на телефоне.
        [ib(btn("fav_remove" if is_fav else "fav_add", lang), f"fav:{station.id}")],
    ]
    if back:
        rows.append(back_row(back, lang))
    return kb(rows)


# ------------------------------------------------------------ отметка


def _status_buttons(station_id: int, lang: str) -> list[list[InlineKeyboardButton]]:
    def b(key: str) -> InlineKeyboardButton:
        return ib(STATUS_LABELS[key][lang], f"mk:{station_id}:{key}", style=STATUS_BUTTON_STYLE.get(key))

    return [[b(STATUSES[i]), b(STATUSES[i + 1])] for i in range(0, len(STATUSES), 2)]


def place_status_keyboard(stations: list[Station], lang: str, back: str | None) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if len(stations) == 1:
        rows.extend(_status_buttons(stations[0].id, lang))
    else:
        for s in stations:
            rows.append([ib(f"— ⛽ {FUEL_LABELS[s.fuel_type][lang]} —", "noop")])
            rows.extend(_status_buttons(s.id, lang))
    if back:
        rows.append(back_row(back, lang))
    return kb(rows)


def places_pick_keyboard(items: list[tuple[int, str]], lang: str, back: str | None) -> InlineKeyboardMarkup:
    """items: [(id первой строки места, подпись)]."""
    rows = [[ib(label, f"mkpl:{sid}")] for sid, label in items]
    if back:
        rows.append(back_row(back, lang))
    return kb(rows)


def mark_result_keyboard(
    station: Station, lang: str, is_fav: bool, others: list[Station] | None = None
) -> InlineKeyboardMarkup:
    share = (
        ib(btn("share", lang), switch=f"#{station.id}")
        if INLINE_SHARE["enabled"]
        else ib(btn("share", lang), f"share:{station.id}")
    )
    rows = [
        [ib(btn("add_queue", lang), f"mkq:{station.id}"), ib(btn("add_price", lang), f"mkp:{station.id}")],
        [ib(btn("fav_remove" if is_fav else "fav_add", lang), f"fav:{station.id}")],
        [share],
    ]
    for other in others or []:
        rows.append([ib(btn("mark_other", lang).format(fuel=FUEL_LABELS[other.fuel_type][lang]),
                        f"mkst:{other.id}", style="success")])
    return kb(rows)


def single_status_keyboard(station: Station, lang: str, back: str | None) -> InlineKeyboardMarkup:
    return place_status_keyboard([station], lang, back)


def queue_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    def b(key: str) -> InlineKeyboardButton:
        return ib(QUEUE_LABELS[key][lang], f"q:{station_id}:{key}")

    return kb([[b("no"), b("small"), b("big")], back_row(f"mkres:{station_id}", lang)])


def price_back_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    return kb([back_row(f"mkres:{station_id}", lang)])


def nearby_mark_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    return kb([[ib(btn("mark_here", lang), f"mkpl:{station_id}", style="success")]])


def mark_list_offer_keyboard(lang: str) -> InlineKeyboardMarkup:
    return kb([[ib(btn("choose_from_list", lang), "mklist")]])


# ------------------------------------------------ избранное, уведомления


def favorites_menu_keyboard(lang: str) -> InlineKeyboardMarkup:
    return kb([[ib(btn("fav_edit", lang), "favedit")], back_row("more:back", lang)])


def favorites_toggle_keyboard(stations: list[Station], fav_ids: set[int], lang: str) -> InlineKeyboardMarkup:
    rows = []
    for fuel_key in FUEL_TYPES:
        group = [s for s in stations if s.fuel_type == fuel_key]
        if not group:
            continue
        rows.append([ib(f"— ⛽ {FUEL_LABELS[fuel_key][lang]} —", "noop")])
        for s in group:
            mark = "⭐" if s.id in fav_ids else "☆"
            rows.append([ib(f"{mark} {s.name}", f"favl:{s.id}")])
    rows.append(back_row("more:favorites", lang))
    return kb(rows)


def notifications_settings_keyboard(settings: dict[str, bool], fuel_subs: set[str], lang: str) -> InlineKeyboardMarkup:
    rows = []
    for field, label_key in (
        ("notify_available", "notify_label_available"),
        ("notify_closed", "notify_label_closed"),
        ("notify_queue", "notify_label_queue"),
        ("notify_price", "notify_label_price"),
    ):
        mark = "✅" if settings.get(field) else "⬜"
        rows.append([ib(f"{mark} ⭐ {btn(label_key, lang)}", f"nf:{field}")])
    fuel_row = []
    for f in FUEL_TYPES:
        mark = "✅" if f in fuel_subs else "⬜"
        fuel_row.append(ib(f"{mark} {FUEL_LABELS[f][lang]}", f"nfu:{f}"))
    rows.append(fuel_row[:2])
    rows.append(fuel_row[2:])
    rows.append(back_row("more:back", lang))
    return kb(rows)


def notification_open_keyboard(station: Station, lang: str) -> InlineKeyboardMarkup:
    return kb(
        [[ib(btn("route", lang), url=maps_route_link(station.latitude, station.longitude)),
          ib(btn("open_map", lang), web_app=f"{MAP_URL}?lang={lang}&station={station.id}")]]
    )


def more_back_keyboard(lang: str) -> InlineKeyboardMarkup:
    return kb([back_row("more:back", lang)])


# ------------------------------------------------------- добавление


def yes_no_keyboard(prefix: str, lang: str, back: str | None = None) -> InlineKeyboardMarkup:
    rows = [[ib(btn("yes", lang), f"{prefix}:yes"), ib(btn("no", lang), f"{prefix}:no")]]
    if back:
        rows.append(back_row(back, lang))
    return kb(rows)


# ------------------------------------------------------------- админ


def admin_stations_keyboard(stations: list[Station], lang: str, prefix: str) -> InlineKeyboardMarkup:
    rows = []
    for fuel_key in FUEL_TYPES:
        group = [s for s in stations if s.fuel_type == fuel_key]
        if not group:
            continue
        rows.append([ib(f"— ⛽ {FUEL_LABELS[fuel_key][lang]} —", "noop")])
        for s in group:
            rows.append([ib(s.name, f"{prefix}:{s.id}")])
    rows.append([ib(btn("cancel_inline", lang), "adm_cancel")])
    return kb(rows)


def admin_pending_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    return kb(
        [[ib(btn("pending_approve", lang), f"pending_ok:{station_id}", style="success"),
          ib(btn("pending_reject", lang), f"pending_no:{station_id}", style="danger")]]
    )


def admin_field_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    return kb(
        [
            [ib(btn("edit_name", lang), f"admin_field:name:{station_id}"),
             ib(btn("edit_address", lang), f"admin_field:address:{station_id}")],
            [ib(btn("edit_fuel", lang), f"admin_field:fuel:{station_id}"),
             ib(btn("edit_location", lang), f"admin_field:location:{station_id}")],
            [ib(btn("edit_delete", lang), f"admin_delete_pick:{station_id}", style="danger")],
            [ib(btn("cancel_inline", lang), "adm_cancel")],
        ]
    )


def admin_fuel_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    buttons = [ib(FUEL_LABELS[f][lang], f"admin_set_fuel:{station_id}:{f}") for f in FUEL_TYPES]
    return kb([buttons[:2], buttons[2:], back_row(f"admin_edit_pick:{station_id}", lang)])


def admin_delete_confirm_keyboard(station_id: int, lang: str) -> InlineKeyboardMarkup:
    return kb(
        [
            [ib(btn("confirm_delete", lang), f"admin_delete_confirm:{station_id}", style="danger")],
            [ib(btn("cancel_inline", lang), "adm_cancel")],
        ]
    )


def admin_cancel_keyboard(lang: str) -> InlineKeyboardMarkup:
    return kb([[ib(btn("cancel_inline", lang), "adm_cancel")]])
