from __future__ import annotations
from typing import Callable, Dict, Optional
from contextlib import AbstractAsyncContextManager

from bot.db import repo
from bot.texts import SETTING_KEYS

SessionCM = Callable[[], AbstractAsyncContextManager]


class SettingsCache:
    def __init__(self, session_cm_factory: SessionCM):
        self._cm = session_cm_factory
        self._values: Dict[str, str] = {}

    async def load(self) -> None:
        async with self._cm() as s:
            stored = await repo.all_settings(s)
        merged = dict(SETTING_KEYS)
        merged.update(stored)
        self._values = merged

    def get(self, key: str) -> str:
        return self._values.get(key, SETTING_KEYS.get(key, ""))

    def get_int(self, key: str) -> Optional[int]:
        v = self.get(key)
        if not v:
            return None
        try:
            return int(v)
        except ValueError:
            return None

    async def set(self, key: str, value: str) -> None:
        async with self._cm() as s:
            await repo.set_setting(s, key, value)
            await s.commit()
        self._values[key] = value
