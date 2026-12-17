import datetime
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
# с конкретной маркой. Один физический бензин-АЗС с АИ-92 и АИ-95 — это
# две строки в stations с одинаковыми координатами.
FUEL_GROUPS = ("metan", "propan", "benzin")
FUEL_GROUP_MEMBERS = {
    "metan": ("metan",),
    "propan": ("propan",),
    "benzin": ("ai92", "ai95"),
}

# Метан продаётся за кубометр, остальное — за литр (решение владельца).
PRICE_UNIT_M3 = {"metan"}

# Разумные границы цены в сумах — защита от опечаток ("4.5" вместо 4500,
# лишние нули). Широкие намеренно: точные цены меняются, а отсечь надо
# только явную ошибку.
PRICE_MIN = 1_000
PRICE_MAX = 50_000

# --- Защита от ложных отметок (Ф2) ---
# Отметка считается "с места", если водитель прислал геолокацию не дальше
# этого расстояния от заправки (так же делает Waze — отчёт только рядом).
MARK_RADIUS_M = 500
# Сколько минут действует проверка "вы рядом" после отправки геолокации.
NEAR_VALID_MINUTES = 20
# Один водитель — одна отметка на заправку за это время (повтор в окне
# считается исправлением своей же отметки, а не новой).
SAME_STATION_COOLDOWN_MIN = 10
# Не больше стольких новых отметок в час от одного водителя.
USER_MARKS_PER_HOUR = 20
# Отметка "из списка" (не с места) не может перебить свежую отметку
# другого водителя, сделанную на месте, младше этого возраста.
ONSITE_PROTECT_MIN = 30
# Уведомление об одной и той же заправке одному человеку — не чаще.
NOTIFY_COOLDOWN_MIN = 30

# "Ближайшая" дальше этого расстояния бессмысленна — водитель не в Ангрене.
NEAREST_MAX_KM = 30

# Прямоугольник вокруг Ангрена для новых заявок (защита от точек в Москве
# и т.п.). С запасом ~20 км во все стороны от города.
AREA_LAT = (40.80, 41.25)
AREA_LON = (69.75, 70.55)
ADD_NAME_MIN, ADD_NAME_MAX = 2, 60
ADD_PER_DAY_LIMIT = 5
# Новая заявка ближе этого к существующей заправке с похожим названием —
# дубль.
DUPLICATE_RADIUS_M = 300

# Публичный адрес сервиса — используется для ссылки на карту (Telegram
# Mini App и обычная веб-страница открывают один и тот же URL).
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "https://angrenzapravka.onrender.com")
MAP_URL = f"{PUBLIC_BASE_URL}/map"

# Ключ MapTiler (необязательный) для другого стиля тайлов. Без ключа —
# обычные тайлы OpenStreetMap.
MAPTILER_KEY = os.getenv("MAPTILER_KEY", "")

# Погода — Open-Meteo (бесплатно для некоммерческого использования,
# подпись источника обязательна). Координаты центра Ангрена.
WEATHER_LAT = 41.0167
WEATHER_LON = 70.1436
WEATHER_CACHE_MINUTES = 30

TASHKENT_TZ = datetime.timezone(datetime.timedelta(hours=5))


def is_festive(now: datetime.datetime | None = None) -> bool:
    """Новогодний слой: с 1 декабря по 15 января включительно (по времени
    Ташкента). Переменная окружения FESTIVE_MODE=true/false переопределяет
    дату — например, чтобы выключить раньше без правки кода."""
    override = os.getenv("FESTIVE_MODE")
    if override is not None and override.strip() != "":
        return override.strip().lower() == "true"
    now = now or datetime.datetime.now(TASHKENT_TZ)
    return now.month == 12 or (now.month == 1 and now.day <= 15)


# Telegram user_id администраторов (через запятую в ADMIN_IDS).
ADMIN_IDS = {
    int(uid.strip()) for uid in os.getenv("ADMIN_IDS", "").split(",") if uid.strip().isdigit()
}


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS
