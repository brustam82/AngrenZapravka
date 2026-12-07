import os

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DB_PATH = os.getenv("DB_PATH", "angren_zapravka.db")

# Через сколько минут статус считается устаревшим и помечается "нет данных"
STATUS_STALE_MINUTES = 180

# Сколько ближайших заправок показывать в "Ближайшей открытой заправке"
NEAREST_RESULTS_LIMIT = 3

FUEL_TYPES = ("metan", "propan", "ai92")
STATUSES = ("working", "closed", "queue", "low_fuel")
