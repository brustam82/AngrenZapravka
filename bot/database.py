"""
Слой доступа к данным. Хранилище — Postgres (Supabase, бесплатный тариф),
через пул соединений asyncpg.

Все изменения схемы — только добавляющие (CREATE ... IF NOT EXISTS,
ADD COLUMN IF NOT EXISTS): существующие строки и данные не трогаются.

ssl="require" по умолчанию (Supabase). Для локальной проверки без TLS
можно задать DATABASE_SSL=disable.
"""

from __future__ import annotations

import datetime
import json
import os
import time
from dataclasses import dataclass

import asyncpg

from bot.config import (
    DUPLICATE_RADIUS_M,
    NOTIFY_COOLDOWN_MIN,
    ONSITE_PROTECT_MIN,
    SAME_STATION_COOLDOWN_MIN,
    STATUS_STALE_MINUTES,
    USER_MARKS_PER_HOUR,
    DATABASE_URL,
)
from bot.geo import haversine_km
from bot.i18n import DEFAULT_LANG, fix_uz_apostrophes

_pool: asyncpg.Pool | None = None

SCHEMA = [
    """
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
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id BIGINT PRIMARY KEY,
        language TEXT NOT NULL DEFAULT 'uz',
        marks_count INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT now()::text
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS favorites (
        user_id BIGINT NOT NULL,
        station_id INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT now()::text,
        PRIMARY KEY (user_id, station_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS app_settings (
        id INTEGER PRIMARY KEY DEFAULT 1,
        announce_uz TEXT NOT NULL DEFAULT '',
        announce_ru TEXT NOT NULL DEFAULT '',
        updated_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tips (
        id SERIAL PRIMARY KEY,
        tip_uz TEXT NOT NULL,
        tip_ru TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT now()::text
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS news_items (
        id SERIAL PRIMARY KEY,
        news_uz TEXT NOT NULL,
        news_ru TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT now()::text
    )
    """,
    # Журнал всех принятых отметок — основа защиты от спама (лимиты по
    # времени) и статистики /stats. Ничего из старых таблиц не меняет.
    """
    CREATE TABLE IF NOT EXISTS marks (
        id BIGSERIAL PRIMARY KEY,
        station_id INTEGER NOT NULL,
        user_id BIGINT NOT NULL,
        status TEXT NOT NULL,
        near INTEGER NOT NULL DEFAULT 0,
        distance_m INTEGER,
        source TEXT NOT NULL DEFAULT 'bot',
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS marks_user_time ON marks (user_id, created_at)",
    "CREATE INDEX IF NOT EXISTS marks_station_time ON marks (station_id, created_at)",
    # Шаги диалога (FSM) — раньше жили только в памяти и терялись при
    # каждом перезапуске Render (водитель вводил цену — бот молчал).
    """
    CREATE TABLE IF NOT EXISTS fsm_state (
        key TEXT PRIMARY KEY,
        state TEXT,
        data JSONB NOT NULL DEFAULT '{}'::jsonb,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
]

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

STATION_NEW_COLUMNS = {
    "status_confirmed_at": "TEXT",
    "status_confirmed_by": "BIGINT",
    "queue_size": "TEXT",
    "price": "DOUBLE PRECISION",
    "is_approved": "INTEGER NOT NULL DEFAULT 1",
    "submitted_by": "BIGINT",
    # 1 — последний статус отмечен водителем, который был рядом (≤500 м).
    "status_near": "INTEGER NOT NULL DEFAULT 0",
    # Цена живёт дольше статуса, поэтому у неё своё время обновления.
    "price_updated_at": "TEXT",
    "queue_updated_at": "TEXT",
}

NEWS_NEW_COLUMNS = {
    "source": "TEXT",
    "url": "TEXT",
    "category": "TEXT NOT NULL DEFAULT 'country'",
    "published_at": "TEXT NOT NULL DEFAULT now()::text",
}

USER_NEW_COLUMNS = {
    "seen_queue_tip": "INTEGER NOT NULL DEFAULT 0",
    "notify_available": "INTEGER NOT NULL DEFAULT 1",
    "notify_closed": "INTEGER NOT NULL DEFAULT 0",
    "notify_queue": "INTEGER NOT NULL DEFAULT 0",
    "notify_price": "INTEGER NOT NULL DEFAULT 0",
    # 1 — водитель сам выбрал язык (при первом /start спрашиваем кнопками).
    "lang_chosen": "INTEGER NOT NULL DEFAULT 0",
    # Ф10: подписка "топливо появилось" по виду топлива на ВСЕХ заправках,
    # через запятую: "metan,ai92". Пусто — не подписан.
    "notify_fuel": "TEXT NOT NULL DEFAULT ''",
    "last_active_at": "TEXT",
    # 1 — админ запретил этому человеку отмечать и добавлять заправки (/ban).
    "is_banned": "INTEGER NOT NULL DEFAULT 0",
    # 1 — водитель заблокировал бота: не шлём ему уведомления, пока не вернётся.
    "bot_blocked": "INTEGER NOT NULL DEFAULT 0",
}

NOTIFY_FIELDS = ("notify_available", "notify_closed", "notify_queue", "notify_price")

FUEL_TYPE_CHECK_MIGRATION = (
    "ALTER TABLE stations DROP CONSTRAINT IF EXISTS stations_fuel_type_check",
    "ALTER TABLE stations ADD CONSTRAINT stations_fuel_type_check "
    "CHECK (fuel_type IN ('metan', 'propan', 'ai92', 'ai95'))",
)


def utcnow() -> datetime.datetime:
    """Наивное UTC-время — в таком виде (isoformat) хранятся все TEXT-метки
    времени в stations, менять формат старых данных не нужно."""
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _minutes_since(iso: str | None) -> float | None:
    if not iso:
        return None
    try:
        ts = datetime.datetime.fromisoformat(iso)
    except ValueError:
        return None
    if ts.tzinfo is not None:
        ts = ts.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return (utcnow() - ts).total_seconds() / 60


# «Предохранитель»: когда известно, что база лежит, не ждём таймаут
# подключения на каждом запросе — сразу отвечаем ошибкой, и водитель за
# секунду получает «сервер занят». Снимается первой удачной проверкой (ping).
_breaker_until = 0.0


def open_breaker(seconds: float) -> None:
    global _breaker_until
    _breaker_until = max(_breaker_until, time.monotonic() + seconds)


def close_breaker() -> None:
    global _breaker_until
    _breaker_until = 0.0


async def _get_pool(bypass_breaker: bool = False) -> asyncpg.Pool:
    global _pool
    if not bypass_breaker and time.monotonic() < _breaker_until:
        raise ConnectionError("database temporarily unavailable")
    if _pool is None:
        ssl_mode = os.getenv("DATABASE_SSL", "require")
        _pool = await asyncpg.create_pool(
            dsn=DATABASE_URL,
            ssl=None if ssl_mode == "disable" else ssl_mode,
            min_size=1,
            max_size=5,
            command_timeout=15,
            timeout=20,
        )
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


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
    status_near: bool = False
    price_updated_at: str | None = None
    queue_updated_at: str | None = None

    def status_age_minutes(self) -> float | None:
        return _minutes_since(self.status_updated_at)

    def is_stale(self) -> bool:
        age = self.status_age_minutes()
        return age is None or age > STATUS_STALE_MINUTES

    def effective_status(self) -> str:
        """Статус с учётом свежести: устаревший или пустой — 'no_data'."""
        if self.is_stale() or self.status == "unknown":
            return "no_data"
        return self.status

    def is_confirmed(self) -> bool:
        return bool(self.status_confirmed_at) and not self.is_stale()

    def queue_fresh(self) -> str | None:
        """Очередь показываем, только пока статус свежий."""
        if not self.queue_size or self.is_stale():
            return None
        return self.queue_size

    def price_age_days(self) -> float | None:
        age = _minutes_since(self.price_updated_at or self.status_updated_at)
        return None if age is None else age / 1440

    def price_fresh(self) -> float | None:
        """Цена меняется редко — показываем до 14 дней с её обновления."""
        if not self.price:
            return None
        days = self.price_age_days()
        if days is None or days > 14:
            return None
        return self.price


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
        status_near=bool(row["status_near"]),
        price_updated_at=row["price_updated_at"],
        queue_updated_at=row["queue_updated_at"],
    )


async def init_db() -> None:
    pool = await _get_pool(bypass_breaker=True)
    async with pool.acquire() as conn:
        close_breaker()
        for statement in SCHEMA:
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
    await fix_stored_uz_apostrophes()


UZ_TEXT_COLUMNS = (("stations", "name"), ("stations", "address"), ("tips", "tip_uz"), ("news_items", "news_uz"))


async def fix_stored_uz_apostrophes() -> int:
    """Разово (и безопасно при повторе) меняет ' ‘ ’ ` на правильные ʻ/ʼ
    в названиях/адресах заправок и узбекских советах/новостях.
    Меняется только написание апострофов, остальной текст не трогаем."""
    pool = await _get_pool()
    changed = 0
    for table, column in UZ_TEXT_COLUMNS:
        rows = await pool.fetch(
            f"SELECT id, {column} AS v FROM {table} WHERE {column} ~ $1", "['‘’`]|[oOgG]ʼ"
        )
        for row in rows:
            fixed = fix_uz_apostrophes(row["v"])
            if fixed != row["v"]:
                await pool.execute(f"UPDATE {table} SET {column} = $1 WHERE id = $2", fixed, row["id"])
                changed += 1
    return changed


async def ping() -> bool:
    try:
        pool = await _get_pool(bypass_breaker=True)
        ok = await pool.fetchval("SELECT 1") == 1
    except Exception:
        return False
    if ok:
        close_breaker()
    return ok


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


# ---------------------------------------------------------------- stations


async def get_all_stations() -> list[Station]:
    """Только одобренные станции — то, что видят карта и бот."""
    pool = await _get_pool()
    rows = await pool.fetch("SELECT * FROM stations WHERE is_approved = 1 ORDER BY fuel_type, name")
    return [_row_to_station(r) for r in rows]


async def get_pending_stations() -> list[Station]:
    pool = await _get_pool()
    rows = await pool.fetch("SELECT * FROM stations WHERE is_approved = 0 ORDER BY id")
    return [_row_to_station(r) for r in rows]


async def approve_station(station_id: int) -> bool:
    pool = await _get_pool()
    result = await pool.execute(
        "UPDATE stations SET is_approved = 1 WHERE id = $1 AND is_approved = 0", station_id
    )
    return result != "UPDATE 0"


async def reject_station(station_id: int) -> bool:
    pool = await _get_pool()
    result = await pool.execute("DELETE FROM stations WHERE id = $1 AND is_approved = 0", station_id)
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


@dataclass
class MarkResult:
    """Итог попытки отметить статус.

    outcome:
      saved      — новый статус сохранён;
      confirmed  — тот же статус подтвердил другой водитель;
      corrected  — водитель исправил свою же отметку (в окне cooldown);
      duplicate  — тот же водитель повторил тот же статус — ничего не меняем;
      rate_limited — слишком много отметок за час;
      protected  — отметка не с места не может перебить свежую отметку
                   другого водителя, сделанную на месте;
      not_found  — заправки нет (удалена или не одобрена);
      banned     — админ запретил этому человеку отмечать.
    """

    outcome: str
    station: Station | None = None
    old_effective_status: str = "no_data"
    old_queue: str | None = None
    protect_minutes: int = 0
    marks_count: int = 0

    @property
    def accepted(self) -> bool:
        return self.outcome in ("saved", "confirmed", "corrected")


async def apply_mark(
    station_id: int,
    user_id: int,
    status: str,
    *,
    near: bool,
    distance_m: int | None = None,
    source: str = "bot",
) -> MarkResult:
    pool = await _get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            if await conn.fetchval("SELECT is_banned FROM users WHERE user_id = $1", user_id):
                return MarkResult("banned")
            row = await conn.fetchrow(
                "SELECT * FROM stations WHERE id = $1 AND is_approved = 1 FOR UPDATE", station_id
            )
            if not row:
                return MarkResult("not_found")
            station = _row_to_station(row)
            old_eff = station.effective_status()
            result = MarkResult("saved", station, old_eff, station.queue_fresh())
            now = utcnow().isoformat()

            last = await conn.fetchrow(
                """
                SELECT id, status, created_at FROM marks
                WHERE user_id = $1 AND station_id = $2
                  AND created_at > now() - make_interval(mins => $3)
                ORDER BY created_at DESC LIMIT 1
                """,
                user_id,
                station_id,
                SAME_STATION_COOLDOWN_MIN,
            )
            if last is not None:
                if last["status"] == status:
                    result.outcome = "duplicate"
                    return result
                # Исправление своей же недавней отметки: меняем статус, но
                # не считаем это новой отметкой (не растёт счётчик).
                await conn.execute(
                    """
                    UPDATE stations SET status = $1, status_updated_at = $2, status_updated_by = $3,
                        status_near = $4, status_confirmed_at = NULL, status_confirmed_by = NULL,
                        queue_size = NULL, queue_updated_at = NULL
                    WHERE id = $5
                    """,
                    status, now, user_id, int(near), station_id,
                )
                await conn.execute(
                    "UPDATE marks SET status = $1, near = GREATEST(near, $2) WHERE id = $3",
                    status, int(near), last["id"],
                )
                result.outcome = "corrected"
                result.marks_count = await conn.fetchval(
                    "SELECT marks_count FROM users WHERE user_id = $1", user_id
                ) or 0
                return result

            recent = await conn.fetchval(
                "SELECT COUNT(*) FROM marks WHERE user_id = $1 AND created_at > now() - interval '1 hour'",
                user_id,
            )
            if recent >= USER_MARKS_PER_HOUR:
                result.outcome = "rate_limited"
                return result

            age = station.status_age_minutes()
            # "near" из Mini App — это координаты, присланные самим клиентом в
            # JSON, без проверки Telegram: их легко подделать запросом в обход
            # интерфейса. Поэтому отметка из карты никогда не обходит защиту
            # "не перебивать свежую отметку с места" — это может только бот
            # (там near приходит из родного запроса геолокации Telegram).
            if (
                (not near or source == "map")
                and station.status_near
                and station.status_updated_by not in (None, user_id)
                and status != station.status
                and age is not None
                and age < ONSITE_PROTECT_MIN
            ):
                result.outcome = "protected"
                result.protect_minutes = max(1, int(age))
                return result

            is_confirmation = (
                station.status == status
                and station.status_updated_by not in (None, user_id)
                and age is not None
                and age <= 60
            )
            if is_confirmation:
                await conn.execute(
                    """
                    UPDATE stations SET status_confirmed_at = $1, status_confirmed_by = $2,
                        status_near = GREATEST(status_near, $3)
                    WHERE id = $4
                    """,
                    now, user_id, int(near), station_id,
                )
                result.outcome = "confirmed"
            else:
                await conn.execute(
                    """
                    UPDATE stations
                    SET status = $1, status_updated_at = $2, status_updated_by = $3,
                        status_near = $4, status_confirmed_at = NULL, status_confirmed_by = NULL,
                        views_since_update = 0, queue_size = NULL, queue_updated_at = NULL
                    WHERE id = $5
                    """,
                    status, now, user_id, int(near), station_id,
                )

            await conn.execute(
                """
                INSERT INTO marks (station_id, user_id, status, near, distance_m, source)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                station_id, user_id, status, int(near), distance_m, source,
            )
            result.marks_count = await conn.fetchval(
                """
                INSERT INTO users (user_id, marks_count) VALUES ($1, 1)
                ON CONFLICT (user_id) DO UPDATE SET marks_count = users.marks_count + 1
                RETURNING marks_count
                """,
                user_id,
            )
            return result


async def _has_recent_mark(conn, user_id: int, station_id: int, minutes: int = 30) -> bool:
    return bool(
        await conn.fetchval(
            """
            SELECT 1 FROM marks WHERE user_id = $1 AND station_id = $2
              AND created_at > now() - make_interval(mins => $3) LIMIT 1
            """,
            user_id,
            station_id,
            minutes,
        )
    )


async def set_station_queue(station_id: int, user_id: int, queue: str) -> tuple[bool, str | None]:
    """Очередь можно указать только сразу после своей отметки (30 мин).
    Возвращает (успех, старая очередь)."""
    pool = await _get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            if not await _has_recent_mark(conn, user_id, station_id):
                return False, None
            row = await conn.fetchrow(
                "SELECT * FROM stations WHERE id = $1 FOR UPDATE", station_id
            )
            if not row:
                return False, None
            old = _row_to_station(row).queue_fresh()
            await conn.execute(
                "UPDATE stations SET queue_size = $1, queue_updated_at = $2 WHERE id = $3",
                queue, utcnow().isoformat(), station_id,
            )
            return True, old


async def set_station_price(station_id: int, user_id: int, price: float) -> tuple[bool, float | None]:
    """Цену можно указать только сразу после своей отметки (30 мин).
    Возвращает (успех, старая цена)."""
    pool = await _get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            if not await _has_recent_mark(conn, user_id, station_id):
                return False, None
            row = await conn.fetchrow("SELECT * FROM stations WHERE id = $1 FOR UPDATE", station_id)
            if not row:
                return False, None
            old = _row_to_station(row).price_fresh()
            await conn.execute(
                "UPDATE stations SET price = $1, price_updated_at = $2 WHERE id = $3",
                price, utcnow().isoformat(), station_id,
            )
            return True, old


def _norm_name(name: str) -> str:
    return "".join(ch for ch in name.lower() if ch.isalnum())


async def find_duplicate_station(name: str, lat: float, lng: float) -> Station | None:
    """Похожая заправка (одобренная или в очереди) рядом — значит, дубль."""
    pool = await _get_pool()
    rows = await pool.fetch("SELECT * FROM stations")
    target = _norm_name(name)
    for row in rows:
        st = _row_to_station(row)
        dist_m = haversine_km(lat, lng, st.latitude, st.longitude) * 1000
        if dist_m > DUPLICATE_RADIUS_M:
            continue
        other = _norm_name(st.name)
        if dist_m <= 40 or (target and other and (target in other or other in target)):
            return st
    return None


async def count_user_submissions_today(user_id: int) -> int:
    pool = await _get_pool()
    return await pool.fetchval(
        """
        SELECT COUNT(*) FROM stations
        WHERE submitted_by = $1 AND created_at::timestamptz > now() - interval '1 day'
        """,
        user_id,
    )


async def add_station(
    name: str,
    fuel_type: str,
    address: str | None,
    latitude: float,
    longitude: float,
    submitted_by: int | None = None,
) -> int:
    """Станция от водителя всегда уходит на модерацию (is_approved=0)."""
    pool = await _get_pool()
    return await pool.fetchval(
        """
        INSERT INTO stations (name, fuel_type, address, latitude, longitude, is_placeholder, is_approved, submitted_by)
        VALUES ($1, $2, $3, $4, $5, 0, 0, $6)
        RETURNING id
        """,
        fix_uz_apostrophes(name), fuel_type, fix_uz_apostrophes(address), latitude, longitude, submitted_by,
    )


async def update_station_field(station_id: int, field: str, value) -> None:
    """`field` — из фиксированного набора в handlers/admin.py."""
    if field not in ("name", "address", "fuel_type"):
        raise ValueError(f"field not allowed: {field}")
    if field in ("name", "address"):
        value = fix_uz_apostrophes(value)
    pool = await _get_pool()
    await pool.execute(f"UPDATE stations SET {field} = $1 WHERE id = $2", value, station_id)


async def update_station_location(station_id: int, latitude: float, longitude: float) -> None:
    pool = await _get_pool()
    await pool.execute(
        "UPDATE stations SET latitude = $1, longitude = $2 WHERE id = $3", latitude, longitude, station_id
    )


async def delete_station(station_id: int) -> None:
    pool = await _get_pool()
    await pool.execute("DELETE FROM stations WHERE id = $1", station_id)


# ------------------------------------------------------------------- users


async def get_user_language_info(user_id: int) -> tuple[str, bool]:
    """(язык, выбран ли язык самим водителем). Создаёт строку при первом
    обращении."""
    pool = await _get_pool()
    row = await pool.fetchrow("SELECT language, lang_chosen FROM users WHERE user_id = $1", user_id)
    if row:
        return row["language"], bool(row["lang_chosen"])
    await pool.execute(
        "INSERT INTO users (user_id, language) VALUES ($1, $2) ON CONFLICT (user_id) DO NOTHING",
        user_id,
        DEFAULT_LANG,
    )
    return DEFAULT_LANG, False


async def get_or_create_user_language(user_id: int) -> str:
    lang, _ = await get_user_language_info(user_id)
    return lang


async def set_user_language(user_id: int, language: str) -> None:
    pool = await _get_pool()
    await pool.execute(
        """
        INSERT INTO users (user_id, language, lang_chosen) VALUES ($1, $2, 1)
        ON CONFLICT (user_id) DO UPDATE SET language = excluded.language, lang_chosen = 1
        """,
        user_id,
        language,
    )


async def touch_user(user_id: int) -> None:
    pool = await _get_pool()
    await pool.execute(
        "UPDATE users SET last_active_at = $1, bot_blocked = 0 WHERE user_id = $2", utcnow().isoformat(), user_id
    )


async def set_bot_blocked(user_id: int) -> None:
    pool = await _get_pool()
    await pool.execute("UPDATE users SET bot_blocked = 1 WHERE user_id = $1", user_id)


async def is_banned(user_id: int) -> bool:
    pool = await _get_pool()
    return bool(await pool.fetchval("SELECT is_banned FROM users WHERE user_id = $1", user_id))


async def set_banned(user_id: int, banned: bool) -> None:
    pool = await _get_pool()
    await pool.execute(
        """
        INSERT INTO users (user_id, is_banned) VALUES ($1, $2)
        ON CONFLICT (user_id) DO UPDATE SET is_banned = excluded.is_banned
        """,
        user_id,
        int(banned),
    )


async def get_recent_marks(station_id: int | None = None, user_id: int | None = None, limit: int = 15) -> list[dict]:
    """Последние отметки (для админа: кто, где, что, с места ли)."""
    pool = await _get_pool()
    rows = await pool.fetch(
        """
        SELECT m.station_id, m.user_id, m.status, m.near, m.distance_m, m.source, m.created_at,
               s.name, s.fuel_type
        FROM marks m LEFT JOIN stations s ON s.id = m.station_id
        WHERE ($1::int IS NULL OR m.station_id = $1) AND ($2::bigint IS NULL OR m.user_id = $2)
        ORDER BY m.created_at DESC LIMIT $3
        """,
        station_id,
        user_id,
        limit,
    )
    return [dict(r) for r in rows]


def _ts_to_iso(ts: datetime.datetime) -> str:
    """timestamptz из marks → наш формат status_updated_at (UTC без зоны)."""
    if ts.tzinfo is not None:
        ts = ts.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return ts.isoformat()


async def revert_user_marks(user_id: int, hours: int) -> tuple[int, int]:
    """Удаляет отметки человека за последние hours часов и возвращает
    заправкам предыдущий статус (последнюю оставшуюся отметку или «нет
    данных»). Возвращает (сколько отметок удалено, сколько заправок затронуто)."""
    pool = await _get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            deleted = await conn.fetch(
                """
                DELETE FROM marks WHERE user_id = $1 AND created_at > now() - make_interval(hours => $2)
                RETURNING station_id
                """,
                user_id,
                hours,
            )
            station_ids = sorted({r["station_id"] for r in deleted})
            for sid in station_ids:
                st = await conn.fetchrow(
                    "SELECT status_updated_by, status_confirmed_by FROM stations WHERE id = $1 FOR UPDATE", sid
                )
                if st is None:
                    continue
                if st["status_updated_by"] == user_id:
                    last = await conn.fetchrow(
                        """
                        SELECT status, user_id, near, created_at FROM marks
                        WHERE station_id = $1 ORDER BY created_at DESC LIMIT 1
                        """,
                        sid,
                    )
                    if last:
                        await conn.execute(
                            """
                            UPDATE stations SET status = $1, status_updated_at = $2, status_updated_by = $3,
                                status_near = $4, status_confirmed_at = NULL, status_confirmed_by = NULL,
                                queue_size = NULL, queue_updated_at = NULL
                            WHERE id = $5
                            """,
                            last["status"], _ts_to_iso(last["created_at"]), last["user_id"], last["near"], sid,
                        )
                    else:
                        await conn.execute(
                            """
                            UPDATE stations SET status = 'unknown', status_updated_at = NULL,
                                status_updated_by = NULL, status_near = 0, status_confirmed_at = NULL,
                                status_confirmed_by = NULL, queue_size = NULL, queue_updated_at = NULL
                            WHERE id = $1
                            """,
                            sid,
                        )
                elif st["status_confirmed_by"] == user_id:
                    await conn.execute(
                        "UPDATE stations SET status_confirmed_at = NULL, status_confirmed_by = NULL WHERE id = $1",
                        sid,
                    )
            await conn.execute(
                "UPDATE users SET marks_count = GREATEST(0, marks_count - $2) WHERE user_id = $1",
                user_id,
                len(deleted),
            )
            return len(deleted), len(station_ids)


async def get_user_marks_count(user_id: int) -> int:
    pool = await _get_pool()
    row = await pool.fetchrow("SELECT marks_count FROM users WHERE user_id = $1", user_id)
    return row["marks_count"] if row else 0


async def toggle_favorite(user_id: int, station_id: int) -> bool:
    """True — после вызова заправка в избранном."""
    pool = await _get_pool()
    async with pool.acquire() as conn:
        deleted = await conn.execute(
            "DELETE FROM favorites WHERE user_id = $1 AND station_id = $2", user_id, station_id
        )
        if deleted != "DELETE 0":
            return False
        await conn.execute(
            "INSERT INTO favorites (user_id, station_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
            user_id,
            station_id,
        )
        return True


async def get_user_favorite_ids(user_id: int) -> set[int]:
    pool = await _get_pool()
    rows = await pool.fetch("SELECT station_id FROM favorites WHERE user_id = $1", user_id)
    return {row["station_id"] for row in rows}


async def get_notification_settings(user_id: int) -> dict[str, bool]:
    pool = await _get_pool()
    row = await pool.fetchrow(f"SELECT {', '.join(NOTIFY_FIELDS)} FROM users WHERE user_id = $1", user_id)
    if not row:
        return {"notify_available": True, "notify_closed": False, "notify_queue": False, "notify_price": False}
    return {field: bool(row[field]) for field in NOTIFY_FIELDS}


async def toggle_notification_setting(user_id: int, field: str) -> bool:
    if field not in NOTIFY_FIELDS:
        raise ValueError(f"unknown notification field: {field}")
    pool = await _get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "INSERT INTO users (user_id) VALUES ($1) ON CONFLICT (user_id) DO NOTHING", user_id
            )
            return bool(
                await conn.fetchval(
                    f"UPDATE users SET {field} = 1 - {field} WHERE user_id = $1 RETURNING {field}",
                    user_id,
                )
            )


async def get_favorite_user_ids_with_setting(station_id: int, field: str) -> list[int]:
    if field not in NOTIFY_FIELDS:
        raise ValueError(f"unknown notification field: {field}")
    pool = await _get_pool()
    rows = await pool.fetch(
        f"""
        SELECT f.user_id FROM favorites f JOIN users u ON u.user_id = f.user_id
        WHERE f.station_id = $1 AND u.{field} = 1 AND u.bot_blocked = 0
        """,
        station_id,
    )
    return [row["user_id"] for row in rows]


async def get_fuel_subscriptions(user_id: int) -> set[str]:
    pool = await _get_pool()
    value = await pool.fetchval("SELECT notify_fuel FROM users WHERE user_id = $1", user_id)
    return {f for f in (value or "").split(",") if f}


async def toggle_fuel_subscription(user_id: int, fuel_type: str) -> bool:
    """Ф10. True — после вызова подписан."""
    current = await get_fuel_subscriptions(user_id)
    now_on = fuel_type not in current
    if now_on:
        current.add(fuel_type)
    else:
        current.discard(fuel_type)
    pool = await _get_pool()
    await pool.execute(
        """
        INSERT INTO users (user_id, notify_fuel) VALUES ($1, $2)
        ON CONFLICT (user_id) DO UPDATE SET notify_fuel = excluded.notify_fuel
        """,
        user_id,
        ",".join(sorted(current)),
    )
    return now_on


async def get_fuel_subscriber_ids(fuel_type: str) -> list[int]:
    pool = await _get_pool()
    rows = await pool.fetch(
        "SELECT user_id FROM users WHERE bot_blocked = 0 AND ',' || notify_fuel || ',' LIKE '%,' || $1 || ',%'",
        fuel_type,
    )
    return [row["user_id"] for row in rows]


# ----------------------------------------------------------- notify throttle

# Кто и о какой заправке уже получал уведомление (в памяти: потеря при
# перезапуске безопасна — максимум одно лишнее уведомление).
_notify_sent: dict[tuple[int, str], datetime.datetime] = {}


def notify_allowed(user_id: int, key: str) -> bool:
    now = utcnow()
    last = _notify_sent.get((user_id, key))
    if last and (now - last).total_seconds() < NOTIFY_COOLDOWN_MIN * 60:
        return False
    _notify_sent[(user_id, key)] = now
    if len(_notify_sent) > 20000:
        cutoff = now - datetime.timedelta(minutes=NOTIFY_COOLDOWN_MIN)
        for k in [k for k, v in _notify_sent.items() if v < cutoff]:
            _notify_sent.pop(k, None)
    return True


# ------------------------------------------------------------------- stats


async def get_stats() -> dict:
    pool = await _get_pool()
    row = await pool.fetchrow(
        """
        SELECT
          (SELECT COUNT(*) FROM users) AS users_total,
          (SELECT COUNT(*) FROM users
             WHERE last_active_at IS NOT NULL
               AND last_active_at::timestamp > (now() at time zone 'utc') - interval '1 day') AS active_1d,
          (SELECT COUNT(*) FROM users
             WHERE last_active_at IS NOT NULL
               AND last_active_at::timestamp > (now() at time zone 'utc') - interval '7 days') AS active_7d,
          (SELECT COUNT(*) FROM marks WHERE created_at > now() - interval '1 day') AS marks_1d,
          (SELECT COUNT(*) FROM marks WHERE created_at > now() - interval '7 days') AS marks_7d,
          (SELECT COUNT(DISTINCT user_id) FROM marks WHERE created_at > now() - interval '7 days') AS markers_7d,
          (SELECT COUNT(*) FROM marks WHERE created_at > now() - interval '7 days' AND near = 1) AS near_7d,
          (SELECT COUNT(*) FROM stations WHERE is_approved = 0) AS pending,
          (SELECT COUNT(*) FROM favorites) AS favorites
        """
    )
    return dict(row)


# ------------------------------------------------------------ announcements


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
    if await pool.fetchval("SELECT COUNT(*) FROM tips") > 0:
        return
    for tip in SEED_TIPS:
        await pool.execute(
            "INSERT INTO tips (tip_uz, tip_ru) VALUES ($1, $2)", fix_uz_apostrophes(tip["uz"]), tip["ru"]
        )


async def get_all_tips() -> list[dict]:
    pool = await _get_pool()
    rows = await pool.fetch("SELECT id, tip_uz, tip_ru FROM tips ORDER BY id")
    return [{"id": row["id"], "uz": row["tip_uz"], "ru": row["tip_ru"]} for row in rows]


async def add_tip(tip_uz: str, tip_ru: str) -> None:
    pool = await _get_pool()
    await pool.execute("INSERT INTO tips (tip_uz, tip_ru) VALUES ($1, $2)", fix_uz_apostrophes(tip_uz), tip_ru)


async def delete_tip(tip_id: int) -> bool:
    pool = await _get_pool()
    return await pool.execute("DELETE FROM tips WHERE id = $1", tip_id) != "DELETE 0"


async def seed_news_if_empty() -> None:
    pool = await _get_pool()
    if await pool.fetchval("SELECT COUNT(*) FROM news_items") > 0:
        return
    for item in SEED_NEWS:
        await pool.execute(
            "INSERT INTO news_items (news_uz, news_ru) VALUES ($1, $2)",
            fix_uz_apostrophes(item["uz"]),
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


async def add_news(news_uz: str, news_ru: str, source=None, url=None, category: str = "country") -> None:
    pool = await _get_pool()
    await pool.execute(
        "INSERT INTO news_items (news_uz, news_ru, source, url, category) VALUES ($1, $2, $3, $4, $5)",
        fix_uz_apostrophes(news_uz), news_ru, source, url, category,
    )


async def delete_news(news_id: int) -> bool:
    pool = await _get_pool()
    return await pool.execute("DELETE FROM news_items WHERE id = $1", news_id) != "DELETE 0"


# -------------------------------------------------------------- FSM storage


async def fsm_get(key: str) -> tuple[str | None, dict]:
    pool = await _get_pool()
    row = await pool.fetchrow("SELECT state, data FROM fsm_state WHERE key = $1", key)
    if not row:
        return None, {}
    data = row["data"]
    if isinstance(data, str):
        data = json.loads(data)
    return row["state"], data or {}


async def fsm_set_state(key: str, state: str | None) -> None:
    pool = await _get_pool()
    await pool.execute(
        """
        INSERT INTO fsm_state (key, state, updated_at) VALUES ($1, $2, now())
        ON CONFLICT (key) DO UPDATE SET state = excluded.state, updated_at = now()
        """,
        key,
        state,
    )


async def fsm_set_data(key: str, data: dict) -> None:
    pool = await _get_pool()
    await pool.execute(
        """
        INSERT INTO fsm_state (key, data, updated_at) VALUES ($1, $2::jsonb, now())
        ON CONFLICT (key) DO UPDATE SET data = excluded.data, updated_at = now()
        """,
        key,
        json.dumps(data, ensure_ascii=False),
    )


async def fsm_cleanup(days: int = 7) -> None:
    pool = await _get_pool()
    await pool.execute(
        "DELETE FROM fsm_state WHERE updated_at < now() - make_interval(days => $1)", days
    )
