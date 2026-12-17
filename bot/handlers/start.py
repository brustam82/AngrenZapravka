from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import is_festive
from bot.database import get_user_marks_count, set_user_language
from bot.i18n import get_title, is_button, next_title_threshold, t
from bot.keyboards import language_keyboard, main_menu, map_open_keyboard, more_back_keyboard, more_menu

router = Router()


def welcome_text(lang: str) -> str:
    text = t("welcome", lang)
    return (t("festive_prefix", lang) + text) if is_festive() else text


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, lang: str, lang_chosen: bool) -> None:
    await state.clear()
    if not lang_chosen:
        await message.answer(t("choose_lang", lang), reply_markup=language_keyboard())
        return
    await message.answer(welcome_text(lang), reply_markup=main_menu(lang))


@router.callback_query(F.data.in_({"lang:uz", "lang:ru"}))
async def choose_lang(callback: CallbackQuery, state: FSMContext) -> None:
    new_lang = callback.data.split(":")[1]
    await set_user_language(callback.from_user.id, new_lang)
    await state.clear()
    await callback.message.edit_text(t("lang_changed", new_lang))
    await callback.message.answer(welcome_text(new_lang), reply_markup=main_menu(new_lang))
    await callback.answer()


@router.message(Command("lang"))
async def cmd_lang(message: Message) -> None:
    await message.answer(t("choose_lang", "uz"), reply_markup=language_keyboard())


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("menu_hint", lang), reply_markup=main_menu(lang))


@router.message(Command("help"))
async def cmd_help(message: Message, lang: str) -> None:
    await message.answer(t("how_it_works", lang), reply_markup=main_menu(lang))


@router.message(Command("myid"))
async def cmd_myid(message: Message, lang: str) -> None:
    await message.answer(t("myid", lang, id=message.from_user.id))


def profile_text(marks_count: int, lang: str) -> str:
    if marks_count == 0:
        return t("profile_zero", lang)
    text = t("profile_count_line", lang, count=marks_count)
    title = get_title(marks_count, lang)
    if title:
        text += "\n" + t("profile_title_line", lang, title=title)
    nxt = next_title_threshold(marks_count)
    if nxt:
        text += "\n" + t("profile_next_title_line", lang, remaining=nxt - marks_count)
    return text


@router.message(Command("profile"))
async def cmd_profile(message: Message, lang: str) -> None:
    count = await get_user_marks_count(message.from_user.id)
    await message.answer(profile_text(count, lang), reply_markup=main_menu(lang))


@router.message(F.text.func(lambda text: is_button("more", text)))
async def open_more_menu(message: Message, lang: str) -> None:
    await message.answer(t("more_menu_title", lang), reply_markup=more_menu(lang))


@router.message(F.text.func(lambda text: is_button("map", text)))
@router.message(Command("map"))
async def open_map_menu(message: Message, lang: str) -> None:
    await message.answer(t("map_menu_text", lang), reply_markup=map_open_keyboard(lang))


@router.callback_query(F.data == "more:back")
async def more_back(callback: CallbackQuery, lang: str) -> None:
    await callback.message.edit_text(t("more_menu_title", lang), reply_markup=more_menu(lang))
    await callback.answer()


@router.callback_query(F.data == "more:how")
async def more_how(callback: CallbackQuery, lang: str) -> None:
    await callback.message.edit_text(t("how_it_works", lang), reply_markup=more_back_keyboard(lang))
    await callback.answer()


@router.callback_query(F.data == "more:profile")
async def more_profile(callback: CallbackQuery, lang: str) -> None:
    count = await get_user_marks_count(callback.from_user.id)
    await callback.message.edit_text(profile_text(count, lang), reply_markup=more_back_keyboard(lang))
    await callback.answer()
