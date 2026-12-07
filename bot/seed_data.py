"""
Сид-список заправок Ангрена.

is_placeholder=0 — станция найдена на Google Maps (поиск "АГЗС Ангрен" /
"пропан Ангрен"), координаты взяты из карточки места на карте (как правило
точность в пределах нескольких метров). Название, адрес и тип топлива всё
равно стоит сверить на месте — Google Maps не всегда точно разделяет
метан/пропан/АИ-92 для одной и той же точки.

is_placeholder=1 — реальной карточки на картах не нашлось (или тип топлива
для найденной точки не подтверждён). Координаты — реалистичная оценка
(подставлены в черте города рядом с другими известными заправками), их
обязательно нужно проверить и поправить через "➕ Добавить заправку" или
напрямую в БД, прежде чем доверять им для построения маршрута.
"""

SEED_STATIONS = [
    # --- Найдены на Google Maps, координаты реальные ---
    {
        "name": "Propan Azs",
        "fuel_type": "propan",
        "address": "Angren, Toshkent viloyati",
        "latitude": 40.9930645,
        "longitude": 70.0516857,
        "is_placeholder": 0,
    },
    {
        "name": "АЗС Saneg",
        "fuel_type": "ai92",
        "address": "Angren, Toshkent viloyati (X3W7+WXG)",
        "latitude": 40.997408,
        "longitude": 70.066317,
        "is_placeholder": 0,
    },
    {
        "name": "Metan Gaz",
        "fuel_type": "metan",
        "address": "Angren, Toshkent viloyati (2462+36)",
        "latitude": 41.0101888,
        "longitude": 70.1005495,
        "is_placeholder": 0,
    },
    {
        "name": "Gaz Zapravka (KPG)",
        "fuel_type": "metan",
        "address": "Angren, Toshkent viloyati (23GF+GP4)",
        "latitude": 41.0262668,
        "longitude": 70.0743319,
        "is_placeholder": 0,
    },
    {
        "name": "АЗС (Angren)",
        "fuel_type": "ai92",
        "address": "Angren, Toshkent viloyati (236P+X52)",
        "latitude": 41.0123758,
        "longitude": 70.0854051,
        "is_placeholder": 0,
    },
    {
        "name": "Angren Metan",
        "fuel_type": "metan",
        "address": "Angren, Toshkent viloyati (24JQ+GV)",
        "latitude": 41.031367,
        "longitude": 70.1396782,
        "is_placeholder": 0,
    },
    {
        "name": "Angren Metan (2)",
        "fuel_type": "metan",
        "address": "Angren, Toshkent viloyati (2486+VQ)",
        "latitude": 41.0171329,
        "longitude": 70.1118949,
        "is_placeholder": 0,
    },
    {
        "name": "АЗС №2",
        "fuel_type": "ai92",
        "address": "Angren, Toshkent viloyati",
        "latitude": 41.0069048,
        "longitude": 70.0915396,
        "is_placeholder": 0,
    },
    # --- Плейсхолдеры: координаты оценочные, требуют проверки на месте ---
    {
        "name": 'АГЗС "Нурафшон" (ПЛЕЙСХОЛДЕР, проверить)',
        "fuel_type": "propan",
        "address": "массив Нурафшон, Ангрен (требует проверки)",
        "latitude": 41.0050,
        "longitude": 70.0800,
        "is_placeholder": 1,
    },
    {
        "name": 'АГЗС "Юбилейная" (ПЛЕЙСХОЛДЕР, проверить)',
        "fuel_type": "propan",
        "address": "ул. Юбилейная, Ангрен (требует проверки)",
        "latitude": 41.0200,
        "longitude": 70.0650,
        "is_placeholder": 1,
    },
    {
        "name": 'АГЗС "Чорвадор" (ПЛЕЙСХОЛДЕР, проверить)',
        "fuel_type": "metan",
        "address": "ул. Чорвадор, Ангрен (требует проверки)",
        "latitude": 41.0220,
        "longitude": 70.1200,
        "is_placeholder": 1,
    },
    {
        "name": 'АЗС "Олмалык йули" (ПЛЕЙСХОЛДЕР, проверить)',
        "fuel_type": "ai92",
        "address": "трасса на Алмалык, Ангрен (требует проверки)",
        "latitude": 41.0000,
        "longitude": 70.0300,
        "is_placeholder": 1,
    },
]
