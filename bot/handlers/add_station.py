"""➕ Qoʻshish: название → топливо → место. Заявка уходит админу на проверку."""

import logging
from html import escape as esc

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.config import (
    ADD_NAME_MAX,
    ADD_NAME_MIN,
    ADD_PER_DAY_LIMIT,
    ADMIN_IDS,
    AREA_LAT,
    AREA_LON,
    FUEL_GROUPS,
)
from bot.database import (
    add_station,
    count_user_submissions_today,
    find_duplicate_station,
    get_or_create_user_language,
    is_banned,
)
from bot.geo import is_short_map_link, parse_location_input
from bot.i18n import FUEL_LABELS, is_button, step, t
from bot.keyboards import (
    admin_pending_keyboard,
    fuel_group_keyboard,
    ib,
    kb,
    location_request_keyboard,
    main_menu,
    yes_no_keyboard,
)
from bot.i18n import btn

router = Router()
logger = logging.getLogger(__name__)


class AddStationForm(StatesGroup):
    waiting_name = State()
    waiting_fuel_group = State()
    waiting_benzin_grades = State()
    waiting_location = State()


def _cancel_kb(lang: str):
    return kb([[ib(btn("cancel_inline", lang), "addcancel")]])


def pending_map_link(lat: float, lng: float) -> str:
    return f"https://yandex.ru/maps/?pt={lng},{lat}&z=17&l=map"


@router.message(F.text.func(lambda text: is_button("add", text)))
async def start_add_station(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    if await is_banned(message.from_user.id):
        await message.answer(t("add_banned", lang), reply_markup=main_menu(lang))
        return
    await state.set_state(AddStationForm.waiting_name)
    await message.answer(t("add_ask_name", lang, step=step(1, 3, lang)), reply_markup=_cancel_kb(lang))


@router.callback_query(F.data == "addcancel")
async def cancel_add_inline(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.clear()
    await callback.message.edit_text(t("cancelled", lang))
    await callback.answer()


@router.message(AddStationForm.waiting_name)
async def got_name(message: Message, state: FSMContext, lang: str) -> None:
    name = " ".join((message.text or "").split())
    if not (ADD_NAME_MIN <= len(name) <= ADD_NAME_MAX):
        await message.answer(t("add_name_bad", lang, min=ADD_NAME_MIN, max=ADD_NAME_MAX), reply_markup=_cancel_kb(lang))
        return
    await state.update_data(name=name)
    await state.set_state(AddStationForm.waiting_fuel_group)
    await message.answer(t("add_ask_fuel", lang, step=step(2, 3, lang)),
                         reply_markup=fuel_group_keyboard("ad", lang, back="addcancel"))


@router.callback_query(AddStationForm.waiting_fuel_group, F.data.startswith("grp:ad:"))
async def got_fuel_group(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    group = callback.data.split(":")[2]
    if group not in FUEL_GROUPS:
        await callback.answer()
        return
    if group != "benzin":
        await state.update_data(fuel_types=[group])
        await _ask_location(callback, state, lang, [group])
        return
    await state.update_data(fuel_types=[])
    await state.set_state(AddStationForm.waiting_benzin_grades)
    await callback.message.edit_text(t("add_ask_ai92", lang), reply_markup=yes_no_keyboard("new_ai92", lang, back="addcancel"))
    await callback.answer()


@router.callback_query(AddStationForm.waiting_benzin_grades, F.data.startswith("new_ai92:"))
async def got_ai92(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.update_data(fuel_types=["ai92"] if callback.data.endswith(":yes") else [])
    await callback.message.edit_text(t("add_ask_ai95", lang), reply_markup=yes_no_keyboard("new_ai95", lang, back="addcancel"))
    await callback.answer()


@router.callback_query(AddStationForm.waiting_benzin_grades, F.data.startswith("new_ai95:"))
async def got_ai95(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    fuel_types = list((await state.get_data()).get("fuel_types", []))
    if callback.data.endswith(":yes"):
        fuel_types.append("ai95")
    if not fuel_types:
        await state.update_data(fuel_types=[])
        await callback.message.edit_text(
            t("add_benzin_need_one", lang) + "\n\n" + t("add_ask_ai92", lang),
            reply_markup=yes_no_keyboard("new_ai92", lang, back="addcancel"),
        )
        await callback.answer()
        return
    await state.update_data(fuel_types=fuel_types)
    await _ask_location(callback, state, lang, fuel_types)


async def _ask_location(callback: CallbackQuery, state: FSMContext, lang: str, fuel_types: list[str]) -> None:
    await state.set_state(AddStationForm.waiting_location)
    fuel_label = " / ".join(FUEL_LABELS[f][lang] for f in fuel_types)
    await callback.message.edit_text(f"➕ <b>{fuel_label}</b>")
    await callback.message.answer(
        t("add_ask_location", lang, step=step(3, 3, lang), fuel=fuel_label),
        reply_markup=location_request_keyboard(lang),
    )
    await callback.answer()


@router.message(AddStationForm.waiting_location, F.text.func(lambda text: is_button("cancel", text)))
async def cancel_add(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang))


async def _save_new_station(message: Message, state: FSMContext, lang: str, bot: Bot, lat: float, lng: float) -> None:
    if not (AREA_LAT[0] <= lat <= AREA_LAT[1] and AREA_LON[0] <= lng <= AREA_LON[1]):
        await message.answer(t("add_out_of_area", lang))
        return
    data = await state.get_data()
    name, fuel_types = data.get("name"), data.get("fuel_types") or []
    if not name or not fuel_types:
        await state.clear()
        await message.answer(t("old_button", lang), reply_markup=main_menu(lang))
        return
    if await count_user_submissions_today(message.from_user.id) >= ADD_PER_DAY_LIMIT:
        await state.clear()
        await message.answer(t("add_limit", lang), reply_markup=main_menu(lang))
        return
    duplicate = await find_duplicate_station(name, lat, lng)
    if duplicate:
        await state.clear()
        await message.answer(t("add_duplicate", lang, name=esc(duplicate.name)), reply_markup=main_menu(lang))
        return

    new_ids = [await add_station(name, f, None, lat, lng, submitted_by=message.from_user.id) for f in fuel_types]
    await state.clear()
    fuel_label = " / ".join(FUEL_LABELS[f][lang] for f in fuel_types)
    await message.answer(t("add_pending", lang, name=esc(name), fuel=fuel_label), reply_markup=main_menu(lang))
    logger.info("new station request user=%s ids=%s", message.from_user.id, new_ids)

    for admin_id in ADMIN_IDS:
        try:
            admin_lang = await get_or_create_user_language(admin_id)
            await bot.send_message(admin_id, t("admin_new_submission", admin_lang, user_id=message.from_user.id))
            for sid, fuel in zip(new_ids, fuel_types):
                await bot.send_message(
                    admin_id,
                    t("admin_pending_item", admin_lang, name=esc(name), fuel=FUEL_LABELS[fuel][admin_lang],
                      link=pending_map_link(lat, lng), lat=round(lat, 5), lng=round(lng, 5), dup=""),
                    reply_markup=admin_pending_keyboard(sid, admin_lang),
                    disable_web_page_preview=True,
                )
        except Exception:
            logger.warning("could not notify admin %s", admin_id, exc_info=True)


@router.message(AddStationForm.waiting_location, F.location)
async def got_location(message: Message, state: FSMContext, lang: str, bot: Bot) -> None:
    await _save_new_station(message, state, lang, bot, message.location.latitude, message.location.longitude)


@router.message(AddStationForm.waiting_location, F.text)
async def got_location_text(message: Message, state: FSMContext, lang: str, bot: Bot) -> None:
    text = message.text or ""
    coords = parse_location_input(text)
    if not coords:
        key = "location_short_link" if is_short_map_link(text) else "add_location_parse_failed"
        await message.answer(t(key, lang))
        return
    await _save_new_station(message, state, lang, bot, *coords)


@router.message(AddStationForm.waiting_location)
async def need_location(message: Message, lang: str) -> None:
    await message.answer(t("add_location_parse_failed", lang))
