"""
Состояние сервиса и короткие сообщения админу о сбоях.

- health: когда приходило последнее обновление от Telegram, жива ли база
  (отдаётся на /health для проверки снаружи).
- notify_admins: одно и то же оповещение — не чаще раза в 30 минут,
  чтобы при сбое админа не завалило сообщениями.
"""

from __future__ import annotations

import asyncio
import logging
import time

from bot import database as db
from bot.config import ADMIN_IDS
from bot.i18n import t

logger = logging.getLogger(__name__)

ALERT_COOLDOWN_SEC = 30 * 60
DB_CHECK_EVERY_SEC = 60
DB_DOWN_ALERT_AFTER_SEC = 3 * 60

health = {
    "started": time.time(),
    "last_update": None,  # time.time() последнего апдейта от Telegram
    "db_ok": None,
    "db_down_since": None,
}

_last_alert: dict[str, float] = {}


def mark_update() -> None:
    health["last_update"] = time.time()


def _alert_allowed(key: str) -> bool:
    now = time.monotonic()
    if now - _last_alert.get(key, -ALERT_COOLDOWN_SEC) < ALERT_COOLDOWN_SEC:
        return False
    _last_alert[key] = now
    return True


async def notify_admins(bot, text_key: str, key: str | None = None, **kwargs) -> None:
    if bot is None or not ADMIN_IDS or not _alert_allowed(key or text_key):
        return
    for admin_id in ADMIN_IDS:
        lang = "ru"
        try:
            lang = await asyncio.wait_for(db.get_or_create_user_language(admin_id), 3)
        except Exception:
            pass  # база может быть как раз недоступна
        try:
            await bot.send_message(admin_id, t(text_key, lang, **kwargs))
        except Exception:
            logger.warning("could not alert admin %s", admin_id, exc_info=True)


async def db_watch_loop(bot) -> None:
    """Раз в минуту проверяем базу. Лежит дольше 3 минут — пишем админу;
    поднялась — тоже пишем."""
    alerted = False
    while True:
        await asyncio.sleep(DB_CHECK_EVERY_SEC)
        try:
            ok = await asyncio.wait_for(db.ping(), 25)
        except Exception:
            ok = False
        health["db_ok"] = ok
        if ok:
            if health["db_down_since"] is not None:
                logger.warning("database is back after %.0fs", time.time() - health["db_down_since"])
            health["db_down_since"] = None
            if alerted:
                alerted = False
                await notify_admins(bot, "alert_db_up", key=f"db_up:{time.time()}")
            continue
        # До следующей проверки запросы к базе сразу отвечают ошибкой,
        # а не ждут таймаут (водитель быстро получает «сервер занят»).
        db.open_breaker(DB_CHECK_EVERY_SEC + 10)
        if health["db_down_since"] is None:
            health["db_down_since"] = time.time()
            logger.error("database ping failed")
        down_for = time.time() - health["db_down_since"]
        if not alerted and down_for >= DB_DOWN_ALERT_AFTER_SEC:
            alerted = True
            await notify_admins(bot, "alert_db_down", key=f"db_down:{time.time()}", minutes=int(down_for // 60))
