"""
Сид-список заправок Ангрена.

Актуализировано в декабре 2026 по данным Яндекс.Карт (категории "АЗС" и
"АГЗС" для города Ангрен + точечные поисковые запросы "Метан Ангрен",
"Пропан Ангрен", "АГЗС Ангрен" и т.д.). Несколько дублирующихся карточек
на одном и том же месте (например "Propan Azs" и generic "АГЗС" в
махалле Гафур Гулом) объединены в одну запись.

Название и адрес хранятся в одном поле на узбекской латинице (это язык
интерфейса по умолчанию и большинства пользователей) — переключение на
русский язык меняет только текст интерфейса, а не эти значения.

is_placeholder=0 — станция подтверждена на Яндекс.Картах, координаты
взяты из карточки места (ll=.../ссылка маршрута), есть реальные отзывы
пользователей.

is_placeholder=1 — карточка на Яндекс.Картах существует, но без отзывов
и/или без точного адреса (использованы приблизительные/дефолтные
координаты центра города) — стоит перепроверить на месте.
"""

SEED_STATIONS = [
    # --- Gaz (metan/propan), Yandex.Kartalarda tasdiqlangan ---
    {
        "name": "Metan gaz",
        "fuel_type": "metan",
        "address": "Angren, Mustaqillik mahallasi",
        "latitude": 41.006604,
        "longitude": 70.098605,
        "is_placeholder": 0,
    },
    {
        "name": "Propan Azs",
        "fuel_type": "propan",
        "address": "Angren, G'afur G'ulom mahallasi",
        "latitude": 40.987398,
        "longitude": 70.060296,
        "is_placeholder": 0,
    },
    {
        "name": "Angren neft biznes",
        "fuel_type": "metan",
        "address": "Angren, Buston mahallasi, Alisher Navoiy ko'chasi, 189",
        "latitude": 41.014340,
        "longitude": 70.116778,
        "is_placeholder": 0,
    },
    {
        "name": "AZS (Chinniobod)",
        "fuel_type": "metan",
        "address": "Angren, Chinniobod mahallasi, Ohangaron ko'chasi, 14B",
        "latitude": 41.031153,
        "longitude": 70.139847,
        "is_placeholder": 0,
    },
    {
        "name": "Metan (Kimyogar)",
        "fuel_type": "metan",
        "address": "Angren, Kimyogar mahallasi",
        "latitude": 40.995069,
        "longitude": 70.060354,
        "is_placeholder": 1,
    },
    # --- Benzin/DT (AZS), Yandex.Kartalarda tasdiqlangan ---
    {
        "name": "Lukoil",
        "fuel_type": "ai92",
        "address": "Angren, Yangi Gushsoy mahallasi",
        "latitude": 40.992292,
        "longitude": 70.036707,
        "is_placeholder": 0,
    },
    {
        "name": "Carvon",
        "fuel_type": "ai92",
        "address": "Angren, Do'stlik ko'chasi, 104",
        "latitude": 40.993075,
        "longitude": 70.052423,
        "is_placeholder": 0,
    },
    {
        "name": "Global Gas",
        "fuel_type": "ai92",
        "address": "Angren, Alisher Navoiy ko'chasi, 1",
        "latitude": 41.021427,
        "longitude": 70.099499,
        "is_placeholder": 0,
    },
    {
        "name": "AZS (Mustaqillik, 76)",
        "fuel_type": "ai92",
        "address": "Angren, Mustaqillik mahallasi, Ohangaron ko'chasi, 76",
        "latitude": 41.009966,
        "longitude": 70.098228,
        "is_placeholder": 0,
    },
    {
        "name": "AZS (Do'stlik, 122)",
        "fuel_type": "ai92",
        "address": "Angren, Do'stlik mahallasi, Ohangaron ko'chasi, 122",
        "latitude": 40.996941,
        "longitude": 70.069060,
        "is_placeholder": 0,
    },
    {
        "name": "AZS (Do'stona ko'chasi, 18)",
        "fuel_type": "ai92",
        "address": "Angren, Do'stona ko'chasi, 18",
        "latitude": 41.026649,
        "longitude": 70.074332,
        "is_placeholder": 0,
    },
    {
        "name": "AZS (Yangi Gushsoy, Yoshlik 118)",
        "fuel_type": "ai92",
        "address": "Angren, Yangi Gushsoy mahallasi, Yoshlik ko'chasi, 118",
        "latitude": 40.987058,
        "longitude": 70.035939,
        "is_placeholder": 0,
    },
    # --- Yandex.Kartalarda topildi, lekin sharhlarsiz/aniq manzilsiz ---
    {
        "name": "AZS (Jigariston)",
        "fuel_type": "ai92",
        "address": "Angren, Jigariston mahallasi (tekshirish kerak)",
        "latitude": 41.017216,
        "longitude": 70.181905,
        "is_placeholder": 1,
    },
    {
        "name": "Metan eco",
        "fuel_type": "metan",
        "address": "Angren (tekshirish kerak)",
        "latitude": 41.021427,
        "longitude": 70.099499,
        "is_placeholder": 1,
    },
]
