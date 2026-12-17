"""Ф9: «@angrenzapravka_bot» в любом чате — карточка заправки одним тапом.

Работает только если у бота включён inline-режим (BotFather → /setinline).
"""

import logging

from aiogram import Router
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    LinkPreviewOptions,
)

from bot.cards import share_text
from bot.database import get_all_stations
from bot.i18n import BOT_USERNAME, FUEL_LABELS, age_text, search_key, status_dot, status_label, t

router = Router()
logger = logging.getLogger(__name__)


@router.inline_query()
async def inline_stations(query: InlineQuery, lang: str) -> None:
    text = search_key(query.query).strip()
    stations = await get_all_stations()
    if text.startswith("#") and text[1:].isdigit():
        stations = [s for s in stations if s.id == int(text[1:])]
    elif text:
        stations = [
            s for s in stations
            if text in search_key(s.name) or text in search_key(FUEL_LABELS[s.fuel_type][lang])
            or text in search_key(FUEL_LABELS[s.fuel_type]["uz"])
        ]
    stations.sort(key=lambda s: (s.effective_status() == "no_data", s.fuel_type, s.name))
    open_bot = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⛽ @" + BOT_USERNAME, url=f"https://t.me/{BOT_USERNAME}")]]
    )
    results = []
    for s in stations[:50]:
        eff = s.effective_status()
        desc = status_label(eff, lang)
        if eff != "no_data":
            desc += " · " + age_text(s.status_age_minutes(), lang)
        results.append(
            InlineQueryResultArticle(
                id=str(s.id),
                title=t("inline_title", lang, dot=status_dot(s.status, s.is_stale()), name=s.name,
                        fuel=FUEL_LABELS[s.fuel_type][lang]),
                description=desc,
                input_message_content=InputTextMessageContent(
                    message_text=share_text(s, lang),
                    parse_mode="HTML",
                    link_preview_options=LinkPreviewOptions(is_disabled=True),
                ),
                reply_markup=open_bot,
            )
        )
    await query.answer(results, cache_time=30, is_personal=True)
