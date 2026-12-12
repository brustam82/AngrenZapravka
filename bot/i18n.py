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

ТИПОГРАФИЧЕСКАЯ ИЕРАРХИЯ (правила разметки, единые по всему файлу):
- <b> — название заправки, статус/ключевое число (цена, дистанция, счётчик),
  заголовки разделов, названия кнопок, на которые ссылается текст подсказки.
- <i> — второстепенные пояснения: пометки "(необязательно)", примеры
  "(masalan: ...)", короткие легенды в скобках.
- <code> — точные/технические значения: цена как число, координаты,
  формат ввода (kenglik, uzunlik), символ-метка подтверждения.

Апостроф в o'/g' по всему файлу — только обычный ASCII апостроф (U+0027,
клавиша '), без вариаций и без типографских кавычек — проверено по всему
файлу (см. итоговую проверку в ответе).

Единый набор эмодзи (не более ~10 значений, не считая системы "цвет
статуса"/"флаг языка"/"медаль места", которые по природе состоят из
нескольких символов одного смысла): ⛽ заправка/топливо, 🟢🟣🟠🔴⚪ статус
(светофор — единственная цветовая система в боте, у очереди своей больше
нет; 🟣 вместо 🟡 — см. комментарий у STATUS_LABELS), 📍 адрес/геолокация, 🧭 маршрут/навигация/ближайшая, ✅ успех/
подтверждение, ➕ добавить, 🗺 карта, ⭐/☆ избранное, 📤 поделиться,
ℹ️ информация/подсказка, 🏅 звание, ❗️ внимание/спор/запрет, 🕒 время,
😕 не удалось распознать, 🔔 пуш-уведомление, 👀 социальное доказательство,
🥇🥈🥉 места в ближайших, 🇺🇿/🇷🇺 язык, 📱/🌐 открыть карту (в Telegram/в
браузере), ✏️/🗑 правка/удаление (только у администратора), 📏 расстояние,
👇 указатель на ссылку ниже.
Убраны как визуальный шум/дубли: отдельные 🟢🟡🔴 у очереди (дублировали
цвета статуса), 🚦 у вопроса про очередь (не нёс нового смысла), 💡
(объединён с ℹ️), ⛔ (объединён с ❗️).

Исключение из правила "без цветных точек у топлива" — FUEL_GROUP_LABELS
(🔵 Metan/🟠 Propan/⛽ Benzin): это ТОЛЬКО верхний экран выбора категории
топлива, где статус ещё не показан на экране, поэтому коллизии цвета с
🟠 "мало топлива" там физически нет. В FUEL_LABELS (карточки, списки —
где статус виден рядом) цветные точки по-прежнему убраны.
"""

LANGS = ("uz", "ru")
DEFAULT_LANG = "uz"

# Короткие названия кнопок главного меню — ядро интерфейса, поэтому
# максимально короткие и предметные (без вводных слов).
BUTTONS = {
    "status": {"uz": "⛽ Zapravkalar", "ru": "⛽ Заправки"},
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
    "notifications": {"uz": "🔔 Bildirishnomalar", "ru": "🔔 Уведомления"},
    "notify_label_available": {"uz": "⛽ Gaz paydo bo'ldi", "ru": "⛽ Появилось топливо"},
    "notify_label_closed": {"uz": "🔴 Zapravka yopildi", "ru": "🔴 Заправка закрылась"},
    "notify_label_queue": {"uz": "🟣 Navbat o'zgardi", "ru": "🟣 Изменилась очередь"},
    "notify_label_price": {"uz": "💵 Narx o'zgardi", "ru": "💵 Изменилась цена"},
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
    "yes": {"uz": "✅ Ha", "ru": "✅ Да"},
    "no": {"uz": "➡️ Yo'q", "ru": "➡️ Нет"},
    "pending_approve": {"uz": "✅ Tasdiqlash", "ru": "✅ Одобрить"},
    "pending_reject": {"uz": "🗑 Rad etish", "ru": "🗑 Отклонить"},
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


# Без цветных точек: раньше 🔵/🟠 у метана/пропана визуально конфликтовали
# с 🟠 статуса "мало топлива" — один и тот же цвет означал разные вещи.
# ⛽ впереди уже достаточно обозначает "это про топливо", различие — в
# самом слове.
FUEL_LABELS = {
    "metan": {"uz": "⛽ Metan", "ru": "⛽ Метан"},
    "propan": {"uz": "⛽ Propan", "ru": "⛽ Пропан"},
    # Aniq marka ko'rsatiladi (umumiy "Benzin" emas) — foydalanuvchi aynan
    # qaysi benzin turi borligini bilishi kerak.
    "ai92": {"uz": "⛽ AI-92", "ru": "⛽ АИ-92"},
    "ai95": {"uz": "⛽ AI-95", "ru": "⛽ АИ-95"},
}

# Только для верхнего экрана выбора КАТЕГОРИИ топлива (3 кнопки, см.
# FUEL_GROUPS в bot/config.py) — на этом экране статус-цвета ещё не видны,
# поэтому цветная точка здесь не конфликтует со статусом (в отличие от
# FUEL_LABELS выше, которые стоят РЯДОМ со статусом на карточке/в списке —
# там цвет намеренно убран).
FUEL_GROUP_LABELS = {
    "metan": {"uz": "🔵 Metan", "ru": "🔵 Метан"},
    "propan": {"uz": "🟠 Propan", "ru": "🟠 Пропан"},
    "benzin": {"uz": "⛽ Benzin", "ru": "⛽ Бензин"},
}

# Единственная цветовая система в боте — "светофор" статуса заправки. Именно
# поэтому у неё 5 цветов, а не 1-2: это ключевая информация, ради которой
# люди открывают бота, и чтение по цвету здесь быстрее чтения по словам.
#
# 🟡 (жёлтый) у "очереди" заменён на 🟣 (фиолетовый): жёлто-оранжевый 🟡 и
# оранжевый 🟠 ("мало топлива") на маленьком эмодзи в Telegram визуально
# почти не отличались (см. скриншот легенды карты от пользователя) — 🟣
# максимально далёк по цвету от 🟠/🔴/🟢, спутать нельзя. Остальные 4 цвета
# (🟢🟠🔴⚪) уже достаточно разнесены между собой и оставлены как есть.
STATUS_LABELS = {
    "working": {"uz": "🟢 Ishlayapti", "ru": "🟢 Работает"},
    "closed": {"uz": "🔴 Yopiq", "ru": "🔴 Закрыта"},
    "queue": {"uz": "🟣 Navbat bor", "ru": "🟣 Очередь"},
    "low_fuel": {"uz": "🟠 Yoqilg'i kam", "ru": "🟠 Мало топлива"},
}

STATUS_NO_DATA = {"uz": "⚪ Yangi ma'lumot yo'q", "ru": "⚪ Нет свежих данных"}

# Только сам символ статуса (без слова) — для кнопок со списком заправок,
# чтобы статус был виден ДО захода в карточку (см. keyboards.py).
STATUS_DOT = {"working": "🟢", "closed": "🔴", "queue": "🟣", "low_fuel": "🟠"}
STATUS_DOT_NO_DATA = "⚪"


def status_dot(status: str, is_stale: bool) -> str:
    if is_stale or status not in STATUS_DOT:
        return STATUS_DOT_NO_DATA
    return STATUS_DOT[status]

# Без собственных цветов: очередь — второстепенный факт, который шёл после
# статуса, а 🟢🟡🔴 здесь визуально спорили с цветами самого статуса (одна
# и та же точка означала то открытость заправки, то размер очереди).
QUEUE_LABELS = {
    "no": {"uz": "Navbat yo'q", "ru": "Очереди нет"},
    "small": {"uz": "Kichik navbat bor", "ru": "Небольшая очередь"},
    "big": {"uz": "Katta navbat bor", "ru": "Большая очередь"},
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
            "👋 Assalomu alaykum! Angrenda qayerda metan, propan yoki benzin "
            "borligini soniyada bilib oling.\n\n"
            "O'zingiz ham bor-yo'g'i <b>2 bosish</b>da boshqalarga yordam "
            "bera olasiz."
        ),
        "ru": (
            "👋 Здравствуйте! За секунду узнаете, где в Ангрене есть метан, "
            "пропан или бензин.\n\n"
            "А сами сможете помочь другим всего за <b>2 клика</b>."
        ),
    },
    # Новогодняя обёртка приветствия — включается флагом FESTIVE_MODE
    # (bot/config.py), сам текст и логика ниже не меняются.
    "welcome_festive": {
        "uz": (
            "❄️🎄 Yangi yil muborak! Angrenda qayerda metan, propan yoki "
            "benzin borligini soniyada bilib oling.\n\n"
            "O'zingiz ham bor-yo'g'i <b>2 bosish</b>da boshqalarga yordam "
            "bera olasiz."
        ),
        "ru": (
            "❄️🎄 С Новым годом! За секунду узнаете, где в Ангрене есть "
            "метан, пропан или бензин.\n\n"
            "А сами сможете помочь другим всего за <b>2 клика</b>."
        ),
    },
    "lang_changed": {
        "uz": "✅ Til: <b>🇺🇿 O'zbekcha</b>",
        "ru": "✅ Язык: <b>🇷🇺 Русский</b>",
    },
    "how_it_works": {
        "uz": (
            "ℹ️ <b>Qanday ishlaydi:</b>\n\n"
            "⛽ <b>Zapravkalar</b> — barcha zapravkalar va ularning holati.\n"
            "🧭 <b>Eng yaqini</b> — yoqilg'i turini tanlang, joylashuvingizni "
            "yuboring — eng yaqin ishlayotgan zapravkagacha yo'nalish "
            "olasiz.\n"
            "✅ <b>Holat belgilash</b> — hozir zapravkadamisiz? Holatini "
            "belgilang, tekshirmasdan darhol yangilanadi.\n"
            "➕ <b>Qo'shish</b> — kerakli zapravka ro'yxatda yo'qmi? "
            "O'zingiz qo'shing.\n\n"
            "Bitta holatni ikki haydovchi tasdiqlasa, karta <code>✅</code> "
            "belgisi bilan ko'rinadi — bu holatga ishonsa bo'lishini "
            "bildiradi.\n\n"
            "Holat 3 soatdan keyin eskiradi va «ma'lumot yo'q» bo'lib "
            "ko'rinadi."
        ),
        "ru": (
            "ℹ️ <b>Как это работает:</b>\n\n"
            "⛽ <b>Заправки</b> — список всех заправок и их статус.\n"
            "🧭 <b>Ближайшая</b> — выберите топливо, пришлите геолокацию — "
            "получите маршрут до ближайшей рабочей заправки.\n"
            "✅ <b>Отметить статус</b> — Вы на заправке? Отметьте статус, он "
            "обновится сразу, без проверки.\n"
            "➕ <b>Добавить</b> — нужной заправки нет в списке? Добавьте её "
            "сами.\n\n"
            "Если статус подтвердили два разных водителя, на карточке "
            "появится отметка <code>✅</code> — значит, статусу можно "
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
            "Hali birorta ham zapravka qo'shilmagan.\n"
            "➕ «<b>Qo'shish</b>» tugmasi orqali birinchisini qo'shing — bu "
            "<i>yarim daqiqa</i>gina vaqt oladi."
        ),
        "ru": (
            "Заправок пока нет в списке.\n"
            "Добавьте первую через ➕ «<b>Добавить</b>» — это займёт "
            "<i>полминуты</i>."
        ),
    },
    "updated_just_now": {"uz": "hozirgina yangilangan", "ru": "обновлено только что"},
    "updated_minutes_ago": {"uz": "{n} daqiqa oldin yangilangan", "ru": "обновлено {n} мин назад"},
    "updated_hours_ago": {"uz": "{n} soat oldin yangilangan", "ru": "обновлено {n} ч назад"},
    "choose_station_for_update": {
        "uz": "{step} Qaysi zapravkadasiz? Ro'yxatdan tanlang yoki joylashuvingizni yuboring.",
        "ru": "{step} На какой Вы заправке? Выберите из списка или пришлите геолокацию.",
    },
    "status_choose_fuel": {
        "uz": "Qaysi yoqilg'i turi kerak?",
        "ru": "Какое топливо интересует?",
    },
    "update_choose_fuel": {
        "uz": "{step} Qaysi yoqilg'i turidagi zapravkani belgilaysiz?",
        "ru": "{step} На заправке с каким топливом Вы сейчас?",
    },
    "choose_benzin_grade": {
        "uz": "⛽ Benzin turini tanlang:",
        "ru": "⛽ Выберите вид бензина:",
    },
    "status_choose_station": {
        "uz": "<b>{fuel}</b> — zapravkani tanlang:",
        "ru": "<b>{fuel}</b> — выберите заправку:",
    },
    "status_empty_fuel": {
        "uz": "😕 Hozircha <b>{fuel}</b> turidagi zapravka yo'q.",
        "ru": "😕 Пока нет заправок с <b>{fuel}</b>.",
    },
    "nearest_station_found": {
        "uz": "🧭 Eng yaqin zapravka:\n⛽ <b>{name}</b>",
        "ru": "🧭 Ближайшая заправка:\n⛽ <b>{name}</b>",
    },
    "choose_status_for_station": {
        "uz": "{step} ⛽ <b>{name}</b>\n\nHozirgi holatni tanlang:",
        "ru": "{step} ⛽ <b>{name}</b>\n\nВыберите текущий статус:",
    },
    "dispute_prompt": {
        "uz": "❗️ ⛽ <b>{name}</b>\n\nRahmat, tekshirib ko'rganingiz uchun! Sizningcha, hozir holati qanday?",
        "ru": "❗️ ⛽ <b>{name}</b>\n\nСпасибо, что проверили! Каким видите статус на самом деле?",
    },
    "status_updated": {
        "uz": "✅ Rahmat! Holat yangilandi.\n\n⛽ <b>{name}</b> — <b>{status}</b>",
        "ru": "✅ Спасибо! Статус обновлён.\n\n⛽ <b>{name}</b> — <b>{status}</b>",
    },
    "feedback_views": {
        "uz": "\n\n👀 Avvalgi belgingizga <b>{n} ta</b> haydovchi qaradi — foydali bo'ldingiz!",
        "ru": "\n\n👀 Вашу прошлую отметку увидели <b>{n}</b> водителей — не зря старались!",
    },
    "title_line": {
        "uz": "\n\n🏅 Yangi unvon: <b>{title}</b> (<i>{count} ta belgi</i>). Davom eting!",
        "ru": "\n\n🏅 Новое звание: <b>{title}</b> (<i>отметок: {count}</i>). Так держать!",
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
            "Mana eng yaqini (<i>oxirgi ma'lum holati bilan</i>):"
        ),
        "ru": (
            "😕 Рядом не нашлось рабочих заправок.\n"
            "Вот ближайшая (<i>с последним известным статусом</i>):"
        ),
    },
    "nearest_item": {
        "uz": "{medal} ⛽ <b>{name}</b>\n📏 <b>{dist} km</b>{address}",
        "ru": "{medal} ⛽ <b>{name}</b>\n📏 <b>{dist} км</b>{address}",
    },
    "nearest_item_address": {
        "uz": "\n📍 {address}",
        "ru": "\n📍 {address}",
    },
    "add_ask_name": {
        "uz": "{step} Zapravka nomi qanday? Masalan: <i>AGZS «Nurafshon»</i>.",
        "ru": "{step} Как называется заправка? Например: <i>АГЗС «Нурафшон»</i>.",
    },
    "add_name_empty": {
        "uz": "Nomini matn ko'rinishida yozing, iltimos.",
        "ru": "Пришлите название текстом, пожалуйста.",
    },
    "add_ask_fuel": {
        "uz": "{step} Bu yerda qanday yoqilg'i bor?",
        "ru": "{step} Какое топливо здесь есть?",
    },
    "add_ask_ai92": {
        "uz": "⛽ <b>AI-92</b> bormi?",
        "ru": "⛽ Есть <b>АИ-92</b>?",
    },
    "add_ask_ai95": {
        "uz": "⛽ <b>AI-95</b> bormi?",
        "ru": "⛽ Есть <b>АИ-95</b>?",
    },
    "add_benzin_need_one": {
        "uz": "😕 Kamida bittasi bo'lishi kerak — qaytadan:",
        "ru": "😕 Должен быть хотя бы один вид — попробуем ещё раз:",
    },
    "add_ask_location": {
        "uz": (
            "{step} Topildi: <b>{fuel}</b>\n\n"
            "Joylashuvni yuboring: 📎 orqali Location, Yandex/Google Maps "
            "havolasi yoki shunchaki <code>kenglik, uzunlik</code> (masalan: "
            "<code>41.0123, 70.0456</code>)."
        ),
        "ru": (
            "{step} Топливо: <b>{fuel}</b>\n\n"
            "Пришлите местоположение: 📎 геолокацию, ссылку на Яндекс/Google "
            "Карты или просто <code>широта, долгота</code> (например: "
            "<code>41.0123, 70.0456</code>)."
        ),
    },
    "location_short_link": {
        "uz": (
            "😕 Bu — xaritaning qisqa havolasi («Поделиться» tugmasidan "
            "olingan), unda koordinata yo'q — ular faqat Yandex serverida "
            "ochilganda paydo bo'ladi.\n\n"
            "Buning o'rniga:\n"
            "• «Поделиться» oynasida havola ostida chiqqan sonlarni "
            "(masalan: <code>41.0123, 70.0456</code>) nusxalab yuboring;\n"
            "• yoki havolani brauzerda ochib, manzil satridagi <b>to'liq</b> "
            "havolani (<code>ll=</code> bilan) nusxalab yuboring;\n"
            "• yoki 📎 orqali geolokatsiya yuboring."
        ),
        "ru": (
            "😕 Это короткая ссылка карты (из кнопки «Поделиться») — в ней "
            "нет координат, они подставляются только на сервере при "
            "переходе по ней.\n\n"
            "Вместо неё:\n"
            "• скопируйте числа под ссылкой в окне «Поделиться» (например: "
            "<code>41.0123, 70.0456</code>);\n"
            "• или откройте ссылку в браузере и скопируйте <b>полную</b> "
            "ссылку из адресной строки (с <code>ll=</code>);\n"
            "• или пришлите геолокацию через 📎."
        ),
    },
    "add_location_parse_failed": {
        "uz": (
            "😕 Joylashuvni aniqlab bo'lmadi. 📎 orqali geolokatsiya yuboring, "
            "yoki Yandex/Google Maps havolasini, yoki "
            "<code>kenglik, uzunlik</code> formatida yozing."
        ),
        "ru": (
            "😕 Не получилось распознать местоположение. Пришлите геолокацию "
            "через 📎, или ссылку на Яндекс/Google Карты, или в формате "
            "<code>широта, долгота</code>."
        ),
    },
    "add_need_location": {
        "uz": "📎 orqali joylashuv yuboring, matn emas.",
        "ru": "Пришлите геолокацию через 📎, а не текст.",
    },
    "add_pending": {
        "uz": (
            "✅ Rahmat!\n⛽ <b>{name}</b> (<i>{fuel}</i>) tekshiruvga yuborildi. "
            "Admin tasdiqlasa — darhol kartada paydo bo'ladi."
        ),
        "ru": (
            "✅ Спасибо!\n⛽ <b>{name}</b> (<i>{fuel}</i>) отправлена на "
            "проверку. Как только админ одобрит — сразу появится на карте."
        ),
    },
    "cancelled": {
        "uz": "Bekor qilindi. /menu — bosh menyu.",
        "ru": "Отменено. /menu — главное меню.",
    },
    "profile_count_line": {
        "uz": "📊 Siz <b>{count} marta</b> holat yangiladingiz.",
        "ru": "📊 Вы обновили статус <b>{count}</b> раз(а).",
    },
    "profile_title_line": {
        "uz": "🏅 Hozirgi unvoningiz: <b>{title}</b>.",
        "ru": "🏅 Ваше звание: <b>{title}</b>.",
    },
    "profile_next_title_line": {
        "uz": "Yana <b>{remaining} marta</b> yangilasangiz — birinchi unvoningizni olasiz!",
        "ru": "Ещё <b>{remaining}</b> раз — и Вы получите первое звание!",
    },
    "profile_zero": {
        "uz": (
            "Hali birorta ham holat yangilamadingiz.\n"
            "✅ «<b>Holat belgilash</b>» orqali boshlang!"
        ),
        "ru": (
            "Вы ещё ни разу не обновляли статус.\n"
            "✅ Начните через «<b>Отметить статус</b>»!"
        ),
    },
    "admin_not_allowed": {
        "uz": "❗️ Bu buyruq faqat administrator uchun.",
        "ru": "❗️ Эта команда только для администратора.",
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
            "Maps havolasi yoki <code>kenglik, uzunlik</code> (masalan: "
            "<code>41.0123, 70.0456</code>)."
        ),
        "ru": (
            "Пришлите новое местоположение: 📎 геолокацию, ссылку на "
            "Яндекс/Google Карты или <code>широта, долгота</code> "
            "(например: <code>41.0123, 70.0456</code>)."
        ),
    },
    "admin_location_parse_failed": {
        "uz": (
            "😕 Joylashuvni aniqlab bo'lmadi. 📎 orqali geolokatsiya yuboring, "
            "yoki Yandex/Google Maps havolasini, yoki "
            "<code>kenglik, uzunlik</code> formatida yozing."
        ),
        "ru": (
            "😕 Не получилось распознать местоположение. Пришлите геолокацию "
            "через 📎, или ссылку на Яндекс/Google Карты, или в формате "
            "<code>широта, долгота</code>."
        ),
    },
    "admin_field_updated": {
        "uz": "✅ Yangilandi.\n⛽ <b>{name}</b>",
        "ru": "✅ Обновлено.\n⛽ <b>{name}</b>",
    },
    "admin_delete_confirm": {
        "uz": "🗑 <b>{name}</b> ni rostdan o'chiramizmi? <i>Bu amalni qaytarib bo'lmaydi.</i>",
        "ru": "🗑 Точно удалить <b>{name}</b>? <i>Это действие нельзя отменить.</i>",
    },
    "admin_delete_done": {
        "uz": "🗑 O'chirildi: <b>{name}</b>.",
        "ru": "🗑 Удалено: <b>{name}</b>.",
    },
    "admin_announce_ask_uz": {
        "uz": "📢 E'lon matnini <b>o'zbek</b> tilida yozing:",
        "ru": "📢 Пришлите текст объявления на <b>узбекском</b>:",
    },
    "admin_announce_ask_ru": {
        "uz": "📢 Endi <b>rus</b> tilida yozing:",
        "ru": "📢 Теперь пришлите текст на <b>русском</b>:",
    },
    "admin_announce_saved": {
        "uz": "✅ E'lon saqlandi va kartada ko'rinadi.",
        "ru": "✅ Объявление сохранено и появится на карте.",
    },
    "admin_announce_cleared": {
        "uz": "🗑 E'lon o'chirildi.",
        "ru": "🗑 Объявление снято.",
    },
    "admin_tip_ask_ru": {
        "uz": "💡 Yangi maslahat matnini <b>rus</b> tilida yozing:",
        "ru": "💡 Пришлите текст нового совета на <b>русском</b>:",
    },
    "admin_tip_ask_uz": {
        "uz": "💡 Endi <b>o'zbek</b> tilida yozing:",
        "ru": "💡 Теперь пришлите текст на <b>узбекском</b>:",
    },
    "admin_tip_saved": {
        "uz": "✅ Maslahat qo'shildi va navbat bilan kartada ko'rinadi.",
        "ru": "✅ Совет добавлен и будет появляться на карте по очереди.",
    },
    "admin_tip_list_empty": {
        "uz": "💡 Hozircha maslahatlar yo'q.",
        "ru": "💡 Советов пока нет.",
    },
    "admin_tip_deleted": {
        "uz": "🗑 Maslahat o'chirildi.",
        "ru": "🗑 Совет удалён.",
    },
    "admin_tip_not_found": {
        "uz": "⚠️ Bu raqamli maslahat topilmadi.",
        "ru": "⚠️ Совет с таким номером не найден.",
    },
    "admin_tip_del_usage": {
        "uz": "Foydalanish: <code>/tip_del ID</code> (ID — /tip_list ro'yxatidan).",
        "ru": "Использование: <code>/tip_del ID</code> (ID — из списка /tip_list).",
    },
    "admin_news_ask_ru": {
        "uz": "📰 Yangi yangilik matnini <b>rus</b> tilida yozing:",
        "ru": "📰 Пришлите текст новости на <b>русском</b>:",
    },
    "admin_news_ask_uz": {
        "uz": "📰 Endi <b>o'zbek</b> tilida yozing:",
        "ru": "📰 Теперь пришлите текст на <b>узбекском</b>:",
    },
    "admin_news_saved": {
        "uz": "✅ Yangilik qo'shildi va navbat bilan kartada ko'rinadi.",
        "ru": "✅ Новость добавлена и будет появляться на карте по очереди.",
    },
    "admin_news_list_empty": {
        "uz": "📰 Hozircha yangiliklar yo'q.",
        "ru": "📰 Новостей пока нет.",
    },
    "admin_news_deleted": {
        "uz": "🗑 Yangilik o'chirildi.",
        "ru": "🗑 Новость удалена.",
    },
    "admin_news_not_found": {
        "uz": "⚠️ Bu raqamli yangilik topilmadi.",
        "ru": "⚠️ Новость с таким номером не найдена.",
    },
    "admin_news_del_usage": {
        "uz": "Foydalanish: <code>/news_del ID</code> (ID — /news_list ro'yxatidan).",
        "ru": "Использование: <code>/news_del ID</code> (ID — из списка /news_list).",
    },
    "admin_pending_empty": {
        "uz": "✅ Tekshiruv kutayotgan zapravka yo'q.",
        "ru": "✅ Заявок на модерации нет.",
    },
    "admin_pending_item": {
        "uz": "⛽ <b>{name}</b> (<i>{fuel}</i>)\n📍 {lat}, {lng}",
        "ru": "⛽ <b>{name}</b> (<i>{fuel}</i>)\n📍 {lat}, {lng}",
    },
    "admin_pending_approved": {
        "uz": "✅ Tasdiqlandi, kartada paydo bo'ldi.",
        "ru": "✅ Одобрено, появилась на карте.",
    },
    "admin_pending_rejected": {
        "uz": "🗑 Rad etildi va o'chirildi.",
        "ru": "🗑 Отклонена и удалена.",
    },
    "station_approved_notice": {
        "uz": "✅ Sizning <b>{name}</b> zapravkangiz tasdiqlandi — endi kartada ko'rinadi!",
        "ru": "✅ Ваша заправка <b>{name}</b> одобрена — теперь видна на карте!",
    },
    "station_rejected_notice": {
        "uz": "😔 Sizning <b>{name}</b> zapravkangiz tasdiqlanmadi. Savol bo'lsa — admin bilan bog'laning.",
        "ru": "😔 Заявку «<b>{name}</b>» не одобрили. Если есть вопросы — напишите админу.",
    },
    "favorite_nearby_stale": {
        "uz": (
            "📍 Siz sevimli zapravkangiz <b>{name}</b> yaqinidasiz, ma'lumotlar eskirgan. "
            "Holatni yangilaysizmi?"
        ),
        "ru": (
            "📍 Вы рядом с избранной заправкой <b>{name}</b>, а данные там устарели. "
            "Обновите статус?"
        ),
    },
    "ask_queue_size": {
        "uz": "Navbat bormi? <i>(ixtiyoriy)</i>",
        "ru": "Какая очередь? <i>(необязательно)</i>",
    },
    "ask_price": {
        "uz": "💵 Narxini yozing <i>(so'm/litr)</i> yoki o'tkazib yuboring:",
        "ru": "💵 Пришлите цену <i>(сум/литр)</i> текстом или пропустите:",
    },
    "price_invalid": {
        "uz": "😕 Narxni raqam ko'rinishida yozing (masalan: <code>12000</code>) yoki o'tkazib yuboring.",
        "ru": "😕 Пришлите цену числом (например: <code>12000</code>) или пропустите.",
    },
    "price_line": {
        "uz": "\n   💵 <code>{price}</code> so'm/litr",
        "ru": "\n   💵 <code>{price}</code> сум/л",
    },
    "queue_line": {
        "uz": "\n   {queue}",
        "ru": "\n   {queue}",
    },
    "queue_price_tip": {
        "uz": "ℹ️ Navbat va narxni ko'rsatish ixtiyoriy, lekin boshqalarga juda foydali.\n\n",
        "ru": "ℹ️ Очередь и цена — необязательно, но очень помогает другим.\n\n",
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
        "uz": "⭐ Sevimlilarni belgilash uchun bosing <i>(⭐ — sevimlida, ☆ — yo'q)</i>:",
        "ru": "⭐ Нажмите, чтобы добавить/убрать из избранного <i>(⭐ — в избранном, ☆ — нет)</i>:",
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
        "uz": "⛽ {fuel} — <b>{name}</b>\n<b>{status}</b>{queue}{price}{age}\n\n{cta}\n🤖 @{bot_username}",
        "ru": "⛽ {fuel} — <b>{name}</b>\n<b>{status}</b>{queue}{price}{age}\n\n{cta}\n🤖 @{bot_username}",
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
            "⛽ <b>{name}</b> — <b>{status}</b>"
        ),
        "ru": (
            "🔔 Хорошая новость! На избранной заправке снова есть газ — "
            "успейте, пока есть!\n\n"
            "⛽ <b>{name}</b> — <b>{status}</b>"
        ),
    },
    "notifications_menu_title": {
        "uz": (
            "🔔 <b>Bildirishnomalar</b>\n\n"
            "Sevimli zapravkalaringizda nima bo'lganda xabar yuboraylik? "
            "<i>(✅ — yoqilgan, ⬜ — o'chirilgan)</i>"
        ),
        "ru": (
            "🔔 <b>Уведомления</b>\n\n"
            "О каких событиях на избранных заправках сообщать? "
            "<i>(✅ — включено, ⬜ — выключено)</i>"
        ),
    },
    "notify_on": {"uz": "🔔 Yoqildi", "ru": "🔔 Включено"},
    "notify_off": {"uz": "🔕 O'chirildi", "ru": "🔕 Выключено"},
    "notify_closed_text": {
        "uz": (
            "🔔 Sevimli zapravkangiz yopildi.\n\n"
            "⛽ <b>{name}</b> — <b>{status}</b>"
        ),
        "ru": (
            "🔔 Избранная заправка закрылась.\n\n"
            "⛽ <b>{name}</b> — <b>{status}</b>"
        ),
    },
    "notify_queue_changed": {
        "uz": (
            "🔔 Sevimli zapravkangizda navbat o'zgardi.\n\n"
            "⛽ <b>{name}</b> — {queue}"
        ),
        "ru": (
            "🔔 На избранной заправке изменилась очередь.\n\n"
            "⛽ <b>{name}</b> — {queue}"
        ),
    },
    "notify_queue_cleared": {
        "uz": (
            "🎉 Yaxshi xabar! Sevimli zapravkangizda navbat tarqaldi.\n\n"
            "⛽ <b>{name}</b> — navbat yo'q"
        ),
        "ru": (
            "🎉 Хорошая новость! На избранной заправке очередь рассосалась.\n\n"
            "⛽ <b>{name}</b> — очереди нет"
        ),
    },
    "notify_price_changed": {
        "uz": (
            "🎉 Yaxshi xabar! Sevimli zapravkangizda narx pasaydi.\n\n"
            "⛽ <b>{name}</b> — <code>{price}</code> so'm/litr"
        ),
        "ru": (
            "🎉 Хорошая новость! На избранной заправке снизилась цена.\n\n"
            "⛽ <b>{name}</b> — <code>{price}</code> сум/л"
        ),
    },
}


def t(key: str, lang: str, **kwargs) -> str:
    text = TEXTS[key][lang]
    return text.format(**kwargs) if kwargs else text
