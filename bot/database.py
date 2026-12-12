"""
Слой доступа к данным. Хранилище — Postgres (Supabase, бесплатный тариф),
через пул соединений asyncpg.

Раньше здесь был SQLite (aiosqlite) с файлом на локальном диске — но диск
бесплатного Render-сервиса временный и стирается при каждом деплое/
перезапуске контейнера, то есть все отметки статусов и избранное пропадали.
Postgres живёт отдельно от контейнера бота и переживает любой деплой.

ssl="require" в create_pool обязателен: без явного указания asyncpg на
этой связке (Windows + пулер Supabase) падает с ConnectionRefusedError
ещё до начала TLS-рукопожатия — тот же сетевой путь при явном ssl="require"
подключается без проблем.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass

import asyncpg

from bot.config import DATABASE_URL, STATUS_STALE_MINUTES
from bot.i18n import DEFAULT_LANG

_pool: asyncpg.Pool | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS stations (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    fuel_type TEXT NOT NULL CHECK (fuel_type IN ('metan', 'propan', 'ai92', 'ai95')),
    address TEXT,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    is_placeholder INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'unknown',
    status_updated_at TEXT,
    status_updated_by BIGINT,
    views_since_update INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT now()::text
);

CREATE TABLE IF NOT EXISTS users (
    user_id BIGINT PRIMARY KEY,
    language TEXT NOT NULL DEFAULT 'uz',
    marks_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT now()::text
);

CREATE TABLE IF NOT EXISTS favorites (
    user_id BIGINT NOT NULL,
    station_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT now()::text,
    PRIMARY KEY (user_id, station_id)
);

-- Единственная строка (id=1) с объявлением в топбаре карты — пока один
-- простой слот (см. get_announcement/set_announcement), без истории и
-- расписания: админ меняет текст командой /announce, когда нужно.
CREATE TABLE IF NOT EXISTS app_settings (
    id INTEGER PRIMARY KEY DEFAULT 1,
    announce_uz TEXT NOT NULL DEFAULT '',
    announce_ru TEXT NOT NULL DEFAULT '',
    updated_at TEXT
);

-- Пул коротких советов для рамки в правой (погодной) колонке топбара —
-- несколько штук в день, ротация по времени считается на фронте
-- (см. renderTip() в map.js), здесь только сам список uz/ru-пар.
-- Админ управляет списком командами /tip_add, /tip_list, /tip_del —
-- без правки кода и редеплоя.
CREATE TABLE IF NOT EXISTS tips (
    id SERIAL PRIMARY KEY,
    tip_uz TEXT NOT NULL,
    tip_ru TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT now()::text
);

-- Пул новостей/уведомлений по стране для левой колонки топбара (там же,
-- где лого/слоган или разовое /announce) — та же механика ротации по
-- времени, что и у tips (см. renderAnnounce() в map.js). Админ управляет
-- командами /news_add, /news_list, /news_del.
CREATE TABLE IF NOT EXISTS news_items (
    id SERIAL PRIMARY KEY,
    news_uz TEXT NOT NULL,
    news_ru TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT now()::text
);
"""

# Стартовый набор советов по экономии топлива — чтобы блок не был пустым
# сразу после деплоя. Добавляются один раз, если таблица tips пуста (см.
# seed_tips_if_empty) — админ может дополнять/удалять через /tip_add и
# /tip_del, этот список не перезатирается при следующих деплоях.
SEED_TIPS = [
    {
        "ru": "Держите шины накачанными по норме — это снижает расход топлива до 3%.",
        "uz": "Shinalarni belgilangan bosimda ushlab turing — bu yoqilg‘i sarfini 3%gacha kamaytiradi.",
    },
    {
        "ru": "Резкий старт и торможение увеличивают расход топлива почти на 30%. Ведите плавно.",
        "uz": "Keskin start va to‘satdan to‘xtash yoqilg‘i sarfini 30%gacha oshiradi. Avtomobilni silliq boshqaring.",
    },
    {
        "ru": "Лишний груз в багажнике повышает расход — убирайте всё ненужное.",
        "uz": "Yukxonadagi keraksiz yuklar yoqilg‘i sarfini oshiradi — ortiqcha narsalarni olib tashlang.",
    },
    {
        "ru": "Не прогревайте двигатель на месте дольше необходимого — трогайтесь и прогревайтесь в движении.",
        "uz": "Dvigatelni joyida kerakidan uzoq isitmang — yurib turib isitish yaxshiroq.",
    },
    {
        "ru": "Закрытые окна на высокой скорости экономят топливо за счёт меньшего сопротивления воздуха.",
        "uz": "Yuqori tezlikda deraza yopiq bo‘lsa, havo qarshiligi kamayadi va yoqilg‘i tejaladi.",
    },
    {
        "ru": "Своевременная замена воздушного фильтра помогает двигателю работать экономичнее.",
        "uz": "Havo filtrini o‘z vaqtida almashtirish dvigatelning tejamkor ishlashiga yordam beradi.",
    },
    {
        "ru": "Держите скорость равномерной — частые разгоны и сбросы скорости расходуют больше топлива.",
        "uz": "Tezlikni bir xil darajada ushlab turing — tez-tez tezlanish va sekinlashish yoqilg‘ini ko‘proq sarflaydi.",
    },
    {
        "ru": "Планируйте маршрут заранее, чтобы избежать пробок и лишнего пробега.",
        "uz": "Tirbandliklardan va ortiqcha yurishdan qochish uchun yo‘lni oldindan rejalashtiring.",
    },
]

# Стартовый набор новостей для левой колонки топбара — два нейтральных,
# не привязанных к дате пункта, чтобы пул не был пустым сразу после
# деплоя. Админ заменяет их реальными новостями из официальных каналов
# через /news_add/ /news_del, этот список не перезатирается повторно.
SEED_NEWS = [
    {
        "ru": "Следите за актуальными новостями о дорогах и топливе в официальных каналах ГУБДД и Минтранса Узбекистана.",
        "uz": "O'zbekiston YHXBB va Transport vazirligining rasmiy kanallarida yo'llar va yoqilg'i bo'yicha so'nggi yangiliklarni kuzatib boring.",
    },
    {
        "ru": "Едете в другой город? В приложении уже есть прогноз погоды на 5 дней — проверьте маршрут заранее.",
        "uz": "Boshqa shaharga ketyapsizmi? Ilovada 5 kunlik ob-havo prognozi bor — yo'lni oldindan tekshiring.",
    },
]

# Колонки, добавленные в stations/users после первого релиза. Добавляются
# через ALTER TABLE ... ADD COLUMN IF NOT EXISTS при старте — так не теряем
# данные уже развёрнутой базы при обновлении кода.
STATION_NEW_COLUMNS = {
    "status_confirmed_at": "TEXT",
    "status_confirmed_by": "BIGINT",
    "queue_size": "TEXT",
    "price": "DOUBLE PRECISION",
    # Модерация новых станций от обычных юзеров (см. add_station.py) — по
    # умолчанию 1, чтобы уже существующие строки (сид-данные и всё, что
    # было добавлено ДО этой колонки) остались видны как есть, без скрытого
    # разового "исчезновения" половины карты после деплоя. Новые заявки от
    # юзеров add_station() вставляет явно с is_approved=0.
    "is_approved": "INTEGER NOT NULL DEFAULT 1",
    "submitted_by": "BIGINT",
}

# Расширение новостной карточки до настоящей карусели (источник/ссылка/
# категория/время публикации) — добавлено позже исходной news_items, тем же
# идемпотентным паттерном ALTER TABLE ... ADD COLUMN IF NOT EXISTS, что и
# STATION_NEW_COLUMNS/USER_NEW_COLUMNS выше. category — одна из "fuel"/
# "country"/"city" (см. CATEGORY_ICON в map.js), по умолчанию "country",
# чтобы уже существующие (старые) записи не остались без иконки.
NEWS_NEW_COLUMNS = {
    "source": "TEXT",
    "url": "TEXT",
    "category": "TEXT NOT NULL DEFAULT 'country'",
    "published_at": "TEXT NOT NULL DEFAULT now()::text",
}

USER_NEW_COLUMNS = {
    "seen_queue_tip": "INTEGER NOT NULL DEFAULT 0",
    # Настройки уведомлений (см. 🔔 "Уведомления" в "Ещё") — каждая НЕЗАВИСИМО
    # включается/выключается пользователем для его избранных заправок.
    # notify_available по умолчанию ВКЛЮЧЕНА (1) — это уже бывшее поведение
    # _notify_favorites, оставляем его как есть для всех существующих
    # пользователей. Остальные три — новые типы событий, по умолчанию
    # выключены (0), чтобы не начать спамить никого без явного согласия.
    "notify_available": "INTEGER NOT NULL DEFAULT 1",
    "notify_closed": "INTEGER NOT NULL DEFAULT 0",
    "notify_queue": "INTEGER NOT NULL DEFAULT 0",
    "notify_price": "INTEGER NOT NULL DEFAULT 0",
}

# Фиксированный набор колонок-настроек уведомлений — используется и как
# "белый список" допустимых значений `field` при подстановке имени колонки
# в SQL (toggle_notification_setting/get_favorite_user_ids_with_setting),
# и как единый источник правды о том, какие типы уведомлений вообще есть.
NOTIFY_FIELDS = ("notify_available", "notify_closed", "notify_queue", "notify_price")

# Список допустимых fuel_type расширился (добавлен 'ai95' — АИ-95, отдельно
# от АИ-92). У уже развёрнутой базы CHECK-constraint из SCHEMA выше не
# применяется повторно (CREATE TABLE IF NOT EXISTS её не трогает), поэтому
# пересоздаём её явно при каждом старте. DROP IF EXISTS + ADD — идемпотентно
# и не трогает ни одну существующую строку/значение.
FUEL_TYPE_CHECK_MIGRATION = (
    "ALTER TABLE stations DROP CONSTRAINT IF EXISTS stations_fuel_type_check",
    "ALTER TABLE stations ADD CONSTRAINT stations_fuel_type_check "
    "CHECK (fuel_type IN ('metan', 'propan', 'ai92', 'ai95'))",
)


async def _get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(dsn=DATABASE_URL, ssl="require", min_size=1, max_size=5)
    return _pool


@dataclass
class Station:
    id: int
    name: str
    fuel_type: str
    address: str | None
    latitude: float
    longitude: float
    is_placeholder: bool
    status: str
    status_updated_at: str | None
    status_updated_by: int | None
    views_since_update: int
    status_confirmed_at: str | None
    status_confirmed_by: int | None
    queue_size: str | None
    price: float | None
    is_approved: bool
    submitted_by: int | None

    def is_stale(self) -> bool:
        if not self.status_updated_at:
            return True
        updated = datetime.datetime.fromisoformat(self.status_updated_at)
        age = datetime.datetime.utcnow() - updated
        return age > datetime.timedelta(minutes=STATUS_STALE_MINUTES)

    def is_confirmed(self) -> bool:
        return bool(self.status_confirmed_at) and not self.is_stale()


def _row_to_station(row: asyncpg.Record) -> Station:
    return Station(
        id=row["id"],
        name=row["name"],
        fuel_type=row["fuel_type"],
        address=row["address"],
        latitude=row["latitude"],
        longitude=row["longitude"],
        is_placeholder=bool(row["is_placeholder"]),
        status=row["status"],
        status_updated_at=row["status_updated_at"],
        status_updated_by=row["status_updated_by"],
        views_since_update=row["views_since_update"],
        status_confirmed_at=row["status_confirmed_at"],
        status_confirmed_by=row["status_confirmed_by"],
        queue_size=row["queue_size"],
        price=row["price"],
        is_approved=bool(row["is_approved"]),
        submitted_by=row["submitted_by"],
    )


async def init_db() -> None:
    pool = await _get_pool()
    async with pool.acquire() as conn:
        for statement in SCHEMA.strip().split(";\n\n"):
            statement = statement.strip().rstrip(";")
            if statement:
                await conn.execute(statement)
        for column, col_type in STATION_NEW_COLUMNS.items():
            await conn.execute(f"ALTER TABLE stations ADD COLUMN IF NOT EXISTS {column} {col_type}")
        for column, col_type in USER_NEW_COLUMNS.items():
            await conn.execute(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {column} {col_type}")
        for column, col_type in NEWS_NEW_COLUMNS.items():
            await conn.execute(f"ALTER TABLE news_items ADD COLUMN IF NOT EXISTS {column} {col_type}")
        for statement in FUEL_TYPE_CHECK_MIGRATION:
            await conn.execute(statement)
    await seed_tips_if_empty()
    await seed_news_if_empty()


async def seed_if_empty(seed_rows: list[dict]) -> None:
    pool = await _get_pool()
    count = await pool.fetchval("SELECT COUNT(*) FROM stations")
    if count > 0:
        return
    for row in seed_rows:
        await pool.execute(
            """
            INSERT INTO stations (name, fuel_type, address, latitude, longitude, is_placeholder)
            VALUES ($1, $2, $3, $4, $5, $6)
            """,
            row["name"],
            row["fuel_type"],
            row["address"],
            row["latitude"],
            row["longitude"],
            int(row["is_placeholder"]),
        )


async def get_all_stations() -> list[Station]:
    """Только одобренные станции — то, что видят карта/боты и флоу выбора
    станции. Заявки, ждущие модерации (is_approved=0), сюда не попадают —
    см. get_pending_stations()/approve_station()/reject_station()."""
    pool = await _get_pool()
    rows = await pool.fetch(
        "SELECT * FROM stations WHERE is_approved = 1 ORDER BY fuel_type, name"
    )
    return [_row_to_station(r) for r in rows]


async def get_pending_stations() -> list[Station]:
    pool = await _get_pool()
    rows = await pool.fetch(
        "SELECT * FROM stations WHERE is_approved = 0 ORDER BY id"
    )
    return [_row_to_station(r) for r in rows]


async def approve_station(station_id: int) -> bool:
    pool = await _get_pool()
    result = await pool.execute(
        "UPDATE stations SET is_approved = 1 WHERE id = $1 AND is_approved = 0", station_id
    )
    return result != "UPDATE 0"


async def reject_station(station_id: int) -> bool:
    pool = await _get_pool()
    result = await pool.execute(
        "DELETE FROM stations WHERE id = $1 AND is_approved = 0", station_id
    )
    return result != "DELETE 0"


async def get_station(station_id: int) -> Station | None:
    pool = await _get_pool()
    row = await pool.fetchrow("SELECT * FROM stations WHERE id = $1", station_id)
    return _row_to_station(row) if row else None


async def record_views(station_ids: list[int]) -> None:
    if not station_ids:
        return
    pool = await _get_pool()
    await pool.execute(
        "UPDATE stations SET views_since_update = views_since_update + 1 WHERE id = ANY($1::int[])",
        station_ids,
    )


async def update_station_status(
    station_id: int,
    status: str,
    user_id: int,
    queue_size: str | None = None,
    price: float | None = None,
) -> tuple[int, bool]:
    """Обновляет статус заправки и счётчик отметок пользователя.

    Если тот же статус в течение часа подтверждает ДРУГОЙ пользователь, это
    считается не новой отметкой, а "подтверждением" — status_updated_at (и
    поэтому возраст отметки "обновлено N назад") не трогаем, только ставим
    status_confirmed_at/by, чтобы показать бейдж доверия. Очередь/цену
    обновляем в любом случае, если их передали.

    Возвращает (views_since_update ДО сброса, is_confirmation) — число
    просмотров нужно для сообщения "отдачи" автору предыдущей отметки.
    """
    now = datetime.datetime.utcnow().isoformat()
    pool = await _get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                "SELECT status, status_updated_at, status_updated_by, views_since_update "
                "FROM stations WHERE id = $1",
                station_id,
            )
            previous_views = row["views_since_update"] if row else 0

            is_confirmation = False
            if row and row["status"] == status and row["status_updated_by"] is not None:
                if row["status_updated_by"] != user_id and row["status_updated_at"]:
                    age = datetime.datetime.utcnow() - datetime.datetime.fromisoformat(
                        row["status_updated_at"]
                    )
                    is_confirmation = age <= datetime.timedelta(hours=1)

            if is_confirmation:
                await conn.execute(
                    """
                    UPDATE stations
                    SET status_confirmed_at = $1, status_confirmed_by = $2, queue_size = $3, price = $4
                    WHERE id = $5
                    """,
                    now,
                    user_id,
                    queue_size,
                    price,
                    station_id,
                )
            else:
                await conn.execute(
                    """
                    UPDATE stations
                    SET status = $1, status_updated_at = $2, status_updated_by = $3,
                        status_confirmed_at = NULL, status_confirmed_by = NULL,
                        views_since_update = 0, queue_size = $4, price = $5
                    WHERE id = $6
                    """,
                    status,
                    now,
                    user_id,
                    queue_size,
                    price,
                    station_id,
                )
            await conn.execute(
                """
                INSERT INTO users (user_id, marks_count) VALUES ($1, 1)
                ON CONFLICT (user_id) DO UPDATE SET marks_count = users.marks_count + 1
                """,
                user_id,
            )
            return previous_views, is_confirmation


async def add_station(
    name: str,
    fuel_type: str,
    address: str | None,
    latitude: float,
    longitude: float,
    submitted_by: int | None = None,
) -> int:
    """Станция от юзера (bot/handlers/add_station.py) всегда уходит на
    модерацию (is_approved=0) — на карту попадает только после /pending
    одобрения админом, см. approve_station()."""
    pool = await _get_pool()
    return await pool.fetchval(
        """
        INSERT INTO stations (name, fuel_type, address, latitude, longitude, is_placeholder, is_approved, submitted_by)
        VALUES ($1, $2, $3, $4, $5, 0, 0, $6)
        RETURNING id
        """,
        name,
        fuel_type,
        address,
        latitude,
        longitude,
        submitted_by,
    )


async def update_station_field(station_id: int, field: str, value) -> None:
    """Обновляет одно поле заправки. `field` берётся из фиксированного набора
    в handlers/admin.py, а не из пользовательского ввода, поэтому подстановка
    имени колонки в SQL здесь безопасна."""
    pool = await _get_pool()
    await pool.execute(f"UPDATE stations SET {field} = $1 WHERE id = $2", value, station_id)


async def update_station_location(station_id: int, latitude: float, longitude: float) -> None:
    pool = await _get_pool()
    await pool.execute(
        "UPDATE stations SET latitude = $1, longitude = $2 WHERE id = $3",
        latitude,
        longitude,
        station_id,
    )


async def delete_station(station_id: int) -> None:
    pool = await _get_pool()
    await pool.execute("DELETE FROM stations WHERE id = $1", station_id)


async def get_or_create_user_language(user_id: int) -> str:
    pool = await _get_pool()
    row = await pool.fetchrow("SELECT language FROM users WHERE user_id = $1", user_id)
    if row:
        return row["language"]
    await pool.execute(
        "INSERT INTO users (user_id, language) VALUES ($1, $2) ON CONFLICT (user_id) DO NOTHING",
        user_id,
        DEFAULT_LANG,
    )
    return DEFAULT_LANG


async def set_user_language(user_id: int, language: str) -> None:
    pool = await _get_pool()
    await pool.execute(
        """
        INSERT INTO users (user_id, language) VALUES ($1, $2)
        ON CONFLICT (user_id) DO UPDATE SET language = excluded.language
        """,
        user_id,
        language,
    )


async def get_user_marks_count(user_id: int) -> int:
    pool = await _get_pool()
    row = await pool.fetchrow("SELECT marks_count FROM users WHERE user_id = $1", user_id)
    return row["marks_count"] if row else 0


async def toggle_favorite(user_id: int, station_id: int) -> bool:
    """Переключает избранное для пары (пользователь, заправка).

    Возвращает True, если после вызова заправка в избранном, False — если
    убрана.
    """
    pool = await _get_pool()
    exists = await pool.fetchrow(
        "SELECT 1 FROM favorites WHERE user_id = $1 AND station_id = $2", user_id, station_id
    )
    if exists:
        await pool.execute(
            "DELETE FROM favorites WHERE user_id = $1 AND station_id = $2", user_id, station_id
        )
        return False
    await pool.execute(
        "INSERT INTO favorites (user_id, station_id) VALUES ($1, $2)", user_id, station_id
    )
    return True


async def get_user_favorite_ids(user_id: int) -> set[int]:
    pool = await _get_pool()
    rows = await pool.fetch("SELECT station_id FROM favorites WHERE user_id = $1", user_id)
    return {row["station_id"] for row in rows}


async def get_favorite_user_ids(station_id: int) -> list[int]:
    pool = await _get_pool()
    rows = await pool.fetch("SELECT user_id FROM favorites WHERE station_id = $1", station_id)
    return [row["user_id"] for row in rows]


async def get_notification_settings(user_id: int) -> dict[str, bool]:
    pool = await _get_pool()
    row = await pool.fetchrow(
        f"SELECT {', '.join(NOTIFY_FIELDS)} FROM users WHERE user_id = $1", user_id
    )
    if not row:
        # Строки users ещё нет — отдаём значения по умолчанию из
        # USER_NEW_COLUMNS, не создавая строку (она появится при первом
        # toggle_notification_setting или любом другом действии пользователя).
        return {"notify_available": True, "notify_closed": False, "notify_queue": False, "notify_price": False}
    return {field: bool(row[field]) for field in NOTIFY_FIELDS}


async def toggle_notification_setting(user_id: int, field: str) -> bool:
    """Переключает одну из NOTIFY_FIELDS для пользователя. Возвращает новое
    значение (True — включено)."""
    if field not in NOTIFY_FIELDS:
        raise ValueError(f"unknown notification field: {field}")
    pool = await _get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "INSERT INTO users (user_id) VALUES ($1) ON CONFLICT (user_id) DO NOTHING",
                user_id,
            )
            row = await conn.fetchrow(f"SELECT {field} FROM users WHERE user_id = $1", user_id)
            new_value = 0 if row[field] else 1
            await conn.execute(
                f"UPDATE users SET {field} = $1 WHERE user_id = $2", new_value, user_id
            )
    return bool(new_value)


async def get_favorite_user_ids_with_setting(station_id: int, field: str) -> list[int]:
    """Как get_favorite_user_ids, но только те, у кого включена настройка
    `field` (одна из NOTIFY_FIELDS)."""
    if field not in NOTIFY_FIELDS:
        raise ValueError(f"unknown notification field: {field}")
    pool = await _get_pool()
    rows = await pool.fetch(
        f"""
        SELECT f.user_id FROM favorites f
        JOIN users u ON u.user_id = f.user_id
        WHERE f.station_id = $1 AND u.{field} = 1
        """,
        station_id,
    )
    return [row["user_id"] for row in rows]


async def get_announcement() -> dict[str, str]:
    pool = await _get_pool()
    row = await pool.fetchrow("SELECT announce_uz, announce_ru FROM app_settings WHERE id = 1")
    if not row:
        return {"uz": "", "ru": ""}
    return {"uz": row["announce_uz"] or "", "ru": row["announce_ru"] or ""}


async def set_announcement(announce_uz: str, announce_ru: str) -> None:
    pool = await _get_pool()
    await pool.execute(
        """
        INSERT INTO app_settings (id, announce_uz, announce_ru, updated_at)
        VALUES (1, $1, $2, now()::text)
        ON CONFLICT (id) DO UPDATE SET
            announce_uz = excluded.announce_uz,
            announce_ru = excluded.announce_ru,
            updated_at = excluded.updated_at
        """,
        announce_uz,
        announce_ru,
    )


async def clear_announcement() -> None:
    await set_announcement("", "")


async def seed_tips_if_empty() -> None:
    pool = await _get_pool()
    count = await pool.fetchval("SELECT COUNT(*) FROM tips")
    if count > 0:
        return
    for tip in SEED_TIPS:
        await pool.execute(
            "INSERT INTO tips (tip_uz, tip_ru) VALUES ($1, $2)",
            tip["uz"],
            tip["ru"],
        )


async def get_all_tips() -> list[dict]:
    pool = await _get_pool()
    rows = await pool.fetch("SELECT id, tip_uz, tip_ru FROM tips ORDER BY id")
    return [{"id": row["id"], "uz": row["tip_uz"], "ru": row["tip_ru"]} for row in rows]


async def add_tip(tip_uz: str, tip_ru: str) -> None:
    pool = await _get_pool()
    await pool.execute("INSERT INTO tips (tip_uz, tip_ru) VALUES ($1, $2)", tip_uz, tip_ru)


async def delete_tip(tip_id: int) -> bool:
    pool = await _get_pool()
    result = await pool.execute("DELETE FROM tips WHERE id = $1", tip_id)
    return result != "DELETE 0"


async def seed_news_if_empty() -> None:
    pool = await _get_pool()
    count = await pool.fetchval("SELECT COUNT(*) FROM news_items")
    if count > 0:
        return
    for item in SEED_NEWS:
        await pool.execute(
            "INSERT INTO news_items (news_uz, news_ru) VALUES ($1, $2)",
            item["uz"],
            item["ru"],
        )


async def get_all_news() -> list[dict]:
    pool = await _get_pool()
    rows = await pool.fetch(
        "SELECT id, news_uz, news_ru, source, url, category, published_at FROM news_items ORDER BY id"
    )
    return [
        {
            "id": row["id"],
            "uz": row["news_uz"],
            "ru": row["news_ru"],
            "source": row["source"],
            "url": row["url"],
            "category": row["category"],
            "published_at": row["published_at"],
        }
        for row in rows
    ]


async def add_news(
    news_uz: str,
    news_ru: str,
    source: str | None = None,
    url: str | None = None,
    category: str = "country",
) -> None:
    pool = await _get_pool()
    await pool.execute(
        "INSERT INTO news_items (news_uz, news_ru, source, url, category) VALUES ($1, $2, $3, $4, $5)",
        news_uz,
        news_ru,
        source,
        url,
        category,
    )


async def delete_news(news_id: int) -> bool:
    pool = await _get_pool()
    result = await pool.execute("DELETE FROM news_items WHERE id = $1", news_id)
    return result != "DELETE 0"


async def has_seen_queue_tip(user_id: int) -> bool:
    pool = await _get_pool()
    row = await pool.fetchrow("SELECT seen_queue_tip FROM users WHERE user_id = $1", user_id)
    return bool(row["seen_queue_tip"]) if row else False


async def mark_seen_queue_tip(user_id: int) -> None:
    pool = await _get_pool()
    await pool.execute(
        """
        INSERT INTO users (user_id, seen_queue_tip) VALUES ($1, 1)
        ON CONFLICT (user_id) DO UPDATE SET seen_queue_tip = 1
        """,
        user_id,
    )
