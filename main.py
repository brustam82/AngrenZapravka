import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeChat
from aiohttp import web

from bot.config import ADMIN_IDS, BOT_TOKEN
from bot.database import init_db, seed_if_empty
from bot.handlers import get_main_router
from bot.middlewares import LanguageMiddleware
from bot.seed_data import SEED_STATIONS
from bot.webapp import build_web_app

# Render Free Web Service требует открытый HTTP-порт, иначе деплой считается
# неудавшимся, и не "засыпает" сервис, пока на этот порт приходят запросы.
# То же приложение, помимо простого "ok" на "/" для внешнего пингера
# (UptimeRobot и т.п.), отдаёт страницу с картой заправок (/map) и её API —
# см. bot/webapp.py.
async def run_web_server() -> None:
    port = int(os.getenv("PORT", "10000"))
    app = build_web_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=port)
    await site.start()


async def run_bot() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN не задан. Заполни .env по образцу .env.example")

    await init_db()
    await seed_if_empty(SEED_STATIONS)

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.message.outer_middleware(LanguageMiddleware())
    dp.callback_query.outer_middleware(LanguageMiddleware())
    dp.include_router(get_main_router())

    # Короткие описания команд в native-меню Telegram (кнопка "/" слева от
    # поля ввода) — названия двуязычные, т.к. команда не привязана к языку
    # конкретного пользователя.
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Qayta ishga tushirish / Перезапустить"),
            BotCommand(command="menu", description="Bosh menyu / Главное меню"),
            BotCommand(command="help", description="Yordam / Помощь"),
            BotCommand(command="profile", description="Mening hissam / Мой вклад"),
        ]
    )

    # /edit и /delete скрыты от обычных пользователей — показываются только
    # в персональном меню команд администратора (ADMIN_IDS), сама проверка
    # прав всё равно дублируется внутри handlers/admin.py.
    admin_commands = [
        BotCommand(command="edit", description="Zapravkani tahrirlash / Редактировать заправку"),
        BotCommand(command="delete", description="Zapravkani o'chirish / Удалить заправку"),
        BotCommand(command="pending", description="Tekshiruv kutayotganlar / Заявки на модерации"),
        BotCommand(command="announce", description="E'lon qo'yish / Поставить объявление"),
        BotCommand(command="announce_clear", description="E'lonni o'chirish / Снять объявление"),
        BotCommand(command="tip_add", description="Maslahat qo'shish / Добавить совет"),
        BotCommand(command="tip_list", description="Maslahatlar ro'yxati / Список советов"),
        BotCommand(command="tip_del", description="Maslahatni o'chirish / Удалить совет"),
        BotCommand(command="news_add", description="Yangilik qo'shish / Добавить новость"),
        BotCommand(command="news_list", description="Yangiliklar ro'yxati / Список новостей"),
        BotCommand(command="news_del", description="Yangilikni o'chirish / Удалить новость"),
    ]
    for admin_id in ADMIN_IDS:
        await bot.set_my_commands(admin_commands, scope=BotCommandScopeChat(chat_id=admin_id))

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    await asyncio.gather(run_web_server(), run_bot())


if __name__ == "__main__":
    asyncio.run(main())
