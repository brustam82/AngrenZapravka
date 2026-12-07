from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from bot.database import set_user_language
from bot.i18n import is_button, t
from bot.keyboards import main_menu

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, lang: str) -> None:
    await message.answer(t("welcome", lang), reply_markup=main_menu(lang))


@router.message(F.text.func(lambda text: is_button("lang", text)))
async def switch_language(message: Message, lang: str) -> None:
    new_lang = "ru" if lang == "uz" else "uz"
    await set_user_language(message.from_user.id, new_lang)
    await message.answer(t("lang_changed", new_lang), reply_markup=main_menu(new_lang))


@router.message(F.text.func(lambda text: is_button("how", text)))
async def how_it_works(message: Message, lang: str) -> None:
    await message.answer(t("how_it_works", lang), reply_markup=main_menu(lang))
