"""
Сид-список заправок Ангрена.

ВАЖНО: часть записей — реальные названия, найденные в открытых справочниках
(Golden Pages, Yellow Pages), но без подтверждённого точного адреса/координат.
Часть записей — реалистичные плейсхолдеры (типичные для Ангрена районы/улицы),
созданные потому что полного открытого списка АГЗС города не существует.

Поле is_placeholder=1 означает: "требует проверки пользователем" — адрес,
координаты и сам факт существования заправки нужно уточнить на месте и
исправить через саму базу (команда "Добавить заправку" или ручное
редактирование БД), прежде чем считать данные надёжными.

is_placeholder=0 — название станции подтверждено открытым источником
(см. комментарий), но адрес всё равно стоит проверить на месте.
"""

SEED_STATIONS = [
    # --- Станции с именами, встречающимися в открытых справочниках ---
    {
        "name": 'АГЗС "Angren Gaz Kompressor" (метан)',
        "fuel_type": "metan",
        "address": "Ангрен, ориентир: городская электросеть / ГУП «Ангрен иссиклик энергияси» (уточнить точный адрес)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 0,  # найдено в Golden Pages, адрес обрезан в источнике
    },
    {
        "name": 'АЗС "SANEG" (Ангрен)',
        "fuel_type": "ai92",
        "address": "Ангрен, ул. Ахангаранская (уточнить)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 0,
    },
    {
        "name": 'АЗС "CARVON" №52',
        "fuel_type": "ai92",
        "address": "Ангрен (точный адрес уточнить)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 0,
    },
    {
        "name": "O'ZBEKNEFTEGAZ АЗС №52",
        "fuel_type": "ai92",
        "address": "Ангрен (точный адрес уточнить)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 0,
    },
    {
        "name": 'АЗС "Uzbek Ilgor Oil"',
        "fuel_type": "ai92",
        "address": "Ангрен (точный адрес уточнить)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 0,
    },
    # --- Реалистичные плейсхолдеры (требуют проверки и дозаполнения) ---
    {
        "name": 'АГЗС "Шахтёр" (ПЛЕЙСХОЛДЕР, проверить)',
        "fuel_type": "metan",
        "address": "район Шахтёрский, Ангрен (требует проверки)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 1,
    },
    {
        "name": 'АГЗС "Янгиобод" (ПЛЕЙСХОЛДЕР, проверить)',
        "fuel_type": "metan",
        "address": "массив Янгиобод, Ангрен (требует проверки)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 1,
    },
    {
        "name": 'АГЗС "Чорвадор" (ПЛЕЙСХОЛДЕР, проверить)',
        "fuel_type": "metan",
        "address": "ул. Чорвадор, Ангрен (требует проверки)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 1,
    },
    {
        "name": 'АГЗС "Центральная" пропан (ПЛЕЙСХОЛДЕР, проверить)',
        "fuel_type": "propan",
        "address": "центр города, Ангрен (требует проверки)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 1,
    },
    {
        "name": 'АГЗС "Нурафшон" пропан (ПЛЕЙСХОЛДЕР, проверить)',
        "fuel_type": "propan",
        "address": "массив Нурафшон, Ангрен (требует проверки)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 1,
    },
    {
        "name": 'АГЗС "Юбилейная" пропан (ПЛЕЙСХОЛДЕР, проверить)',
        "fuel_type": "propan",
        "address": "ул. Юбилейная, Ангрен (требует проверки)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 1,
    },
    {
        "name": 'АЗС "Олмалык йули" АИ-92 (ПЛЕЙСХОЛДЕР, проверить)',
        "fuel_type": "ai92",
        "address": "трасса на Алмалык, Ангрен (требует проверки)",
        "latitude": None,
        "longitude": None,
        "is_placeholder": 1,
    },
]
