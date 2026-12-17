from aiogram import F, Router

from bot.handlers.add_station import router as add_station_router
from bot.handlers.admin import router as admin_router
from bot.handlers.common import router as common_router
from bot.handlers.favorites import router as favorites_router
from bot.handlers.inline import router as inline_router
from bot.handlers.mark import router as mark_router
from bot.handlers.nearest import router as nearest_router
from bot.handlers.notifications import router as notifications_router
from bot.handlers.start import router as start_router
from bot.handlers.status import router as status_router


def get_main_router() -> Router:
    router = Router()
    # Бот работает только в личных сообщениях: в группах молчит (кроме
    # inline-режима, который не является сообщением).
    router.message.filter(F.chat.type == "private")
    for sub in (
        start_router,
        admin_router,
        mark_router,
        nearest_router,
        status_router,
        add_station_router,
        favorites_router,
        notifications_router,
        inline_router,
        common_router,  # всегда последним
    ):
        router.include_router(sub)
    return router
