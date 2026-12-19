"""
Все тексты бота: 'uz' (узбекский, латиница, язык по умолчанию) и 'ru'.

Правила:
- Обращение формальное: «Вы» по-русски, siz-форма по-узбекски.
- Узбекская латиница по официальным правилам: oʻ и gʻ пишутся с ʻ
  (U+02BB), а разделительный знак (maʼlumot, eʼlon) — ʼ (U+02BC).
  Обычный апостроф ' в узбекских текстах не используем.
- parse_mode=HTML: всё, что ввёл пользователь (название заправки и т.п.),
  перед вставкой в t() пропускается через html.escape.
- Этот модуль — только тексты и маленькие помощники форматирования,
  без логики бота.
"""

import re

LANGS = ("uz", "ru")
DEFAULT_LANG = "uz"

BOT_USERNAME = "angrenzapravka_bot"

# --------------------------------------------------------------- кнопки

BUTTONS = {
    # главное меню (reply-клавиатура)
    "status": {"uz": "⛽ Zapravkalar", "ru": "⛽ Заправки"},
    "nearest": {"uz": "🧭 Eng yaqini", "ru": "🧭 Ближайшая"},
    "update": {"uz": '✅ Statusni belgilash', "ru": "✅ Отметить статус"},
    "map": {"uz": "🗺 Xarita", "ru": "🗺 Карта"},
    "add": {"uz": "➕ Qoʻshish", "ru": "➕ Добавить"},
    "more": {"uz": "⚙️ Yana", "ru": "⚙️ Ещё"},
    # клавиатура запроса геолокации
    "send_location": {"uz": "📍 Joylashuvni yuborish", "ru": "📍 Отправить геолокацию"},
    "choose_from_list": {"uz": "📋 Roʻyxatdan tanlash", "ru": "📋 Выбрать из списка"},
    "cancel": {"uz": "⬅️ Orqaga", "ru": "⬅️ Назад"},
    # inline
    "back": {"uz": "⬅️ Orqaga", "ru": "⬅️ Назад"},
    "route": {"uz": '🧭 Yoʻnalish', "ru": "🧭 Маршрут"},
    "fav_add": {"uz": '☆ Sevimlilarga qoʻshish', "ru": "☆ В избранное"},
    "fav_remove": {"uz": "⭐ Sevimlilarda", "ru": "⭐ В избранном"},
    "share": {"uz": "📤 Ulashish", "ru": "📤 Поделиться"},
    "mark_here": {"uz": "✅ Statusni belgilash", "ru": "✅ Отметить статус"},
    "mark_other": {"uz": "✅ {fuel} holatini ham belgilash", "ru": "✅ Отметить и {fuel}"},
    "add_queue": {"uz": "👥 Navbat", "ru": "👥 Очередь"},
    "add_price": {"uz": "💵 Narx", "ru": "💵 Цена"},
    "done": {"uz": "👌 Tayyor", "ru": "👌 Готово"},
    "open_map": {"uz": "🗺 Xaritani ochish", "ru": "🗺 Открыть карту"},
    "open_map_browser": {"uz": '🌐 Brauzerda ochish', "ru": "🌐 В браузере"},
    "favorites": {"uz": "⭐ Sevimlilar", "ru": "⭐ Избранное"},
    "profile": {"uz": "🏅 Mening hissam", "ru": "🏅 Мой вклад"},
    "notifications": {"uz": "🔔 Bildirishnomalar", "ru": "🔔 Уведомления"},
    "how": {"uz": 'ℹ️ Qanday ishlaydi?', "ru": "ℹ️ Как это работает"},
    "fav_edit": {"uz": '✏️ Roʻyxatni tahrirlash', "ru": "✏️ Изменить список"},
    "notify_label_available": {"uz": "Yoqilgʻi yana paydo boʻldi", "ru": "Топливо снова появилось"},
    "notify_label_closed": {"uz": "Zapravka yopildi", "ru": "Заправка закрылась"},
    "notify_label_queue": {"uz": "Navbat oʻzgardi", "ru": "Изменилась очередь"},
    "notify_label_price": {"uz": 'Narx pasaydi', "ru": "Цена снизилась"},
    "yes": {"uz": "✅ Ha", "ru": "✅ Да"},
    "no": {"uz": "❌ Yoʻq", "ru": "❌ Нет"},
    "pending_approve": {"uz": "✅ Tasdiqlash", "ru": "✅ Одобрить"},
    "pending_reject": {"uz": "🗑 Rad etish", "ru": "🗑 Отклонить"},
    "edit_name": {"uz": "✏️ Nomi", "ru": "✏️ Название"},
    "edit_address": {"uz": "📍 Manzili", "ru": "📍 Адрес"},
    "edit_fuel": {"uz": "⛽ Yoqilgʻi turi", "ru": "⛽ Тип топлива"},
    "edit_location": {"uz": "🧭 Joylashuvi", "ru": "🧭 Координаты"},
    "edit_delete": {"uz": "🗑 Oʻchirish", "ru": "🗑 Удалить"},
    "confirm_delete": {"uz": "🗑 Ha, oʻchirilsin", "ru": "🗑 Да, удалить"},
    "cancel_inline": {"uz": "⬅️ Bekor qilish", "ru": "⬅️ Отмена"},
}

# Старые подписи кнопок (до обновления) — у кого-то они ещё висят внизу
# экрана, нажатие должно работать, а не молчать.
LEGACY_BUTTONS = {
    "add": ("➕ Qo'shish",),
    "more": ("⚙️ Ko'proq",),
    "update": ("✅ Holat belgilash", "✅ Holatni belgilash"),
    "cancel": ("⬅️ Bekor qilish", "⬅️ Отмена"),
    "choose_from_list": ("📋 Ro'yxatdan tanlash",),
}

LANG_NAMES = {"uz": "🇺🇿 Oʻzbekcha", "ru": "🇷🇺 Русский"}


def btn(key: str, lang: str) -> str:
    return BUTTONS[key][lang]


def is_button(key: str, text: str | None) -> bool:
    if not text:
        return False
    return text in (BUTTONS[key]["uz"], BUTTONS[key]["ru"]) or text in LEGACY_BUTTONS.get(key, ())


MENU_BUTTON_KEYS = ("status", "nearest", "update", "map", "add", "more")


def is_menu_button(text: str | None) -> bool:
    return any(is_button(k, text) for k in MENU_BUTTON_KEYS)


def other_lang(lang: str) -> str:
    return "ru" if lang == "uz" else "uz"


# ------------------------------------------------------- топливо и статусы

FUEL_LABELS = {
    "metan": {"uz": "Metan", "ru": "Метан"},
    "propan": {"uz": "Propan", "ru": "Пропан"},
    "ai92": {"uz": "AI-92", "ru": "АИ-92"},
    "ai95": {"uz": "AI-95", "ru": "АИ-95"},
}

FUEL_GROUP_LABELS = {
    "metan": {"uz": "🔵 Metan", "ru": "🔵 Метан"},
    "propan": {"uz": "🟤 Propan", "ru": "🟤 Пропан"},
    "benzin": {"uz": "⛽ Benzin", "ru": "⛽ Бензин"},
}

STATUS_LABELS = {
    "working": {"uz": "🟢 Ishlayapti", "ru": "🟢 Работает"},
    "closed": {"uz": "🔴 Yopiq", "ru": "🔴 Закрыта"},
    "queue": {"uz": "🟣 Navbat bor", "ru": "🟣 Очередь"},
    "low_fuel": {"uz": "🟠 Yoqilgʻi kam", "ru": "🟠 Мало топлива"},
}
STATUS_NO_DATA = {"uz": "⚪ Yangi maʼlumot yoʻq", "ru": "⚪ Нет свежих данных"}

STATUS_DOT = {"working": "🟢", "closed": "🔴", "queue": "🟣", "low_fuel": "🟠"}
STATUS_DOT_NO_DATA = "⚪"

# Цвет кнопки статуса (Bot API 9.4+, старые приложения покажут обычную).
STATUS_BUTTON_STYLE = {"working": "success", "closed": "danger", "queue": "primary"}


def status_dot(status: str, is_stale: bool) -> str:
    if is_stale or status not in STATUS_DOT:
        return STATUS_DOT_NO_DATA
    return STATUS_DOT[status]


def status_label(effective_status: str, lang: str) -> str:
    if effective_status in STATUS_LABELS:
        return STATUS_LABELS[effective_status][lang]
    return STATUS_NO_DATA[lang]


QUEUE_LABELS = {
    "no": {"uz": "Navbat yoʻq", "ru": "Очереди нет"},
    "small": {"uz": 'Navbat qisqa', "ru": "Небольшая очередь"},
    "big": {"uz": 'Navbat uzun', "ru": "Большая очередь"},
}

PRICE_UNITS = {
    "m3": {"uz": "m³", "ru": "м³"},
    "l": {"uz": "litr", "ru": "л"},
}


def price_unit(fuel_type: str, lang: str) -> str:
    from bot.config import PRICE_UNIT_M3

    return PRICE_UNITS["m3" if fuel_type in PRICE_UNIT_M3 else "l"][lang]


def format_price(price: float) -> str:
    """12000 → «12 000» (неразрывный пробел)."""
    return f"{price:,.0f}".replace(",", " ")


def format_distance(km: float, lang: str) -> str:
    if km < 1:
        meters = int(round(km * 1000 / 10.0) * 10)
        return f"{meters} m" if lang == "uz" else f"{meters} м"
    value = f"{km:.1f}".replace(".", ",")
    return f"{value} km" if lang == "uz" else f"{value} км"


def age_text(minutes: float | None, lang: str) -> str:
    if minutes is None:
        return ""
    m = int(minutes)
    if m < 1:
        return "hozirgina" if lang == "uz" else "только что"
    if m < 60:
        return f"{m} daqiqa oldin" if lang == "uz" else f"{m} мин назад"
    h = m // 60
    if h < 24:
        return f"{h} soat oldin" if lang == "uz" else f"{h} ч назад"
    d = h // 24
    return f"{d} kun oldin" if lang == "uz" else f"{d} дн. назад"


RANK_EMOJI = {1: "🥇", 2: "🥈", 3: "🥉"}


def rank_emoji(i: int) -> str:
    return RANK_EMOJI.get(i, f"{i}.")


TITLES = [
    (100, {"uz": "Yoʻl qahramoni", "ru": "Герой дорог"}),
    (20, {"uz": "Angren yordamchisi", "ru": "Помощник Ангрена"}),
    (5, {"uz": "Faol haydovchi", "ru": "Активный водитель"}),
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
    return f"{n}/{total}"


# Описание бота в Telegram (экран до нажатия «Старт» и профиль бота).
BOT_DESCRIPTION = {
    "uz": (
        (
        'Angrenda metan, propan va benzin qayerda borligini haydovchilarning oʻzi belgilaydi.\n'
        '\n'
        '⛽ Zapravkalar holati: ishlayapti, yopiq, navbat bor yoki yoqilgʻi kam\n'
        '🧭 Eng yaqin ishlayotgan zapravka va unga borish yoʻnalishi\n'
        '✅ Zapravkada boʻlsangiz, 3 marta bosib holatni belgilang\n'
        '🗺 Barcha zapravkalar xaritada\n'
        '\n'
        'Bepul. Reklamasiz.'
    )
    ),
    "ru": (
        "Где в Ангрене есть метан, пропан и бензин — отмечают сами водители.\n\n"
        "⛽ Статус заправок: работает, закрыта, очередь, мало топлива\n"
        "🧭 Ближайшая рабочая заправка и маршрут\n"
        "✅ Вы на заправке? Отметьте статус в 3 нажатия\n"
        "🗺 Всё на карте\n\n"
        "Бесплатно. Без рекламы."
    ),
}
BOT_SHORT_DESCRIPTION = {
    "uz": (
        'Angren zapravkalarida metan, propan yoki benzin borligini haydovchilarning oʻzi belgilaydi.'
    ),
    "ru": "Заправки Ангрена: есть ли метан, пропан, бензин — отмечают водители.",
}
COMMANDS = {
    "start": {"uz": "Boshlash", "ru": "Начать"},
    "menu": {"uz": "Bosh menyu", "ru": "Главное меню"},
    "map": {"uz": "Xarita", "ru": "Карта"},
    "help": {"uz": 'Qanday ishlaydi?', "ru": "Как это работает"},
    "profile": {"uz": "Mening hissam", "ru": "Мой вклад"},
    "lang": {"uz": "Tilni oʻzgartirish", "ru": "Сменить язык"},
}
ADMIN_COMMANDS = {
    "pending": {"uz": 'Tekshirilayotgan arizalar', "ru": "Заявки на проверку"},
    "stats": {"uz": "Statistika", "ru": "Статистика"},
    "edit": {"uz": "Zapravkani tahrirlash", "ru": "Редактировать заправку"},
    "delete": {"uz": "Zapravkani oʻchirish", "ru": "Удалить заправку"},
    "announce": {"uz": 'Eʼlon joylashtirish', "ru": "Поставить объявление"},
    "announce_clear": {"uz": "Eʼlonni olib tashlash", "ru": "Снять объявление"},
    "tip_add": {"uz": "Maslahat qoʻshish", "ru": "Добавить совет"},
    "tip_list": {"uz": 'Maslahatlar roʻyxati', "ru": "Список советов"},
    "tip_del": {"uz": "Maslahatni oʻchirish", "ru": "Удалить совет"},
    "news_add": {"uz": "Yangilik qoʻshish", "ru": "Добавить новость"},
    "news_list": {"uz": 'Yangiliklar roʻyxati', "ru": "Список новостей"},
    "news_del": {"uz": "Yangilikni oʻchirish", "ru": "Удалить новость"},
    "myid": {"uz": 'Telegram ID raqamim', "ru": "Мой ID"},
    "marks": {"uz": 'Soʻnggi belgilar', "ru": "Последние отметки"},
    "ban": {"uz": 'Holat belgilashni taqiqlash', "ru": "Запретить отмечать"},
    "unban": {"uz": 'Taqiqni bekor qilish', "ru": "Снять запрет"},
}
MENU_BUTTON_TEXT = "Xarita · Карта"


TEXTS = {
    # ------------------------------------------------------------ старт
    "choose_lang": {
        "uz": "🇺🇿 Tilni tanlang\n🇷🇺 Выберите язык",
        "ru": "🇺🇿 Tilni tanlang\n🇷🇺 Выберите язык",
    },
    "welcome": {
        "uz": (
            (
            '👋 Assalomu alaykum!\n'
            '\n'
            'Angrenda metan, propan va benzin qayerda borligini shu yerdan bilib olishingiz mumkin. Maʼlumotlarni haydovchilarning oʻzi kiritadi.\n'
            '\n'
            '⛽ <b>Zapravkalar</b> — joriy holat\n'
            '🧭 <b>Eng yaqini</b> — yaqin atrofdagi ishlayotgan zapravka\n'
            '✅ <b>Statusni belgilash</b> — zapravkada boʻlsangiz, 3 marta bosib, boshqalarga yordam bering\n'
            '🗺 <b>Xarita</b> — barcha zapravkalar bitta xaritada\n'
            '\n'
            'Quyidagi tugmalardan birini tanlang 👇'
        )
        ),
        "ru": (
            "👋 Здравствуйте!\n\n"
            "Здесь видно, где в Ангрене есть метан, пропан и бензин. "
            "Статусы отмечают сами водители.\n\n"
            "⛽ <b>Заправки</b> — текущие статусы\n"
            "🧭 <b>Ближайшая</b> — рабочая заправка рядом с Вами\n"
            "✅ <b>Отметить статус</b> — если Вы на заправке, помогите другим в 3 нажатия\n"
            "🗺 <b>Карта</b> — всё на одной карте\n\n"
            "Выберите кнопку внизу 👇"
        ),
    },
    "festive_prefix": {
        "uz": "❄️🎄 <b>Yangi yil muborak!</b>\n\n",
        "ru": "❄️🎄 <b>С Новым годом!</b>\n\n",
    },
    "menu_hint": {"uz": "Bosh menyu 👇", "ru": "Главное меню 👇"},
    "lang_changed": {"uz": "✅ Til: <b>Oʻzbekcha</b>", "ru": "✅ Язык: <b>русский</b>"},
    "how_it_works": {
        "uz": (
            (
            'ℹ️ <b>Qanday ishlaydi?</b>\n'
            '\n'
            'Holatni zapravkada turgan haydovchilar belgilaydi:\n'
            '🟢 ishlayapti · 🔴 yopiq · 🟣 navbat bor · 🟠 yoqilgʻi kam\n'
            '\n'
            '✅ <b>Statusni belgilash</b> → joylashuvingizni yuboring → holatni tanlang. Boʻldi!\n'
            'Istasangiz, navbat va narxni ham qoʻshishingiz mumkin.\n'
            '\n'
            '📍 Zapravka yonida turib belgilangan holat ishonchliroq boʻladi va xaritada maxsus belgi bilan koʻrsatiladi.\n'
            '✅ Ikki haydovchi bir xil holatni belgilasa, u «tasdiqlangan» deb hisoblanadi.\n'
            '⚪ 3 soatdan keyin holat eskiradi va «maʼlumot yoʻq» deb koʻrsatiladi.\n'
            '\n'
            '🔔 Sevimli zapravkalarda yoqilgʻi paydo boʻlganda bildirishnoma olishingiz mumkin: ⚙️ <b>Yana</b> → 🔔 <b>Bildirishnomalar</b>.'
        )
        ),
        "ru": (
            "ℹ️ <b>Как это работает</b>\n\n"
            "Статусы отмечают водители, которые стоят на заправке:\n"
            "🟢 работает · 🔴 закрыта · 🟣 очередь · 🟠 мало топлива\n\n"
            "✅ <b>Отметить статус</b> → отправьте геолокацию → выберите статус. Готово!\n"
            "Очередь и цену можно добавить по желанию.\n\n"
            "📍 Статус, отмеченный на месте, надёжнее и помечен на карте.\n"
            "✅ Если два водителя отметили одно и то же — статус «подтверждён».\n"
            "⚪ Через 3 часа статус устаревает и показывается как «нет данных».\n\n"
            "🔔 Можно получать уведомления, когда на избранных заправках появится топливо: "
            "⚙️ <b>Ещё</b> → 🔔 <b>Уведомления</b>."
        ),
    },
    "more_menu_title": {"uz": "⚙️ Qoʻshimcha", "ru": "⚙️ Дополнительно"},
    "unknown_text": {
        "uz": (
            (
            '🙂 Quyidagi tugmalardan birini tanlang.\n'
            'Yoki joylashuvingizni yuboring — yaqin atrofdagi zapravkalarni koʻrsataman.'
        )
        ),
        "ru": (
            "🙂 Выберите кнопку внизу.\n"
            "Или пришлите геолокацию — покажу заправки рядом."
        ),
    },
    "old_button": {
        "uz": 'Bu tugma eskirgan. Menyudan qayta boshlang.',
        "ru": "Эта кнопка устарела. Начните заново из меню.",
    },
    "error_generic": {
        "uz": '😕 Nimadir notoʻgʻri ketdi. Birozdan soʻng qayta urinib koʻring.',
        "ru": "😕 Что-то пошло не так. Попробуйте ещё раз чуть позже.",
    },
    "error_db": {
        "uz": (
            '⏳ Server hozir band. 1–2 daqiqadan soʻng qayta urinib koʻring — maʼlumotlaringiz saqlanadi.'
        ),
        "ru": "⏳ Сервер сейчас занят. Попробуйте через 1–2 минуты — Ваши данные сохранятся.",
    },
    "mark_banned": {
        "uz": '🚫 Administrator belgilaringizni vaqtincha qabul qilmayapti.',
        "ru": "🚫 Администратор временно не принимает Ваши отметки.",
    },
    "add_banned": {
        "uz": (
            '🚫 Administrator siz yuborgan yangi zapravkalar haqidagi arizalarni vaqtincha qabul qilmayapti.'
        ),
        "ru": "🚫 Администратор временно не принимает от Вас новые заправки.",
    },
    "cancelled": {"uz": "Bekor qilindi.", "ru": "Отменено."},
    "station_not_found": {
        "uz": 'Bu zapravka topilmadi — ehtimol, u oʻchirib tashlangan.',
        "ru": "Заправка не найдена — возможно, её удалили.",
    },
    "status_empty": {
        "uz": 'Hozircha zapravkalar yoʻq. Birinchi zapravkani ➕ <b>Qoʻshish</b> tugmasi orqali qoʻshing.',
        "ru": "Заправок пока нет. Добавьте первую через ➕ <b>Добавить</b>.",
    },
    # ---------------------------------------------- список и карточка
    "status_choose_fuel": {"uz": 'Qaysi turdagi yoqilgʻi kerak?', "ru": "Какое топливо нужно?"},
    "choose_benzin_grade": {"uz": "Benzin turini tanlang:", "ru": "Выберите вид бензина:"},
    "status_choose_station": {
        "uz": (
            '<b>{fuel}</b> — zapravkani tanlang:\n'
            '<i>🟢 ishlayapti · 🔴 yopiq · 🟣 navbat bor · 🟠 yoqilgʻi kam · ⚪ maʼlumot yoʻq</i>'
        ),
        "ru": "<b>{fuel}</b> — выберите заправку:\n<i>🟢 работает · 🔴 закрыта · 🟣 очередь · 🟠 мало · ⚪ нет данных</i>",
    },
    "status_empty_fuel": {
        "uz": '😕 Hozircha roʻyxatda <b>{fuel}</b> mavjud boʻlgan zapravka yoʻq.',
        "ru": "😕 В списке пока нет заправок, где есть <b>{fuel}</b>.",
    },
    "card_confirmed": {"uz": "✅ tasdiqlangan", "ru": "✅ подтверждено"},
    "card_near": {"uz": '📍 joyida turib belgilangan', "ru": "📍 отмечено на месте"},
    "card_queue": {"uz": "👥 {queue}", "ru": "👥 {queue}"},
    "card_price": {"uz": "💵 {price} soʻm/{unit}", "ru": "💵 {price} сум/{unit}"},
    "card_price_age": {"uz": " <i>({age})</i>", "ru": " <i>({age})</i>"},
    "card_no_data_hint": {
        "uz": (
            '<i>Agar zapravkada boʻlsangiz, holatni belgilang — bu boshqa haydovchilarga yordam beradi.</i>'
        ),
        "ru": "<i>Если Вы на заправке — отметьте статус, это поможет другим.</i>",
    },
    # ----------------------------------------------------- отметка (Ф1)
    "mark_ask_location": {
        "uz": (
            (
            '📍 <b>Qaysi zapravkadasiz?</b>\n'
            '\n'
            'Joylashuvingizni yuboring — yaqin atrofdagi zapravkani topaman.\n'
            '<i>Joylashuv faqat zapravkani aniqlash uchun kerak.</i>'
        )
        ),
        "ru": (
            "📍 <b>На какой Вы заправке?</b>\n\n"
            "Отправьте геолокацию — я сам найду заправку рядом с Вами.\n"
            "<i>Геолокация нужна только чтобы найти заправку.</i>"
        ),
    },
    "mark_found_one": {
        "uz": "📍 Siz <b>{name}</b> yonidasiz ({dist}).",
        "ru": "📍 Вы рядом с <b>{name}</b> ({dist}).",
    },
    "mark_found_many": {
        "uz": '📍 Yaqin atrofda bir nechta zapravka bor. Qaysi biridasiz?',
        "ru": "📍 Рядом несколько заправок. На какой Вы?",
    },
    "mark_none_near": {
        "uz": (
            (
            '😕 {radius} m radiusda zapravka topilmadi.\n'
            'Eng yaqin zapravka — <b>{name}</b>, {dist}.\n'
            '\n'
            'Uni roʻyxatdan tanlashingiz mumkin. Bunday belgi «joyida emas» deb koʻrsatiladi.'
        )
        ),
        "ru": (
            "😕 В радиусе {radius} м заправок не нашлось.\n"
            "Ближайшая — <b>{name}</b>, {dist}.\n\n"
            "Можно выбрать из списка. Такая отметка будет показана как «не на месте»."
        ),
    },
    "mark_choose_status": {
        "uz": "⛽ <b>{name}</b>\nHozir holat qanday?",
        "ru": "⛽ <b>{name}</b>\nКакой сейчас статус?",
    },
    "mark_choose_status_multi": {
        "uz": (
            '⛽ <b>{name}</b>\n'
            'Hozirgi holat qanday? Har bir yoqilgʻi turini alohida belgilang.'
        ),
        "ru": "⛽ <b>{name}</b>\nКакой сейчас статус? Отметьте для каждого топлива отдельно.",
    },
    "mark_remote_note": {
        "uz": "\n<i>ℹ️ Siz zapravkadan uzoqdasiz — belgi «joyida emas» deb koʻrsatiladi.</i>",
        "ru": "\n<i>ℹ️ Вы не рядом с заправкой — отметка будет показана как «не на месте».</i>",
    },
    "mark_list_station": {"uz": "Zapravkani tanlang:", "ru": "Выберите заправку:"},
    "mark_list_mode": {"uz": "📋 Roʻyxatdan tanlaymiz.", "ru": "📋 Выбираем из списка."},
    "mark_waiting_location": {
        "uz": (
            '📍 Pastdagi <b>Joylashuvni yuborish</b> tugmasini bosing yoki zapravkani roʻyxatdan tanlang.'
        ),
        "ru": "📍 Нажмите кнопку <b>Отправить геолокацию</b> внизу или выберите из списка.",
    },
    "mark_saved": {
        "uz": "✅ <b>Saqlandi, rahmat!</b>\n\n⛽ <b>{name}</b> · {fuel}\n{status}",
        "ru": "✅ <b>Сохранено, спасибо!</b>\n\n⛽ <b>{name}</b> · {fuel}\n{status}",
    },
    "mark_confirmed": {
        "uz": "✅ <b>Rahmat, tasdiqladingiz!</b> Endi bu holatga koʻproq ishonish mumkin.\n\n⛽ <b>{name}</b> · {fuel}\n{status}",
        "ru": "✅ <b>Спасибо, Вы подтвердили статус!</b> Теперь ему можно доверять больше.\n\n⛽ <b>{name}</b> · {fuel}\n{status}",
    },
    "mark_corrected": {
        "uz": "✏️ <b>Belgingiz tuzatildi.</b>\n\n⛽ <b>{name}</b> · {fuel}\n{status}",
        "ru": "✏️ <b>Отметка исправлена.</b>\n\n⛽ <b>{name}</b> · {fuel}\n{status}",
    },
    "mark_extra_hint": {
        "uz": (
            '\n'
            '\n'
            'Navbat yoki narxni ham qoʻshmoqchimisiz? <i>(ixtiyoriy)</i>'
        ),
        "ru": "\n\nДобавите очередь или цену? <i>(необязательно)</i>",
    },
    "mark_duplicate": {
        "uz": "👌 Siz bu holatni hozirgina belgilagansiz — saqlangan.",
        "ru": "👌 Вы только что отметили этот статус — он сохранён.",
    },
    "mark_rate_limited": {
        "uz": '⏳ Bir soat ichida juda koʻp belgi qoʻydingiz. Biroz kutib, keyin qayta urinib koʻring.',
        "ru": "⏳ Слишком много отметок за час. Подождите немного и попробуйте снова.",
    },
    "mark_protected": {
        "uz": (
            (
            '🛑 Bu zapravkadagi holat {n} daqiqa oldin shu yerda boʻlgan haydovchi tomonidan belgilangan.\n'
            'Agar holat oʻzgargan boʻlsa, zapravka yonida turib, joylashuvingizni yuborgan holda ✅ <b>Statusni belgilash</b> tugmasi orqali yangi holatni kiriting.'
        )
        ),
        "ru": (
            "🛑 Эту заправку {n} мин назад отметил водитель, который был на месте.\n"
            "Если статус другой — отметьте его, стоя на заправке: ✅ <b>Отметить статус</b> с геолокацией."
        ),
    },
    "title_line": {
        "uz": "\n\n🏅 Yangi unvon: <b>{title}</b>! Siz {count} marta yordam berdingiz.",
        "ru": "\n\n🏅 Новое звание: <b>{title}</b>! Вы помогли уже {count} раз.",
    },
    "ask_queue_size": {"uz": "👥 Navbat qanday?", "ru": "👥 Какая очередь?"},
    "queue_saved": {"uz": "👥 Navbat saqlandi: <b>{queue}</b>", "ru": "👥 Очередь сохранена: <b>{queue}</b>"},
    "ask_price": {
        "uz": (
            '💵 1 {unit} narxini soʻmda kiriting.\n'
            'Masalan: <code>{example}</code>'
        ),
        "ru": "💵 Напишите цену за 1 {unit} в сумах.\nНапример: <code>{example}</code>",
    },
    "price_invalid": {
        "uz": (
            '😕 Narxni tushunmadim. {min}–{max} soʻm oraligʻidagi sonni kiriting. Masalan: <code>{example}</code>.'
        ),
        "ru": "😕 Не понял цену. Напишите число от {min} до {max} сум, например <code>{example}</code>.",
    },
    "price_saved": {
        "uz": "💵 Narx saqlandi: <b>{price}</b> soʻm/{unit}",
        "ru": "💵 Цена сохранена: <b>{price}</b> сум/{unit}",
    },
    "extra_expired": {
        "uz": (
            '⏳ Navbat va narx haqidagi maʼlumotlarni holatni belgilaganingizdan keyin 30 daqiqa ichida qoʻshishingiz mumkin.'
        ),
        "ru": "⏳ Очередь и цену можно добавить в течение 30 минут после отметки статуса.",
    },
    "price_waiting_hint": {
        "uz": '💵 Narxni kiriting yoki ⬅️ <b>Orqaga</b> tugmasini bosing.',
        "ru": "💵 Напишите цену или нажмите ⬅️ <b>Назад</b>.",
    },
    # ------------------------------------------------- ближайшая (Ф3)
    "nearest_choose_fuel": {"uz": '🧭 Qaysi turdagi yoqilgʻi kerak?', "ru": "🧭 Какое топливо нужно?"},
    "nearest_send_location": {
        "uz": (
            '📍 <b>{fuel}</b> uchun joylashuvingizni yuboring — eng yaqin ishlayotgan zapravkani topaman.'
        ),
        "ru": "📍 <b>{fuel}</b> — отправьте геолокацию, найду ближайшую рабочую.",
    },
    "nearest_results_header": {
        "uz": "🧭 <b>Eng yaqin ishlayotgan zapravkalar:</b>",
        "ru": "🧭 <b>Ближайшие рабочие заправки:</b>",
    },
    "nearest_none_working": {
        "uz": '😕 Yaqin atrofda «ishlayapti» deb belgilangan yangi maʼlumot yoʻq. Eng yaqin zapravkalar:',
        "ru": "😕 Свежих отметок «работает» рядом нет. Ближайшие заправки:",
    },
    "nearest_far": {
        "uz": (
            '📍 Siz Angrendan {dist} masofadasiz. Bot faqat Angren va uning atrofidagi zapravkalarni koʻrsatadi.'
        ),
        "ru": "📍 Вы в {dist} от Ангрена. Бот показывает только заправки Ангрена и окрестностей.",
    },
    "nearest_item": {
        "uz": "{medal} <b>{name}</b> · {fuel} — {dist}\n{status}",
        "ru": "{medal} <b>{name}</b> · {fuel} — {dist}\n{status}",
    },
    "location_any_header": {
        "uz": '🧭 <b>Yaqin atrofdagi zapravkalar:</b>',
        "ru": "🧭 <b>Заправки рядом:</b>",
    },
    "location_near_offer": {
        "uz": "📍 Siz <b>{name}</b> yonidasiz — holatini belgilaysizmi?",
        "ru": "📍 Вы рядом с <b>{name}</b> — отметите статус?",
    },
    "favorite_nearby_stale": {
        "uz": (
            '📍 Siz sevimli zapravkangiz <b>{name}</b> yonidasiz, ammo undagi maʼlumot eskirgan. Holatini belgilaysizmi?'
        ),
        "ru": "📍 Вы рядом с избранной заправкой <b>{name}</b>, а данные устарели. Отметите статус?",
    },
    # ------------------------------------------------ добавить заправку
    "add_ask_name": {
        "uz": (
            '➕ <b>Yangi zapravka</b> · {step}\n'
            '\n'
            'Zapravka nomini kiriting.\n'
            'Masalan: <i>AGZS «Nurafshon»</i>'
        ),
        "ru": "➕ <b>Новая заправка</b> · {step}\n\nНапишите название заправки.\nНапример: <i>АГЗС «Нурафшон»</i>",
    },
    "add_name_bad": {
        "uz": '😕 Nom {min}–{max} ta belgidan iborat boʻlishi kerak. Qayta kiriting.',
        "ru": "😕 Название — от {min} до {max} символов. Напишите ещё раз.",
    },
    "add_ask_fuel": {
        "uz": '➕ {step} · Bu yerda qanday yoqilgʻi turlari bor?',
        "ru": "➕ {step} · Какое топливо здесь есть?",
    },
    "add_ask_ai92": {"uz": "⛽ <b>AI-92</b> bormi?", "ru": "⛽ Есть <b>АИ-92</b>?"},
    "add_ask_ai95": {"uz": "⛽ <b>AI-95</b> bormi?", "ru": "⛽ Есть <b>АИ-95</b>?"},
    "add_benzin_need_one": {
        "uz": '😕 Kamida bitta benzin turini tanlash kerak.',
        "ru": "😕 Нужен хотя бы один вид бензина.",
    },
    "add_ask_location": {
        "uz": (
            (
            '➕ {step} · <b>{fuel}</b>\n'
            '\n'
            '📍 Zapravka qayerda joylashgan?\n'
            '• Agar zapravkada boʻlsangiz — pastdagi tugmani bosing;\n'
            '• yoki 📎 → <b>Joylashuv</b> → xaritadan nuqtani tanlang;\n'
            '• yoki Yandex/Google Xaritalar havolasini yoxud <code>41.0123, 70.0456</code> koʻrinishidagi koordinatalarni yuboring.'
        )
        ),
        "ru": (
            "➕ {step} · <b>{fuel}</b>\n\n"
            "📍 Где находится заправка?\n"
            "• если Вы на заправке — нажмите кнопку внизу;\n"
            "• или 📎 → <b>Геопозиция</b> → выберите точку на карте;\n"
            "• или пришлите ссылку Яндекс/Google Карт или координаты вида <code>41.0123, 70.0456</code>."
        ),
    },
    "location_short_link": {
        "uz": (
            (
            '😕 Bu qisqa havolada koordinatalar yoʻq.\n'
            'Uning oʻrniga 📎 → <b>Joylashuv</b> orqali nuqtani yuboring yoki koordinatalarni <code>41.0123, 70.0456</code> koʻrinishida kiriting.'
        )
        ),
        "ru": (
            "😕 Это короткая ссылка — в ней нет координат.\n"
            "Вместо неё отправьте точку через 📎 → <b>Геопозиция</b> или напишите координаты "
            "в виде <code>41.0123, 70.0456</code>."
        ),
    },
    "add_location_parse_failed": {
        "uz": (
            '😕 Joylashuvni aniqlay olmadim. 📎 → <b>Joylashuv</b> orqali yuboring yoki koordinatalarni <code>41.0123, 70.0456</code> koʻrinishida kiriting.'
        ),
        "ru": "😕 Не понял местоположение. Отправьте через 📎 → <b>Геопозиция</b> или напишите в виде <code>41.0123, 70.0456</code>.",
    },
    "add_out_of_area": {
        "uz": (
            '😕 Bu nuqta Angren hududidan tashqarida. Bot faqat Angren va uning atrofidagi zapravkalar uchun moʻljallangan.'
        ),
        "ru": "😕 Эта точка далеко от Ангрена. Бот только для заправок Ангрена и окрестностей.",
    },
    "add_duplicate": {
        "uz": (
            'ℹ️ Bu joyda allaqachon <b>{name}</b> mavjud. Agar bu boshqa zapravka boʻlsa, nomini aniqroq koʻrsatib, qayta qoʻshing.'
        ),
        "ru": "ℹ️ Здесь уже есть <b>{name}</b>. Если это другая заправка — добавьте заново с более точным названием.",
    },
    "add_limit": {
        "uz": "⏳ Bugun juda koʻp ariza yubordingiz. Ertaga qayta urinib koʻring.",
        "ru": "⏳ Сегодня Вы отправили слишком много заявок. Попробуйте завтра.",
    },
    "add_pending": {
        "uz": (
            '✅ <b>Rahmat!</b>\n'
            '⛽ <b>{name}</b> ({fuel}) tekshiruvga yuborildi. Administrator tasdiqlaganidan soʻng xaritada paydo boʻladi.'
        ),
        "ru": "✅ <b>Спасибо!</b>\n⛽ <b>{name}</b> ({fuel}) отправлена на проверку. После одобрения появится на карте.",
    },
    # ---------------------------------------------------------- профиль
    "profile_count_line": {
        "uz": (
            '🏅 <b>Mening hissam</b>\n'
            '\n'
            'Siz holatni <b>{count}</b> marta belgilagansiz.'
        ),
        "ru": "🏅 <b>Мой вклад</b>\n\nОтмечено статусов: <b>{count}</b>.",
    },
    "profile_title_line": {"uz": "Unvoningiz: <b>{title}</b>", "ru": "Ваше звание: <b>{title}</b>"},
    "profile_next_title_line": {
        "uz": 'Keyingi unvonga ega boʻlish uchun yana <b>{remaining}</b> ta belgi qoʻyishingiz kerak.',
        "ru": "До следующего звания осталось отметок: <b>{remaining}</b>.",
    },
    "profile_zero": {
        "uz": (
            '🏅 <b>Mening hissam</b>\n'
            '\n'
            'Siz hali biror marta holat belgilamagansiz. Boshlash uchun ✅ <b>Statusni belgilash</b> tugmasini bosing!'
        ),
        "ru": "🏅 <b>Мой вклад</b>\n\nВы ещё не отмечали статус. Начните с ✅ <b>Отметить статус</b>!",
    },
    "myid": {
        "uz": "Sizning Telegram ID raqamingiz: <code>{id}</code>",
        "ru": "Ваш Telegram ID: <code>{id}</code>",
    },
    # -------------------------------------------------------- избранное
    "favorite_added": {"uz": "⭐ Sevimlilarga qoʻshildi", "ru": "⭐ Добавлено в избранное"},
    "favorite_removed": {"uz": "☆ Sevimlilardan olib tashlandi", "ru": "☆ Убрано из избранного"},
    "favorites_toggle_title": {
        "uz": (
            '⭐ Qoʻshish yoki olib tashlash uchun bosing:\n'
            '<i>⭐ — sevimlilarga qoʻshilgan, ☆ — qoʻshilmagan</i>'
        ),
        "ru": "⭐ Нажмите, чтобы добавить или убрать:\n<i>⭐ — в избранном, ☆ — нет</i>",
    },
    "favorites_list_header": {"uz": "⭐ <b>Sevimli zapravkalar</b>", "ru": "⭐ <b>Избранные заправки</b>"},
    "favorites_empty": {
        "uz": (
            '⭐ <b>Sevimli zapravkalar</b>\n'
            '\n'
            'Hozircha roʻyxat boʻsh. Zapravka kartasidagi ☆ <b>Sevimlilarga qoʻshish</b> tugmasini bosing yoki roʻyxatni tahrirlang.'
        ),
        "ru": "⭐ <b>Избранные заправки</b>\n\nПока пусто. Нажмите ☆ <b>В избранное</b> в карточке заправки или измените список.",
    },
    # ---------------------------------------------------------- поделиться
    "share_ready": {
        "uz": "📤 Tayyor! Quyidagi xabarni istalgan chatga uzating.",
        "ru": "📤 Готово! Перешлите сообщение ниже в любой чат.",
    },
    "share_text": {
        "uz": "⛽ <b>{name}</b> · {fuel}\n{status}{extra}\n\nAngren zapravkalari holati 👉 @{bot_username}",
        "ru": "⛽ <b>{name}</b> · {fuel}\n{status}{extra}\n\nСтатус заправок Ангрена 👉 @{bot_username}",
    },
    "inline_title": {"uz": "{dot} {name} · {fuel}", "ru": "{dot} {name} · {fuel}"},
    "inline_empty": {"uz": "Hech narsa topilmadi", "ru": "Ничего не найдено"},
    # ------------------------------------------------------------- карта
    "map_menu_text": {
        "uz": "🗺 Barcha zapravkalar xaritada: holat, navbat, narx va yoʻl.",
        "ru": "🗺 Все заправки на карте: статус, очередь, цена и маршрут.",
    },
    # ---------------------------------------------------- уведомления
    "notifications_menu_title": {
        "uz": (
            (
            '🔔 <b>Bildirishnomalar</b>\n'
            '\n'
            '<b>Sevimli zapravkalarda</b> qanday oʻzgarishlar boʻlsa, xabar beray?\n'
            '<i>✅ — yoqilgan, ⬜ — oʻchirilgan</i>\n'
            '\n'
            '<b>Istalgan zapravkada</b> quyidagi turdagi yoqilgʻi paydo boʻlsa, xabar beray:'
        )
        ),
        "ru": (
            "🔔 <b>Уведомления</b>\n\n"
            "О чём сообщать на <b>избранных заправках</b>?\n"
            "<i>✅ — включено, ⬜ — выключено</i>\n\n"
            "Сообщать, когда топливо появится на <b>любой заправке</b> (виды ниже):"
        ),
    },
    "notify_on": {"uz": "🔔 Yoqildi", "ru": "🔔 Включено"},
    "notify_off": {"uz": "🔕 Oʻchirildi", "ru": "🔕 Выключено"},
    "fuel_sub_label": {"uz": "Har qanday zapravka: {fuel}", "ru": "Любая заправка: {fuel}"},
    "favorite_notification": {
        "uz": (
            '🔔 <b>{name}</b> — {fuel} yana mavjud!\n'
            '{status}'
        ),
        "ru": "🔔 <b>{name}</b> — снова есть {fuel}!\n{status}",
    },
    "notify_closed_text": {
        "uz": "🔔 Sevimli zapravka yopildi.\n⛽ <b>{name}</b> · {fuel}\n{status}",
        "ru": "🔔 Избранная заправка закрылась.\n⛽ <b>{name}</b> · {fuel}\n{status}",
    },
    "notify_queue_changed": {
        "uz": "🔔 Navbat oʻzgardi.\n⛽ <b>{name}</b> · {fuel}\n👥 {queue}",
        "ru": "🔔 Изменилась очередь.\n⛽ <b>{name}</b> · {fuel}\n👥 {queue}",
    },
    "notify_queue_cleared": {
        "uz": (
            '🎉 Navbat yoʻqoldi!\n'
            '⛽ <b>{name}</b> · {fuel}\n'
            '👥 Navbat yoʻq'
        ),
        "ru": "🎉 Очередь рассосалась!\n⛽ <b>{name}</b> · {fuel}\n👥 Очереди нет",
    },
    "notify_price_changed": {
        "uz": (
            '🎉 Narx pasaydi!\n'
            '⛽ <b>{name}</b> · {fuel}\n'
            '💵 {price} soʻm/{unit}'
        ),
        "ru": "🎉 Цена снизилась!\n⛽ <b>{name}</b> · {fuel}\n💵 {price} сум/{unit}",
    },
    "fuel_appeared": {
        "uz": "🔔 {fuel} paydo boʻldi!\n⛽ <b>{name}</b>\n{status}",
        "ru": "🔔 Появился {fuel}!\n⛽ <b>{name}</b>\n{status}",
    },
    # ------------------------------------------------------------ админ
    "admin_not_allowed": {
        "uz": "❗️ Bu buyruq faqat administrator uchun.",
        "ru": "❗️ Эта команда только для администратора.",
    },
    "admin_marks_header": {
        "uz": (
            '🕒 <b>Soʻnggi belgilar</b> (Toshkent vaqti)\n'
            '<i>📍 — joyida, 🗺 — xaritadan</i>\n'
        ),
        "ru": "🕒 <b>Последние отметки</b> (время ташкентское)\n<i>📍 — на месте, 🗺 — с карты</i>\n",
    },
    "admin_marks_item": {
        "uz": "{time} · {name} ({fuel}) · {status}{near}{src} · <code>{user}</code>",
        "ru": "{time} · {name} ({fuel}) · {status}{near}{src} · <code>{user}</code>",
    },
    "admin_marks_empty": {"uz": "Hali belgilar yoʻq.", "ru": "Отметок пока нет."},
    "admin_marks_hint": {
        "uz": (
            (
            '\n'
            'Bitta zapravka boʻyicha: <code>/marks 17</code> · bitta foydalanuvchi boʻyicha: <code>/marks u2001</code>\n'
            'Spam yuboruvchini bloklash: <code>/ban 2001</code> — uning oxirgi 24 soatdagi belgilari bekor qilinadi.'
        )
        ),
        "ru": (
            "\nОдна заправка: <code>/marks 17</code> · один человек: <code>/marks u2001</code>\n"
            "Остановить спамера: <code>/ban 2001</code> — его отметки за 24 часа отменятся."
        ),
    },
    "admin_ban_usage": {
        "uz": (
            (
            'Quyidagicha kiriting: <code>/ban 2001</code> (ID — /marks roʻyxatidan olinadi).\n'
            'Boshqa muddat uchun: <code>/ban 2001 72</code> — oxirgi 72 soatdagi belgilari bekor qilinadi.'
        )
        ),
        "ru": (
            "Напишите так: <code>/ban 2001</code> (ID — из списка /marks).\n"
            "Другой срок: <code>/ban 2001 72</code> — отменятся отметки за 72 часа."
        ),
    },
    "admin_unban_usage": {"uz": "Shunday yozing: <code>/unban 2001</code>", "ru": "Напишите так: <code>/unban 2001</code>"},
    "admin_banned": {
        "uz": (
            (
            '🚫 <code>{user}</code> endi holatni belgilay olmaydi va zapravka qoʻsha olmaydi.\n'
            'Bekor qilingan belgilar: <b>{marks}</b>, holati tiklangan zapravkalar: <b>{stations}</b> ta.\n'
            'Taqiqni bekor qilish: <code>/unban {user}</code>'
        )
        ),
        "ru": (
            "🚫 <code>{user}</code> больше не может отмечать и добавлять заправки.\n"
            "Отменено отметок: <b>{marks}</b>, затронуто заправок: <b>{stations}</b> — вернули прежние статусы.\n"
            "Вернуть: <code>/unban {user}</code>"
        ),
    },
    "admin_unbanned": {
        "uz": (
            '✅ <code>{user}</code> yana holatni belgilashi mumkin. (Bekor qilingan belgilar tiklanmaydi.)'
        ),
        "ru": "✅ <code>{user}</code> снова может отмечать. (Отменённые отметки не возвращаются.)",
    },
    "admin_ban_self": {"uz": 'Oʻzingizga taqiq qoʻya olmaysiz 🙂', "ru": "Себя запретить нельзя 🙂"},
    "alert_error": {
        "uz": (
            '⚠️ <b>Botda xatolik yuz berdi</b>\n'
            '<code>{error}</code>\n'
            'Batafsil maʼlumot — Render loglarida. Bunday keyingi xabar kamida 30 daqiqadan soʻng yuboriladi.'
        ),
        "ru": "⚠️ <b>Ошибка в боте</b>\n<code>{error}</code>\nПодробности — в логах Render. Следующее такое сообщение — не раньше чем через 30 минут.",
    },
    "alert_db_down": {
        "uz": (
            '🔴 <b>Maʼlumotlar bazasi javob bermayapti</b> ({minutes} daqiqadan beri). Bot ishlayapti, ammo belgilar saqlanmayapti. Supabase holatini tekshiring.'
        ),
        "ru": "🔴 <b>База данных не отвечает</b> (уже {minutes} мин). Бот работает, но отметки не сохраняются. Проверьте состояние Supabase.",
    },
    "alert_db_up": {
        "uz": "🟢 Maʼlumotlar bazasi yana ishlayapti.",
        "ru": "🟢 База данных снова работает.",
    },
    "alert_webapp_down": {
        "uz": (
            '⚠️ <b>Mini App (xarita) ishlamayapti</b>: <code>{endpoint}</code>.\n'
            'Batafsil — Render loglarida. Keyingi xabar kamida 30 daqiqadan soʻng.'
        ),
        "ru": "⚠️ <b>Mini App (карта) не работает</b>: <code>{endpoint}</code>.\nПодробности — в логах Render. Следующее такое сообщение — не раньше чем через 30 минут.",
    },
    "admin_pick_station_edit": {"uz": "✏️ Qaysi zapravkani tahrirlaymiz?", "ru": "✏️ Какую заправку редактируем?"},
    "admin_pick_station_delete": {"uz": "🗑 Qaysi zapravkani oʻchiramiz?", "ru": "🗑 Какую заправку удаляем?"},
    "admin_choose_field": {"uz": (
        '⛽ <b>{name}</b>\n'
        '\n'
        'Nimani oʻzgartirmoqchisiz?'
    ), "ru": "⛽ <b>{name}</b>\n\nЧто меняем?"},
    "admin_ask_name": {"uz": "Yangi nomni yozing:", "ru": "Напишите новое название:"},
    "admin_ask_address": {"uz": "Yangi manzilni yozing:", "ru": "Напишите новый адрес:"},
    "admin_ask_location": {
        "uz": "Yangi joylashuvni yuboring: 📎 → <b>Joylashuv</b>, xarita havolasi yoki <code>41.0123, 70.0456</code>.",
        "ru": "Пришлите новое местоположение: 📎 → <b>Геопозиция</b>, ссылку на карту или <code>41.0123, 70.0456</code>.",
    },
    "admin_field_updated": {"uz": "✅ Yangilandi: <b>{name}</b>", "ru": "✅ Обновлено: <b>{name}</b>"},
    "admin_delete_confirm": {
        "uz": '🗑 <b>{name}</b> oʻchirilsinmi? <i>Bu amalni ortga qaytarib boʻlmaydi.</i>',
        "ru": "🗑 Удалить <b>{name}</b>? <i>Это нельзя отменить.</i>",
    },
    "admin_delete_done": {"uz": "🗑 Oʻchirildi: <b>{name}</b>", "ru": "🗑 Удалено: <b>{name}</b>"},
    "admin_announce_ask_uz": {
        "uz": '📢 Eʼlon matnini <b>oʻzbek tilida</b> kiriting:',
        "ru": "📢 Напишите текст объявления на <b>узбекском</b>:",
    },
    "admin_announce_ask_ru": {"uz": '📢 Endi eʼlon matnini <b>rus tilida</b> kiriting:', "ru": "📢 Теперь на <b>русском</b>:"},
    "admin_announce_saved": {"uz": "✅ Eʼlon xaritada koʻrinadi.", "ru": "✅ Объявление появится на карте."},
    "admin_announce_cleared": {"uz": "🗑 Eʼlon olib tashlandi.", "ru": "🗑 Объявление снято."},
    "admin_tip_ask_ru": {"uz": '💡 Maslahat matnini <b>rus tilida</b> kiriting:', "ru": "💡 Напишите совет на <b>русском</b>:"},
    "admin_tip_ask_uz": {"uz": '💡 Endi maslahat matnini <b>oʻzbek tilida</b> kiriting:', "ru": "💡 Теперь на <b>узбекском</b>:"},
    "admin_tip_saved": {"uz": "✅ Maslahat qoʻshildi.", "ru": "✅ Совет добавлен."},
    "admin_tip_list_empty": {"uz": "💡 Maslahatlar yoʻq.", "ru": "💡 Советов нет."},
    "admin_tip_deleted": {"uz": "🗑 Maslahat oʻchirildi.", "ru": "🗑 Совет удалён."},
    "admin_tip_not_found": {"uz": '⚠️ Bunday raqamli maslahat mavjud emas.', "ru": "⚠️ Совета с таким номером нет."},
    "admin_tip_del_usage": {
        "uz": 'Quyidagicha kiriting: <code>/tip_del 3</code> (raqam — /tip_list roʻyxatidan olinadi).',
        "ru": "Напишите так: <code>/tip_del 3</code> (номер — из /tip_list).",
    },
    "admin_news_ask_ru": {"uz": '📰 Yangilik matnini <b>rus tilida</b> kiriting:', "ru": "📰 Напишите новость на <b>русском</b>:"},
    "admin_news_ask_uz": {"uz": '📰 Endi yangilik matnini <b>oʻzbek tilida</b> kiriting:', "ru": "📰 Теперь на <b>узбекском</b>:"},
    "admin_news_saved": {"uz": "✅ Yangilik qoʻshildi.", "ru": "✅ Новость добавлена."},
    "admin_news_list_empty": {"uz": "📰 Yangiliklar yoʻq.", "ru": "📰 Новостей нет."},
    "admin_news_deleted": {"uz": "🗑 Yangilik oʻchirildi.", "ru": "🗑 Новость удалена."},
    "admin_news_not_found": {"uz": '⚠️ Bunday raqamli yangilik mavjud emas.', "ru": "⚠️ Новости с таким номером нет."},
    "admin_news_del_usage": {
        "uz": 'Quyidagicha kiriting: <code>/news_del 3</code> (raqam — /news_list roʻyxatidan olinadi).',
        "ru": "Напишите так: <code>/news_del 3</code> (номер — из /news_list).",
    },
    "admin_pending_empty": {"uz": '✅ Tekshirish uchun yuborilgan arizalar yoʻq.', "ru": "✅ Заявок на проверку нет."},
    "admin_pending_item": {
        "uz": "🆕 <b>Ariza</b>\n⛽ <b>{name}</b> · {fuel}\n📍 <a href=\"{link}\">Xaritada koʻrish</a> · <code>{lat}, {lng}</code>{dup}",
        "ru": "🆕 <b>Заявка</b>\n⛽ <b>{name}</b> · {fuel}\n📍 <a href=\"{link}\">Посмотреть на карте</a> · <code>{lat}, {lng}</code>{dup}",
    },
    "admin_new_submission": {
        "uz": '🆕 <b>Yangi zapravka qoʻshish arizasi</b> (foydalanuvchi <code>{user_id}</code>)',
        "ru": "🆕 <b>Новая заявка на заправку</b> (пользователь <code>{user_id}</code>)",
    },
    "admin_pending_approved": {"uz": '✅ Tasdiqlandi va xaritada koʻrsatila boshlandi.', "ru": "✅ Одобрено, появилась на карте."},
    "admin_pending_rejected": {"uz": "🗑 Rad etildi.", "ru": "🗑 Отклонено."},
    "station_approved_notice": {
        "uz": (
            '✅ Siz yuborgan <b>{name}</b> zapravkasini qoʻshish haqidagi ariza tasdiqlandi. U xaritada koʻrinadi. Rahmat!'
        ),
        "ru": "✅ Добавленная Вами заправка <b>{name}</b> одобрена и видна на карте. Спасибо!",
    },
    "station_rejected_notice": {
        "uz": (
            '😔 <b>{name}</b> zapravkasini qoʻshish haqidagi arizangiz tasdiqlanmadi. Ehtimol, bu zapravka allaqachon mavjud yoki kiritilgan maʼlumotlar notoʻgʻri.'
        ),
        "ru": "😔 Заявку «<b>{name}</b>» не одобрили. Возможно, она уже есть или данные неточные.",
    },
    "admin_stats": {
        "uz": (
            (
            '📊 <b>Statistika</b>\n'
            '\n'
            '👤 Foydalanuvchilar: <b>{users_total}</b>\n'
            '   oxirgi 24 soatda faol: <b>{active_1d}</b> · 7 kunda: <b>{active_7d}</b>\n'
            '✅ Oxirgi 24 soatdagi belgilar: <b>{marks_1d}</b> · 7 kunda: <b>{marks_7d}</b>\n'
            '   ulardan joyida qoʻyilganlari: <b>{near_7d}</b> · belgi qoʻyganlar: <b>{markers_7d}</b>\n'
            '⭐ Sevimlilar: <b>{favorites}</b>\n'
            '🆕 Tekshiruvdagi arizalar: <b>{pending}</b>'
        )
        ),
        "ru": (
            "📊 <b>Статистика</b>\n\n"
            "👤 Пользователей: <b>{users_total}</b>\n"
            "   активны за 24 ч: <b>{active_1d}</b> · за 7 дн.: <b>{active_7d}</b>\n"
            "✅ Отметок за 24 ч: <b>{marks_1d}</b> · за 7 дн.: <b>{marks_7d}</b>\n"
            "   из них на месте: <b>{near_7d}</b> · отмечали: <b>{markers_7d}</b>\n"
            "⭐ В избранном: <b>{favorites}</b>\n"
            "🆕 Заявок на проверке: <b>{pending}</b>"
        ),
    },
}


def t(key: str, lang: str, **kwargs) -> str:
    text = TEXTS[key][lang]
    return text.format(**kwargs) if kwargs else text


# Узбекская латиница: oʻ/gʻ — знак ʻ (U+02BB), разделительный знак — ʼ (U+02BC).
# Водители и старые данные пишут ' ‘ ’ ` — приводим к правильным знакам.
_UZ_OG = re.compile(r"([oOgG])['‘’`ʼ]")
_UZ_SEPARATOR = re.compile(r"(?<=[A-Za-zʻ])['‘’`](?=[A-Za-z])")


def fix_uz_apostrophes(text: str | None) -> str | None:
    if not text:
        return text
    return _UZ_SEPARATOR.sub("ʼ", _UZ_OG.sub(r"\1ʻ", text))


def search_key(text: str | None) -> str:
    """Для поиска: без регистра и без апострофов любого вида."""
    return re.sub(r"['‘’`ʻʼ]", "", (text or "").lower())
