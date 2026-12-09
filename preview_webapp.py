"""Локальный предпросмотр только веб-части (карта) — без запуска поллинга
бота, чтобы не конфликтовать с уже работающим на Render инстансом того же
BOT_TOKEN. Используется только для визуальной проверки редизайна."""

import asyncio

from aiohttp import web

from bot.webapp import build_web_app


async def main() -> None:
    app = build_web_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="127.0.0.1", port=8765)
    await site.start()
    print("Preview at http://127.0.0.1:8765/map")
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
