from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot.database import get_notification_settings, toggle_notification_setting
from bot.i18n import t
from bot.keyboards import notifications_settings_keyboard

router = Router()


@router.callback_query(F.data == "more:notifications")
async def show_notifications_menu(callback: CallbackQuery, lang: str) -> None:
    settings = await get_notification_settings(callback.from_user.id)
    await callback.message.edit_text(
        t("notifications_menu_title", lang),
        reply_markup=notifications_settings_keyboard(settings, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("notif_toggle:"))
async def toggle_notification(callback: CallbackQuery, lang: str) -> None:
    field = callback.data.split(":", 1)[1]
    new_value = await toggle_notification_setting(callback.from_user.id, field)
    settings = await get_notification_settings(callback.from_user.id)
    await callback.message.edit_reply_markup(
        reply_markup=notifications_settings_keyboard(settings, lang)
    )
    await callback.answer(t("notify_on", lang) if new_value else t("notify_off", lang))
