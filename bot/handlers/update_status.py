import asyncio
from html import escape as esc

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.database import (
    get_all_stations,
    get_favorite_user_ids_with_setting,
    get_or_create_user_language,
    get_station,
    get_user_marks_count,
    has_seen_queue_tip,
    mark_seen_queue_tip,
    update_station_status,
)
from bot.geo import haversine_km
from bot.handlers.status import _format_price
from bot.i18n import FUEL_LABELS, QUEUE_LABELS, STATUS_LABELS, get_title, is_button, step, t
from bot.keyboards import (
    benzin_grade_keyboard,
    fuel_group_keyboard,
    location_request_keyboard,
    main_menu,
    price_skip_keyboard,
    queue_size_keyboard,
    share_suggest_keyboard,
    status_choice_keyboard,
    stations_by_fuel_keyboard,
)

router = Router()

# Статусы, при которых считаем, что газа на заправке по сути нет — переход
# из любого из них в "working"/"queue" означает "газ появился" и будит
# уведомление подписавшимся на избранное (см. _maybe_notify_favorites).
NO_GAS_STATUSES = {"no_data", "closed", "low_fuel"}
GAS_AVAILABLE_STATUSES = {"working", "queue"}


class UpdateStatusForm(StatesGroup):
    choosing_group = State()
    choosing_station = State()
    waiting_price = State()


@router.message(F.text.func(lambda text: is_button("update", text)))
async def choose_group(message: Message, state: FSMContext, lang: str) -> None:
    stations = await get_all_stations()
    if not stations:
        await message.answer(t("status_empty", lang), reply_markup=main_menu(lang))
        return

    await state.clear()
    await state.set_state(UpdateStatusForm.choosing_group)
    await message.answer(
        t("update_choose_fuel", lang, step=step(1, 2, lang)),
        reply_markup=fuel_group_keyboard("upd_group", lang),
    )


@router.callback_query(UpdateStatusForm.choosing_group, F.data.startswith("upd_group:"))
async def pick_group(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    group = callback.data.split(":")[1]
    if group == "benzin":
        await callback.message.edit_text(
            t("choose_benzin_grade", lang),
            reply_markup=benzin_grade_keyboard("upd_fuel", lang),
        )
        await callback.answer()
        return
    await _show_station_pick(callback, state, lang, group)


@router.callback_query(UpdateStatusForm.choosing_group, F.data.startswith("upd_fuel:"))
async def pick_grade(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    fuel_type = callback.data.split(":")[1]
    await _show_station_pick(callback, state, lang, fuel_type)


async def _show_station_pick(
    callback: CallbackQuery, state: FSMContext, lang: str, fuel_type: str
) -> None:
    stations = [s for s in await get_all_stations() if s.fuel_type == fuel_type]
    await state.update_data(fuel_type=fuel_type)
    await state.set_state(UpdateStatusForm.choosing_station)
    if not stations:
        await callback.message.edit_text(
            t("status_empty_fuel", lang, fuel=FUEL_LABELS[fuel_type][lang])
        )
        await callback.answer()
        return
    await callback.message.edit_text(
        t("choose_station_for_update", lang, step=step(2, 2, lang)),
        reply_markup=stations_by_fuel_keyboard(stations, fuel_type, lang, "select_station"),
    )
    await callback.message.answer(
        t("send_location_prompt", lang), reply_markup=location_request_keyboard(lang)
    )
    await callback.answer()


@router.message(UpdateStatusForm.choosing_station, F.text.func(lambda text: is_button("cancel", text)))
async def cancel_update(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang))


@router.message(UpdateStatusForm.choosing_station, F.location)
async def nearest_for_update(message: Message, state: FSMContext, lang: str) -> None:
    data = await state.get_data()
    fuel_type = data["fuel_type"]
    stations = [s for s in await get_all_stations() if s.fuel_type == fuel_type]
    if not stations:
        await state.clear()
        await message.answer(
            t("status_empty_fuel", lang, fuel=FUEL_LABELS[fuel_type][lang]),
            reply_markup=main_menu(lang),
        )
        return

    user_lat, user_lon = message.location.latitude, message.location.longitude
    nearest = min(
        stations, key=lambda s: haversine_km(user_lat, user_lon, s.latitude, s.longitude)
    )

    await state.clear()
    await message.answer(
        t("nearest_station_found", lang, name=esc(nearest.name)), reply_markup=main_menu(lang)
    )
    await message.answer(
        t("choose_status_for_station", lang, step=step(2, 2, lang), name=esc(nearest.name)),
        reply_markup=status_choice_keyboard(nearest.id, lang),
    )


@router.callback_query(F.data == "noop")
async def noop(callback: CallbackQuery) -> None:
    await callback.answer()


@router.callback_query(F.data.startswith("select_station:"))
async def choose_status(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    station_id = int(callback.data.split(":")[1])
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    await state.clear()
    # Выбор станции из списка идёт параллельно с подсказкой "пришли
    # геолокацию" (физическая клавиатура location_request_keyboard,
    # отправленная в choose_station). Если пользователь выбрал станцию из
    # списка, а не прислал геолокацию, эта физическая клавиатура всё ещё
    # висит внизу экрана — без явного сброса на main_menu её "Отмена"
    # осталась бы нажимаемой, но ничего не делающей (нет обработчика для
    # неё вне состояния choosing), что выглядит как зависший бот.
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        t("nearest_station_found", lang, name=esc(station.name)), reply_markup=main_menu(lang)
    )
    await callback.message.answer(
        t("choose_status_for_station", lang, step=step(2, 2, lang), name=esc(station.name)),
        reply_markup=status_choice_keyboard(station_id, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("dispute:"))
async def dispute_status(callback: CallbackQuery, lang: str) -> None:
    station_id = int(callback.data.split(":")[1])
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    await callback.message.answer(
        t("dispute_prompt", lang, name=esc(station.name)),
        reply_markup=status_choice_keyboard(station_id, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("set_status:"))
async def set_status(callback: CallbackQuery, lang: str) -> None:
    _, station_id_str, status_key = callback.data.split(":")
    station_id = int(station_id_str)
    station = await get_station(station_id)
    if not station:
        await callback.answer(t("station_not_found", lang), show_alert=True)
        return

    text = t("ask_queue_size", lang)
    if not await has_seen_queue_tip(callback.from_user.id):
        text = t("queue_price_tip", lang) + text
        await mark_seen_queue_tip(callback.from_user.id)
    await callback.message.edit_text(
        text,
        reply_markup=queue_size_keyboard(station_id, status_key, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("queue_pick:"))
async def pick_queue(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    _, station_id_str, status_key, value = callback.data.split(":")
    station_id = int(station_id_str)

    await state.set_state(UpdateStatusForm.waiting_price)
    await state.update_data(
        station_id=station_id,
        status_key=status_key,
        queue_size=None if value == "skip" else value,
    )
    await callback.message.edit_text(
        t("ask_price", lang),
        reply_markup=price_skip_keyboard(station_id, status_key, value, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("price_skip:"))
async def skip_price(callback: CallbackQuery, state: FSMContext, lang: str, bot: Bot) -> None:
    _, station_id_str, status_key, queue_value = callback.data.split(":")
    station_id = int(station_id_str)
    queue_size = None if queue_value == "skip" else queue_value

    await state.clear()
    await _finalize_status_update(
        callback.message.edit_text,
        bot,
        lang,
        station_id=station_id,
        status_key=status_key,
        queue_size=queue_size,
        price=None,
        user_id=callback.from_user.id,
    )
    await callback.answer()


@router.message(UpdateStatusForm.waiting_price, F.text)
async def enter_price(message: Message, state: FSMContext, lang: str, bot: Bot) -> None:
    raw = message.text.strip().replace(" ", "").replace(",", ".")
    digits = "".join(ch for ch in raw if ch.isdigit() or ch == ".")
    try:
        price = float(digits)
        if price <= 0:
            raise ValueError("non-positive price")
    except ValueError:
        await message.answer(t("price_invalid", lang))
        return

    data = await state.get_data()
    await state.clear()
    await _finalize_status_update(
        message.answer,
        bot,
        lang,
        station_id=data["station_id"],
        status_key=data["status_key"],
        queue_size=data["queue_size"],
        price=price,
        user_id=message.from_user.id,
    )


async def _finalize_status_update(
    answer,
    bot: Bot,
    lang: str,
    *,
    station_id: int,
    status_key: str,
    queue_size: str | None,
    price: float | None,
    user_id: int,
) -> None:
    station = await get_station(station_id)
    if not station:
        await answer(t("station_not_found", lang))
        return

    old_effective_status = (
        "no_data" if (station.is_stale() or station.status == "unknown") else station.status
    )
    old_queue_size = station.queue_size
    old_price = station.price

    previous_views, _is_confirmation = await update_station_status(
        station_id, status_key, user_id, queue_size=queue_size, price=price
    )
    marks_count = await get_user_marks_count(user_id)

    status_label = STATUS_LABELS[status_key][lang]
    text = t("status_updated", lang, name=esc(station.name), status=status_label)

    if previous_views > 0:
        text += t("feedback_views", lang, n=previous_views)

    title = get_title(marks_count, lang)
    if title:
        text += t("title_line", lang, title=title, count=marks_count)

    text += f"\n\n{t('share_suggest', lang)}"
    await answer(text, reply_markup=share_suggest_keyboard(station_id, lang))

    # Каждый тип события — своя настройка (см. 🔔 "Уведомления" в "Ещё",
    # NOTIFY_FIELDS в database.py): пользователь мог включить только часть
    # из них, поэтому проверяем условие для каждого отдельно, а фильтрацию
    # по настройке делает get_favorite_user_ids_with_setting внутри.
    if old_effective_status in NO_GAS_STATUSES and status_key in GAS_AVAILABLE_STATUSES:
        asyncio.create_task(
            _notify_status_event(
                bot, station_id, station.name, status_key, "notify_available",
                "favorite_notification", reporter_id=user_id,
            )
        )

    if status_key == "closed" and old_effective_status != "closed":
        asyncio.create_task(
            _notify_status_event(
                bot, station_id, station.name, status_key, "notify_closed",
                "notify_closed_text", reporter_id=user_id,
            )
        )

    if queue_size and queue_size != old_queue_size:
        asyncio.create_task(
            _notify_queue_change(bot, station_id, station.name, queue_size, reporter_id=user_id)
        )

    if price is not None and price != old_price:
        asyncio.create_task(
            _notify_price_change(bot, station_id, station.name, price, reporter_id=user_id)
        )


async def _notify_status_event(
    bot: Bot,
    station_id: int,
    station_name: str,
    status_key: str,
    field: str,
    text_key: str,
    reporter_id: int,
) -> None:
    """Фоновая рассылка подписчикам избранного, у которых включена настройка
    `field` — запускается через asyncio.create_task, чтобы не задерживать
    ответ бота водителю, который только что отметил статус."""
    user_ids = await get_favorite_user_ids_with_setting(station_id, field)
    for uid in user_ids:
        if uid == reporter_id:
            continue
        try:
            user_lang = await get_or_create_user_language(uid)
            await bot.send_message(
                uid,
                t(
                    text_key,
                    user_lang,
                    name=esc(station_name),
                    status=STATUS_LABELS[status_key][user_lang],
                ),
            )
        except Exception:
            continue


async def _notify_queue_change(
    bot: Bot, station_id: int, station_name: str, queue_size: str, reporter_id: int
) -> None:
    user_ids = await get_favorite_user_ids_with_setting(station_id, "notify_queue")
    for uid in user_ids:
        if uid == reporter_id:
            continue
        try:
            user_lang = await get_or_create_user_language(uid)
            await bot.send_message(
                uid,
                t(
                    "notify_queue_changed",
                    user_lang,
                    name=esc(station_name),
                    queue=QUEUE_LABELS[queue_size][user_lang],
                ),
            )
        except Exception:
            continue


async def _notify_price_change(
    bot: Bot, station_id: int, station_name: str, price: float, reporter_id: int
) -> None:
    user_ids = await get_favorite_user_ids_with_setting(station_id, "notify_price")
    for uid in user_ids:
        if uid == reporter_id:
            continue
        try:
            user_lang = await get_or_create_user_language(uid)
            await bot.send_message(
                uid,
                t(
                    "notify_price_changed",
                    user_lang,
                    name=esc(station_name),
                    price=_format_price(price),
                ),
            )
        except Exception:
            continue
