"""
Простая локализация без внешних библиотек: все тексты лежат в словарях
ниже, ключ языка — 'uz' (узбекский, латиница, язык по умолчанию) или 'ru'.

Сообщения отправляются с parse_mode=HTML (см. main.py), поэтому любой
пользовательский текст (название заправки, адрес) перед вставкой в t()
обязательно пропускается через esc(), иначе он может сломать разметку.
"""

from html import escape as esc

LANGS = ("uz", "ru")
DEFAULT_LANG = "uz"

BUTTONS = {
    "status": {"uz": "📍 Zapravkalar holati", "ru": "📍 Статус заправок"},
    "nearest": {"uz": "🧭 Eng yaqin ochiq zapravka", "ru": "🧭 Ближайшая открытая заправка"},
    "update": {"uz": "✅ Holatni yangilash", "ru": "✅ Обновить статус"},
    "add": {"uz": "➕ Zapravka qo'shish", "ru": "➕ Добавить заправку"},
    "how": {"uz": "ℹ️ Bu qanday ishlaydi", "ru": "ℹ️ Как это работает"},
    "lang": {"uz": "🇺🇿 O'zbekcha / 🇷🇺 Русский", "ru": "🇺🇿 O'zbekcha / 🇷🇺 Русский"},
    "cancel": {"uz": "⬅️ Bekor qilish", "ru": "⬅️ Отмена"},
    "choose_from_list": {"uz": "📋 Ro'yxatdan tanlash", "ru": "📋 Выбрать из списка"},
    "send_location": {"uz": "📍 Joylashuvni yuborish", "ru": "📍 Отправить геолокацию"},
    "route": {"uz": "🧭 Yandex Navigatorda ochish", "ru": "🧭 Открыть в Яндекс Навигаторе"},
    "skip": {"uz": "O'tkazib yuborish", "ru": "Пропустить"},
}


def btn(key: str, lang: str) -> str:
    return BUTTONS[key][lang]


def is_button(key: str, text: str) -> bool:
    return text in (BUTTONS[key]["uz"], BUTTONS[key]["ru"])


FUEL_LABELS = {
    "metan": {"uz": "🔵 METAN", "ru": "🔵 МЕТАН"},
    "propan": {"uz": "🟠 PROPAN", "ru": "🟠 ПРОПАН"},
    "ai92": {"uz": "⛽ AI-92", "ru": "⛽ АИ-92"},
}

STATUS_LABELS = {
    "working": {"uz": "🟢 Ishlayapti", "ru": "🟢 Работает"},
    "closed": {"uz": "🔴 Yopiq", "ru": "🔴 Закрыта"},
    "queue": {"uz": "🟡 Navbat bor", "ru": "🟡 Очередь"},
    "low_fuel": {"uz": "🟠 Yoqilg'i kam", "ru": "🟠 Мало топлива"},
}

STATUS_NO_DATA = {"uz": "⚪ Ma'lumot yo'q", "ru": "⚪ Нет свежих данных"}

RANK_EMOJI = {1: "🥇", 2: "🥈", 3: "🥉"}


def rank_emoji(i: int) -> str:
    return RANK_EMOJI.get(i, f"{i}.")

TITLES = [
    (100, {"uz": "Yo'l qahramoni", "ru": "Герой дорог"}),
    (20, {"uz": "Angren yordamchisi", "ru": "Помощник Ангрена"}),
    (5, {"uz": "Yangi boshlovchi", "ru": "Новичок"}),
]


def get_title(marks_count: int, lang: str) -> str | None:
    for threshold, labels in TITLES:
        if marks_count >= threshold:
            return labels[lang]
    return None


TEXTS = {
    "welcome": {
        "uz": (
            "👋 Salom! Bu — Angren zapravkalari holati boti.\n"
            "Metan, propan va AI-92 qayerda ishlayotganini ko'rasiz va "
            "o'zingiz joylashgan zapravka holatini 2 ta bosishda yangilashingiz mumkin."
        ),
        "ru": (
            "👋 Привет! Это бот статусов заправок Ангрена.\n"
            "Смотри, где сейчас работает метан, пропан и АИ-92, и сам обнови "
            "статус заправки, где ты сейчас находишься, за 2 клика."
        ),
    },
    "lang_changed": {
        "uz": "Til tanlandi: 🇺🇿 O'zbekcha",
        "ru": "Язык выбран: 🇷🇺 Русский",
    },
    "how_it_works": {
        "uz": (
            "ℹ️ Bu qanday ishlaydi:\n\n"
            "1. «📍 Zapravkalar holati» — shahardagi barcha zapravkalar va ularning holati.\n"
            "2. «🧭 Eng yaqin ochiq zapravka» — yoqilg'i turini tanlang, joylashuvingizni yuboring — "
            "eng yaqin ishlayotgan zapravkagacha yo'nalish olasiz.\n"
            "3. «✅ Holatni yangilash» — agar hozir zapravkadasiz, holatini belgilang. "
            "Holat darhol yangilanadi, tekshirmasdan.\n"
            "4. Holat 3 soatdan keyin eskirgan hisoblanadi va «ma'lumot yo'q» deb ko'rsatiladi.\n"
            "5. «➕ Zapravka qo'shish» — agar kerakli zapravka ro'yxatda bo'lmasa, o'zingiz qo'shing."
        ),
        "ru": (
            "ℹ️ Как это работает:\n\n"
            "1. «📍 Статус заправок» — список всех заправок города и их текущий статус.\n"
            "2. «🧭 Ближайшая открытая заправка» — выбери тип топлива, отправь геолокацию — "
            "получишь маршрут до ближайшей работающей заправки.\n"
            "3. «✅ Обновить статус» — если ты сейчас на заправке, отметь статус. "
            "Статус обновляется сразу, без проверки.\n"
            "4. Статус считается устаревшим через 3 часа и помечается как «нет данных».\n"
            "5. «➕ Добавить заправку» — если нужной заправки нет в списке, добавь её сам."
        ),
    },
    "status_empty": {
        "uz": "Zapravkalar ro'yxati hali bo'sh. «➕ Zapravka qo'shish» orqali birinchisini qo'shing.",
        "ru": "Список заправок пуст. Добавь первую через «➕ Добавить заправку».",
    },
    "updated_just_now": {"uz": "hozirgina yangilangan", "ru": "обновлено только что"},
    "updated_minutes_ago": {"uz": "{n} daqiqa oldin yangilangan", "ru": "обновлено {n} мин назад"},
    "updated_hours_ago": {"uz": "{n} soat oldin yangilangan", "ru": "обновлено {n} ч назад"},
    "choose_station_for_update": {
        "uz": "🚗 Qaysi zapravkadasiz? Ro'yxatdan tanlang yoki joylashuvingizni yuboring:",
        "ru": "🚗 Выбери заправку, на которой ты сейчас находишься, или отправь геолокацию:",
    },
    "nearest_station_found": {
        "uz": "📍 Eng yaqin zapravka:\n⛽ <b>{name}</b>",
        "ru": "📍 Ближайшая заправка:\n⛽ <b>{name}</b>",
    },
    "choose_status_for_station": {
        "uz": "⛽ <b>{name}</b>\n\nHozirgi holatni tanlang:",
        "ru": "⛽ <b>{name}</b>\n\nВыбери текущий статус:",
    },
    "status_updated": {
        "uz": "✅ Rahmat, holat yangilandi!\n\n⛽ <b>{name}</b> — {status}",
        "ru": "✅ Спасибо, статус обновлён!\n\n⛽ <b>{name}</b> — {status}",
    },
    "feedback_views": {
        "uz": "\n\n👀 Sening oldingi belgingga {n} ta haydovchi qaradi.",
        "ru": "\n\n👀 Твою предыдущую отметку посмотрели {n} водителей.",
    },
    "title_line": {
        "uz": "\n\n🏅 Sizning unvoningiz: {title} ({count} ta belgi).",
        "ru": "\n\n🏅 Твоё звание: {title} (отметок: {count}).",
    },
    "station_not_found": {
        "uz": "Zapravka topilmadi, ehtimol o'chirilgan.",
        "ru": "Заправка не найдена, возможно её удалили.",
    },
    "send_location_prompt": {
        "uz": "📍 Joylashuvingizni yuboring — eng yaqin zapravkani taklif qilamiz.",
        "ru": "📍 Отправь геолокацию — предложим ближайшую заправку.",
    },
    "nearest_choose_fuel": {
        "uz": "Qaysi yoqilg'i turi kerak?",
        "ru": "Какой тип топлива нужен?",
    },
    "nearest_send_location": {
        "uz": "📍 Endi joylashuvingizni yuboring:",
        "ru": "📍 Теперь отправь геолокацию:",
    },
    "nearest_results_header": {
        "uz": "🧭 <b>Eng yaqin ishlayotgan zapravkalar:</b>",
        "ru": "🧭 <b>Ближайшие работающие заправки:</b>",
    },
    "nearest_none_found": {
        "uz": (
            "😕 Yaqin atrofda ishlayotgan (🟢) zapravka topilmadi.\n"
            "Eng yaqin zapravka (oxirgi ma'lum holati ko'rsatilgan):"
        ),
        "ru": (
            "😕 Поблизости не нашлось заправок со статусом «Работает».\n"
            "Вот ближайшая заправка (с последним известным статусом):"
        ),
    },
    "nearest_item": {
        "uz": "{medal} ⛽ <b>{name}</b>\n📏 {dist} km{address}",
        "ru": "{medal} ⛽ <b>{name}</b>\n📏 {dist} км{address}",
    },
    "nearest_item_address": {
        "uz": "\n📍 {address}",
        "ru": "\n📍 {address}",
    },
    "add_ask_name": {
        "uz": "Zapravka nomi qanday? Nomini yozing (masalan: AGZS «Nurafshon»).",
        "ru": "Как называется заправка? Напиши название (например: АГЗС «Нурафшон»).",
    },
    "add_name_empty": {
        "uz": "Iltimos, nomini matn ko'rinishida yuboring.",
        "ru": "Пришли, пожалуйста, название текстом.",
    },
    "add_ask_fuel": {
        "uz": "Bu yerda qanday yoqilg'i bor?",
        "ru": "Какое топливо на этой заправке?",
    },
    "add_ask_location": {
        "uz": (
            "Topildi: {fuel}\n\n"
            "Endi zapravka joylashuvini yuboring: 📎 (skrepka) → Location. "
            "Manzil matn ko'rinishida qabul qilinmaydi — koordinatalar kerak."
        ),
        "ru": (
            "Топливо: {fuel}\n\n"
            "Теперь пришли геолокацию заправки: 📎 (скрепка) → Локация. "
            "Адрес текстом не принимается — нужны координаты."
        ),
    },
    "add_need_location": {
        "uz": "Iltimos, 📎 orqali Location yuboring (matn emas).",
        "ru": "Пожалуйста, пришли именно геолокацию через 📎 (не текст).",
    },
    "add_done": {
        "uz": "✅ Rahmat!\n⛽ <b>{name}</b> ({fuel}) ro'yxatga qo'shildi.",
        "ru": "✅ Спасибо!\n⛽ <b>{name}</b> ({fuel}) добавлена в список.",
    },
    "cancelled": {
        "uz": "Bekor qilindi.",
        "ru": "Отменено.",
    },
}


def t(key: str, lang: str, **kwargs) -> str:
    text = TEXTS[key][lang]
    return text.format(**kwargs) if kwargs else text
