import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand
from aiohttp import web

from bot.config import BOT_TOKEN
from bot.database import init_db, seed_if_empty
from bot.handlers import get_main_router
from bot.middlewares import LanguageMiddleware
from bot.seed_data import SEED_STATIONS

# Render Free Web Service требует открытый HTTP-порт, иначе деплой считается
# неудавшимся, и не "засыпает" сервис, пока на этот порт приходят запросы.
# Health-check сервер ничего не делает, кроме как отвечает 200 OK — для этого
# используется внешний пингер (например, UptimeRobot), бьющий по "/" каждые
# несколько минут, чтобы сервис не уходил в сон.
async def run_health_server() -> None:
    port = int(os.getenv("PORT", "10000"))
    app = web.Application()
    app.router.add_get("/", lambda request: web.Response(text="ok"))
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

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    await asyncio.gather(run_health_server(), run_bot())


if __name__ == "__main__":
    asyncio.run(main())
