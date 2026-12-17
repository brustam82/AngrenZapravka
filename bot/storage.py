"""
Хранилище шагов диалога (FSM) в Postgres.

Раньше было MemoryStorage: Render перезапускает бесплатный сервис при
каждом деплое и иногда сам — водитель посреди ввода цены оставался
"в пустоте". Теперь шаг и данные лежат в таблице fsm_state.

Если база временно недоступна, работаем из памяти (резервная копия
последнего известного состояния), чтобы бот не падал целиком.
"""

from __future__ import annotations

import logging
from typing import Any, Mapping

from aiogram.fsm.state import State
from aiogram.fsm.storage.base import BaseStorage, StateType, StorageKey

from bot import database as db

logger = logging.getLogger(__name__)


def _key(key: StorageKey) -> str:
    return ":".join(
        str(part)
        for part in (
            key.bot_id,
            key.chat_id,
            key.user_id,
            key.thread_id or 0,
            key.business_connection_id or "",
            key.destiny,
        )
    )


def _state_name(state: StateType) -> str | None:
    if state is None:
        return None
    if isinstance(state, State):
        return state.state
    return str(state)


class PostgresStorage(BaseStorage):
    def __init__(self) -> None:
        self._mem_state: dict[str, str | None] = {}
        self._mem_data: dict[str, dict[str, Any]] = {}

    async def set_state(self, key: StorageKey, state: StateType = None) -> None:
        k = _key(key)
        name = _state_name(state)
        self._mem_state[k] = name
        try:
            await db.fsm_set_state(k, name)
        except Exception:
            logger.warning("fsm: set_state fallback to memory", exc_info=True)

    async def get_state(self, key: StorageKey) -> str | None:
        k = _key(key)
        try:
            state, data = await db.fsm_get(k)
            self._mem_state[k] = state
            self._mem_data[k] = data
            return state
        except Exception:
            logger.warning("fsm: get_state fallback to memory", exc_info=True)
            return self._mem_state.get(k)

    async def set_data(self, key: StorageKey, data: Mapping[str, Any]) -> None:
        k = _key(key)
        plain = dict(data)
        self._mem_data[k] = plain
        try:
            await db.fsm_set_data(k, plain)
        except Exception:
            logger.warning("fsm: set_data fallback to memory", exc_info=True)

    async def get_data(self, key: StorageKey) -> dict[str, Any]:
        k = _key(key)
        try:
            state, data = await db.fsm_get(k)
            self._mem_state[k] = state
            self._mem_data[k] = data
            return dict(data)
        except Exception:
            logger.warning("fsm: get_data fallback to memory", exc_info=True)
            return dict(self._mem_data.get(k, {}))

    async def close(self) -> None:
        return None
