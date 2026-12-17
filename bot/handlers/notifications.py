"""🔔 Bildirishnomalar: события на избранных + «топливо появилось» по виду (Ф10)."""

from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot.config import FUEL_TYPES
from bot.database import (
    NOTIFY_FIELDS,
    get_fuel_subscriptions,
    get_notification_settings,
    toggle_fuel_subscription,
    toggle_notification_setting,
)
from bot.i18n import t
from bot.keyboards import notifications_settings_keyboard

router = Router()


async def _render(callback: CallbackQuery, lang: str) -> None:
    settings = await get_notification_settings(callback.from_user.id)
    subs = await get_fuel_subscriptions(callback.from_user.id)
    await callback.message.edit_reply_markup(reply_markup=notifications_settings_keyboard(settings, subs, lang))


@router.callback_query(F.data == "more:notifications")
async def show_menu(callback: CallbackQuery, lang: str) -> None:
    await callback.message.edit_text(
        t("notifications_menu_title", lang),
        reply_markup=notifications_settings_keyboard(
            await get_notification_settings(callback.from_user.id),
            await get_fuel_subscriptions(callback.from_user.id),
            lang,
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("nf:"))
async def toggle_setting(callback: CallbackQuery, lang: str) -> None:
    field = callback.data.split(":", 1)[1]
    if field not in NOTIFY_FIELDS:
        await callback.answer(t("old_button", lang), show_alert=True)
        return
    now_on = await toggle_notification_setting(callback.from_user.id, field)
    await _render(callback, lang)
    await callback.answer(t("notify_on" if now_on else "notify_off", lang))


@router.callback_query(F.data.startswith("nfu:"))
async def toggle_fuel(callback: CallbackQuery, lang: str) -> None:
    fuel = callback.data.split(":", 1)[1]
    if fuel not in FUEL_TYPES:
        await callback.answer(t("old_button", lang), show_alert=True)
        return
    now_on = await toggle_fuel_subscription(callback.from_user.id, fuel)
    await _render(callback, lang)
    await callback.answer(t("notify_on" if now_on else "notify_off", lang))
