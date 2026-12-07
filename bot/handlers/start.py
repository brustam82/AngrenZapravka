from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from bot.keyboards import main_menu

router = Router()

WELCOME_TEXT = (
    "👋 Привет! Это бот статусов газовых заправок Ангрена.\n"
    "Salom! Bu Angren gaz quyish shoxobchalari holati boti.\n\n"
    "Смотри, где сейчас работает газ/бензин, и сам обновляй статус "
    "за 2 клика, если ты на заправке прямо сейчас."
)

HOW_IT_WORKS_TEXT = (
    "ℹ️ Как это работает:\n\n"
    "1. «📍 Статус заправок» — список всех заправок города и их текущий статус.\n"
    "2. «✅ Обновить статус» — если ты сейчас на заправке, отметь, работает она или нет. "
    "Статус обновляется сразу, без проверки.\n"
    "3. Статус считается устаревшим через 3 часа и помечается как «нет свежих данных».\n"
    "4. «➕ Добавить заправку» — если нужной заправки нет в списке, добавь её сам."
)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(WELCOME_TEXT, reply_markup=main_menu())


@router.message(lambda m: m.text == "ℹ️ Как это работает")
async def how_it_works(message: Message) -> None:
    await message.answer(HOW_IT_WORKS_TEXT, reply_markup=main_menu())
