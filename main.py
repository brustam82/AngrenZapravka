import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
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
from bot.middlewares import LanguageMiddleware, ResetStateMiddleware
from bot.seed_data import SEED_STATIONS
from bot.storage import PostgresStorage
from bot.webapp import build_web_app

logger = logging.getLogger("angrenzapravka")


async def run_web_server(bot: Bot) -> None:
    """Открываем порт сразу — Render считает сервис живым, даже пока база
    ещё подключается. "/" — "ok" для UptimeRobot, /map — карта."""
    port = int(os.getenv("PORT", "10000"))
    runner = web.AppRunner(build_web_app(bot))
    await runner.setup()
    await web.TCPSite(runner, host="0.0.0.0", port=port).start()
    logger.info("web server on port %s", port)


async def init_db_with_retry() -> None:
    delay = 2
    while True:
        try:
            await db.init_db()
            await db.seed_if_empty(SEED_STATIONS)
            logger.info("database ready")
            return
        except Exception:
            logger.exception("database not ready, retry in %ss", delay)
            await db.close_pool()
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
    async def on_error(event: ErrorEvent) -> bool:
        logger.exception("update failed: %s", event.exception, exc_info=event.exception)
        update = event.update
        try:
            if update.callback_query:
                await update.callback_query.answer(t("error_generic", "uz"), show_alert=True)
            elif update.message and update.message.chat.type == "private":
                lang = "uz"
                try:
                    lang = await db.get_or_create_user_language(update.message.from_user.id)
                except Exception:
                    pass
                await update.message.answer(t("error_generic", lang), reply_markup=main_menu(lang))
        except Exception:
            logger.warning("could not report error to user", exc_info=True)
        return True

    return dp


async def run_bot(bot: Bot) -> None:
    await init_db_with_retry()
    await setup_bot_profile(bot)
    dp = build_dispatcher()
    asyncio.create_task(cleanup_loop())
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
