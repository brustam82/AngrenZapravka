import logging
import time
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from bot import database as db
from bot.alerts import mark_update
from bot.i18n import DEFAULT_LANG, is_menu_button

logger = logging.getLogger(__name__)

_last_touch: dict[int, float] = {}
TOUCH_EVERY_SEC = 600


class LanguageMiddleware(BaseMiddleware):
    """Кладёт в data["lang"] язык пользователя и data["lang_chosen"].

    Если база недоступна — не роняем обработку, отвечаем по-узбекски
    (обработчик сам сообщит об ошибке, если ему нужна база).
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        mark_update()
        user = data.get("event_from_user")
        data["lang"], data["lang_chosen"] = DEFAULT_LANG, True
        if user is not None:
            try:
                data["lang"], data["lang_chosen"] = await db.get_user_language_info(user.id)
                if time.monotonic() - _last_touch.get(user.id, 0) > TOUCH_EVERY_SEC:
                    _last_touch[user.id] = time.monotonic()
                    await db.touch_user(user.id)
            except Exception:
                logger.warning("language lookup failed", exc_info=True)
                # База недоступна: язык из памяти, иначе из настроек Telegram.
                data["lang"] = cached_lang(user.id, user.language_code)
            if data["lang"] not in ("uz", "ru"):
                data["lang"] = DEFAULT_LANG
            remember_lang(user.id, data["lang"])
        return await handler(event, data)


_lang_cache: dict[int, str] = {}


def remember_lang(user_id: int, lang: str) -> None:
    if len(_lang_cache) > 50000:
        _lang_cache.clear()
    _lang_cache[user_id] = lang


def cached_lang(user_id: int, language_code: str | None = None) -> str:
    if user_id in _lang_cache:
        return _lang_cache[user_id]
    return "ru" if (language_code or "").startswith("ru") else DEFAULT_LANG


class ResetStateMiddleware(BaseMiddleware):
    """Кнопка главного меню или команда всегда выводит из любого шага.

    Раньше бот ждал цену и на «➕ Qoʻshish» отвечал «цена неверная» —
    водитель застревал. Теперь любой пункт меню и любая /команда сначала
    сбрасывают текущий шаг, а потом обрабатываются как обычно.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        if isinstance(event, Message):
            text = event.text or ""
            state = data.get("state")
            if state is not None and (text.startswith("/") or is_menu_button(text)):
                if await state.get_state() is not None:
                    await state.set_state(None)
                # Фильтры шагов смотрят на уже прочитанный raw_state.
                data["raw_state"] = None
        return await handler(event, data)
