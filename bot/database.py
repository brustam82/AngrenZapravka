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
"""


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

    def is_stale(self) -> bool:
        if not self.status_updated_at:
            return True
        updated = datetime.datetime.fromisoformat(self.status_updated_at)
        age = datetime.datetime.utcnow() - updated
        return age > datetime.timedelta(minutes=STATUS_STALE_MINUTES)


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
    )


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(SCHEMA)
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


async def update_station_status(station_id: int, status: str, user_id: int) -> int:
    """Обновляет статус заправки и счётчик отметок пользователя.

    Возвращает значение views_since_update ДО сброса — сколько раз заправку
    смотрели с момента предыдущей отметки (для сообщения "отдачи" автору).
    """
    now = datetime.datetime.utcnow().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT views_since_update FROM stations WHERE id = ?", (station_id,)
        )
        row = await cursor.fetchone()
        previous_views = row[0] if row else 0

        await db.execute(
            """
            UPDATE stations
            SET status = ?, status_updated_at = ?, status_updated_by = ?, views_since_update = 0
            WHERE id = ?
            """,
            (status, now, user_id, station_id),
        )
        await db.execute(
            """
            INSERT INTO users (user_id, marks_count) VALUES (?, 1)
            ON CONFLICT(user_id) DO UPDATE SET marks_count = marks_count + 1
            """,
            (user_id,),
        )
        await db.commit()
        return previous_views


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
