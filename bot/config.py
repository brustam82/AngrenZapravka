import os

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DB_PATH = os.getenv("DB_PATH", "angren_zapravka.db")

# Через сколько минут статус считается устаревшим и помечается "нет данных"
STATUS_STALE_MINUTES = 180

FUEL_TYPES = {
    "metan": "🔵 МЕТАН",
    "propan": "🟠 ПРОПАН",
    "ai92": "⛽ АИ-92",
}

STATUSES = {
    "working": "🟢 Работает",
    "closed": "🔴 Закрыта",
    "queue": "🟡 Очередь",
    "low_fuel": "🟠 Мало топлива",
}

STATUS_NO_DATA = "⚪ Нет свежих данных"
