"""
Слой доступа к данным. MVP использует SQLite (aiosqlite).

Схема таблицы `stations` спроектирована так, чтобы её можно было напрямую
перенести на Supabase/Postgres: достаточно создать такую же таблицу в
Postgres (типы почти не меняются, `INTEGER PRIMARY KEY AUTOINCREMENT` ->
`BIGSERIAL PRIMARY KEY`) и переписать этот модуль поверх `asyncpg`/
`supabase-py`, оставив сигнатуры функций прежними — остальной код бота
(handlers/keyboards) менять не придётся.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass

import aiosqlite

from bot.config import DB_PATH, STATUS_STALE_MINUTES

SCHEMA = """
CREATE TABLE IF NOT EXISTS stations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    fuel_type TEXT NOT NULL CHECK (fuel_type IN ('metan', 'propan', 'ai92')),
    address TEXT,
    latitude REAL,
    longitude REAL,
    is_placeholder INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'unknown',
    status_updated_at TEXT,
    status_updated_by INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


@dataclass
class Station:
    id: int
    name: str
    fuel_type: str
    address: str | None
    latitude: float | None
    longitude: float | None
    is_placeholder: bool
    status: str
    status_updated_at: str | None
    status_updated_by: int | None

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
    )


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(SCHEMA)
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
        cursor = await db.execute(
            "SELECT * FROM stations ORDER BY fuel_type, name"
        )
        rows = await cursor.fetchall()
        return [_row_to_station(r) for r in rows]


async def get_station(station_id: int) -> Station | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM stations WHERE id = ?", (station_id,)
        )
        row = await cursor.fetchone()
        return _row_to_station(row) if row else None


async def update_station_status(station_id: int, status: str, user_id: int) -> None:
    now = datetime.datetime.utcnow().isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE stations
            SET status = ?, status_updated_at = ?, status_updated_by = ?
            WHERE id = ?
            """,
            (status, now, user_id, station_id),
        )
        await db.commit()


async def add_station(
    name: str,
    fuel_type: str,
    address: str | None,
    latitude: float | None,
    longitude: float | None,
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
