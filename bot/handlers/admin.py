import logging
from html import escape as esc

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.config import FUEL_TYPES, TASHKENT_TZ, is_admin
from bot.database import (
    add_news,
    add_tip,
    approve_station,
    clear_announcement,
    delete_news,
    delete_station,
    delete_tip,
    get_all_news,
    get_all_stations,
    get_all_tips,
    get_or_create_user_language,
    get_pending_stations,
    get_recent_marks,
    get_stats,
    get_station,
    reject_station,
    revert_user_marks,
    set_announcement,
    set_banned,
    update_station_field,
    update_station_location,
)
from bot.geo import is_short_map_link, parse_location_input
from bot.i18n import FUEL_LABELS, STATUS_DOT, t
from bot.keyboards import (
    admin_delete_confirm_keyboard,
    admin_field_keyboard,
    admin_fuel_keyboard,
    admin_pending_keyboard,
    admin_cancel_keyboard,
    admin_stations_keyboard,
    main_menu,
)
from bot.handlers.add_station import pending_map_link

router = Router()
logger = logging.getLogger(__name__)

ALLOWED_TEXT_FIELDS = {"name", "address"}


class AdminEditForm(StatesGroup):
    waiting_text = State()
    waiting_location = State()


class AdminAnnounceForm(StatesGroup):
    waiting_uz = State()
    waiting_ru = State()


class AdminTipForm(StatesGroup):
    waiting_ru = State()
    waiting_uz = State()


class AdminNewsForm(StatesGroup):
    waiting_ru = State()
    waiting_uz = State()


@router.message(Command("edit"))
async def cmd_edit(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return

    await state.clear()
    stations = await get_all_stations()
    if not stations:
        await message.answer(t("status_empty", lang), reply_markup=main_menu(lang))
        return
    await message.answer(
        t("admin_pick_station_edit", lang),
        reply_markup=admin_stations_keyboard(stations, lang, "admin_edit_pick"),
    )


@router.message(Command("delete"))
async def cmd_delete(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return

    await state.clear()
    stations = await get_all_stations()
    if not stations:
        await message.answer(t("status_empty", lang), reply_markup=main_menu(lang))
        return
    await message.answer(
        t("admin_pick_station_delete", lang),
        reply_markup=admin_stations_keyboard(stations, lang, "admin_delete_pick"),
    )


@router.callback_query(F.data.startswith("admin_edit_pick:"))
async def pick_field(callback: CallbackQuery, lang: str) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer(t("admin_not_allowed", lang), show_alert=True)
        return

    station_id = int(callback.data.split(":")[1])
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    await callback.message.edit_text(
        t("admin_choose_field", lang, name=esc(station.name)),
        reply_markup=admin_field_keyboard(station_id, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_field:"))
async def choose_field(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer(t("admin_not_allowed", lang), show_alert=True)
        return

    _, field, station_id_str = callback.data.split(":")
    station_id = int(station_id_str)
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    if field == "fuel":
        await callback.message.edit_text(
            t("admin_choose_field", lang, name=esc(station.name)),
            reply_markup=admin_fuel_keyboard(station_id, lang),
        )
        await callback.answer()
        return

    if field in ALLOWED_TEXT_FIELDS:
        await state.update_data(station_id=station_id, field=field)
        await state.set_state(AdminEditForm.waiting_text)
        prompt_key = "admin_ask_name" if field == "name" else "admin_ask_address"
        await callback.message.edit_text(t(prompt_key, lang), reply_markup=admin_cancel_keyboard(lang))
        await callback.answer()
        return

    if field == "location":
        await state.update_data(station_id=station_id)
        await state.set_state(AdminEditForm.waiting_location)
        await callback.message.edit_text(t("admin_ask_location", lang), reply_markup=admin_cancel_keyboard(lang))
        await callback.answer()
        return

    await callback.answer()


@router.message(AdminEditForm.waiting_text)
async def got_new_text(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    data = await state.get_data()
    station_id = data["station_id"]
    field = data["field"]
    if field not in ALLOWED_TEXT_FIELDS:
        await state.clear()
        return

    value = (message.text or "").strip()
    if not value:
        return

    await update_station_field(station_id, field, value)
    await state.clear()
    station = await get_station(station_id)
    await message.answer(
        t("admin_field_updated", lang, name=esc(station.name)), reply_markup=main_menu(lang)
    )


async def _save_new_location(message: Message, state: FSMContext, lang: str, lat: float, lng: float) -> None:
    data = await state.get_data()
    station_id = data["station_id"]
    await update_station_location(station_id, lat, lng)
    await state.clear()
    station = await get_station(station_id)
    await message.answer(
        t("admin_field_updated", lang, name=esc(station.name)), reply_markup=main_menu(lang)
    )


@router.message(AdminEditForm.waiting_location, F.location)
async def got_new_location(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    await _save_new_location(
        message, state, lang, message.location.latitude, message.location.longitude
    )


@router.message(AdminEditForm.waiting_location, F.text)
async def got_new_location_text(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    text = message.text or ""
    coords = parse_location_input(text)
    if not coords:
        if is_short_map_link(text):
            await message.answer(t("location_short_link", lang))
        else:
            await message.answer(t("admin_location_parse_failed", lang))
        return

    lat, lng = coords
    await _save_new_location(message, state, lang, lat, lng)


@router.callback_query(F.data.startswith("admin_set_fuel:"))
async def set_fuel(callback: CallbackQuery, lang: str) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer(t("admin_not_allowed", lang), show_alert=True)
        return

    _, station_id_str, fuel_key = callback.data.split(":")
    station_id = int(station_id_str)
    if fuel_key not in FUEL_TYPES:
        await callback.answer()
        return

    await update_station_field(station_id, "fuel_type", fuel_key)
    station = await get_station(station_id)
    await callback.message.edit_text(t("admin_field_updated", lang, name=esc(station.name)))
    await callback.answer()


@router.callback_query(F.data.startswith("admin_delete_pick:"))
async def confirm_delete(callback: CallbackQuery, lang: str) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer(t("admin_not_allowed", lang), show_alert=True)
        return

    station_id = int(callback.data.split(":")[1])
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    await callback.message.edit_text(
        t("admin_delete_confirm", lang, name=esc(station.name)),
        reply_markup=admin_delete_confirm_keyboard(station_id, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_delete_confirm:"))
async def do_delete(callback: CallbackQuery, lang: str) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer(t("admin_not_allowed", lang), show_alert=True)
        return

    station_id = int(callback.data.split(":")[1])
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    await delete_station(station_id)
    await callback.message.edit_text(t("admin_delete_done", lang, name=esc(station.name)))
    await callback.answer()


@router.callback_query(F.data == "adm_cancel")
async def admin_cancel(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    await state.clear()
    await callback.message.edit_text(t("cancelled", lang))
    await callback.answer()


@router.message(Command("stats"))
async def cmd_stats(message: Message, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return
    await message.answer(t("admin_stats", lang, **await get_stats()))


# Объявление в топбаре карты (см. #announce в bot/webapp_static/index.html,
# renderAnnounce() в map.js) — один общий слот на двух языках, меняется
# здесь, а не правкой кода/редеплоем, т.к. это может понадобиться срочно
# (перекрытие дороги, временный дефицит топлива и т.п.).
@router.message(Command("announce"))
async def cmd_announce(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return

    await state.clear()
    await state.set_state(AdminAnnounceForm.waiting_uz)
    await message.answer(t("admin_announce_ask_uz", lang), reply_markup=admin_cancel_keyboard(lang))


@router.message(AdminAnnounceForm.waiting_uz, F.text)
async def got_announce_uz(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    value = (message.text or "").strip()
    if not value:
        return

    await state.update_data(announce_uz=value)
    await state.set_state(AdminAnnounceForm.waiting_ru)
    await message.answer(t("admin_announce_ask_ru", lang), reply_markup=admin_cancel_keyboard(lang))


@router.message(AdminAnnounceForm.waiting_ru, F.text)
async def got_announce_ru(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    value = (message.text or "").strip()
    if not value:
        return

    data = await state.get_data()
    await set_announcement(data["announce_uz"], value)
    await state.clear()
    await message.answer(t("admin_announce_saved", lang), reply_markup=main_menu(lang))


@router.message(Command("announce_clear"))
async def cmd_announce_clear(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return

    await state.clear()
    await clear_announcement()
    await message.answer(t("admin_announce_cleared", lang), reply_markup=main_menu(lang))


# Пул советов для рамки в правой (погодной) колонке топбара — показываются
# по очереди, ротация по времени считается на фронте (см. renderTip() в
# map.js). Админ пополняет/чистит список здесь, без правки кода и редеплоя.
@router.message(Command("tip_add"))
async def cmd_tip_add(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return

    await state.clear()
    await state.set_state(AdminTipForm.waiting_ru)
    await message.answer(t("admin_tip_ask_ru", lang), reply_markup=admin_cancel_keyboard(lang))


@router.message(AdminTipForm.waiting_ru, F.text)
async def got_tip_ru(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    value = (message.text or "").strip()
    if not value:
        return

    await state.update_data(tip_ru=value)
    await state.set_state(AdminTipForm.waiting_uz)
    await message.answer(t("admin_tip_ask_uz", lang), reply_markup=admin_cancel_keyboard(lang))


@router.message(AdminTipForm.waiting_uz, F.text)
async def got_tip_uz(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    value = (message.text or "").strip()
    if not value:
        return

    data = await state.get_data()
    await add_tip(value, data["tip_ru"])
    await state.clear()
    await message.answer(t("admin_tip_saved", lang), reply_markup=main_menu(lang))


@router.message(Command("tip_list"))
async def cmd_tip_list(message: Message, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return

    tips = await get_all_tips()
    if not tips:
        await message.answer(t("admin_tip_list_empty", lang))
        return

    lines = [f"#{tip['id']} 🇷🇺 {esc(tip['ru'])}\n    🇺🇿 {esc(tip['uz'])}" for tip in tips]
    await message.answer("\n\n".join(lines))


@router.message(Command("tip_del"))
async def cmd_tip_del(message: Message, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip().isdigit():
        await message.answer(t("admin_tip_del_usage", lang))
        return

    deleted = await delete_tip(int(parts[1].strip()))
    await message.answer(t("admin_tip_deleted" if deleted else "admin_tip_not_found", lang))


# Пул новостей/уведомлений по стране для левой колонки топбара (там же, где
# лого/слоган или разовое /announce) — та же механика ротации по времени,
# что и у советов (см. renderAnnounce() в map.js).
@router.message(Command("news_add"))
async def cmd_news_add(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return

    await state.clear()
    await state.set_state(AdminNewsForm.waiting_ru)
    await message.answer(t("admin_news_ask_ru", lang), reply_markup=admin_cancel_keyboard(lang))


@router.message(AdminNewsForm.waiting_ru, F.text)
async def got_news_ru(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    value = (message.text or "").strip()
    if not value:
        return

    await state.update_data(news_ru=value)
    await state.set_state(AdminNewsForm.waiting_uz)
    await message.answer(t("admin_news_ask_uz", lang), reply_markup=admin_cancel_keyboard(lang))


@router.message(AdminNewsForm.waiting_uz, F.text)
async def got_news_uz(message: Message, state: FSMContext, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    value = (message.text or "").strip()
    if not value:
        return

    data = await state.get_data()
    await add_news(value, data["news_ru"])
    await state.clear()
    await message.answer(t("admin_news_saved", lang), reply_markup=main_menu(lang))


@router.message(Command("news_list"))
async def cmd_news_list(message: Message, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return

    items = await get_all_news()
    if not items:
        await message.answer(t("admin_news_list_empty", lang))
        return

    lines = [f"#{item['id']} 🇷🇺 {esc(item['ru'])}\n    🇺🇿 {esc(item['uz'])}" for item in items]
    await message.answer("\n\n".join(lines))


@router.message(Command("news_del"))
async def cmd_news_del(message: Message, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip().isdigit():
        await message.answer(t("admin_news_del_usage", lang))
        return

    deleted = await delete_news(int(parts[1].strip()))
    await message.answer(t("admin_news_deleted" if deleted else "admin_news_not_found", lang))


# Модерация новых станций от обычных юзеров (см. bot/handlers/add_station.py
# и is_approved в database.py) — заявка видна только здесь, пока админ не
# нажмёт "Одобрить"/"Отклонить"; на публичную карту (get_all_stations)
# не попадает до одобрения.
@router.message(Command("pending"))
async def cmd_pending(message: Message, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return

    stations = await get_pending_stations()
    if not stations:
        await message.answer(t("admin_pending_empty", lang))
        return

    for station in stations:
        await message.answer(
            t(
                "admin_pending_item",
                lang,
                name=esc(station.name),
                fuel=FUEL_LABELS[station.fuel_type][lang],
                lat=round(station.latitude, 5),
                lng=round(station.longitude, 5),
                link=pending_map_link(station.latitude, station.longitude),
                dup="",
            ),
            disable_web_page_preview=True,
            reply_markup=admin_pending_keyboard(station.id, lang),
        )


@router.callback_query(F.data.startswith("pending_ok:"))
async def pending_approve(callback: CallbackQuery, lang: str, bot: Bot) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer(t("admin_not_allowed", lang), show_alert=True)
        return

    station_id = int(callback.data.split(":")[1])
    station = await get_station(station_id)
    if not station or not await approve_station(station_id):
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    await callback.message.edit_text(t("admin_pending_approved", lang))
    await callback.answer()
    if station.submitted_by:
        try:
            user_lang = await get_or_create_user_language(station.submitted_by)
            await bot.send_message(
                station.submitted_by,
                t("station_approved_notice", user_lang, name=esc(station.name)),
            )
        except Exception:
            logger.warning("could not notify submitter %s", station.submitted_by, exc_info=True)


@router.callback_query(F.data.startswith("pending_no:"))
async def pending_reject(callback: CallbackQuery, lang: str, bot: Bot) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer(t("admin_not_allowed", lang), show_alert=True)
        return

    station_id = int(callback.data.split(":")[1])
    station = await get_station(station_id)
    if not station or not await reject_station(station_id):
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    await callback.message.edit_text(t("admin_pending_rejected", lang))
    await callback.answer()
    if station.submitted_by:
        try:
            user_lang = await get_or_create_user_language(station.submitted_by)
            await bot.send_message(
                station.submitted_by,
                t("station_rejected_notice", user_lang, name=esc(station.name)),
            )
        except Exception:
            logger.warning("could not notify submitter %s", station.submitted_by, exc_info=True)


# ------------------------------------------------ защита от ложных отметок


def _parse_marks_filter(arg: str) -> tuple[int | None, int | None]:
    """'17' — заправка, 'u2001' — человек. Возвращает (station_id, user_id)."""
    arg = arg.strip().lower()
    if arg.startswith("u") and arg[1:].isdigit():
        return None, int(arg[1:])
    if arg.isdigit():
        return int(arg), None
    return None, None


@router.message(Command("marks"))
async def cmd_marks(message: Message, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return
    parts = (message.text or "").split(maxsplit=1)
    station_id, user_id = _parse_marks_filter(parts[1]) if len(parts) > 1 else (None, None)
    rows = await get_recent_marks(station_id=station_id, user_id=user_id, limit=20)
    if not rows:
        await message.answer(t("admin_marks_empty", lang) + t("admin_marks_hint", lang))
        return
    lines = [t("admin_marks_header", lang)]
    for r in rows:
        when = r["created_at"].astimezone(TASHKENT_TZ).strftime("%d.%m %H:%M")
        lines.append(
            t(
                "admin_marks_item",
                lang,
                time=when,
                name=esc(r["name"] or f"#{r['station_id']}"),
                fuel=FUEL_LABELS.get(r["fuel_type"], {}).get(lang, "?"),
                status=STATUS_DOT.get(r["status"], "⚪"),
                near=" 📍" if r["near"] else "",
                src=" 🗺" if r["source"] == "map" else "",
                user=r["user_id"],
            )
        )
    lines.append(t("admin_marks_hint", lang))
    await message.answer("\n".join(lines))


@router.message(Command("ban"))
async def cmd_ban(message: Message, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit() or (len(parts) > 2 and not parts[2].isdigit()):
        await message.answer(t("admin_ban_usage", lang))
        return
    target = int(parts[1])
    hours = min(int(parts[2]), 24 * 30) if len(parts) > 2 else 24
    if target == message.from_user.id:
        await message.answer(t("admin_ban_self", lang))
        return
    await set_banned(target, True)
    marks, stations = await revert_user_marks(target, hours)
    logger.warning("admin %s banned %s, reverted %s marks on %s stations", message.from_user.id, target, marks, stations)
    await message.answer(t("admin_banned", lang, user=target, marks=marks, stations=stations))


@router.message(Command("unban"))
async def cmd_unban(message: Message, lang: str) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(t("admin_not_allowed", lang))
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer(t("admin_unban_usage", lang))
        return
    await set_banned(int(parts[1]), False)
    logger.warning("admin %s unbanned %s", message.from_user.id, parts[1])
    await message.answer(t("admin_unbanned", lang, user=int(parts[1])))
