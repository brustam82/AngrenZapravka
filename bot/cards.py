"""Тексты карточек заправки — одинаковые во всех местах бота."""

from __future__ import annotations

from html import escape as esc

from bot.database import Station
from bot.geo import maps_route_link
from bot.i18n import (
    BOT_USERNAME,
    FUEL_LABELS,
    QUEUE_LABELS,
    age_text,
    format_price,
    price_unit,
    status_label,
    t,
)


def status_block(station: Station, lang: str) -> str:
    eff = station.effective_status()
    lines = [f"<b>{status_label(eff, lang)}</b>"]
    if eff != "no_data":
        meta = [f"🕒 {age_text(station.status_age_minutes(), lang)}"]
        if station.status_near:
            meta.append(t("card_near", lang))
        if station.is_confirmed():
            meta.append(t("card_confirmed", lang))
        lines.append(" · ".join(meta))
        queue = station.queue_fresh()
        if queue:
            lines.append(t("card_queue", lang, queue=QUEUE_LABELS[queue][lang]))
    price = station.price_fresh()
    if price:
        line = t("card_price", lang, price=format_price(price), unit=price_unit(station.fuel_type, lang))
        days = station.price_age_days()
        if days is not None and days >= 1:
            line += t("card_price_age", lang, age=age_text(days * 1440, lang))
        lines.append(line)
    return "\n".join(lines)


def station_title(station: Station, lang: str) -> str:
    return f"⛽ <b>{esc(station.name)}</b> · {FUEL_LABELS[station.fuel_type][lang]}"


def station_card(station: Station, lang: str) -> str:
    parts = [station_title(station, lang), status_block(station, lang)]
    if station.address:
        link = maps_route_link(station.latitude, station.longitude)
        parts.append(f'📍 <a href="{link}">{esc(station.address)}</a>')
    if station.effective_status() == "no_data":
        parts.append("")
        parts.append(t("card_no_data_hint", lang))
    return "\n".join(parts)


def share_text(station: Station, lang: str) -> str:
    block = status_block(station, lang)
    first, _, rest = block.partition("\n")
    return t(
        "share_text",
        lang,
        name=esc(station.name),
        fuel=FUEL_LABELS[station.fuel_type][lang],
        status=first,
        extra=("\n" + rest) if rest else "",
        bot_username=BOT_USERNAME,
    )
