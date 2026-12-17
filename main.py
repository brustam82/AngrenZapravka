import asyncio
import html
import logging
import os

import asyncpg
from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramBadRequest
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import (
    BotCommand,
    BotCommandScopeChat,
    BotCommandScopeDefault,
    ErrorEvent,
    MenuButtonWebApp,
    WebAppInfo,
)
from aiohttp import web

from bot import database as db
from bot.alerts import db_watch_loop, notify_admins
from bot.config import ADMIN_IDS, BOT_TOKEN, MAP_URL
from bot.handlers import get_main_router
from bot.i18n import (
    ADMIN_COMMANDS,
    BOT_DESCRIPTION,
    BOT_SHORT_DESCRIPTION,
    COMMANDS,
    MENU_BUTTON_TEXT,
    t,
)
from bot.keyboards import INLINE_SHARE, main_menu
from bot.middlewares import LanguageMiddleware, ResetStateMiddleware, cached_lang
from bot.seed_data import SEED_STATIONS
from bot.storage import PostgresStorage
from bot.webapp import build_web_app

logger = logging.getLogger("angrenzapravka")

# Ответы Telegram, которые не означают поломку (кнопку нажали дважды,
# кнопка устарела и т. п.).
HARMLESS_TG_ERRORS = (
    "message is not modified",
    "query is too old",
    "query ID is invalid",
    "message to edit not found",
    "message can't be edited",
)
# Ошибки связи с базой: водителю — «сервер занят», админу пишет db_watch_loop.
DB_ERRORS = (
    OSError,
    asyncio.TimeoutError,
    asyncpg.InterfaceError,
    asyncpg.CannotConnectNowError,
    asyncpg.TooManyConnectionsError,
    asyncpg.ConnectionDoesNotExistError,
)


async def run_web_server(bot: Bot) -> None:
    """Открываем порт сразу — Render считает сервис живым, даже пока база
    ещё подключается. "/" — "ok" для UptimeRobot, /map — карта."""
    port = int(os.getenv("PORT", "10000"))
    runner = web.AppRunner(build_web_app(bot))
    await runner.setup()
    await web.TCPSite(runner, host="0.0.0.0", port=port).start()
    logger.info("web server on port %s", port)


async def init_db_with_retry(bot: Bot) -> None:
    delay = 2
    started = asyncio.get_running_loop().time()
    alerted = False
    while True:
        try:
            await db.init_db()
            await db.seed_if_empty(SEED_STATIONS)
            logger.info("database ready")
            if alerted:
                await notify_admins(bot, "alert_db_up", key="db_up:start")
            return
        except Exception:
            logger.exception("database not ready, retry in %ss", delay)
            await db.close_pool()
            down_for = asyncio.get_running_loop().time() - started
            if not alerted and down_for >= 180:
                alerted = True
                await notify_admins(bot, "alert_db_down", key="db_down:start", minutes=int(down_for // 60))
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)


def _commands(lang: str, table: dict) -> list[BotCommand]:
    return [BotCommand(command=cmd, description=labels[lang]) for cmd, labels in table.items()]


async def setup_bot_profile(bot: Bot) -> None:
    """Описание, команды и кнопка «Карта» — каждый вызов отдельно, чтобы
    сбой одного не мешал остальным и запуску бота."""
    calls = [
        bot.set_my_commands(_commands("uz", COMMANDS), scope=BotCommandScopeDefault()),
        bot.set_my_commands(_commands("ru", COMMANDS), scope=BotCommandScopeDefault(), language_code="ru"),
        bot.set_my_description(BOT_DESCRIPTION["uz"]),
        bot.set_my_description(BOT_DESCRIPTION["ru"], language_code="ru"),
        bot.set_my_short_description(BOT_SHORT_DESCRIPTION["uz"]),
        bot.set_my_short_description(BOT_SHORT_DESCRIPTION["ru"], language_code="ru"),
        bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text=MENU_BUTTON_TEXT, web_app=WebAppInfo(url=MAP_URL))),
    ]
    for admin_id in ADMIN_IDS:
        all_uz = _commands("uz", COMMANDS) + _commands("uz", ADMIN_COMMANDS)
        all_ru = _commands("ru", COMMANDS) + _commands("ru", ADMIN_COMMANDS)
        calls.append(bot.set_my_commands(all_uz, scope=BotCommandScopeChat(chat_id=admin_id)))
        calls.append(bot.set_my_commands(all_ru, scope=BotCommandScopeChat(chat_id=admin_id), language_code="ru"))
    for call in calls:
        try:
            await call
        except Exception:
            logger.warning("bot profile setup call failed", exc_info=True)
    try:
        me = await bot.get_me()
        INLINE_SHARE["enabled"] = bool(me.supports_inline_queries)
        logger.info("bot @%s, inline mode: %s", me.username, INLINE_SHARE["enabled"])
    except Exception:
        logger.warning("get_me failed", exc_info=True)


async def cleanup_loop() -> None:
    while True:
        await asyncio.sleep(24 * 3600)
        try:
            await db.fsm_cleanup()
        except Exception:
            logger.warning("fsm cleanup failed", exc_info=True)


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=PostgresStorage())
    for observer in (dp.message, dp.callback_query, dp.inline_query):
        observer.outer_middleware(LanguageMiddleware())
    dp.message.outer_middleware(ResetStateMiddleware())
    dp.include_router(get_main_router())

    @dp.errors()
    async def on_error(event: ErrorEvent, bot: Bot) -> bool:
        exc = event.exception
        update = event.update
        # Безобидные ответы Telegram: повторное нажатие той же кнопки, старая
        # кнопка — не ошибка для водителя.
        if isinstance(exc, TelegramBadRequest) and any(s in str(exc) for s in HARMLESS_TG_ERRORS):
            logger.info("ignored telegram error: %s", exc)
            if update.callback_query:
                try:
                    await update.callback_query.answer()
                except Exception:
                    pass
            return True

        db_problem = isinstance(exc, DB_ERRORS)
        if db_problem:
            db.open_breaker(15)
        logger.error("update %s failed: %r", update.update_id, exc, exc_info=exc)
        if not db_problem:
            await notify_admins(
                bot, "alert_error", key=f"err:{type(exc).__name__}",
                error=html.escape(f"{type(exc).__name__}: {exc}")[:300],
            )
        text_key = "error_db" if db_problem else "error_generic"
        user = update.callback_query.from_user if update.callback_query else (
            update.message.from_user if update.message else None
        )
        lang = cached_lang(user.id, user.language_code) if user else "uz"
        try:
            if update.callback_query:
                await update.callback_query.answer(t(text_key, lang), show_alert=True)
            elif update.message and update.message.chat.type == "private":
                await update.message.answer(t(text_key, lang), reply_markup=main_menu(lang))
        except Exception:
            logger.warning("could not report error to user", exc_info=True)
        return True

    return dp


_tasks: set[asyncio.Task] = set()  # держим ссылки, чтобы задачи не собрал GC


async def run_bot(bot: Bot) -> None:
    # Ждём базу до минуты. Не поднялась — всё равно запускаем бота: водители
    # получат «сервер занят» вместо молчания, а база подключится сама.
    init_task = asyncio.create_task(init_db_with_retry(bot))
    _tasks.add(init_task)
    try:
        await asyncio.wait_for(asyncio.shield(init_task), 60)
    except asyncio.TimeoutError:
        logger.error("database still unavailable, starting bot anyway")
    await setup_bot_profile(bot)
    dp = build_dispatcher()
    _tasks.add(asyncio.create_task(cleanup_loop()))
    _tasks.add(asyncio.create_task(db_watch_loop(bot)))
    await bot.delete_webhook(drop_pending_updates=False)
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN не задан. Заполните .env по образцу .env.example")
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await run_web_server(bot)
    await run_bot(bot)


if __name__ == "__main__":
    asyncio.run(main())
