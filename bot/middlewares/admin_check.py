from __future__ import annotations
from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from bot.db import repo


class AdminGuard(BaseMiddleware):
    def __init__(self, sessionmaker):
        self._sm = sessionmaker

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is not None:
            async with self._sm() as session:
                data["is_admin"] = await repo.is_admin(session, user.id)
        else:
            data["is_admin"] = False
        return await handler(event, data)
