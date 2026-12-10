import os

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# Постоянное хранилище (Supabase/Postgres) — обязателен в проде: диск
# бесплатного Render-сервиса временный и стирается при каждом деплое/
# перезапуске, поэтому локальный SQLite-файл для продакшена не годится.
DATABASE_URL = os.getenv("DATABASE_URL", "")

# Через сколько минут статус считается устаревшим и помечается "нет данных"
STATUS_STALE_MINUTES = 180

# Сколько ближайших заправок показывать в "Ближайшей открытой заправке"
NEAREST_RESULTS_LIMIT = 3

FUEL_TYPES = ("metan", "propan", "ai92", "ai95")
STATUSES = ("working", "closed", "queue", "low_fuel")

# Пользователь выбирает топливо в боте в 2 уровня: сначала одна из 3
# категорий (метан/пропан/бензин), и только для бензина — ещё один шаг
# с конкретной маркой. Так один физический бензин-АЗС, продающая и АИ-92,
# и АИ-95, остаётся двумя обычными строками в stations (как сегодня любая
# заправка — одна строка на один вид топлива), без отдельной таблицы и
# миграции данных: это расширяет уже работающую модель, а не ломает её.
FUEL_GROUPS = ("metan", "propan", "benzin")
FUEL_GROUP_MEMBERS = {
    "metan": ("metan",),
    "propan": ("propan",),
    "benzin": ("ai92", "ai95"),
}

# Публичный адрес сервиса — используется для ссылки на карту (Telegram
# Mini App и обычная веб-страница открывают один и тот же URL).
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "https://angrenzapravka.onrender.com")
MAP_URL = f"{PUBLIC_BASE_URL}/map"

# Ключ MapTiler (бесплатный тариф, cloud.maptiler.com) для красивых светлых
# тайлов карты с полными названиями улиц (данные OSM) — см. bot/webapp_static/
# map.js. Пока не задан, карта показывает обычные OSM-тайлы (с названиями,
# но без минималистичного стиля) — см. комментарий в map.js.
MAPTILER_KEY = os.getenv("MAPTILER_KEY", "")

# Новогодний визуальный слой (приветствие бота + снег/градиент в Mini App) —
# один переключатель, чтобы после праздников вернуть обычный вид без правок
# кода: поменять переменную окружения на Render и сохранить (авто-редеплой).
FESTIVE_MODE = os.getenv("FESTIVE_MODE", "false").lower() == "true"

# Telegram user_id администраторов, которым доступны /edit и /delete для
# исправления неточностей в списке заправок (через запятую в ADMIN_IDS).
ADMIN_IDS = {
    int(uid.strip()) for uid in os.getenv("ADMIN_IDS", "").split(",") if uid.strip().isdigit()
}


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS
