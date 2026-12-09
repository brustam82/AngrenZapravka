"""
Слой доступа к данным. MVP использует SQLite (aiosqlite).

Схема спроектирована так, чтобы её можно было напрямую перенести на
Supabase/Postgres: достаточно создать такие же таблицы в Postgres и
переписать этот модуль поверх asyncpg/supabase-py, оставив сигнатуры
функций прежними — остальной код бота (handlers/keyboards) менять не
придётся.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass

import aiosqlite

from bot.config import DB_PATH, STATUS_STALE_MINUTES
from bot.i18n import DEFAULT_LANG

SCHEMA = """
CREATE TABLE IF NOT EXISTS stations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    fuel_type TEXT NOT NULL CHECK (fuel_type IN ('metan', 'propan', 'ai92')),
    address TEXT,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    is_placeholder INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'unknown',
    status_updated_at TEXT,
    status_updated_by INTEGER,
    views_since_update INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    language TEXT NOT NULL DEFAULT 'uz',
    marks_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS favorites (
    user_id INTEGER NOT NULL,
    station_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, station_id)
);
"""

# Колонки, добавленные в stations после первого релиза. Добавляются через
# ALTER TABLE ADD COLUMN при старте, если их ещё нет — это позволяет не
# терять данные в уже развёрнутой (ephemeral на Render, но на всякий случай)
# базе при обновлении кода.
STATION_NEW_COLUMNS = {
    "status_confirmed_at": "TEXT",
    "status_confirmed_by": "INTEGER",
    "queue_size": "TEXT",
    "price": "REAL",
}


async def _migrate_stations_columns(db: aiosqlite.Connection) -> None:
    cursor = await db.execute("PRAGMA table_info(stations)")
    existing = {row[1] for row in await cursor.fetchall()}
    for column, col_type in STATION_NEW_COLUMNS.items():
        if column not in existing:
            await db.execute(f"ALTER TABLE stations ADD COLUMN {column} {col_type}")


USER_NEW_COLUMNS = {
    "seen_queue_tip": "INTEGER NOT NULL DEFAULT 0",
}


async def _migrate_users_columns(db: aiosqlite.Connection) -> None:
    cursor = await db.execute("PRAGMA table_info(users)")
    existing = {row[1] for row in await cursor.fetchall()}
    for column, col_type in USER_NEW_COLUMNS.items():
        if column not in existing:
            await db.execute(f"ALTER TABLE users ADD COLUMN {column} {col_type}")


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

    def is_stale(self) -> bool:
        if not self.status_updated_at:
            return True
        updated = datetime.datetime.fromisoformat(self.status_updated_at)
        age = datetime.datetime.utcnow() - updated
        return age > datetime.timedelta(minutes=STATUS_STALE_MINUTES)

    def is_confirmed(self) -> bool:
        return bool(self.status_confirmed_at) and not self.is_stale()


def _row_to_station(row: aiosqlite.Row) -> Station:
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
    )


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(SCHEMA)
        await _migrate_stations_columns(db)
        await _migrate_users_columns(db)
        await db.commit()


async def seed_if_empty(seed_rows: list[dict]) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT COUNT(*) FROM stations")
        (count,) = await cursor.fetchone()
        if count > 0:
            return
        for row in seed_rows:
            await db.execute(
                """
                INSERT INTO stations (name, fuel_type, address, latitude, longitude, is_placeholder)
                VALUES (:name, :fuel_type, :address, :latitude, :longitude, :is_placeholder)
                """,
                row,
            )
        await db.commit()


async def get_all_stations() -> list[Station]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM stations ORDER BY fuel_type, name")
        rows = await cursor.fetchall()
        return [_row_to_station(r) for r in rows]


async def get_station(station_id: int) -> Station | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM stations WHERE id = ?", (station_id,))
        row = await cursor.fetchone()
        return _row_to_station(row) if row else None


async def record_views(station_ids: list[int]) -> None:
    if not station_ids:
        return
    async with aiosqlite.connect(DB_PATH) as db:
        placeholders = ",".join("?" * len(station_ids))
        await db.execute(
            f"UPDATE stations SET views_since_update = views_since_update + 1 "
            f"WHERE id IN ({placeholders})",
            station_ids,
        )
        await db.commit()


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
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT status, status_updated_at, status_updated_by, views_since_update "
            "FROM stations WHERE id = ?",
            (station_id,),
        )
        row = await cursor.fetchone()
        previous_views = row["views_since_update"] if row else 0

        is_confirmation = False
        if row and row["status"] == status and row["status_updated_by"] is not None:
            if row["status_updated_by"] != user_id and row["status_updated_at"]:
                age = datetime.datetime.utcnow() - datetime.datetime.fromisoformat(
                    row["status_updated_at"]
                )
                is_confirmation = age <= datetime.timedelta(hours=1)

        if is_confirmation:
            await db.execute(
                """
                UPDATE stations
                SET status_confirmed_at = ?, status_confirmed_by = ?, queue_size = ?, price = ?
                WHERE id = ?
                """,
                (now, user_id, queue_size, price, station_id),
            )
        else:
            await db.execute(
                """
                UPDATE stations
                SET status = ?, status_updated_at = ?, status_updated_by = ?,
                    status_confirmed_at = NULL, status_confirmed_by = NULL,
                    views_since_update = 0, queue_size = ?, price = ?
                WHERE id = ?
                """,
                (status, now, user_id, queue_size, price, station_id),
            )
        await db.execute(
            """
            INSERT INTO users (user_id, marks_count) VALUES (?, 1)
            ON CONFLICT(user_id) DO UPDATE SET marks_count = marks_count + 1
            """,
            (user_id,),
        )
        await db.commit()
        return previous_views, is_confirmation


async def add_station(
    name: str,
    fuel_type: str,
    address: str | None,
    latitude: float,
    longitude: float,
) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            INSERT INTO stations (name, fuel_type, address, latitude, longitude, is_placeholder)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (name, fuel_type, address, latitude, longitude),
        )
        await db.commit()
        return cursor.lastrowid


async def update_station_field(station_id: int, field: str, value) -> None:
    """Обновляет одно поле заправки. `field` берётся из фиксированного набора
    в handlers/admin.py, а не из пользовательского ввода, поэтому подстановка
    имени колонки в SQL здесь безопасна."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE stations SET {field} = ? WHERE id = ?", (value, station_id))
        await db.commit()


async def update_station_location(station_id: int, latitude: float, longitude: float) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE stations SET latitude = ?, longitude = ? WHERE id = ?",
            (latitude, longitude, station_id),
        )
        await db.commit()


async def delete_station(station_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM stations WHERE id = ?", (station_id,))
        await db.commit()


async def get_or_create_user_language(user_id: int) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT language FROM users WHERE user_id = ?", (user_id,))
        row = await cursor.fetchone()
        if row:
            return row[0]
        await db.execute(
            "INSERT INTO users (user_id, language) VALUES (?, ?)", (user_id, DEFAULT_LANG)
        )
        await db.commit()
        return DEFAULT_LANG


async def set_user_language(user_id: int, language: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO users (user_id, language) VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET language = excluded.language
            """,
            (user_id, language),
        )
        await db.commit()


async def get_user_marks_count(user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT marks_count FROM users WHERE user_id = ?", (user_id,)
        )
        row = await cursor.fetchone()
        return row[0] if row else 0


async def toggle_favorite(user_id: int, station_id: int) -> bool:
    """Переключает избранное для пары (пользователь, заправка).

    Возвращает True, если после вызова заправка в избранном, False — если
    убрана.
    """
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT 1 FROM favorites WHERE user_id = ? AND station_id = ?",
            (user_id, station_id),
        )
        exists = await cursor.fetchone()
        if exists:
            await db.execute(
                "DELETE FROM favorites WHERE user_id = ? AND station_id = ?",
                (user_id, station_id),
            )
            await db.commit()
            return False
        await db.execute(
            "INSERT INTO favorites (user_id, station_id) VALUES (?, ?)",
            (user_id, station_id),
        )
        await db.commit()
        return True


async def get_user_favorite_ids(user_id: int) -> set[int]:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT station_id FROM favorites WHERE user_id = ?", (user_id,)
        )
        rows = await cursor.fetchall()
        return {row[0] for row in rows}


async def get_favorite_user_ids(station_id: int) -> list[int]:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT user_id FROM favorites WHERE station_id = ?", (station_id,)
        )
        rows = await cursor.fetchall()
        return [row[0] for row in rows]


async def has_seen_queue_tip(user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT seen_queue_tip FROM users WHERE user_id = ?", (user_id,)
        )
        row = await cursor.fetchone()
        return bool(row[0]) if row else False


async def mark_seen_queue_tip(user_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO users (user_id, seen_queue_tip) VALUES (?, 1)
            ON CONFLICT(user_id) DO UPDATE SET seen_queue_tip = 1
            """,
            (user_id,),
        )
        await db.commit()
