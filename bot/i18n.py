"""
Простая локализация без внешних библиотек: все пользовательские тексты
лежат в словарях ниже, ключ языка — 'uz' (узбекский, латиница, язык по
умолчанию) или 'ru'.

Обращение к пользователю везде формальное — "Вы" на русском (siz-форма
глаголов на узбекском), а не "ты"/"sen". Это касается прямых обращений в
TEXTS; короткие названия кнопок в BUTTONS — именные/инфинитивные формы
("Добавить", "Qo'shish"), в них разница ты/Вы не выражается.

Сообщения отправляются с parse_mode=HTML (см. main.py), поэтому любой
пользовательский текст (название заправки, адрес) перед вставкой в t()
обязательно пропускается через esc(), иначе он может сломать разметку.

Этот модуль не содержит никакой логики бота — только тексты и мелкие
форматирующие хелперы. Это сделано специально: при переходе на Telegram
Mini App тот же словарь можно будет отдавать напрямую в веб-интерфейс
(как JSON), не переписывая тексты заново.
"""

LANGS = ("uz", "ru")
DEFAULT_LANG = "uz"

# Короткие названия кнопок главного меню — ядро интерфейса, поэтому
# максимально короткие и предметные (без вводных слов).
BUTTONS = {
    "status": {"uz": "📍 Zapravkalar", "ru": "📍 Заправки"},
    "nearest": {"uz": "🧭 Eng yaqini", "ru": "🧭 Ближайшая"},
    "update": {"uz": "✅ Holat belgilash", "ru": "✅ Отметить статус"},
    "add": {"uz": "➕ Qo'shish", "ru": "➕ Добавить"},
    "more": {"uz": "⚙️ Ko'proq", "ru": "⚙️ Ещё"},
    "how": {"uz": "ℹ️ Qanday ishlaydi", "ru": "ℹ️ Как это работает"},
    "profile": {"uz": "🏅 Mening hissam", "ru": "🏅 Мой вклад"},
    "cancel": {"uz": "⬅️ Bekor qilish", "ru": "⬅️ Отмена"},
    "choose_from_list": {"uz": "📋 Ro'yxatdan tanlash", "ru": "📋 Выбрать из списка"},
    "send_location": {"uz": "📍 Joylashuvni yuborish", "ru": "📍 Отправить геолокацию"},
    "route": {"uz": "🧭 Yo'l ko'rsatish", "ru": "🧭 Проложить маршрут"},
    "fav_add": {"uz": "☆ Sevimlilarga", "ru": "☆ В избранное"},
    "fav_remove": {"uz": "⭐ Sevimlida", "ru": "⭐ В избранном"},
    "share": {"uz": "📤 Ulashish", "ru": "📤 Поделиться"},
    "favorites": {"uz": "⭐ Sevimlilar", "ru": "⭐ Избранное"},
    "skip": {"uz": "➡️ O'tkazib yuborish", "ru": "➡️ Пропустить"},
    "map": {"uz": "🗺 Xarita", "ru": "🗺 Карта"},
    "map_open_telegram": {"uz": "📱 Telegram ichida ochish", "ru": "📱 Открыть в Telegram"},
    "map_open_browser": {"uz": "🌐 Brauzerda ochish", "ru": "🌐 Открыть в браузере"},
    "edit_name": {"uz": "✏️ Nomi", "ru": "✏️ Название"},
    "edit_address": {"uz": "📍 Manzili", "ru": "📍 Адрес"},
    "edit_fuel": {"uz": "⛽ Yoqilg'i turi", "ru": "⛽ Тип топлива"},
    "edit_location": {"uz": "🧭 Joylashuvi", "ru": "🧭 Координаты"},
    "edit_delete": {"uz": "🗑 Zapravkani o'chirish", "ru": "🗑 Удалить заправку"},
    "confirm_delete": {"uz": "🗑 Ha, o'chirish", "ru": "🗑 Да, удалить"},
    "dispute": {"uz": "❗️ Bu unday emas", "ru": "❗️ Это не так"},
}

# Названия языков для переключателя — показываем язык, НА КОТОРЫЙ переключаем
# (не текущий), чтобы кнопка сразу отвечала на вопрос "куда она меня денёт".
LANG_NAMES = {"uz": "🇺🇿 O'zbekcha", "ru": "🇷🇺 Русский"}


def btn(key: str, lang: str) -> str:
    return BUTTONS[key][lang]


def is_button(key: str, text: str) -> bool:
    return text in (BUTTONS[key]["uz"], BUTTONS[key]["ru"])


def other_lang(lang: str) -> str:
    return "ru" if lang == "uz" else "uz"


FUEL_LABELS = {
    "metan": {"uz": "🔵 METAN", "ru": "🔵 МЕТАН"},
    "propan": {"uz": "🟠 PROPAN", "ru": "🟠 ПРОПАН"},
    "ai92": {"uz": "⛽ Benzin", "ru": "⛽ Бензин"},
}

STATUS_LABELS = {
    "working": {"uz": "🟢 Ishlayapti", "ru": "🟢 Работает"},
    "closed": {"uz": "🔴 Yopiq", "ru": "🔴 Закрыта"},
    "queue": {"uz": "🟡 Navbat bor", "ru": "🟡 Очередь"},
    "low_fuel": {"uz": "🟠 Yoqilg'i kam", "ru": "🟠 Мало топлива"},
}

STATUS_NO_DATA = {"uz": "⚪ Ma'lumot yo'q", "ru": "⚪ Нет свежих данных"}

QUEUE_LABELS = {
    "no": {"uz": "🟢 Navbat yo'q", "ru": "🟢 Очереди нет"},
    "small": {"uz": "🟡 Navbat kichik", "ru": "🟡 Очередь маленькая"},
    "big": {"uz": "🔴 Navbat katta", "ru": "🔴 Очередь большая"},
}

CONFIRMED_BADGE = {"uz": "<code>✅ tasdiqlangan</code>", "ru": "<code>✅ подтверждено</code>"}

BOT_USERNAME = "angrenzapravka_bot"

RANK_EMOJI = {1: "🥇", 2: "🥈", 3: "🥉"}


def rank_emoji(i: int) -> str:
    return RANK_EMOJI.get(i, f"{i}.")


# Пороги званий за вклад (по убыванию) — чем больше отметок статуса сделал
# пользователь, тем выше звание. Публичного рейтинга нет, только личный
# прогресс самого пользователя.
TITLES = [
    (100, {"uz": "Yo'l qahramoni", "ru": "Герой дорог"}),
    (20, {"uz": "Angren yordamchisi", "ru": "Помощник Ангрена"}),
    (5, {"uz": "Yangi boshlovchi", "ru": "Новичок"}),
]
TITLE_THRESHOLDS = sorted(threshold for threshold, _ in TITLES)


def get_title(marks_count: int, lang: str) -> str | None:
    for threshold, labels in TITLES:
        if marks_count >= threshold:
            return labels[lang]
    return None


def next_title_threshold(marks_count: int) -> int | None:
    for threshold in TITLE_THRESHOLDS:
        if marks_count < threshold:
            return threshold
    return None


def step(n: int, total: int, lang: str) -> str:
    label = "Qadam" if lang == "uz" else "Шаг"
    return f"{label} {n}/{total}."


TEXTS = {
    "welcome": {
        "uz": (
            "👋 Assalomu alaykum! 1 soniyada bilib oling: Angrenda qayerda "
            "metan, propan yoki benzin bor.\n\n"
            "Siz ham 2 bosishda boshqalarga yordam bera olasiz."
        ),
        "ru": (
            "👋 Здравствуйте! За секунду узнаете, где в Ангрене есть метан, "
            "пропан или бензин.\n\n"
            "А сами сможете помочь другим за 2 клика."
        ),
    },
    # Новогодняя обёртка приветствия — включается флагом FESTIVE_MODE
    # (bot/config.py), сам текст и логика ниже не меняются.
    "welcome_festive": {
        "uz": (
            "❄️🎄 Yangi yil muborak! 1 soniyada bilib oling: Angrenda qayerda "
            "metan, propan yoki benzin bor.\n\n"
            "Siz ham 2 bosishda boshqalarga yordam bera olasiz."
        ),
        "ru": (
            "❄️🎄 С Новым годом! За секунду узнаете, где в Ангрене есть метан, "
            "пропан или бензин.\n\n"
            "А сами сможете помочь другим за 2 клика."
        ),
    },
    "lang_changed": {
        "uz": "✅ Til: 🇺🇿 O'zbekcha",
        "ru": "✅ Язык: 🇷🇺 Русский",
    },
    "how_it_works": {
        "uz": (
            "ℹ️ <b>Qanday ishlaydi:</b>\n\n"
            "📍 Zapravkalar — barcha zapravkalar va ularning holati.\n"
            "🧭 Eng yaqini — yoqilg'i turini tanlang, joylashuvingizni "
            "yuboring — eng yaqin ishlayotgan zapravkagacha yo'nalish "
            "olasiz.\n"
            "✅ Holat belgilash — hozir zapravkadamisiz? Holatini "
            "belgilang, tekshirmasdan darhol yangilanadi.\n"
            "➕ Qo'shish — kerakli zapravka ro'yxatda yo'qmi? O'zingiz "
            "qo'shing.\n\n"
            "Agar bir xil holatni ikki haydovchi tasdiqlasa, karta ✅ "
            "belgisi bilan ko'rinadi — bu holatga ishonish mumkinligini "
            "bildiradi.\n\n"
            "Holat 3 soatdan keyin eskiradi va «ma'lumot yo'q» bo'lib "
            "ko'rinadi."
        ),
        "ru": (
            "ℹ️ <b>Как это работает:</b>\n\n"
            "📍 Заправки — список всех заправок и их статус.\n"
            "🧭 Ближайшая — выберите топливо, пришлите геолокацию — "
            "получите маршрут до ближайшей рабочей заправки.\n"
            "✅ Отметить статус — Вы на заправке? Отметьте статус, он "
            "обновится сразу, без проверки.\n"
            "➕ Добавить — нужной заправки нет в списке? Добавьте её сами.\n\n"
            "Если один и тот же статус подтвердили двое разных водителей, "
            "на карточке появится отметка ✅ — значит, статусу можно "
            "доверять.\n\n"
            "Статус устаревает через 3 часа и помечается как «нет данных»."
        ),
    },
    "more_menu_title": {
        "uz": "⚙️ Qo'shimcha:",
        "ru": "⚙️ Дополнительно:",
    },
    "status_empty": {
        "uz": (
            "Hali hech qanday zapravka qo'shilmagan.\n"
            "➕ «Qo'shish» orqali birinchisini qo'shing — bu yarim daqiqa "
            "oladi."
        ),
        "ru": (
            "Заправок пока нет в списке.\n"
            "Добавьте первую через ➕ «Добавить» — это займёт полминуты."
        ),
    },
    "updated_just_now": {"uz": "hozirgina yangilangan", "ru": "обновлено только что"},
    "updated_minutes_ago": {"uz": "{n} daqiqa oldin yangilangan", "ru": "обновлено {n} мин назад"},
    "updated_hours_ago": {"uz": "{n} soat oldin yangilangan", "ru": "обновлено {n} ч назад"},
    "choose_station_for_update": {
        "uz": "{step} Qaysi zapravkadasiz? Ro'yxatdan tanlang yoki joylashuvingizni yuboring.",
        "ru": "{step} На какой Вы заправке? Выберите из списка или пришлите геолокацию.",
    },
    "nearest_station_found": {
        "uz": "📍 Eng yaqin zapravka:\n⛽ <b>{name}</b>",
        "ru": "📍 Ближайшая заправка:\n⛽ <b>{name}</b>",
    },
    "choose_status_for_station": {
        "uz": "{step} ⛽ <b>{name}</b>\n\nHozirgi holatni tanlang:",
        "ru": "{step} ⛽ <b>{name}</b>\n\nВыберите текущий статус:",
    },
    "dispute_prompt": {
        "uz": "❗️ ⛽ <b>{name}</b>\n\nRahmat, tekshirib ko'rdingiz! Hozirgi holatni qanday deb bilasiz?",
        "ru": "❗️ ⛽ <b>{name}</b>\n\nСпасибо, что проверили! Каким видите статус на самом деле?",
    },
    "status_updated": {
        "uz": "✅ Rahmat! Holat yangilandi.\n\n⛽ <b>{name}</b> — {status}",
        "ru": "✅ Спасибо! Статус обновлён.\n\n⛽ <b>{name}</b> — {status}",
    },
    "feedback_views": {
        "uz": "\n\n👀 Avvalgi belgingizga {n} ta haydovchi qaradi — foydali bo'ldingiz!",
        "ru": "\n\n👀 Вашу прошлую отметку увидели {n} водителей — не зря старались!",
    },
    "title_line": {
        "uz": "\n\n🏅 Yangi unvon: <b>{title}</b> ({count} ta belgi). Davom eting!",
        "ru": "\n\n🏅 Новое звание: <b>{title}</b> (отметок: {count}). Так держать!",
    },
    "station_not_found": {
        "uz": "Bu zapravka topilmadi — ehtimol o'chirilgan. /menu orqali qaytadan boshlang.",
        "ru": "Эта заправка не найдена — возможно, её удалили. Начните заново через /menu.",
    },
    "send_location_prompt": {
        "uz": "📍 Joylashuvingizni yuboring — eng yaqin zapravkani topamiz.",
        "ru": "📍 Пришлите геолокацию — найдём ближайшую заправку.",
    },
    "nearest_choose_fuel": {
        "uz": "{step} Qaysi yoqilg'i kerak?",
        "ru": "{step} Какое топливо нужно?",
    },
    "nearest_send_location": {
        "uz": "{step} Endi joylashuvingizni yuboring:",
        "ru": "{step} Теперь пришлите геолокацию:",
    },
    "nearest_results_header": {
        "uz": "🧭 <b>Eng yaqin ishlayotgan zapravkalar:</b>",
        "ru": "🧭 <b>Ближайшие рабочие заправки:</b>",
    },
    "nearest_none_found": {
        "uz": (
            "😕 Yaqin atrofda ishlayotgan zapravka topilmadi.\n"
            "Mana eng yaqini (oxirgi ma'lum holati bilan):"
        ),
        "ru": (
            "😕 Рядом не нашлось рабочих заправок.\n"
            "Вот ближайшая (с последним известным статусом):"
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
        "uz": "{step} Zapravka nomi qanday? Masalan: AGZS «Nurafshon».",
        "ru": "{step} Как называется заправка? Например: АГЗС «Нурафшон».",
    },
    "add_name_empty": {
        "uz": "Nomini matn ko'rinishida yozing, iltimos.",
        "ru": "Пришлите название текстом, пожалуйста.",
    },
    "add_ask_fuel": {
        "uz": "{step} Bu yerda qanday yoqilg'i bor?",
        "ru": "{step} Какое топливо здесь есть?",
    },
    "add_ask_location": {
        "uz": (
            "{step} Topildi: {fuel}\n\n"
            "Joylashuvni yuboring: 📎 orqali Location, Yandex/Google Maps "
            "havolasi yoki shunchaki \"kenglik, uzunlik\" (masalan: 41.0123, 70.0456)."
        ),
        "ru": (
            "{step} Топливо: {fuel}\n\n"
            "Пришлите местоположение: 📎 геолокацию, ссылку на Яндекс/Google "
            "Карты или просто «широта, долгота» (например: 41.0123, 70.0456)."
        ),
    },
    "location_short_link": {
        "uz": (
            "😕 Bu — xaritaning qisqa havolasi («Поделиться» tugmasidan olingan), "
            "unda koordinata yo'q — ular faqat Yandex serverida ochilganda paydo bo'ladi.\n\n"
            "Buning o'rniga:\n"
            "• «Поделиться» oynasida havola ostida chiqqan sonlarni (masalan: "
            "41.0123, 70.0456) nusxalab yuboring;\n"
            "• yoki havolani brauzerda ochib, manzil satridagi TO'LIQ havolani "
            "(ll= bilan) nusxalab yuboring;\n"
            "• yoki 📎 orqali geolokatsiya yuboring."
        ),
        "ru": (
            "😕 Это короткая ссылка карты (из кнопки «Поделиться») — в ней нет "
            "координат, они подставляются только на сервере при переходе по ней.\n\n"
            "Вместо неё:\n"
            "• скопируйте числа под ссылкой в окне «Поделиться» (например: "
            "41.0123, 70.0456);\n"
            "• или откройте ссылку в браузере и скопируйте ПОЛНУЮ ссылку из "
            "адресной строки (с ll=);\n"
            "• или пришлите геолокацию через 📎."
        ),
    },
    "add_location_parse_failed": {
        "uz": (
            "😕 Joylashuvni aniqlab bo'lmadi. 📎 orqali geolokatsiya yuboring, "
            "yoki Yandex/Google Maps havolasini, yoki \"kenglik, uzunlik\" "
            "formatida yozing."
        ),
        "ru": (
            "😕 Не получилось распознать местоположение. Пришлите геолокацию "
            "через 📎, или ссылку на Яндекс/Google Карты, или в формате "
            "«широта, долгота»."
        ),
    },
    "add_need_location": {
        "uz": "📎 orqali joylashuv yuboring, matn emas.",
        "ru": "Пришлите геолокацию через 📎, а не текст.",
    },
    "add_done": {
        "uz": (
            "✅ Rahmat!\n⛽ <b>{name}</b> ({fuel}) ro'yxatga qo'shildi. "
            "Boshqa haydovchilarga foydali bo'ladi!"
        ),
        "ru": (
            "✅ Спасибо!\n⛽ <b>{name}</b> ({fuel}) добавлена в список. "
            "Пригодится другим водителям!"
        ),
    },
    "cancelled": {
        "uz": "Bekor qilindi. /menu — bosh menyu.",
        "ru": "Отменено. /menu — главное меню.",
    },
    "profile_count_line": {
        "uz": "📊 Siz {count} marta holat yangiladingiz.",
        "ru": "📊 Вы обновили статус {count} раз(а).",
    },
    "profile_title_line": {
        "uz": "🏅 Hozirgi unvoningiz: <b>{title}</b>.",
        "ru": "🏅 Ваше звание: <b>{title}</b>.",
    },
    "profile_next_title_line": {
        "uz": "Yana {remaining} marta yangilasangiz — birinchi unvoningizni olasiz!",
        "ru": "Ещё {remaining} раз — и Вы получите первое звание!",
    },
    "profile_zero": {
        "uz": (
            "Hali birorta ham holat yangilamadingiz.\n"
            "✅ «Holat belgilash» orqali boshlang!"
        ),
        "ru": (
            "Вы ещё ни разу не обновляли статус.\n"
            "✅ Начните через «Отметить статус»!"
        ),
    },
    "admin_not_allowed": {
        "uz": "⛔ Bu buyruq faqat administrator uchun.",
        "ru": "⛔ Эта команда только для администратора.",
    },
    "admin_pick_station_edit": {
        "uz": "✏️ Qaysi zapravkani tahrirlaymiz?",
        "ru": "✏️ Какую заправку редактируем?",
    },
    "admin_pick_station_delete": {
        "uz": "🗑 Qaysi zapravkani o'chiramiz?",
        "ru": "🗑 Какую заправку удаляем?",
    },
    "admin_choose_field": {
        "uz": "⛽ <b>{name}</b>\n\nNimani o'zgartiramiz?",
        "ru": "⛽ <b>{name}</b>\n\nЧто меняем?",
    },
    "admin_ask_name": {
        "uz": "Yangi nomini yozing:",
        "ru": "Пришлите новое название:",
    },
    "admin_ask_address": {
        "uz": "Yangi manzilni yozing:",
        "ru": "Пришлите новый адрес:",
    },
    "admin_ask_location": {
        "uz": (
            "Yangi joylashuvni yuboring: 📎 orqali Location, Yandex/Google "
            "Maps havolasi yoki \"kenglik, uzunlik\" (masalan: 41.0123, 70.0456)."
        ),
        "ru": (
            "Пришлите новое местоположение: 📎 геолокацию, ссылку на "
            "Яндекс/Google Карты или «широта, долгота» (например: 41.0123, 70.0456)."
        ),
    },
    "admin_location_parse_failed": {
        "uz": (
            "😕 Joylashuvni aniqlab bo'lmadi. 📎 orqali geolokatsiya yuboring, "
            "yoki Yandex/Google Maps havolasini, yoki \"kenglik, uzunlik\" "
            "formatida yozing."
        ),
        "ru": (
            "😕 Не получилось распознать местоположение. Пришлите геолокацию "
            "через 📎, или ссылку на Яндекс/Google Карты, или в формате "
            "«широта, долгота»."
        ),
    },
    "admin_field_updated": {
        "uz": "✅ Yangilandi.\n⛽ <b>{name}</b>",
        "ru": "✅ Обновлено.\n⛽ <b>{name}</b>",
    },
    "admin_delete_confirm": {
        "uz": "🗑 <b>{name}</b> ni rostdan o'chiramizmi? Bu amalni qaytarib bo'lmaydi.",
        "ru": "🗑 Точно удалить <b>{name}</b>? Это действие нельзя отменить.",
    },
    "admin_delete_done": {
        "uz": "🗑 O'chirildi: <b>{name}</b>.",
        "ru": "🗑 Удалено: <b>{name}</b>.",
    },
    "ask_queue_size": {
        "uz": "🚦 Navbat bormi? (ixtiyoriy)",
        "ru": "🚦 Какая очередь? (необязательно)",
    },
    "ask_price": {
        "uz": "💵 Narxini yozing (so'm/litr) yoki o'tkazib yuboring:",
        "ru": "💵 Пришлите цену (сум/литр) текстом или пропустите:",
    },
    "price_invalid": {
        "uz": "😕 Narxni raqam ko'rinishida yozing (masalan: 12000) yoki o'tkazib yuboring.",
        "ru": "😕 Пришлите цену числом (например: 12000) или пропустите.",
    },
    "price_line": {
        "uz": "\n   💵 {price} so'm/litr",
        "ru": "\n   💵 {price} сум/л",
    },
    "queue_line": {
        "uz": "\n   {queue}",
        "ru": "\n   {queue}",
    },
    "queue_price_tip": {
        "uz": "💡 Navbat va narxni ko'rsatish ixtiyoriy, lekin boshqalarga juda foydali.\n\n",
        "ru": "💡 Очередь и цена — необязательно, но очень помогает другим.\n\n",
    },
    "share_suggest": {
        "uz": "Bu ma'lumot boshqalarga ham kerak bo'lishi mumkin — ulashasizmi?",
        "ru": "Эта информация пригодится другим — поделитесь?",
    },
    "favorite_added": {
        "uz": "⭐ Sevimlilarga qo'shildi",
        "ru": "⭐ Добавлено в избранное",
    },
    "favorite_removed": {
        "uz": "☆ Sevimlilardan olib tashlandi",
        "ru": "☆ Убрано из избранного",
    },
    "favorites_toggle_title": {
        "uz": "⭐ Sevimlilarni belgilash uchun bosing (⭐ — sevimlida, ☆ — yo'q):",
        "ru": "⭐ Нажмите, чтобы добавить/убрать из избранного (⭐ — в избранном, ☆ — нет):",
    },
    "favorites_list_header": {
        "uz": "⭐ <b>Sevimli zapravkalaringiz:</b>",
        "ru": "⭐ <b>Ваши избранные заправки:</b>",
    },
    "favorites_empty": {
        "uz": "Hali sevimli zapravka tanlanmagan. Yuqoridagi ro'yxatdan ⭐ bosing.",
        "ru": "Избранных заправок пока нет. Нажмите ⭐ в списке выше, чтобы добавить.",
    },
    "share_ready": {
        "uz": "📤 Tayyor! Bu xabarni istalgan chatga forward qiling.",
        "ru": "📤 Готово! Перешлите это сообщение в любой чат.",
    },
    "share_text": {
        "uz": "⛽ {fuel} — <b>{name}</b>\n{status}{queue}{price}{age}\n\n{cta}\n🤖 @{bot_username}",
        "ru": "⛽ {fuel} — <b>{name}</b>\n{status}{queue}{price}{age}\n\n{cta}\n🤖 @{bot_username}",
    },
    "share_cta": {
        "uz": "Angrendagi barcha zapravkalarni shu yerdan bilib oling 👇",
        "ru": "Все заправки Ангрена — здесь 👇",
    },
    "map_menu_text": {
        "uz": (
            "🗺 Barcha zapravkalar xaritada — holat, navbat, narx va manzil "
            "bir joyda. Qanday ochamiz?"
        ),
        "ru": (
            "🗺 Все заправки на карте — статус, очередь, цена и адрес в "
            "одном месте. Как открыть?"
        ),
    },
    "favorite_notification": {
        "uz": (
            "🔔 Yaxshi xabar! Sevimli zapravkangizda gaz bor — hoziroq "
            "yo'lga chiqing!\n\n"
            "⛽ <b>{name}</b> — {status}"
        ),
        "ru": (
            "🔔 Хорошая новость! На избранной заправке снова есть газ — "
            "успейте, пока есть!\n\n"
            "⛽ <b>{name}</b> — {status}"
        ),
    },
}


def t(key: str, lang: str, **kwargs) -> str:
    text = TEXTS[key][lang]
    return text.format(**kwargs) if kwargs else text
