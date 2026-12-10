from aiogram import Router

from bot.handlers.start import router as start_router
from bot.handlers.status import router as status_router
from bot.handlers.nearest import router as nearest_router
from bot.handlers.update_status import router as update_status_router
from bot.handlers.add_station import router as add_station_router
from bot.handlers.admin import router as admin_router
from bot.handlers.favorites import router as favorites_router
from bot.handlers.notifications import router as notifications_router


def get_main_router() -> Router:
    router = Router()
    router.include_router(start_router)
    router.include_router(status_router)
    router.include_router(nearest_router)
    router.include_router(update_status_router)
    router.include_router(add_station_router)
    router.include_router(admin_router)
    router.include_router(favorites_router)
    router.include_router(notifications_router)
    return router
