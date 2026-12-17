"""Ответы «по умолчанию» — подключается ПОСЛЕДНИМ, ловит всё, что не
поймали остальные: бот больше не молчит."""

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from bot.i18n import t
from bot.keyboards import main_menu

router = Router()


@router.callback_query(F.data == "noop")
async def noop(callback: CallbackQuery) -> None:
    await callback.answer()


@router.callback_query()
async def stale_callback(callback: CallbackQuery, lang: str) -> None:
    await callback.answer(t("old_button", lang), show_alert=True)


@router.message()
async def unknown_message(message: Message, lang: str) -> None:
    await message.answer(t("unknown_text", lang), reply_markup=main_menu(lang))
