from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import FESTIVE_MODE
from bot.database import get_user_marks_count, set_user_language
from bot.i18n import get_title, is_button, next_title_threshold, other_lang, t
from bot.keyboards import main_menu, map_open_keyboard, more_menu

router = Router()


def welcome_text(lang: str) -> str:
    return t("welcome_festive", lang) if FESTIVE_MODE else t("welcome", lang)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(welcome_text(lang), reply_markup=main_menu(lang))


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(welcome_text(lang), reply_markup=main_menu(lang))


@router.message(Command("help"))
async def cmd_help(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("how_it_works", lang), reply_markup=main_menu(lang))


async def send_profile(message: Message, user_id: int, lang: str) -> None:
    marks_count = await get_user_marks_count(user_id)
    if marks_count == 0:
        await message.answer(t("profile_zero", lang), reply_markup=main_menu(lang))
        return

    text = t("profile_count_line", lang, count=marks_count)
    title = get_title(marks_count, lang)
    if title:
        text += "\n" + t("profile_title_line", lang, title=title)
    else:
        remaining = next_title_threshold(marks_count) - marks_count
        text += "\n" + t("profile_next_title_line", lang, remaining=remaining)
    await message.answer(text, reply_markup=main_menu(lang))


@router.message(Command("profile"))
async def cmd_profile(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await send_profile(message, message.from_user.id, lang)


@router.message(F.text.func(lambda text: is_button("more", text)))
async def open_more_menu(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("more_menu_title", lang), reply_markup=more_menu(lang))


@router.message(F.text.func(lambda text: is_button("map", text)))
async def open_map_menu(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("map_menu_text", lang), reply_markup=map_open_keyboard(lang))


@router.callback_query(F.data == "more:how")
async def more_how(callback: CallbackQuery, lang: str) -> None:
    await callback.message.edit_text(t("how_it_works", lang))
    await callback.answer()


@router.callback_query(F.data == "more:profile")
async def more_profile(callback: CallbackQuery, lang: str) -> None:
    await callback.message.edit_reply_markup(reply_markup=None)
    await send_profile(callback.message, callback.from_user.id, lang)
    await callback.answer()


@router.callback_query(F.data == "more:lang")
async def more_lang(callback: CallbackQuery, lang: str) -> None:
    new_lang = other_lang(lang)
    await set_user_language(callback.from_user.id, new_lang)
    await callback.message.edit_text(t("lang_changed", new_lang))
    await callback.message.answer(welcome_text(new_lang), reply_markup=main_menu(new_lang))
    await callback.answer()
