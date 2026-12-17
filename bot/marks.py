"""
Отметка статуса — общие правила для бота и Mini App:
защита от спама (database.apply_mark), проверка "вы рядом" (Ф2),
уведомления после отметки.
"""

from __future__ import annotations

import asyncio
import datetime
import logging
from html import escape as esc

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter

from bot import database as db
from bot.config import MARK_RADIUS_M, NEAR_VALID_MINUTES
from bot.database import MarkResult, Station
from bot.i18n import FUEL_LABELS, QUEUE_LABELS, format_price, price_unit, status_label, t

logger = logging.getLogger(__name__)

NO_GAS = {"no_data", "closed", "low_fuel"}
GAS = {"working", "queue"}

_background: set[asyncio.Task] = set()


def run_background(coro) -> None:
    task = asyncio.create_task(coro)
    _background.add(task)
    task.add_done_callback(_background.discard)


# ------------------------------------------------------ "вы рядом" (Ф2)


def near_payload(items: list[tuple[int, float]]) -> dict:
    """items: [(station_id, км)] — заправки в радиусе отметки."""
    return {
        "ids": [sid for sid, km in items if km * 1000 <= MARK_RADIUS_M],
        "dist": {str(sid): int(km * 1000) for sid, km in items},
        "at": db.utcnow().isoformat(),
    }


def near_check(data: dict, station_id: int) -> tuple[bool, int | None]:
    near = data.get("near") or {}
    try:
        at = datetime.datetime.fromisoformat(near.get("at", ""))
    except ValueError:
        return False, None
    if (db.utcnow() - at).total_seconds() > NEAR_VALID_MINUTES * 60:
        return False, None
    dist = (near.get("dist") or {}).get(str(station_id))
    return station_id in (near.get("ids") or []), dist


# ------------------------------------------------------------ отметка


async def submit_mark(
    bot: Bot | None,
    user_id: int,
    station_id: int,
    status: str,
    *,
    near: bool,
    distance_m: int | None,
    source: str,
) -> MarkResult:
    result = await db.apply_mark(
        station_id, user_id, status, near=near, distance_m=distance_m, source=source
    )
    logger.info(
        "mark user=%s station=%s status=%s near=%s dist=%s src=%s -> %s",
        user_id, station_id, status, near, distance_m, source, result.outcome,
    )
    if bot is not None and result.outcome in ("saved", "corrected") and result.station:
        run_background(_after_status_change(bot, result.station, result.old_effective_status, status, user_id))
    return result


async def _after_status_change(bot: Bot, station: Station, old: str, new: str, reporter: int) -> None:
    try:
        if old in NO_GAS and new in GAS:
            fav_ids = await db.get_favorite_user_ids_with_setting(station.id, "notify_available")
            await _broadcast(
                bot, fav_ids, reporter, f"{station.id}:avail", station,
                lambda lang: t("favorite_notification", lang, name=esc(station.name),
                               fuel=FUEL_LABELS[station.fuel_type][lang], status=status_label(new, lang)),
            )
            subs = [u for u in await db.get_fuel_subscriber_ids(station.fuel_type) if u not in fav_ids]
            await _broadcast(
                bot, subs, reporter, f"fuel:{station.fuel_type}:{station.id}", station,
                lambda lang: t("fuel_appeared", lang, name=esc(station.name),
                               fuel=FUEL_LABELS[station.fuel_type][lang], status=status_label(new, lang)),
            )
        if new == "closed" and old != "closed":
            ids = await db.get_favorite_user_ids_with_setting(station.id, "notify_closed")
            await _broadcast(
                bot, ids, reporter, f"{station.id}:closed", station,
                lambda lang: t("notify_closed_text", lang, name=esc(station.name),
                               fuel=FUEL_LABELS[station.fuel_type][lang], status=status_label(new, lang)),
            )
    except Exception:
        logger.exception("notify after status change failed")


async def after_queue_change(bot: Bot, station: Station, old: str | None, new: str, reporter: int) -> None:
    try:
        ids = await db.get_favorite_user_ids_with_setting(station.id, "notify_queue")
        if old in ("small", "big") and new == "no":
            await _broadcast(
                bot, ids, reporter, f"{station.id}:queue", station,
                lambda lang: t("notify_queue_cleared", lang, name=esc(station.name),
                               fuel=FUEL_LABELS[station.fuel_type][lang]),
            )
        elif new != old:
            await _broadcast(
                bot, ids, reporter, f"{station.id}:queue", station,
                lambda lang: t("notify_queue_changed", lang, name=esc(station.name),
                               fuel=FUEL_LABELS[station.fuel_type][lang], queue=QUEUE_LABELS[new][lang]),
            )
    except Exception:
        logger.exception("notify queue failed")


async def after_price_change(bot: Bot, station: Station, old: float | None, new: float, reporter: int) -> None:
    if old is None or new >= old:
        return
    try:
        ids = await db.get_favorite_user_ids_with_setting(station.id, "notify_price")
        await _broadcast(
            bot, ids, reporter, f"{station.id}:price", station,
            lambda lang: t("notify_price_changed", lang, name=esc(station.name),
                           fuel=FUEL_LABELS[station.fuel_type][lang], price=format_price(new),
                           unit=price_unit(station.fuel_type, lang)),
        )
    except Exception:
        logger.exception("notify price failed")


async def _mark_blocked(user_id: int) -> None:
    """Водитель заблокировал бота — больше не пишем ему, пока он не вернётся."""
    try:
        await db.set_bot_blocked(user_id)
    except Exception:
        logger.warning("could not mark %s as blocked", user_id, exc_info=True)


async def _broadcast(bot: Bot, user_ids: list[int], reporter: int, key: str, station: Station, build) -> None:
    from bot.keyboards import notification_open_keyboard

    sent = 0
    for uid in user_ids:
        if uid == reporter or not db.notify_allowed(uid, key):
            continue
        for attempt in (1, 2):
            try:
                lang = await db.get_or_create_user_language(uid)
                await bot.send_message(uid, build(lang), reply_markup=notification_open_keyboard(station, lang))
                sent += 1
            except TelegramRetryAfter as e:
                # Telegram просит подождать — ждём и пробуем ещё раз один раз.
                logger.warning("notify: flood limit, sleeping %ss", e.retry_after)
                await asyncio.sleep(e.retry_after)
                continue
            except TelegramForbiddenError:
                logger.info("notify: user %s blocked the bot", uid)
                await _mark_blocked(uid)
            except TelegramBadRequest as e:
                if "chat not found" in str(e).lower():
                    await _mark_blocked(uid)
                else:
                    logger.warning("notify: failed to message %s: %s", uid, e)
            except Exception:
                logger.warning("notify: failed to message %s", uid, exc_info=True)
            break
        if sent and sent % 25 == 0:
            await asyncio.sleep(1)
    if sent:
        logger.info("notify %s: sent %s", key, sent)
